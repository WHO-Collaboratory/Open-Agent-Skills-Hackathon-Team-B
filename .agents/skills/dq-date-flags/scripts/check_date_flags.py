#!/usr/bin/env python3
"""Verify date_rules.json and its flag-only audit outputs with the Z3 solver.

Usage (from the project root):
    python .agents/skills/dq-date-flags/scripts/check_date_flags.py \
        --rules outputs/05_date_flags/date_rules.json \
        [--outdir outputs/05_date_flags]

What it proves with Z3:
  Policy       flag_only policy enforced, raw workbook SHA-256 unchanged, and
               zero raw date cells modified in any date_flags_<sheet>.csv.
  Coverage     every date column in the data dictionary (and every date column
               and dq_date_order rule in dq_checks.json, if linked) is covered
               or marked not applicable with a reason.
  Consistency  date ranges, order rules, delay upper bounds, allowed inversions
               (including transitive checks), and swap-candidate hypotheses are
               logically coherent and jointly satisfiable (solved by Z3).
  Accounting   every rule has one summary row, CSV row counts match the raw
               workbook, and boolean audit columns match summary counts exactly.
  Privacy      no identifying column appears in any audit CSV, and no
               identifying value leaks into any summary, heap, or log file.

PASS -> writes date_audit_report.md (plus date_rules.smt2, date_z3_report.json).
FAIL -> deletes any stale date_audit_report.md and lists every broken rule.
Exit code: 0 pass, 1 rules broken, 2 input unreadable.
Requires: python -m pip install z3-solver
"""
import argparse
import collections
import csv
import datetime as dt
import json
import os
import re
import sys

try:
    import z3
except ImportError:
    sys.exit("z3-solver is not installed: run  python -m pip install z3-solver")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from xlsx_reader import parse_date_cell, read_data_dictionary, read_workbook, sha256_file  # noqa: E402

SEV_ORDER = {"high": 0, "medium": 1, "low": 2}


def day(iso_str):
    return dt.date.fromisoformat(str(iso_str)).toordinal()


def slug(s):
    return re.sub(r"[^A-Z0-9]+", "_", str(s).upper()).strip("_")


def expected_rule_ids(spec):
    ids = []
    for dc in spec.get("date_columns", []):
        sh_s, c_s = slug(dc["sheet"]), slug(dc["column"])
        ids.append(f"FMT_{sh_s}_{c_s}_UNPARSEABLE")
        ids.append(f"FMT_{sh_s}_{c_s}_AMBIGUOUS")
        ids.append(f"FMT_{sh_s}_{c_s}_NON_ISO")
        if dc.get("expected_storage", "date") == "date":
            ids.append(f"FMT_{sh_s}_{c_s}_TEXT")
        ids.append(f"RNG_{sh_s}_{c_s}")
        ids.append(f"MIS_{sh_s}_{c_s}")
    for key in ("dependent_rules", "order_rules", "delay_rules", "heaping_rules"):
        for r in spec.get(key, []):
            ids.append(r["id"])
    return ids


def collect_identifying_values(wb_data, id_cols):
    """Collect identifying values containing letters (names, alphanumeric/prefixed IDs).

    Pure-numeric IDs are excluded from raw substring scans of summary/log files
    because counts, years (e.g. 2026), and Excel row numbers are numeric; instead,
    all identifying columns (numeric and non-numeric) are blocked structurally from
    appearing in any rule or CSV header.
    """
    vals = set()
    for sh, col in id_cols:
        sdata = wb_data.get(sh)
        if not sdata or col not in sdata["headers"]:
            continue
        j = sdata["headers"].index(col)
        for _, rvals, _ in sdata["rows"]:
            v = rvals[j]
            if v is not None:
                s = str(v).strip()
                if len(s) >= 4 and any(ch.isalpha() for ch in s):
                    vals.add(s)
    return vals


def verify_sheet_csv(sheet_name, sdata, dcs, expected_sheet_rules, csv_path, id_cols_sheet):
    """Independently verify row count, immutability, flag counts, and privacy of one CSV."""
    res = {
        "exists": os.path.exists(csv_path),
        "row_count_match": False,
        "zero_modified_cells": False,
        "no_id_columns": False,
        "row_accounting_ok": False,
        "flag_counts": {},
        "n_modified": 0,
    }
    if not res["exists"]:
        return res

    hdr_raw = sdata["headers"]
    raw_idx = {h: i for i, h in enumerate(hdr_raw)}
    raw_rows = sdata["rows"]
    raw_by_excel = {excel_row: (vals, kinds) for excel_row, vals, kinds in raw_rows}

    with open(csv_path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        csv_hdr = reader.fieldnames or []
        # Privacy: no identifying column name or prefixed identifying column in CSV headers
        leaked_cols = [
            c for c in csv_hdr
            if c in id_cols_sheet or any(c.startswith(f"{idc}__") for idc in id_cols_sheet)
        ]
        res["no_id_columns"] = len(leaked_cols) == 0

        flag_cols = [f"flag_{rid}" for rid in expected_sheet_rules]
        non_actionable = set()
        for dc in dcs:
            sh_s, c_s = slug(dc["sheet"]), slug(dc["column"])
            if dc.get("expected_storage", "date") == "date":
                non_actionable.add(f"FMT_{sh_s}_{c_s}_TEXT")
            if bool(dc.get("allow_blank", False)):
                non_actionable.add(f"MIS_{sh_s}_{c_s}")
        counts = {rid: 0 for rid in expected_sheet_rules}
        n_csv_rows = 0
        n_modified = 0
        row_acct_ok = True

        for row in reader:
            n_csv_rows += 1
            erow = int(row["excel_row"])
            if erow not in raw_by_excel:
                row_acct_ok = False
                continue
            rvals, rkinds = raw_by_excel[erow]
            # Verify every raw date cell matches workbook verbatim
            for dc in dcs:
                col = dc["column"]
                j = raw_idx[col]
                ph = dc.get("placeholders", ["NA", "N/A", "unknown", "none", "-", ""])
                _, _, expected_raw = parse_date_cell(rvals[j], rkinds[j], placeholders=ph)
                if row.get(f"{col}__raw", "") != expected_raw:
                    n_modified += 1
            # Count TRUE flags & verify row-level accounting
            row_true = 0
            row_act = 0
            for rid, fcol in zip(expected_sheet_rules, flag_cols):
                v = row.get(fcol, "FALSE")
                if v == "TRUE":
                    counts[rid] += 1
                    row_true += 1
                    if rid not in non_actionable:
                        row_act += 1
                elif v != "FALSE":
                    row_acct_ok = False
            if int(row.get("n_date_flags", "-1")) != row_true:
                row_acct_ok = False
            if int(row.get("n_anomaly_flags", "-1")) != row_act:
                row_acct_ok = False
            exp_rev = "unmodified_flagged" if row_act > 0 else "clean"
            if row.get("review_status") != exp_rev:
                row_acct_ok = False
            if row_act > 0 and not row.get("flag_summary", "").strip():
                row_acct_ok = False

    res["row_count_match"] = (n_csv_rows == len(raw_rows))
    res["n_modified"] = n_modified
    res["zero_modified_cells"] = (n_modified == 0)
    res["row_accounting_ok"] = row_acct_ok
    res["flag_counts"] = counts
    return res


def build(spec, dict_triples, dq_spec, wb_data, summary_rows, heaping_rows, audit_log, outdir):
    s = z3.Solver()
    s.set(unsat_core=True)
    rules, facts = [], []

    def fact(*e):
        s.add(*e)
        facts.extend(e)

    def rule(label, expr, text, solve=False):
        s.assert_and_track(expr, z3.Bool(label))
        rules.append((label, expr, text, solve))

    ctx = spec["context"]
    dict_cols = {(sh, col) for sh, col, _ in dict_triples}
    sheets = sorted({sh for sh, _, _ in dict_triples})

    # ---- Policy & Context
    wb_path = ctx["workbook"]
    wb_exists = os.path.exists(wb_path)
    wb_sha_now = sha256_file(wb_path) if wb_exists else ""
    rule("POL.flag_only", z3.BoolVal(ctx.get("policy") == "flag_only"),
         "context.policy is 'flag_only' (no raw dates modified)")
    rule("CTX.workbook_exists", z3.BoolVal(wb_exists), "context.workbook exists")
    rule("POL.workbook_unchanged",
         z3.BoolVal(wb_exists and audit_log.get("workbook_sha256_before") == wb_sha_now
                    and audit_log.get("workbook_sha256_after") == wb_sha_now),
         "raw workbook SHA-256 is identical before, after, and at verification time")
    rule("POL.audit_log_zero_modified",
         z3.BoolVal(int(audit_log.get("total_date_cells_modified", -1)) == 0),
         "date_audit_log.json reports 0 modified date cells")

    study_start, data_end = z3.Int("study_start"), z3.Int("data_end")
    fact(study_start == day(ctx["study_start"]), data_end == day(ctx["data_end"]))
    rule("CTX.study_start_le_data_end", study_start <= data_end, "study_start is on or before data_end")

    # ---- Date columns & well-formedness
    dcs = spec.get("date_columns", [])
    dc_pairs = [(dc["sheet"], dc["column"]) for dc in dcs]
    dc_set = set(dc_pairs)
    rule("DC.unique", z3.BoolVal(len(dc_pairs) == len(dc_set) and len(dc_pairs) > 0),
         "each date column is listed once, and at least one date column is configured")
    for sh, col in dc_pairs:
        rule(f"DC.{sh}.{col}.exists", z3.BoolVal((sh, col) in dict_cols),
             f"{sh}.{col} exists in data_dictionary")

    na_items = spec.get("not_applicable", [])
    na_date_cols = {
        (n.get("sheet"), n.get("column"))
        for n in na_items
        if n.get("scope") == "date_column" and str(n.get("reason", "")).strip()
    }
    na_orders = {
        (n.get("sheet"), n.get("earlier"), n.get("later"))
        for n in na_items
        if n.get("scope") == "order_rule" and str(n.get("reason", "")).strip()
    }

    # ---- Coverage vs data_dictionary & optional dq_checks.json
    if dq_spec is not None:
        dq_date_cols = [(c["sheet"], c["column"]) for c in dq_spec.get("columns", []) if c.get("kind") == "date"]
        for sh, col in dq_date_cols:
            rule(f"COV.dq_date_col.{sh}.{col}",
                 z3.BoolVal((sh, col) in dc_set or (sh, col) in na_date_cols),
                 f"{sh}.{col} from dq_checks.json is covered in date_columns or marked not applicable")
        ord_pairs = {(r["sheet"], r["earlier"], r["later"]) for r in spec.get("order_rules", [])}
        for ck in dq_spec.get("checks", []):
            if ck.get("helper") == "dq_date_order":
                a = ck.get("args", {})
                e = (a.get("earlier") or {}).get("col")
                l_ = (a.get("later") or {}).get("col")
                if e and l_:
                    sh = ck["sheet"]
                    rule(f"COV.dq_order.{ck['id']}",
                         z3.BoolVal((sh, e, l_) in ord_pairs or (sh, e, l_) in na_orders),
                         f"dq_checks {ck['id']} ({sh}: {e} <= {l_}) is carried forward in order_rules or marked not applicable")
    else:
        for sh, col, desc in dict_triples:
            if "date" in col.lower() or desc.lower().startswith("date "):
                rule(f"COV.dict_date_col.{sh}.{col}",
                     z3.BoolVal((sh, col) in dc_set or (sh, col) in na_date_cols),
                     f"{sh}.{col} from data_dictionary is covered in date_columns or marked not applicable")

    # ---- Unique rule IDs & column existence across all rule families
    all_custom_rules = (
        spec.get("dependent_rules", [])
        + spec.get("order_rules", [])
        + spec.get("delay_rules", [])
        + spec.get("heaping_rules", [])
    )
    exp_ids = expected_rule_ids(spec)
    rule("RUL.ids_unique", z3.BoolVal(len(exp_ids) == len(set(exp_ids))),
         "all generated and custom rule IDs are unique")

    for r in all_custom_rules:
        rid, sh = r["id"], r.get("sheet")
        rule(f"RUL.{rid}.sheet_exists", z3.BoolVal(sh in sheets), f"{rid}: sheet exists in data_dictionary")
        rule(f"RUL.{rid}.meta",
             z3.BoolVal(bool(str(r.get("rule", "")).strip()) and r.get("severity") in SEV_ORDER),
             f"{rid}: has a non-empty rule description and valid severity")

    for r in spec.get("dependent_rules", []):
        sh = r["sheet"]
        rule(f"DEP.{r['id']}.cols_exist",
             z3.BoolVal((sh, r["if_present"]) in dict_cols and (sh, r["requires"]) in dict_cols),
             f"{r['id']}: if_present and requires columns exist in {sh}")

    for r in spec.get("order_rules", []):
        sh = r["sheet"]
        rule(f"ORD.{r['id']}.cols_are_dates",
             z3.BoolVal((sh, r["earlier"]) in dc_set and (sh, r["later"]) in dc_set),
             f"{r['id']}: earlier and later columns are configured date_columns in {sh}")

    for r in spec.get("delay_rules", []):
        sh = r["sheet"]
        rule(f"DLY.{r['id']}.cols_are_dates",
             z3.BoolVal((sh, r["from"]) in dc_set and (sh, r["to"]) in dc_set),
             f"{r['id']}: from and to columns are configured date_columns in {sh}")
        rule(f"DLY.{r['id']}.max_days_nonneg",
             z3.BoolVal(int(r.get("max_days", -1)) >= 0),
             f"{r['id']}: max_days is >= 0")

    for r in spec.get("heaping_rules", []):
        sh = r["sheet"]
        rule(f"HEP.{r['id']}.col_is_date",
             z3.BoolVal((sh, r["column"]) in dc_set),
             f"{r['id']}: column is a configured date_column in {sh}")
        rule(f"HEP.{r['id']}.params_valid",
             z3.BoolVal(int(r.get("window_days", 0)) >= 2 and float(r.get("ratio_threshold", 0)) > 1.0),
             f"{r['id']}: window_days >= 2 and ratio_threshold > 1.0")

    # ---- Z3-solved temporal consistency (ranges + orders + delays + inversions + swap soundness)
    dvar = {}

    def dv(sh, col):
        return dvar.setdefault((sh, col), z3.Int(f"{sh}__{col}__date"))

    dc_ranges = {}
    for dc in dcs:
        sh, col = dc["sheet"], dc["column"]
        lo, hi = day(dc["min_date"]), day(dc["max_date"])
        dc_ranges[(sh, col)] = (lo, hi)
        rule(f"RNG.{sh}.{col}.bounds_ordered", z3.IntVal(lo) <= z3.IntVal(hi),
             f"{sh}.{col}: min_date ({dc['min_date']}) <= max_date ({dc['max_date']})")
        rule(f"RNG.{sh}.{col}.max_le_data_end", z3.IntVal(hi) <= data_end,
             f"{sh}.{col}: max_date ({dc['max_date']}) <= data_end ({ctx['data_end']})")
        rule(f"TIM.{sh}.{col}.in_range", z3.And(dv(sh, col) >= lo, dv(sh, col) <= hi),
             f"{sh}.{col} within [{dc['min_date']}, {dc['max_date']}]", solve=True)

    ord_by_sheet = collections.defaultdict(list)
    for r in spec.get("order_rules", []):
        sh, e, l_ = r["sheet"], r["earlier"], r["later"]
        ord_by_sheet[sh].append(r)
        rule(f"ORD.{r['id']}.consistent", dv(sh, e) <= dv(sh, l_),
             f"{r['id']}: {sh}.{e} <= {sh}.{l_}", solve=True)

    for r in spec.get("delay_rules", []):
        sh, f_, t_, md = r["sheet"], r["from"], r["to"], int(r["max_days"])
        rule(f"DLY.{r['id']}.feasible",
             z3.And(dv(sh, t_) >= dv(sh, f_), dv(sh, t_) - dv(sh, f_) <= md),
             f"{r['id']}: 0 <= {sh}.{t_} - {sh}.{f_} <= {md} days is jointly satisfiable", solve=True)

    # Allowed inversions: check with fresh per-inversion Z3 witness variables so that
    # `first < second` is consistent with ALL ranges and ALL order_rules (catches transitive contradictions!)
    for idx_inv, inv in enumerate(spec.get("allowed_inversions", []), start=1):
        sh, fst, snd = inv["sheet"], inv["first"], inv["second"]
        has_reason = bool(str(inv.get("reason", "")).strip())
        rule(f"INV.{idx_inv}.has_reason", z3.BoolVal(has_reason),
             f"allowed_inversion {sh}: {fst} < {snd} states an epidemiological reason")
        rule(f"INV.{idx_inv}.cols_are_dates",
             z3.BoolVal((sh, fst) in dc_set and (sh, snd) in dc_set),
             f"allowed_inversion {sh}: {fst} and {snd} are configured date columns")
        if (sh, fst) in dc_set and (sh, snd) in dc_set:
            inv_vars = {col: z3.Int(f"inv{idx_inv}__{sh}__{col}") for s_, col in dc_set if s_ == sh}
            conj = [inv_vars[fst] < inv_vars[snd]]
            for (s_, col), (lo, hi) in dc_ranges.items():
                if s_ == sh:
                    conj.append(z3.And(inv_vars[col] >= lo, inv_vars[col] <= hi))
            for r_ord in ord_by_sheet.get(sh, []):
                conj.append(inv_vars[r_ord["earlier"]] <= inv_vars[r_ord["later"]])
            rule(f"INV.{idx_inv}.no_contradiction", z3.And(*conj),
                 f"allowed_inversion ({sh}: {fst} < {snd}) does not contradict any direct or transitive order_rule",
                 solve=True)

    # Swap-candidate soundness: Z3 proves a pre-swap record (a > b) can satisfy all order_rules after swapping
    for p in spec.get("diagnostic_patterns", []):
        pid, sh = p["id"], p["sheet"]
        if p.get("kind") == "swap_candidate":
            ca, cb = p["col_a"], p["col_b"]
            rule(f"DIAG.{pid}.cols_are_dates",
                 z3.BoolVal((sh, ca) in dc_set and (sh, cb) in dc_set),
                 f"{pid}: swap columns {ca} and {cb} are configured date columns in {sh}")
            if (sh, ca) in dc_set and (sh, cb) in dc_set:
                sv = {col: z3.Int(f"swap_{pid}__{sh}__{col}") for s_, col in dc_set if s_ == sh}
                conj = [sv[ca] > sv[cb]]
                for (s_, col), (lo, hi) in dc_ranges.items():
                    if s_ == sh:
                        conj.append(z3.And(sv[col] >= lo, sv[col] <= hi))
                for r_ord in ord_by_sheet.get(sh, []):
                    ce, cl = r_ord["earlier"], r_ord["later"]
                    ve = sv[cb] if ce == ca else (sv[ca] if ce == cb else sv[ce])
                    vl = sv[cb] if cl == ca else (sv[ca] if cl == cb else sv[cl])
                    conj.append(ve <= vl)
                rule(f"DIAG.{pid}.swap_sound", z3.And(*conj),
                     f"{pid}: swapping ({ca}, {cb}) when {ca} > {cb} is satisfiable under all {sh} order_rules",
                     solve=True)

    # ---- Audit Accounting & Row-Level Verification
    sum_by_id = {r["rule_id"]: r for r in summary_rows}
    missing_sum = sorted(set(exp_ids) - set(sum_by_id))
    extra_sum = sorted(set(sum_by_id) - set(exp_ids))
    rule("AUD.summary_complete", z3.BoolVal(not missing_sum),
         "every date rule has a row in date_flag_summary.csv"
         + (f" (missing: {', '.join(missing_sum[:6])})" if missing_sum else ""))
    rule("AUD.summary_no_extras", z3.BoolVal(not extra_sum),
         "no unknown rule IDs in date_flag_summary.csv"
         + (f" (extra: {', '.join(extra_sum[:6])})" if extra_sum else ""))
    rule("AUD.summary_unique", z3.BoolVal(len(summary_rows) == len(sum_by_id)),
         "each rule appears once in date_flag_summary.csv")

    for r in summary_rows:
        rid = r["rule_id"]
        nf, nc = int(r["n_flagged"]), int(r["n_checked"])
        rule(f"AUD.{rid}.status_matches_count",
             z3.BoolVal((r["status"] == "flagged") == (nf > 0)),
             f"{rid}: status is 'flagged' iff n_flagged > 0")
        rule(f"AUD.{rid}.bounds",
             z3.BoolVal(0 <= nf <= nc),
             f"{rid}: 0 <= n_flagged ({nf}) <= n_checked ({nc})")

    id_cols_all = {(c["sheet"], c["column"]) for c in spec.get("identifying_columns", [])}
    if dq_spec is not None:
        for c in dq_spec.get("columns", []):
            if c.get("kind") in ("id", "name") or c.get("identifying"):
                id_cols_all.add((c["sheet"], c["column"]))

    dcs_by_sheet = collections.defaultdict(list)
    for dc in dcs:
        dcs_by_sheet[dc["sheet"]].append(dc)
    rules_by_sheet = collections.defaultdict(list)
    for r in summary_rows:
        rules_by_sheet[r["sheet"]].append(r["rule_id"])

    for sh in sorted(dcs_by_sheet.keys()):
        csv_path = os.path.join(outdir, f"date_flags_{sh}.csv")
        id_cols_sh = {col for s_, col in id_cols_all if s_ == sh}
        vr = verify_sheet_csv(sh, wb_data[sh], dcs_by_sheet[sh], rules_by_sheet[sh], csv_path, id_cols_sh)
        rule(f"AUD.{sh}.csv_exists", z3.BoolVal(vr["exists"]), f"date_flags_{sh}.csv exists")
        rule(f"AUD.{sh}.row_count_matches_raw", z3.BoolVal(vr["row_count_match"]),
             f"date_flags_{sh}.csv has exact same row count as raw sheet {sh}")
        rule(f"POL.{sh}.zero_date_cells_modified", z3.BoolVal(vr["zero_modified_cells"]),
             f"date_flags_{sh}.csv preserves every raw date cell verbatim (modified: {vr['n_modified']})")
        rule(f"PRV.{sh}.no_identifying_columns", z3.BoolVal(vr["no_id_columns"]),
             f"date_flags_{sh}.csv contains no identifying columns")
        rule(f"AUD.{sh}.row_accounting_consistent", z3.BoolVal(vr["row_accounting_ok"]),
             f"date_flags_{sh}.csv per-row flag counts and review_status are consistent")
        for rid in rules_by_sheet[sh]:
            exp_nf = int(sum_by_id[rid]["n_flagged"])
            obs_nf = vr["flag_counts"].get(rid, -1)
            rule(f"AUD.{rid}.csv_matches_summary", z3.BoolVal(obs_nf == exp_nf),
                 f"{rid}: CSV TRUE count ({obs_nf}) equals summary n_flagged ({exp_nf})")

    # ---- Structural privacy check: no identifying column used in any date rule
    referenced_cols = set(dc_pairs)
    for r in spec.get("dependent_rules", []):
        referenced_cols.add((r["sheet"], r["if_present"]))
        referenced_cols.add((r["sheet"], r["requires"]))
    for r in spec.get("order_rules", []):
        referenced_cols.add((r["sheet"], r["earlier"]))
        referenced_cols.add((r["sheet"], r["later"]))
    for r in spec.get("delay_rules", []):
        referenced_cols.add((r["sheet"], r["from"]))
        referenced_cols.add((r["sheet"], r["to"]))
    for r in spec.get("heaping_rules", []):
        referenced_cols.add((r["sheet"], r["column"]))
    rule("PRV.no_identifying_columns_in_rules",
         z3.BoolVal(not (referenced_cols & id_cols_all)),
         "no identifying column is referenced by any date rule")

    # ---- Privacy scan on text outputs (summary, heaping, audit log)
    id_vals = collect_identifying_values(wb_data, id_cols_all)
    text_blobs = {
        "date_flag_summary.csv": open(os.path.join(outdir, "date_flag_summary.csv"), encoding="utf-8").read(),
        "date_heaping_detected.csv": open(os.path.join(outdir, "date_heaping_detected.csv"), encoding="utf-8").read(),
        "date_audit_log.json": open(os.path.join(outdir, "date_audit_log.json"), encoding="utf-8").read(),
    }
    for fname, blob in text_blobs.items():
        leaked = any(v in blob for v in id_vals)
        rule(f"PRV.{slug(fname)}.no_identifying_values", z3.BoolVal(not leaked),
             f"{fname}: contains no names or alphanumeric identifiers from identifying columns")

    return s, rules, facts


def render_report(spec, summary_rows, heaping_rows, audit_log, rules, rules_sha):
    ctx = spec["context"]
    flagged = [r for r in summary_rows if r["status"] == "flagged"]
    out = [
        f"# Date Audit & Flagging Report: `{ctx['workbook']}`",
        "",
        f"Policy: **`{ctx['policy']}`** — **0 raw date cells modified**; raw workbook SHA-256 unchanged (`{audit_log['workbook_sha256_before'][:16]}`). "
        f"Study period from {ctx['study_start']}; data up to {ctx['data_end']}.",
        "",
        f"**Z3 check: PASS.** {len(rules)} rules hold (Z3 {z3.get_version_string()}): flag-only immutability, "
        f"column and order-rule coverage, joint temporal consistency (ranges, orders, delays, allowed inversions, and swap soundness), "
        f"exact row-level flag accounting, and zero personal data leakage. "
        f"Checked: `date_rules.json` (sha256 `{rules_sha[:16]}`); formalisation in `date_rules.smt2`.",
        "",
        f"**{len(summary_rows)} date rules evaluated, {len(flagged)} flagged, {len(heaping_rows)} statistical heap day(s) detected.**",
        "",
        "## Summary by rule family",
        "",
        "| Family | Rules | Flagged | Clean |",
        "|---|---:|---:|---:|",
    ]
    fams = list(dict.fromkeys(r["family"] for r in summary_rows))
    for fam in fams:
        fr = [r for r in summary_rows if r["family"] == fam]
        n_fl = sum(r["status"] == "flagged" for r in fr)
        out.append(f"| `{fam}` | {len(fr)} | {n_fl} | {len(fr) - n_fl} |")

    out += ["", "## Diagnostic root-cause breakdown (advisory only — no dates modified)", ""]
    for sh, info in audit_log["sheets"].items():
        out += [
            f"### Sheet `{sh}` ({info['n_rows']:,} rows -> `{info['output_csv']}`)",
            "",
            "| Diagnostic class | Rows | Share |",
            "|---|---:|---:|",
        ]
        bd = info["diagnostic_breakdown"]
        n_tot = info["n_rows"] or 1
        for k, v in sorted(bd.items(), key=lambda kv: -kv[1]):
            out.append(f"| `{k}` | {v:,} | {100.0 * v / n_tot:.2f}% |")
        out.append("")

    if heaping_rows:
        out += [
            "## Statistically detected date heaping (candidate batch-entry dates)",
            "",
            "| Rule | Sheet | Column | Date | Count | Local median | Ratio | Excess rows | Rows with order conflict |",
            "|---|---|---|---|---:|---:|---:|---:|---:|",
        ]
        for h in heaping_rows:
            out.append(
                f"| `{h['rule_id']}` | `{h['sheet']}` | `{h['column']}` | {h['date']} | "
                f"{int(h['count']):,} | {float(h['local_median']):,.1f} | {float(h['ratio']):.2f}x | "
                f"+{float(h['excess']):,.1f} | {int(h['rows_with_order_conflict']):,} |"
            )
        out.append("")

    out += ["## Flagged rules", ""]
    flagged.sort(key=lambda r: (SEV_ORDER.get(r["severity"], 3), -int(r["n_flagged"]), r["rule_id"]))
    for r in flagged:
        out += [
            f"### `{r['rule_id']}` ({r['family']} · {r['dimension']} · `{r['sheet']}` · {r['columns']} · severity {r['severity']})",
            "",
            f"**{int(r['n_flagged']):,}** of {int(r['n_checked']):,} rows ({r['pct_flagged']}%).",
            "",
        ]
        if r["notes"]:
            out += [r["notes"], ""]
        if r["first_excel_rows"]:
            out += [f"First Excel rows flagged: {r['first_excel_rows'].replace(';', ', ')}", ""]

    if spec.get("allowed_inversions"):
        out += [
            "## Epidemiologically plausible inversions (intentionally NOT flagged)",
            "",
            "| Sheet | Plausible inversion | Reason |",
            "|---|---|---|",
        ]
        for inv in spec["allowed_inversions"]:
            out.append(f"| `{inv['sheet']}` | `{inv['first']} < {inv['second']}` | {inv['reason']} |")
        out.append("")

    if audit_log.get("open_questions"):
        out += ["## Decisions needed before any date modification", ""]
        for q in audit_log["open_questions"]:
            out.append(f"- **`{q['rule_id']}`** ({int(q['n_flagged']):,} rows): {q['question']}")
        out.append("")

    if spec.get("not_applicable"):
        out += [
            "## Not applicable",
            "",
            "| Scope | Sheet | Column | Reason |",
            "|---|---|---|---|",
        ]
        for n in spec["not_applicable"]:
            col_s = n.get("column") or (f"{n.get('earlier')} <= {n.get('later')}" if n.get("earlier") else "(sheet)")
            out.append(f"| `{n.get('scope', '')}` | `{n.get('sheet', '')}` | `{col_s}` | {n.get('reason', '')} |")
        out.append("")

    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rules", required=True)
    ap.add_argument("--outdir", default=None)
    args = ap.parse_args()

    outdir = args.outdir or os.path.dirname(os.path.abspath(args.rules))
    try:
        rules_sha = sha256_file(args.rules)
        spec = json.load(open(args.rules, encoding="utf-8"))
        for k in ("context", "date_columns"):
            assert k in spec, f"missing top-level key '{k}'"
        for k in ("workbook", "study_start", "data_end", "policy"):
            assert k in spec["context"], f"missing context.{k}"
        summary_rows = list(csv.DictReader(open(os.path.join(outdir, "date_flag_summary.csv"), encoding="utf-8")))
        heaping_rows = list(csv.DictReader(open(os.path.join(outdir, "date_heaping_detected.csv"), encoding="utf-8")))
        audit_log = json.load(open(os.path.join(outdir, "date_audit_log.json"), encoding="utf-8"))
    except (json.JSONDecodeError, AssertionError, OSError) as e:
        print(f"UNREADABLE input: {e}")
        sys.exit(2)

    dq_spec = None
    dq_path = spec["context"].get("dq_checks")
    if dq_path and os.path.exists(dq_path):
        dq_spec = json.load(open(dq_path, encoding="utf-8"))

    wb_path = spec["context"]["workbook"]
    dict_triples = read_data_dictionary(wb_path)
    need_sheets = sorted(
        {dc["sheet"] for dc in spec.get("date_columns", [])}
        | {c["sheet"] for c in spec.get("identifying_columns", [])}
        | ({c["sheet"] for c in dq_spec.get("columns", []) if c.get("kind") in ("id", "name") or c.get("identifying")}
           if dq_spec else set())
    )
    wb_data = read_workbook(wb_path, sheets=need_sheets)

    s, rules, facts = build(spec, dict_triples, dq_spec, wb_data, summary_rows, heaping_rows, audit_log, outdir)
    smt_path = os.path.join(outdir, "date_rules.smt2")
    with open(smt_path, "w", encoding="utf-8") as fh:
        fh.write(f"; Z3 formalisation of {os.path.basename(args.rules)} (sha256 {rules_sha})\n{s.sexpr()}(check-sat)\n")

    result = s.check()
    labels = {lab: txt for lab, _, txt, _ in rules}
    report = {
        "result": "PASS" if result == z3.sat else "FAIL",
        "z3_version": z3.get_version_string(),
        "rules_sha256": rules_sha,
        "n_rules": len(rules),
        "n_summary_rows": len(summary_rows),
        "n_heaping_days": len(heaping_rows),
    }

    md_path = os.path.join(outdir, "date_audit_report.md")
    if result == z3.sat:
        with open(md_path, "w", encoding="utf-8") as fh:
            fh.write(render_report(spec, summary_rows, heaping_rows, audit_log, rules, rules_sha))
        print(f"PASS: all {len(rules)} rules hold. Wrote date_audit_report.md and date_rules.smt2.")
    else:
        fs = z3.Solver()
        fs.add(*facts)
        fs.check()
        m = fs.model()
        failed = [lab for lab, e, _, solve in rules if not solve and z3.is_false(m.eval(e, model_completion=True))]
        js = z3.Solver()
        js.set(unsat_core=True)
        js.add(*facts)
        for lab, e, _, solve in rules:
            if solve:
                js.assert_and_track(e, z3.Bool(lab))
        if js.check() == z3.unsat:
            failed += [str(c) for c in js.unsat_core()]
        core = [str(c) for c in s.unsat_core()]
        report["violated_rules"] = [{"rule": f, "meaning": labels.get(f, "")} for f in failed]
        report["unsat_core"] = core
        if os.path.exists(md_path):
            os.remove(md_path)
        print(f"FAIL: {len(failed)} rule(s) broken. No date_audit_report.md written.")
        for f in failed[:60]:
            print(f"  - {f}: {labels.get(f, '')}")
        if len(failed) > 60:
            print(f"  ... and {len(failed) - 60} more (see date_z3_report.json)")

    with open(os.path.join(outdir, "date_z3_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    sys.exit(0 if result == z3.sat else 1)


if __name__ == "__main__":
    main()
