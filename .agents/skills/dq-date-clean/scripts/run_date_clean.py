#!/usr/bin/env python3
"""Execute date_cleaning_plan.json into labeled cleaned date columns + full audit trail.

Usage (from the project root):
    python .agents/skills/dq-date-clean/scripts/run_date_clean.py \
        --plan outputs/06_clean_dates/date_cleaning_plan.json \
        [--outdir outputs/06_clean_dates]

Guarantees:
  - Never modifies the raw workbook.
  - Preserves every raw date cell verbatim as <col>__raw alongside <col><clean_suffix> (default <col>__clean).
  - Never imputes or fabricates dates from blank cells.
  - Documents every cell change in date_change_log.csv with rule_id and reason.
  - Records every remaining unresolved issue in date_unresolved_log.csv.
  - Exports zero personal identifiers (keyed strictly by 1-indexed excel_row).
"""
import argparse
import collections
import csv
import datetime as dt
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from xlsx_reader import parse_date_cell, read_workbook, sha256_file  # noqa: E402

DMY_MDY_RE = re.compile(r"^(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{4})(?:[ T]\d{2}:\d{2}(?::\d{2})?)?$")


def parse_ambiguous_with_locale(raw_str, locale):
    m = DMY_MDY_RE.match(str(raw_str).strip())
    if not m:
        return None
    a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        if locale == "dmy":
            return dt.date(y, b, a).isoformat()
        if locale == "mdy":
            return dt.date(y, a, b).isoformat()
    except ValueError:
        return None
    return None


def to_date_or_none(iso_str):
    if not iso_str:
        return None
    try:
        return dt.date.fromisoformat(iso_str)
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--outdir", default=None)
    args = ap.parse_args()

    plan_sha = sha256_file(args.plan)
    plan = json.load(open(args.plan, encoding="utf-8"))
    outdir = args.outdir or os.path.dirname(os.path.abspath(args.plan))
    os.makedirs(outdir, exist_ok=True)

    ctx = plan["context"]
    if ctx.get("policy") != "clean_into_labeled_columns":
        sys.exit(f"Refusing to run: context.policy must be 'clean_into_labeled_columns' (got {ctx.get('policy')!r}).")
    if ctx.get("allow_imputation") is not False:
        sys.exit("Refusing to run: context.allow_imputation must be false.")

    suffix = str(ctx.get("clean_suffix", "__clean"))
    if not suffix.strip():
        sys.exit("Refusing to run: context.clean_suffix must be non-empty.")

    rules_path = ctx["date_rules"]
    flags_dir = ctx.get("flags_dir") or os.path.dirname(os.path.abspath(rules_path))
    dq_dir = ctx.get("dq_dir")
    if not dq_dir:
        sys.exit(
            "Prerequisite error: context.dq_dir is required. Run the 'dq-dimensions' skill first "
            "(producing outputs/04_quality/dq_checks.json, dq_findings.csv, dq_z3_report.json, and dq_profile.md)."
        )

    # Hard prerequisite gate: dq-dimensions MUST have completed and passed Z3
    dq_required = ["dq_checks.json", "dq_findings.csv", "dq_z3_report.json", "dq_profile.md"]
    missing_dq = [f for f in dq_required if not os.path.exists(os.path.join(dq_dir, f))]
    if missing_dq:
        sys.exit(
            f"Prerequisite error: dq-dimensions is incomplete in {dq_dir!r} "
            f"(missing: {', '.join(missing_dq)}). Run 'dq-dimensions' first."
        )
    dq_z3 = json.load(open(os.path.join(dq_dir, "dq_z3_report.json"), encoding="utf-8"))
    if dq_z3.get("result") != "PASS":
        sys.exit(
            f"Prerequisite error: dq-dimensions Z3 check did not PASS (result={dq_z3.get('result')!r}). "
            f"Resolve dq-dimensions first."
        )

    # Hard prerequisite gate: dq-date-flags MUST have completed and passed Z3
    fl_required = ["date_rules.json", "date_z3_report.json", "date_audit_report.md"]
    missing_fl = [f for f in fl_required if not os.path.exists(os.path.join(flags_dir, f))]
    if missing_fl:
        sys.exit(
            f"Prerequisite error: dq-date-flags is incomplete in {flags_dir!r} "
            f"(missing: {', '.join(missing_fl)}). Run 'dq-date-flags' before cleaning."
        )
    fl_z3 = json.load(open(os.path.join(flags_dir, "date_z3_report.json"), encoding="utf-8"))
    if fl_z3.get("result") != "PASS":
        sys.exit(
            f"Prerequisite error: dq-date-flags Z3 check did not PASS (result={fl_z3.get('result')!r}). "
            f"Resolve dq-date-flags first."
        )

    rules_sha = sha256_file(rules_path)
    rules_spec = json.load(open(rules_path, encoding="utf-8"))

    wb_path = ctx["workbook"]
    wb_sha_before = sha256_file(wb_path)

    # Load detected heap days from flags_dir (produced by dq-date-flags)
    heap_days_by_rule = collections.defaultdict(set)
    heap_csv = os.path.join(flags_dir, "date_heaping_detected.csv")
    if os.path.exists(heap_csv):
        with open(heap_csv, encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                heap_days_by_rule[row["rule_id"]].add(row["date"])

    dcs_by_sheet = collections.defaultdict(list)
    for dc in rules_spec.get("date_columns", []):
        dcs_by_sheet[dc["sheet"]].append(dc)
    ord_by_sheet = collections.defaultdict(list)
    for r in rules_spec.get("order_rules", []):
        ord_by_sheet[r["sheet"]].append(r)
    hep_by_sheet = collections.defaultdict(list)
    for r in rules_spec.get("heaping_rules", []):
        hep_by_sheet[r["sheet"]].append(r)

    id_cols = {(c["sheet"], c["column"]) for c in rules_spec.get("identifying_columns", [])}
    target_sheets = sorted(dcs_by_sheet.keys())
    wb = read_workbook(wb_path, sheets=target_sheets)

    actions = plan.get("actions", [])
    change_log = []
    unresolved_log = []
    action_counts = collections.Counter()
    rule_counts = collections.Counter()
    sheet_manifest = {}

    for sh in target_sheets:
        sdata = wb.get(sh)
        if not sdata:
            sys.exit(f"Sheet {sh!r} not found in workbook {wb_path}")
        hdr = sdata["headers"]
        hdr_idx = {h: i for i, h in enumerate(hdr)}
        rows = sdata["rows"]
        n_rows = len(rows)

        dcs = dcs_by_sheet[sh]
        dc_map = {dc["column"]: dc for dc in dcs}
        col_names = [dc["column"] for dc in dcs]
        sh_orders = ord_by_sheet.get(sh, [])
        ord_by_id = {r["id"]: r for r in sh_orders}

        for col in col_names:
            if (sh, col) in id_cols:
                sys.exit(f"Privacy error: {sh}.{col} is listed as an identifying column.")
            if col not in hdr_idx:
                sys.exit(f"Column {sh}.{col} not found in sheet headers.")

        # Initial parse (preserving raw verbatim)
        raw_reprs = {}
        init_iso = {}
        init_status = {}
        clean_val = {}
        cell_action = {}
        cell_reason = {}
        cell_rule = {}
        cell_triggers = {}

        before_fmt = collections.Counter()
        before_rng = 0

        for dc in dcs:
            col = dc["column"]
            j = hdr_idx[col]
            ph = dc.get("placeholders", None)
            lo_d = dt.date.fromisoformat(dc["min_date"])
            hi_d = dt.date.fromisoformat(dc["max_date"])
            rr, iiso, ist, cval = [], [], [], []
            for _, vals, kinds in rows:
                iso, st, raw_r = parse_date_cell(vals[j], kinds[j], placeholders=ph)
                rr.append(raw_r)
                iiso.append(iso or "")
                ist.append(st)
                cval.append(iso or "")
                before_fmt[st] += 1
                if iso:
                    d_obj = dt.date.fromisoformat(iso)
                    if d_obj < lo_d or d_obj > hi_d:
                        before_rng += 1
            raw_reprs[col] = rr
            init_iso[col] = iiso
            init_status[col] = ist
            clean_val[col] = cval
            cell_action[col] = ["unchanged"] * n_rows
            cell_reason[col] = [""] * n_rows
            cell_rule[col] = [""] * n_rows
            cell_triggers[col] = [""] * n_rows

        before_orders = {}
        for r_ord in sh_orders:
            ce, cl = r_ord["earlier"], r_ord["later"]
            cnt = 0
            for i in range(n_rows):
                de, dl = to_date_or_none(init_iso[ce][i]), to_date_or_none(init_iso[cl][i])
                if de is not None and dl is not None and dl < de:
                    cnt += 1
            before_orders[r_ord["id"]] = cnt

        def target_cols_for(act):
            if act.get("sheet") not in ("*", sh):
                return []
            c_spec = act.get("columns", "*")
            if c_spec == "*":
                return list(col_names)
            return [c for c in c_spec if c in dc_map]

        def record_cell_change(col, i, new_iso, act_name, rule_id, trigger, reason_text):
            clean_val[col][i] = new_iso
            cell_action[col][i] = act_name
            cell_reason[col][i] = reason_text
            cell_rule[col][i] = rule_id
            cell_triggers[col][i] = trigger

        # Track rows touched by unverified heap day for caveats
        sh_heap_rules = hep_by_sheet.get(sh, [])
        heap_days_by_col = collections.defaultdict(set)
        for hr in sh_heap_rules:
            heap_days_by_col[hr["column"]].update(heap_days_by_rule.get(hr["id"], set()))

        # Execute approved actions in declared order
        for act in actions:
            aid = act["id"]
            kind = act["kind"]
            reason_txt = act["reason"]

            if kind == "standardize_iso":
                for col in target_cols_for(act):
                    for i in range(n_rows):
                        if init_status[col][i] == "text_non_iso" and clean_val[col][i]:
                            record_cell_change(
                                col, i, clean_val[col][i], "standardize_iso", aid, "FMT_NON_ISO", reason_txt
                            )

            elif kind == "clear_unparseable":
                for col in target_cols_for(act):
                    for i in range(n_rows):
                        if init_status[col][i] in ("unparseable", "placeholder"):
                            trig = "FMT_UNPARSEABLE" if init_status[col][i] == "unparseable" else "MIS_PLACEHOLDER"
                            record_cell_change(col, i, "", "clear_unparseable", aid, trig, reason_txt)

            elif kind == "parse_ambiguous_locale":
                loc = act.get("locale", "clear")
                for col in target_cols_for(act):
                    for i in range(n_rows):
                        if init_status[col][i] == "ambiguous_format":
                            if loc in ("dmy", "mdy"):
                                parsed_iso = parse_ambiguous_with_locale(raw_reprs[col][i], loc)
                                if parsed_iso:
                                    record_cell_change(
                                        col, i, parsed_iso, "parse_ambiguous_locale", aid, "FMT_AMBIGUOUS", reason_txt
                                    )
                                else:
                                    record_cell_change(
                                        col, i, "", "clear_ambiguous", aid, "FMT_AMBIGUOUS",
                                        f"{reason_txt} (failed {loc} parse; cleared)"
                                    )
                            else:
                                record_cell_change(col, i, "", "clear_ambiguous", aid, "FMT_AMBIGUOUS", reason_txt)

            elif kind == "clear_out_of_range":
                for col in target_cols_for(act):
                    lo_d = dt.date.fromisoformat(dc_map[col]["min_date"])
                    hi_d = dt.date.fromisoformat(dc_map[col]["max_date"])
                    for i in range(n_rows):
                        d_obj = to_date_or_none(clean_val[col][i])
                        if d_obj is not None and (d_obj < lo_d or d_obj > hi_d):
                            record_cell_change(
                                col, i, "", "clear_out_of_range", aid, "RNG_OUT_OF_RANGE", reason_txt
                            )

            elif kind == "clear_on_heap_conflict":
                if act.get("sheet") != sh:
                    continue
                col = act["column"]
                hr_id = act["heaping_rule"]
                hdays = heap_days_by_rule.get(hr_id, set())
                scope = act.get("scope", "conflict_only")
                linked_ords = [ord_by_id[oid] for oid in act.get("order_rules", []) if oid in ord_by_id]
                if not hdays:
                    continue
                for i in range(n_rows):
                    cur = clean_val[col][i]
                    if cur not in hdays:
                        continue
                    if scope == "all_heap_day":
                        record_cell_change(col, i, "", "clear_heap_all", aid, hr_id, reason_txt)
                    else:
                        violated_ids = []
                        for ro in linked_ords:
                            de = to_date_or_none(clean_val[ro["earlier"]][i])
                            dl = to_date_or_none(clean_val[ro["later"]][i])
                            if de is not None and dl is not None and dl < de:
                                violated_ids.append(ro["id"])
                        if violated_ids:
                            trig = ";".join([hr_id] + violated_ids)
                            record_cell_change(col, i, "", "clear_heap_conflict", aid, trig, reason_txt)

            elif kind == "swap_columns":
                if act.get("sheet") != sh:
                    continue
                ca, cb = act["col_a"], act["col_b"]
                req_cons = bool(act.get("require_consistent", True))
                for i in range(n_rows):
                    va, vb = clean_val[ca][i], clean_val[cb][i]
                    da, db = to_date_or_none(va), to_date_or_none(vb)
                    if da is None or db is None or not (da > db):
                        continue
                    if req_cons:
                        ok_after = True
                        for ro in sh_orders:
                            ce, cl = ro["earlier"], ro["later"]
                            de = db if ce == ca else (da if ce == cb else to_date_or_none(clean_val[ce][i]))
                            dl = db if cl == ca else (da if cl == cb else to_date_or_none(clean_val[cl][i]))
                            if de is not None and dl is not None and dl < de:
                                ok_after = False
                                break
                        if not ok_after:
                            continue
                    trig = f"SWAP:{ca}>{cb}"
                    record_cell_change(ca, i, vb, "swap_columns", aid, trig, reason_txt)
                    record_cell_change(cb, i, va, "swap_columns", aid, trig, reason_txt)

            elif kind == "resolve_remaining_order_conflict":
                if act.get("sheet") not in ("*", sh):
                    continue
                pol = act.get("policy", "leave_unresolved")
                if pol == "leave_unresolved":
                    continue
                target_clr_cols = set(act.get("columns", []))
                for i in range(n_rows):
                    violated = []
                    for ro in sh_orders:
                        de = to_date_or_none(clean_val[ro["earlier"]][i])
                        dl = to_date_or_none(clean_val[ro["later"]][i])
                        if de is not None and dl is not None and dl < de:
                            violated.append(ro)
                    if not violated:
                        continue
                    v_ids = ";".join(ro["id"] for ro in violated)
                    cols_to_clear = set()
                    if pol == "clear_both":
                        for ro in violated:
                            cols_to_clear.add(ro["earlier"])
                            cols_to_clear.add(ro["later"])
                    elif pol == "clear_columns":
                        for ro in violated:
                            if ro["earlier"] in target_clr_cols:
                                cols_to_clear.add(ro["earlier"])
                            if ro["later"] in target_clr_cols:
                                cols_to_clear.add(ro["later"])
                    for col in sorted(cols_to_clear):
                        if clean_val[col][i]:
                            record_cell_change(col, i, "", "clear_order_conflict", aid, v_ids, reason_txt)

        # Evaluate AFTER metrics, write cleaned_dates_<sheet>.csv, populate change_log & unresolved_log
        after_orders = {r["id"]: 0 for r in sh_orders}
        after_rng = 0
        status_counts = collections.Counter()
        n_format_std_only = 0

        out_csv = os.path.join(outdir, f"cleaned_dates_{sh}.csv")
        csv_headers = ["excel_row"]
        for col in col_names:
            csv_headers += [
                f"{col}__raw",
                f"{col}{suffix}",
                f"{col}__clean_action",
                f"{col}__clean_reason",
            ]
        csv_headers += ["n_changes_on_row", "change_summary", "residual_caveats", "clean_status"]

        with open(out_csv, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(csv_headers)
            for i, (excel_row, _, _) in enumerate(rows):
                row_changes = []
                row_caveats = []
                row_unresolved = []

                for col in col_names:
                    act_name = cell_action[col][i]
                    new_v = clean_val[col][i]
                    old_i = init_iso[col][i]
                    old_r = raw_reprs[col][i]
                    st_i = init_status[col][i]

                    if act_name != "unchanged":
                        row_changes.append(f"{col}:{act_name}")
                        action_counts[act_name] += 1
                        rule_counts[cell_rule[col][i]] += 1
                        if act_name == "standardize_iso":
                            n_format_std_only += 1
                        change_log.append({
                            "sheet": sh,
                            "excel_row": excel_row,
                            "column": col,
                            "old_raw": old_r,
                            "old_iso": old_i,
                            "new_clean": new_v,
                            "action": act_name,
                            "rule_id": cell_rule[col][i],
                            "trigger_flags": cell_triggers[col][i],
                            "reason": cell_reason[col][i],
                        })

                    # Check unresolved ambiguous/unparseable that were left uncleared or cleared due to ambiguity
                    if st_i == "ambiguous_format" and act_name in ("unchanged", "clear_ambiguous"):
                        row_unresolved.append((col, "ambiguous_locale_format",
                                               "Numeric date string ambiguous between DD/MM and MM/DD; source locale not confirmed"))

                    # Check post-cleaning range
                    d_new = to_date_or_none(new_v)
                    if d_new is not None:
                        lo_d = dt.date.fromisoformat(dc_map[col]["min_date"])
                        hi_d = dt.date.fromisoformat(dc_map[col]["max_date"])
                        if d_new < lo_d or d_new > hi_d:
                            after_rng += 1
                            row_unresolved.append((col, "out_of_range",
                                                   f"Cleaned value {new_v} remains outside [{dc_map[col]['min_date']}, {dc_map[col]['max_date']}]"))

                    # Check residual heap-day caveat
                    if new_v and new_v in heap_days_by_col.get(col, set()):
                        row_caveats.append(f"on_heap_day_unverified:{col}")

                # Check post-cleaning order rules
                for ro in sh_orders:
                    de = to_date_or_none(clean_val[ro["earlier"]][i])
                    dl = to_date_or_none(clean_val[ro["later"]][i])
                    if de is not None and dl is not None and dl < de:
                        after_orders[ro["id"]] += 1
                        row_unresolved.append((
                            f"{ro['earlier']};{ro['later']}",
                            f"residual_order_conflict:{ro['id']}",
                            f"Chronological rule {ro['id']} ({ro['earlier']} <= {ro['later']}) still violated after cleaning"
                        ))

                for u_cols, u_cls, u_why in row_unresolved:
                    unresolved_log.append({
                        "sheet": sh,
                        "excel_row": excel_row,
                        "columns": u_cols,
                        "issue_class": u_cls,
                        "reason_unresolved": u_why,
                    })

                if row_unresolved:
                    cstat = "unresolved"
                elif row_caveats:
                    cstat = "cleaned_with_caveat"
                elif row_changes:
                    cstat = "cleaned_valid"
                else:
                    cstat = "clean_unchanged"
                status_counts[cstat] += 1

                out_r = [excel_row]
                for col in col_names:
                    out_r += [
                        raw_reprs[col][i],
                        clean_val[col][i],
                        cell_action[col][i],
                        cell_reason[col][i],
                    ]
                out_r += [
                    len(row_changes),
                    ";".join(row_changes),
                    ";".join(row_caveats),
                    cstat,
                ]
                w.writerow(out_r)

        sheet_manifest[sh] = {
            "n_rows": n_rows,
            "date_columns": col_names,
            "clean_columns": [f"{c}{suffix}" for c in col_names],
            "output_csv": os.path.basename(out_csv),
            "before": {
                "format_counts": dict(before_fmt),
                "out_of_range_cells": before_rng,
                "order_violations": before_orders,
                "total_order_violations": sum(before_orders.values()),
            },
            "after": {
                "out_of_range_cells": after_rng,
                "order_violations": after_orders,
                "total_order_violations": sum(after_orders.values()),
            },
            "n_format_standardizations": n_format_std_only,
            "clean_status_breakdown": dict(status_counts),
        }

    # Write date_change_log.csv
    chg_path = os.path.join(outdir, "date_change_log.csv")
    chg_fields = [
        "sheet", "excel_row", "column", "old_raw", "old_iso",
        "new_clean", "action", "rule_id", "trigger_flags", "reason"
    ]
    with open(chg_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=chg_fields)
        w.writeheader()
        w.writerows(change_log)

    # Write date_unresolved_log.csv
    unr_path = os.path.join(outdir, "date_unresolved_log.csv")
    unr_fields = ["sheet", "excel_row", "columns", "issue_class", "reason_unresolved"]
    with open(unr_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=unr_fields)
        w.writeheader()
        w.writerows(unresolved_log)

    wb_sha_after = sha256_file(wb_path)
    manifest = {
        "policy": ctx["policy"],
        "clean_suffix": suffix,
        "allow_imputation": False,
        "workbook": wb_path,
        "workbook_sha256_before": wb_sha_before,
        "workbook_sha256_after": wb_sha_after,
        "workbook_unchanged": wb_sha_before == wb_sha_after,
        "plan_sha256": plan_sha,
        "date_rules_sha256": rules_sha,
        "total_cells_changed": len(change_log),
        "total_unresolved_items": len(unresolved_log),
        "changes_by_action": dict(action_counts),
        "changes_by_rule": dict(rule_counts),
        "sheets": sheet_manifest,
        "not_cleaned": plan.get("not_cleaned", []),
    }
    man_path = os.path.join(outdir, "date_cleaning_manifest.json")
    with open(man_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)

    tot_ord_before = sum(v["before"]["total_order_violations"] for v in sheet_manifest.values())
    tot_ord_after = sum(v["after"]["total_order_violations"] for v in sheet_manifest.values())
    print(
        f"Cleaned {len(target_sheets)} sheets into labeled '*{suffix}' columns: "
        f"{len(change_log):,} cell changes logged, order violations {tot_ord_before:,} -> {tot_ord_after:,}, "
        f"{len(unresolved_log):,} unresolved item(s), raw workbook unchanged."
    )


if __name__ == "__main__":
    main()
