#!/usr/bin/env python3
"""Assemble cleaning_changelog.csv from the dq-date-clean and dq-data-clean logs, and
scan every Stage 1 output for leaked names/ids. Run from the project root."""
import csv, glob, os, re, sys
import pandas as pd

RUN = sys.argv[1] if len(sys.argv) > 1 else "runs/scenario-b-analysis/run-20261211-0854/01_data_management"
cols = ["stage", "sheet", "excel_row", "column", "old_value", "new_value", "action", "rule_id", "reason"]
d = pd.read_csv(os.path.join(RUN, "04_clean_dates/date_change_log.csv"), dtype=str, keep_default_na=False)
d = d.rename(columns={"old_raw": "old_value", "new_clean": "new_value"}).assign(stage="04_dq-date-clean")
c = pd.read_csv(os.path.join(RUN, "05_clean_data/data_change_log.csv"), dtype=str, keep_default_na=False)
c = c.assign(stage="05_dq-data-clean")
m = pd.read_csv(os.path.join(RUN, "05_clean_data/dedup_merge_log.csv"), dtype=str, keep_default_na=False)
m = pd.DataFrame({"stage": "05_dq-data-clean", "sheet": m.sheet, "excel_row": m.merged_excel_rows, "column": "*",
                  "old_value": "", "new_value": "merged into Excel row " + m.kept_excel_row +
                  " (" + m.blanks_recovered + " blank cells recovered)",
                  "action": "merge_duplicate:" + m.stage_id, "rule_id": m.rule_id, "reason": m.reason})
out = pd.concat([d[cols], c[cols], m[cols]], ignore_index=True)
out.to_csv(os.path.join(RUN, "cleaning_changelog.csv"), index=False)
print("cleaning_changelog.csv rows:", len(out))
print(out.groupby(["stage", "action"]).size().to_string())

# ---- PII leak scan over every text output of Stage 1 (names >= 5 chars, ids >= 6 chars)
raw = "data-scenario-B/raw/outbreak_data_2026-04-29.xlsx"
vals = set()
for sh, cs in {"linelist": ["case_name", "id"], "contacts": ["from", "to"],
               "serosurvey": ["participant_id", "contact_name", "named_by"]}.items():
    df = pd.read_excel(raw, sh, dtype=str)
    for col in cs:
        for v in df[col].dropna():
            v = v.strip()
            if (col in ("id",) and len(re.sub(r"\D", "", v)) >= 6) or (col not in ("id",) and len(v) >= 5):
                vals.add(v)
names = {v for v in vals if re.search(r"[A-Za-z]{2}", v)}
ids = vals - names
norm_names = {re.sub(r"\s+", " ", v.lower()) for v in names}
maxw = max(len(v.split()) for v in norm_names)
hits = {}
for f in glob.glob(os.path.join(RUN, "**/*"), recursive=True):
    if os.path.isdir(f) or not f.endswith((".csv", ".md", ".json", ".log", ".smt2", ".R", ".py", ".txt")):
        continue
    txt = open(f, encoding="utf-8", errors="ignore").read()
    words = re.findall(r"[A-Za-z][A-Za-z'\-]*", txt.lower())
    grams = {" ".join(words[i:i + k]) for k in range(2, maxw + 1) for i in range(len(words) - k + 1)}
    n_name = len(grams & norm_names)
    toks = set(re.findall(r"(?<![\d._A-Za-z])(?:ID-)?\d{6,8}(?:\.0)?(?![\d])", txt))
    n_id = len(toks & ids)
    if n_name or n_id:
        hits[os.path.relpath(f, RUN)] = (n_name, n_id)
print("PII scan:", "no names or ids found" if not hits else hits)
