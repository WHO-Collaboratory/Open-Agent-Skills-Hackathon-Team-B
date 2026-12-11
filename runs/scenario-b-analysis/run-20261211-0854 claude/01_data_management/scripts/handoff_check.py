#!/usr/bin/env python3
"""Stage 1 handoff check: compare dq-data-clean outputs with the processed workbook.

Aggregate counts only; no names or ids are printed or written. Cleaned records are
expanded to their source Excel rows (source_excel_rows) so each processed row can be
compared cell by cell with the cleaned value of the record it was merged into.
Run from the project root.
"""
import csv, json, os, re, sys
import pandas as pd

RUN = sys.argv[1] if len(sys.argv) > 1 else "runs/scenario-b-analysis/run-20261211-0854/01_data_management"
CLEAN = os.path.join(RUN, "05_clean_data")
PROC = "data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx"
RAW = "data-scenario-B/raw/outbreak_data_2026-04-29.xlsx"
PII = {"id", "case_name", "from", "to", "participant_id", "contact_name", "named_by"}
LINK = {("linelist", "case_name"): "person_link_token", ("contacts", "from"): "from_person_link_token",
        ("contacts", "to"): "to_person_link_token", ("serosurvey", "named_by"): "named_by_person_link_token",
        ("serosurvey", "contact_name"): "contact_person_link_token"}

def norm(v):
    """Comparable text: blank, ISO date, integer-valued numbers without .0, TRUE/FALSE."""
    if v is None or (not isinstance(v, str) and pd.isna(v)) or (isinstance(v, str) and v.strip() == ""):
        return ""
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    s = str(v).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}( 00:00:00)?", s):
        return s[:10]
    try:
        f = float(s)
        return str(int(f)) if f.is_integer() else repr(round(f, 6)).rstrip("0").rstrip(".")
    except ValueError:
        pass
    if s.upper() in ("TRUE", "FALSE"):
        return s.upper()
    return s

proc = pd.read_excel(PROC, sheet_name=None)
raw_hdr = {s: list(d.columns) for s, d in pd.read_excel(RAW, sheet_name=None, nrows=0).items()}
map_rows, sheet_rows, agree_rows = [], [], []
key = {}
for sh, pdf in proc.items():
    if sh == "data_dictionary":
        continue
    cpath = os.path.join(CLEAN, f"cleaned_{sh}.csv")
    cdf = pd.read_csv(cpath, dtype=str, keep_default_na=False)
    ccols = list(cdf.columns)
    # ---- column map
    for col in pdf.columns:
        if col in PII:
            cc = LINK.get((sh, col), "")
            status = "stripped_pii_pseudonymised" if cc else "stripped_pii"
            note = ("replaced by opaque run-local token (exact normalised-name match); record_uid/source_excel_rows replace row ids"
                    if cc else "not exported; record_uid + source_excel_rows identify the row")
        elif col in ccols:
            cc, status, note = col, "same_name", ""
        elif f"{col}__clean" in ccols:
            cc, status, note = f"{col}__clean", "renamed_clean_suffix", "dq-date-clean labelled date column (ISO text)"
        else:
            cc, status, note = "", "missing_in_cleaned", ""
        map_rows.append({"sheet": sh, "processed_column": col, "raw_column": col if col in raw_hdr.get(sh, []) else "",
                         "cleaned_column": cc, "status": status, "note": note})
    for cc in ccols:
        if cc in ("record_uid", "source_excel_rows", "n_source_rows") or cc.endswith("_link_token"):
            map_rows.append({"sheet": sh, "processed_column": "", "raw_column": "", "cleaned_column": cc,
                             "status": "added_in_cleaned",
                             "note": "provenance key" if not cc.endswith("_link_token") else "pseudonymous link token"})
    # ---- expand cleaned records to source rows
    exp = cdf.assign(src=cdf.source_excel_rows.str.split(";")).explode("src")
    exp["excel_row"] = exp.src.astype(int)
    exp = exp.set_index("excel_row")
    pdf = pdf.copy()
    pdf.index = pdf.index + 2
    sheet_rows.append({"sheet": sh, "processed_rows": len(pdf), "cleaned_records": len(cdf),
                       "merged_away": len(pdf) - len(cdf),
                       "processed_rows_covered": int(pdf.index.isin(exp.index).sum())})
    for col in pdf.columns:
        if col in PII:
            continue
        cc = col if col in ccols else f"{col}__clean"
        p = pdf[col].map(norm)
        c = exp.loc[pdf.index, cc].map(norm)
        both_blank = ((p == "") & (c == "")).sum()
        eq = ((p == c) & (p != "")).sum()
        c_blank = ((c == "") & (p != "")).sum()
        p_blank = ((p == "") & (c != "")).sum()
        diff = ((p != c) & (p != "") & (c != "")).sum()
        n = len(p)
        agree_rows.append({"sheet": sh, "column": col, "cleaned_column": cc, "rows": n, "equal_nonblank": int(eq),
                           "both_blank": int(both_blank), "cleaned_blank_processed_filled": int(c_blank),
                           "processed_blank_cleaned_filled": int(p_blank), "different_values": int(diff),
                           "agreement_pct": round(100 * (eq + both_blank) / n, 3)})
    key[sh] = (pdf, cdf, exp)

pd.DataFrame(map_rows).to_csv(os.path.join(RUN, "handoff_column_map.csv"), index=False)
agree = pd.DataFrame(agree_rows)
agree.to_csv(os.path.join(RUN, "handoff_value_agreement.csv"), index=False)

# ---- key-field aggregates (linelist)
pdf, cdf, exp = key["linelist"]
first = cdf.source_excel_rows.str.split(";").str[0].astype(int)          # processed row of each kept record
pdedup = pdf.loc[first.values]
def vc(s): return s.map(norm).replace("", "(blank)").value_counts().to_dict()
agg = {
 "case_type": {"processed_all_rows": vc(pdf.case_type), "processed_rows_of_kept_records": vc(pdedup.case_type),
               "cleaned": vc(cdf.case_type),
               "briefing": {"Confirmed case": 8642, "Not a case": 41103, "Suspected case": 1928}},
 "outcome": {"processed_all_rows": vc(pdf.outcome), "processed_rows_of_kept_records": vc(pdedup.outcome),
             "cleaned": vc(cdf.outcome)},
 "deaths_not_ruled_out": {
     "processed_all_rows": int(((pdf.outcome == "died") & (pdf.case_type != "Not a case")).sum()),
     "processed_rows_of_kept_records": int(((pdedup.outcome == "died") & (pdedup.case_type != "Not a case")).sum()),
     "cleaned": int(((cdf.outcome == "died") & (cdf.case_type != "Not a case")).sum()), "briefing": 122},
 "sex": {"processed_all_rows": vc(pdf.sex), "cleaned": vc(cdf.sex)},
}
dates = {}
for col in [c for c in pdf.columns if c.startswith("date_")]:
    pv = pdf[col].map(norm); cv = cdf[f"{col}__clean"].map(norm)
    pv, cv = pv[pv != ""], cv[cv != ""]
    dates[col] = {"processed_min": pv.min(), "processed_max": pv.max(), "processed_n": int(len(pv)),
                  "cleaned_min": cv.min(), "cleaned_max": cv.max(), "cleaned_n": int(len(cv))}
wards = {}
for sh in key:
    pdf_, cdf_, _ = key[sh]
    for col in ("ward", "origin", "destination"):
        if col in pdf_.columns:
            ps, cs = set(pdf_[col].dropna().map(norm)), set(cdf_[col].map(norm)) - {""}
            wards[f"{sh}.{col}"] = {"processed_distinct": len(ps), "cleaned_distinct": len(cs),
                                    "same_set": ps == cs, "only_processed": sorted(ps - cs), "only_cleaned": sorted(cs - ps)}
json.dump({"sheets": sheet_rows, "key_fields": agg, "date_ranges": dates, "wards": wards},
          open(os.path.join(RUN, "logs", "handoff_aggregates.json"), "w"), indent=1, default=str)
print(pd.DataFrame(sheet_rows).to_string(index=False))
print(agree[agree.agreement_pct < 100].to_string(index=False))
print(json.dumps(agg, indent=0, default=str)[:3000])
print(json.dumps(dates, indent=0))
print(json.dumps(wards, indent=0)[:1500])

# ---- row map so users of the processed workbook can deduplicate it (Excel row -> cleaned record)
pdf, cdf, exp = key["linelist"]
rm = exp[["record_uid"]].copy()
rm = rm.reset_index()
rm["kept_row"] = rm.excel_row.isin(first.values)
rm[["excel_row", "record_uid", "kept_row"]].sort_values("excel_row").to_csv(
    os.path.join(RUN, "handoff_linelist_row_map.csv"), index=False)
print("row map:", len(rm), "rows,", int(rm.kept_row.sum()), "kept")
