#!/usr/bin/env python3
"""Evaluate date_rules.json in flag-only mode and emit audit tables + summary.

Usage (from the project root):
    python .agents/skills/dq-date-flags/scripts/run_date_flags.py \
        --rules outputs/05_date_flags/date_rules.json \
        [--outdir outputs/05_date_flags]

Policy:
  - Never modifies the raw workbook.
  - Never modifies any raw date value.
  - Never writes personal identifiers (id, name, or identifying_columns).
  - Keys every row-level audit file strictly by 1-indexed excel_row.
"""
import argparse
import collections
import csv
import datetime as dt
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from xlsx_reader import parse_date_cell, read_workbook, sha256_file  # noqa: E402

SEV_RANK = {"high": 3, "medium": 2, "low": 1, "none": 0}
RANK_SEV = {3: "high", 2: "medium", 1: "low", 0: "none"}


def slug(s):
    return re.sub(r"[^A-Z0-9]+", "_", str(s).upper()).strip("_")


def is_present_value(val, placeholders):
    if val is None:
        return False
    s = str(val).strip()
    if not s:
        return False
    return s.lower() not in placeholders


def detect_heaping_days(day_counter, window_days, ratio_threshold, min_excess):
    """Return dict[iso_date] -> {count, local_median, ratio, excess}."""
    if len(day_counter) < 5:
        return {}
    dates = sorted(day_counter.keys())
    d_objs = [dt.date.fromisoformat(d) for d in dates]
    detected = {}
    for i, d_str in enumerate(dates):
        d_obj = d_objs[i]
        cnt = day_counter[d_str]
        neighbors = [
            day_counter[dates[j]]
            for j in range(len(dates))
            if j != i and 1 <= abs((d_objs[j] - d_obj).days) <= window_days
        ]
        if len(neighbors) < 4:
            continue
        med = statistics.median(neighbors)
        if med <= 0:
            continue
        ratio = cnt / med
        excess = cnt - med
        if ratio >= ratio_threshold and excess >= min_excess:
            detected[d_str] = {
                "count": cnt,
                "local_median": round(med, 2),
                "ratio": round(ratio, 3),
                "excess": round(excess, 2),
            }
    return detected


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rules", required=True)
    ap.add_argument("--outdir", default=None)
    args = ap.parse_args()

    raw_rules = open(args.rules, "rb").read()
    rules_sha = sha256_file(args.rules)
    spec = json.loads(raw_rules.decode("utf-8"))
    outdir = args.outdir or os.path.dirname(os.path.abspath(args.rules))
    os.makedirs(outdir, exist_ok=True)

    ctx = spec["context"]
    if ctx.get("policy") != "flag_only":
        sys.exit(f"Refusing to run: context.policy must be 'flag_only' (got {ctx.get('policy')!r}).")

    wb_path = ctx["workbook"]
    wb_sha_before = sha256_file(wb_path)

    # Identify all sheets referenced by date rules
    date_cols_by_sheet = collections.defaultdict(list)
    for dc in spec.get("date_columns", []):
        date_cols_by_sheet[dc["sheet"]].append(dc)
    dep_by_sheet = collections.defaultdict(list)
    for r in spec.get("dependent_rules", []):
        dep_by_sheet[r["sheet"]].append(r)
    ord_by_sheet = collections.defaultdict(list)
    for r in spec.get("order_rules", []):
        ord_by_sheet[r["sheet"]].append(r)
    dly_by_sheet = collections.defaultdict(list)
    for r in spec.get("delay_rules", []):
        dly_by_sheet[r["sheet"]].append(r)
    hep_by_sheet = collections.defaultdict(list)
    for r in spec.get("heaping_rules", []):
        hep_by_sheet[r["sheet"]].append(r)
    diag_by_sheet = collections.defaultdict(list)
    for r in spec.get("diagnostic_patterns", []):
        diag_by_sheet[r["sheet"]].append(r)

    id_cols = {(c["sheet"], c["column"]) for c in spec.get("identifying_columns", [])}
    target_sheets = sorted(
        set(date_cols_by_sheet) | set(dep_by_sheet) | set(ord_by_sheet) | set(dly_by_sheet) | set(hep_by_sheet)
    )
    wb = read_workbook(wb_path, sheets=target_sheets)

    summary_rows = []
    heaping_rows = []
    sheet_audit = {}

    for sh in target_sheets:
        sdata = wb.get(sh)
        if not sdata:
            sys.exit(f"Sheet {sh!r} not found in workbook {wb_path}")
        hdr = sdata["headers"]
        hdr_idx = {h: i for i, h in enumerate(hdr)}
        rows = sdata["rows"]
        n_rows = len(rows)

        dcs = date_cols_by_sheet.get(sh, [])
        sh_slug = slug(sh)

        # Verify no audited date column is an identifying column
        for dc in dcs:
            if (sh, dc["column"]) in id_cols:
                sys.exit(f"Privacy error: {sh}.{dc['column']} is listed as an identifying column.")

        # Pre-parse every configured date column (preserving raw value & storage kind verbatim)
        parsed = {}  # col -> list of (iso_str_or_None, date_obj_or_None, status, raw_repr)
        day_counters = {}
        for dc in dcs:
            col = dc["column"]
            if col not in hdr_idx:
                sys.exit(f"Column {sh}.{col} not found in sheet headers.")
            j = hdr_idx[col]
            ph = dc.get("placeholders", ["NA", "N/A", "unknown", "none", "-", ""])
            col_parsed = []
            dcnt = collections.Counter()
            for _, vals, kinds in rows:
                iso, st, raw_repr = parse_date_cell(vals[j], kinds[j], placeholders=ph)
                d_obj = dt.date.fromisoformat(iso) if iso else None
                col_parsed.append((iso, d_obj, st, raw_repr))
                if iso:
                    dcnt[iso] += 1
            parsed[col] = col_parsed
            day_counters[col] = dcnt

        # Ordered list of rule flag definitions for this sheet:
        # (rule_id, family, dimension, columns_str, severity, bool_list, notes_str, is_actionable)
        flag_defs = []

        # 1. Column-level format, range, completeness flags
        for dc in dcs:
            col = dc["column"]
            c_slug = slug(col)
            min_d = dt.date.fromisoformat(dc["min_date"])
            max_d = dt.date.fromisoformat(dc["max_date"])
            exp_storage = dc.get("expected_storage", "date")
            allow_blank = bool(dc.get("allow_blank", False))
            mis_sev = dc.get("missing_severity", "low" if allow_blank else "medium")
            col_p = parsed[col]

            # FMT unparseable
            f_unp = [st == "unparseable" for _, _, st, _ in col_p]
            flag_defs.append((
                f"FMT_{sh_slug}_{c_slug}_UNPARSEABLE", "format", "D02", col, "high", f_unp,
                "Non-blank cell cannot be parsed as a valid calendar date", True
            ))

            # FMT ambiguous DD/MM vs MM/DD
            f_amb = [st == "ambiguous_format" for _, _, st, _ in col_p]
            flag_defs.append((
                f"FMT_{sh_slug}_{c_slug}_AMBIGUOUS", "format", "D02", col, "high", f_amb,
                "Numeric date string is ambiguous between DD/MM/YYYY and MM/DD/YYYY (not guessed)", True
            ))

            # FMT unambiguous non-ISO string
            f_noniso = [st == "text_non_iso" for _, _, st, _ in col_p]
            flag_defs.append((
                f"FMT_{sh_slug}_{c_slug}_NON_ISO", "format", "D02", col, "medium", f_noniso,
                "Date written in a non-ISO text format (e.g. slash or month-name format)", True
            ))

            # FMT text ISO storage (optional, informational storage notice)
            if exp_storage == "date":
                f_txt = [st == "text_iso" for _, _, st, _ in col_p]
                flag_defs.append((
                    f"FMT_{sh_slug}_{c_slug}_TEXT", "format", "D02", col, "low", f_txt,
                    "Valid ISO date stored as text rather than native Excel date", False
                ))

            # RNG range
            f_rng = [(d is not None and (d < min_d or d > max_d)) for _, d, _, _ in col_p]
            flag_defs.append((
                f"RNG_{sh_slug}_{c_slug}", "range", "D03", col, "high", f_rng,
                f"Allowed range {dc['min_date']} to {dc['max_date']}", True
            ))

            # MIS completeness (actionable only when allow_blank is false)
            f_mis = [st in ("blank", "placeholder") for _, _, st, _ in col_p]
            n_bl = sum(st == "blank" for _, _, st, _ in col_p)
            n_ph = sum(st == "placeholder" for _, _, st, _ in col_p)
            note_mis = f"{n_bl} blank, {n_ph} placeholder (allow_blank={str(allow_blank).lower()})"
            flag_defs.append((
                f"MIS_{sh_slug}_{c_slug}", "completeness", "D04", col, mis_sev, f_mis, note_mis, not allow_blank
            ))

        # 2. Dependent completeness flags (D05)
        default_ph = {"na", "n/a", "unknown", "none", "-", ""}
        for r in dep_by_sheet.get(sh, []):
            c_has, c_req = r["if_present"], r["requires"]
            if c_has not in hdr_idx or c_req not in hdr_idx:
                sys.exit(f"Dependent rule {r['id']}: column not found in {sh}")
            jh, jr = hdr_idx[c_has], hdr_idx[c_req]
            flags = [
                is_present_value(vals[jh], default_ph) and not is_present_value(vals[jr], default_ph)
                for _, vals, _ in rows
            ]
            flag_defs.append((
                r["id"], "dependent_completeness", "D05", f"{c_has};{c_req}", r["severity"], flags, r["rule"], True
            ))

        # 3. Within-record order flags (D07)
        order_flag_map = {}
        for r in ord_by_sheet.get(sh, []):
            ce, cl = r["earlier"], r["later"]
            pe, pl = parsed[ce], parsed[cl]
            flags = []
            neg_diffs = []
            for i in range(n_rows):
                de, dl = pe[i][1], pl[i][1]
                bad = (de is not None and dl is not None and dl < de)
                flags.append(bad)
                if bad:
                    neg_diffs.append((dl - de).days)
            order_flag_map[r["id"]] = flags
            note = r["rule"]
            if neg_diffs:
                note += f" | days out of order: median {statistics.median(neg_diffs):g}, range {min(neg_diffs)} to {max(neg_diffs)}"
            flag_defs.append((
                r["id"], "order", "D07", f"{ce};{cl}", r["severity"], flags, note, True
            ))

        # 4. Delay flags (D09 / D10)
        for r in dly_by_sheet.get(sh, []):
            cf, ct = r["from"], r["to"]
            max_d = int(r["max_days"])
            cat = r.get("category", "plausibility")
            dim = "D10" if cat == "timeliness_truncation" else "D09"
            pf, pt = parsed[cf], parsed[ct]
            flags = []
            valid_delays = []
            for i in range(n_rows):
                df_, dt_ = pf[i][1], pt[i][1]
                if df_ is not None and dt_ is not None and dt_ >= df_:
                    delta = (dt_ - df_).days
                    valid_delays.append(delta)
                    flags.append(delta > max_d)
                else:
                    flags.append(False)
            note = r["rule"]
            if valid_delays:
                sv = sorted(valid_delays)
                p90 = sv[int(0.90 * (len(sv) - 1))]
                p99 = sv[int(0.99 * (len(sv) - 1))]
                note += f" | valid delay median {statistics.median(sv):g}, p90 {p90}, p99 {p99}, max {sv[-1]} days"
            flag_defs.append((
                r["id"], f"delay_{cat}", dim, f"{cf};{ct}", r["severity"], flags, note, True
            ))

        # 5. Statistical heaping flags (D09)
        heap_flag_map = {}
        heap_days_by_rule = {}
        any_order_bad = [
            any(order_flag_map[oid][i] for oid in order_flag_map)
            for i in range(n_rows)
        ]
        for r in hep_by_sheet.get(sh, []):
            col = r["column"]
            win = int(r.get("window_days", 7))
            rat = float(r.get("ratio_threshold", 1.45))
            min_ex = float(r.get("min_excess", 100))
            detected = detect_heaping_days(day_counters[col], win, rat, min_ex)
            heap_days_by_rule[r["id"]] = detected
            flags = [(parsed[col][i][0] in detected) for i in range(n_rows)]
            heap_flag_map[r["id"]] = flags
            if detected:
                day_desc = "; ".join(
                    f"{d} (n={info['count']}, med={info['local_median']}, {info['ratio']}x)"
                    for d, info in sorted(detected.items())
                )
                note = f"{len(detected)} heap day(s) detected: {day_desc}"
            else:
                note = f"No heap days detected (window=±{win}d, ratio>={rat}x, excess>={min_ex:g})"
            flag_defs.append((
                r["id"], "heaping", "D09", col, r["severity"], flags, note, True
            ))
            for d_str, info in sorted(detected.items()):
                ord_conf_cnt = sum(
                    1 for i in range(n_rows)
                    if parsed[col][i][0] == d_str and any_order_bad[i]
                )
                heaping_rows.append({
                    "rule_id": r["id"],
                    "sheet": sh,
                    "column": col,
                    "date": d_str,
                    "count": info["count"],
                    "local_median": info["local_median"],
                    "ratio": info["ratio"],
                    "excess": info["excess"],
                    "rows_with_order_conflict": ord_conf_cnt,
                })

        # 6. Diagnostic root-cause classification (advisory only; NO raw dates changed!)
        swap_patterns = [p for p in diag_by_sheet.get(sh, []) if p.get("kind") == "swap_candidate"]
        heap_patterns = [p for p in diag_by_sheet.get(sh, []) if p.get("kind") == "heaping_conflict"]
        sh_order_rules = ord_by_sheet.get(sh, [])

        diag_classes = []
        diag_counter = collections.Counter()
        # Pre-index severity, families, and actionable bit per flag_def
        flag_meta = [(fid, fam, sev, act) for fid, fam, _, _, sev, _, _, act in flag_defs]
        flag_lists = [fl for _, _, _, _, _, fl, _, _ in flag_defs]

        # Build row-level CSV
        out_csv_path = os.path.join(outdir, f"date_flags_{sh}.csv")
        csv_headers = ["excel_row"]
        for dc in dcs:
            col = dc["column"]
            csv_headers += [f"{col}__raw", f"{col}__storage", f"{col}__iso"]
        csv_headers += [f"flag_{fid}" for fid, _, _, _ in flag_meta]
        csv_headers += [
            "n_date_flags", "n_anomaly_flags", "n_high_flags", "max_severity",
            "diagnostic_class", "flag_summary", "review_status"
        ]

        # Track whether any date cell was altered (always 0 by construction)
        unmodified_ok = 0
        with open(out_csv_path, "w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(csv_headers)
            for i, (excel_row, _, _) in enumerate(rows):
                n_all_flags = 0
                triggered = []
                n_high = 0
                max_rank = 0
                has_core_error = False
                for m_idx, (fid, fam, sev, is_act) in enumerate(flag_meta):
                    if flag_lists[m_idx][i]:
                        n_all_flags += 1
                        if is_act:
                            triggered.append(fid)
                            r_sev = SEV_RANK.get(sev, 0)
                            if r_sev > max_rank:
                                max_rank = r_sev
                            if sev == "high":
                                n_high += 1
                            if fam in ("order", "range") or (
                                fam == "format" and (
                                    fid.endswith("_UNPARSEABLE") or fid.endswith("_AMBIGUOUS") or fid.endswith("_NON_ISO")
                                )
                            ):
                                has_core_error = True

                # Classify advisory diagnostic_class on actionable flags without mutating any value
                dclass = "clean"
                if triggered:
                    row_ord_bad = any_order_bad[i]
                    matched_diag = None

                    # Check heaping conflict first (order violation sitting on a detected heap day)
                    if row_ord_bad:
                        for hp in heap_patterns:
                            h_id = hp["heaping_rule"]
                            h_ords = hp.get("order_rules", [])
                            if h_id in heap_flag_map and heap_flag_map[h_id][i]:
                                if any(order_flag_map.get(oid, [False] * n_rows)[i] for oid in h_ords):
                                    matched_diag = "likely_batch_entry_heap"
                                    break

                    # Check swap candidate (hypothetical in-memory swap test)
                    if row_ord_bad and matched_diag is None:
                        for sp in swap_patterns:
                            ca, cb = sp["col_a"], sp["col_b"]
                            da, db = parsed[ca][i][1], parsed[cb][i][1]
                            if da is not None and db is not None and da > db:
                                # Test all order_rules on this sheet with ca and cb hypothetically swapped
                                all_ok_after_swap = True
                                for r_ord in sh_order_rules:
                                    ce, cl = r_ord["earlier"], r_ord["later"]
                                    ve = db if ce == ca else (da if ce == cb else parsed[ce][i][1])
                                    vl = db if cl == ca else (da if cl == cb else parsed[cl][i][1])
                                    if ve is not None and vl is not None and vl < ve:
                                        all_ok_after_swap = False
                                        break
                                matched_diag = "swap_consistent" if all_ok_after_swap else "swap_ambiguous"
                                break

                    if matched_diag is not None:
                        dclass = matched_diag
                    elif row_ord_bad:
                        dclass = "order_conflict_other"
                    elif any(heap_flag_map[hid][i] for hid in heap_flag_map):
                        dclass = "on_heap_day_unverified"
                    elif has_core_error:
                        dclass = "format_or_range_error"
                    else:
                        dclass = "delay_or_completeness_only"

                diag_classes.append(dclass)
                diag_counter[dclass] += 1

                row_out = [excel_row]
                for dc in dcs:
                    iso, _, st, raw_repr = parsed[dc["column"]][i]
                    row_out += [raw_repr, st, iso or ""]
                unmodified_ok += 1
                row_out += ["TRUE" if flag_lists[m_idx][i] else "FALSE" for m_idx in range(len(flag_meta))]
                row_out += [
                    n_all_flags,
                    len(triggered),
                    n_high,
                    RANK_SEV[max_rank],
                    dclass,
                    ";".join(triggered),
                    "unmodified_flagged" if triggered else "clean",
                ]
                writer.writerow(row_out)

        # Record summary rows for this sheet
        for fid, fam, dim, cols_str, sev, flist, note, _ in flag_defs:
            flagged_excel = [rows[i][0] for i, v in enumerate(flist) if v]
            n_fl = len(flagged_excel)
            pct = round(100.0 * n_fl / n_rows, 2) if n_rows else 0.0
            summary_rows.append({
                "rule_id": fid,
                "family": fam,
                "dimension": dim,
                "sheet": sh,
                "columns": cols_str,
                "severity": sev,
                "status": "flagged" if n_fl > 0 else "clean",
                "n_flagged": n_fl,
                "n_checked": n_rows,
                "pct_flagged": pct,
                "notes": note,
                "first_excel_rows": ";".join(str(x) for x in flagged_excel[:15]),
            })

        sheet_audit[sh] = {
            "n_rows": n_rows,
            "date_columns": [dc["column"] for dc in dcs],
            "output_csv": os.path.basename(out_csv_path),
            "n_rows_with_any_flag": sum(1 for d in diag_classes if d != "clean"),
            "n_rows_modified": 0,
            "diagnostic_breakdown": dict(diag_counter),
        }

    # Write date_flag_summary.csv
    sum_path = os.path.join(outdir, "date_flag_summary.csv")
    sum_fields = [
        "rule_id", "family", "dimension", "sheet", "columns", "severity",
        "status", "n_flagged", "n_checked", "pct_flagged", "notes", "first_excel_rows"
    ]
    with open(sum_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=sum_fields)
        w.writeheader()
        w.writerows(summary_rows)

    # Write date_heaping_detected.csv
    heap_path = os.path.join(outdir, "date_heaping_detected.csv")
    heap_fields = [
        "rule_id", "sheet", "column", "date", "count",
        "local_median", "ratio", "excess", "rows_with_order_conflict"
    ]
    with open(heap_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=heap_fields)
        w.writeheader()
        w.writerows(heaping_rows)

    wb_sha_after = sha256_file(wb_path)

    # Collect open human questions from flagged rules
    q_map = {}
    for r in spec.get("dependent_rules", []) + spec.get("order_rules", []) + spec.get("delay_rules", []) + spec.get("heaping_rules", []):
        if r.get("question"):
            q_map[r["id"]] = r["question"]
    open_questions = [
        {"rule_id": sr["rule_id"], "n_flagged": sr["n_flagged"], "question": q_map[sr["rule_id"]]}
        for sr in summary_rows
        if sr["status"] == "flagged" and sr["rule_id"] in q_map
    ]

    audit_log = {
        "policy": ctx["policy"],
        "workbook": wb_path,
        "workbook_sha256_before": wb_sha_before,
        "workbook_sha256_after": wb_sha_after,
        "workbook_unchanged": wb_sha_before == wb_sha_after,
        "rules_sha256": rules_sha,
        "study_start": ctx["study_start"],
        "data_end": ctx["data_end"],
        "n_rules_evaluated": len(summary_rows),
        "n_rules_flagged": sum(1 for sr in summary_rows if sr["status"] == "flagged"),
        "n_heaping_days_detected": len(heaping_rows),
        "total_date_cells_modified": 0,
        "sheets": sheet_audit,
        "allowed_inversions": spec.get("allowed_inversions", []),
        "open_questions": open_questions,
    }
    log_path = os.path.join(outdir, "date_audit_log.json")
    with open(log_path, "w", encoding="utf-8") as fh:
        json.dump(audit_log, fh, indent=2)

    print(
        f"Evaluated {len(summary_rows)} date flag rules across {len(target_sheets)} sheets: "
        f"{audit_log['n_rules_flagged']} flagged, {len(heaping_rows)} heap day(s) detected, "
        f"0 date cells modified."
    )


if __name__ == "__main__":
    main()
