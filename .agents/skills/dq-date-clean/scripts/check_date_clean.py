#!/usr/bin/env python3
"""Verify date_cleaning_plan.json and its cleaned date outputs with the Z3 solver.

Usage (from the project root):
    python .agents/skills/dq-date-clean/scripts/check_date_clean.py \
        --plan outputs/06_clean_dates/date_cleaning_plan.json \
        [--outdir outputs/06_clean_dates]

What it proves with Z3:
  Prerequisites  dq-dimensions and dq-date-flags both completed and passed Z3
                 on the same raw workbook before cleaning ran.
  Immutability   raw workbook SHA-256 unchanged and every <col>__raw cell in
                 every cleaned_dates_<sheet>.csv matches the raw workbook verbatim.
  No-imputation  zero blank/placeholder cells turned into non-blank cleaned dates,
                 and every non-blank <col>__clean traces strictly to the row's own
                 raw values (standardized, authorized swap partner, or locale parse).
  Coherence      action rules are well-formed with reasons, temporal rules and
                 allowed inversions are jointly satisfiable, and every swap action
                 is logically sound (solved by Z3).
  Post-validity  every non-blank <col>__clean is strict ISO YYYY-MM-DD; every row
                 not marked 'unresolved' satisfies 100% of range and order rules.
  Audit trail    every changed cell has exactly one entry in date_change_log.csv
                 with rule_id and reason, with zero silent edits and zero ghosts.
  Privacy        no identifying column or identifying name/code leaks into outputs.

PASS -> writes date_cleaning_report.md (plus date_cleaning_plan.smt2, date_clean_z3_report.json).
FAIL -> deletes any stale date_cleaning_report.md and lists every broken rule.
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
from xlsx_reader import parse_date_cell, read_workbook, sha256_file  # noqa: E402

VALID_KINDS = {
    "standardize_iso",
    "clear_unparseable",
    "parse_ambiguous_locale",
    "clear_out_of_range",
    "clear_on_heap_conflict",
    "swap_columns",
    "resolve_remaining_order_conflict",
}
STRICT_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DMY_MDY_RE = re.compile(r"^(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{4})(?:[ T]\d{2}:\d{2}(?::\d{2})?)?$")


def day(iso_str):
    return dt.date.fromisoformat(str(iso_str)).toordinal()


def slug(s):
    return re.sub(r"[^A-Z0-9]+", "_", str(s).upper()).strip("_")


def norm_path(p):
    return os.path.normcase(os.path.normpath(str(p or "")))


def to_date_or_none(iso_str):
    if not iso_str or not STRICT_ISO_RE.match(iso_str):
        return None
    try:
        return dt.date.fromisoformat(iso_str)
    except ValueError:
        return None


def allowed_locale_parses(raw_str):
    out = set()
    m = DMY_MDY_RE.match(str(raw_str).strip())
    if not m:
        return out
    a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    for mm, dd in ((a, b), (b, a)):
        try:
            out.add(dt.date(y, mm, dd).isoformat())
        except ValueError:
            pass
    return out


def collect_identifying_values(wb_data, id_cols):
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


def verify_cleaned_sheet(sh, sdata, dcs, sh_orders, swap_partners, locale_cols, suffix,
                         csv_path, id_cols_sh, chg_by_cell, unr_rows_sh):
    res = {
        "exists": os.path.exists(csv_path),
        "row_count_match": False,
        "zero_raw_modified": False,
        "zero_imputed": False,
        "no_invented_dates": False,
        "all_clean_strict_iso": False,
        "post_valid_rows_clean": False,
        "unresolved_rows_logged": False,
        "no_silent_edits": False,
        "changelog_matches_csv": False,
        "no_id_columns": False,
        "n_raw_mod": 0,
        "n_imputed": 0,
        "n_invented": 0,
        "n_bad_iso": 0,
        "n_post_bad": 0,
        "n_silent": 0,
        "n_log_mismatch": 0,
    }
    if not res["exists"]:
        return res

    hdr_raw = sdata["headers"]
    raw_idx = {h: i for i, h in enumerate(hdr_raw)}
    raw_rows = sdata["rows"]
    raw_by_excel = {excel_row: (vals, kinds) for excel_row, vals, kinds in raw_rows}
    dc_map = {dc["column"]: dc for dc in dcs}
    col_names = [dc["column"] for dc in dcs]
    bounds = {
        dc["column"]: (dt.date.fromisoformat(dc["min_date"]), dt.date.fromisoformat(dc["max_date"]))
        for dc in dcs
    }

    with open(csv_path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        csv_hdr = reader.fieldnames or []
        leaked_cols = [
            c for c in csv_hdr
            if c in id_cols_sh or any(c.startswith(f"{idc}__") for idc in id_cols_sh)
        ]
        res["no_id_columns"] = len(leaked_cols) == 0

        n_csv_rows = 0
        n_raw_mod = 0
        n_imputed = 0
        n_invented = 0
        n_bad_iso = 0
        n_post_bad = 0
        n_unr_missing = 0
        n_silent = 0
        n_log_mismatch = 0
        seen_logged_keys = set()

        for row in reader:
            n_csv_rows += 1
            erow = int(row["excel_row"])
            if erow not in raw_by_excel:
                n_raw_mod += 1
                continue
            rvals, rkinds = raw_by_excel[erow]

            # Parse raw row cells first so swap partner provenance can be checked
            raw_parsed = {}
            for col in col_names:
                j = raw_idx[col]
                ph = dc_map[col].get("placeholders", None)
                iso, st, exp_raw = parse_date_cell(rvals[j], rkinds[j], placeholders=ph)
                raw_parsed[col] = (iso or "", st, exp_raw)
                if row.get(f"{col}__raw", "") != exp_raw:
                    n_raw_mod += 1

            clean_dates = {}
            row_has_range_or_amb_err = False
            for col in col_names:
                old_iso, st, exp_raw = raw_parsed[col]
                cval = row.get(f"{col}{suffix}", "")
                cact = row.get(f"{col}__clean_action", "")
                crea = row.get(f"{col}__clean_reason", "")

                # No imputation from blank/placeholder
                if st in ("blank", "placeholder") and cval != "":
                    n_imputed += 1

                # Strict ISO check
                if cval != "":
                    d_c = to_date_or_none(cval)
                    if d_c is None:
                        n_bad_iso += 1
                    else:
                        clean_dates[col] = d_c
                        lo_d, hi_d = bounds[col]
                        if d_c < lo_d or d_c > hi_d:
                            row_has_range_or_amb_err = True
                else:
                    clean_dates[col] = None

                # No invented dates: must come from own iso, authorized swap partner, or authorized locale parse
                if cval != "":
                    allowed_vals = set()
                    if old_iso:
                        allowed_vals.add(old_iso)
                    for partner in swap_partners.get(col, set()):
                        p_iso = raw_parsed[partner][0]
                        if p_iso:
                            allowed_vals.add(p_iso)
                    if col in locale_cols and st == "ambiguous_format":
                        allowed_vals.update(allowed_locale_parses(exp_raw))
                    if cval not in allowed_vals:
                        n_invented += 1

                if st == "ambiguous_format" and cact in ("unchanged", "clear_ambiguous"):
                    row_has_range_or_amb_err = True

                # Silent edit check: if value differs from old_iso, action MUST NOT be unchanged
                if cval != old_iso and cact == "unchanged":
                    n_silent += 1

                # Change log 1:1 check
                key = (sh, erow, col)
                if cact != "unchanged":
                    seen_logged_keys.add(key)
                    entry = chg_by_cell.get(key)
                    if entry is None:
                        n_log_mismatch += 1
                    else:
                        if (
                            entry["new_clean"] != cval
                            or entry["action"] != cact
                            or not entry["reason"].strip()
                            or not entry["rule_id"].strip()
                            or not crea.strip()
                        ):
                            n_log_mismatch += 1

            # Check post-cleaning order rules on clean_dates
            row_ord_err = False
            for ro in sh_orders:
                de = clean_dates.get(ro["earlier"])
                dl = clean_dates.get(ro["later"])
                if de is not None and dl is not None and dl < de:
                    row_ord_err = True
                    break

            cstat = row.get("clean_status", "")
            if (row_ord_err or row_has_range_or_amb_err) and cstat != "unresolved":
                n_post_bad += 1
            if cstat == "unresolved" and erow not in unr_rows_sh:
                n_unr_missing += 1

        # Check for ghost change-log entries on this sheet
        sh_log_keys = {k for k in chg_by_cell if k[0] == sh}
        if sh_log_keys != seen_logged_keys:
            n_log_mismatch += len(sh_log_keys ^ seen_logged_keys)

    res["row_count_match"] = (n_csv_rows == len(raw_rows))
    res["n_raw_mod"] = n_raw_mod
    res["zero_raw_modified"] = (n_raw_mod == 0)
    res["n_imputed"] = n_imputed
    res["zero_imputed"] = (n_imputed == 0)
    res["n_invented"] = n_invented
    res["no_invented_dates"] = (n_invented == 0)
    res["n_bad_iso"] = n_bad_iso
    res["all_clean_strict_iso"] = (n_bad_iso == 0)
    res["n_post_bad"] = n_post_bad
    res["post_valid_rows_clean"] = (n_post_bad == 0)
    res["unresolved_rows_logged"] = (n_unr_missing == 0)
    res["n_silent"] = n_silent
    res["no_silent_edits"] = (n_silent == 0)
    res["n_log_mismatch"] = n_log_mismatch
    res["changelog_matches_csv"] = (n_log_mismatch == 0)
    return res


def build(plan, rules_spec, dq_info, fl_info, wb_data, change_rows, unresolved_rows, manifest, outdir):
    s = z3.Solver()
    s.set(unsat_core=True)
    rules, facts = [], []

    def fact(*e):
        s.add(*e)
        facts.extend(e)

    def rule(label, expr, text, solve=False):
        s.assert_and_track(expr, z3.Bool(label))
        rules.append((label, expr, text, solve))

    ctx = plan["context"]
    wb_path = ctx["workbook"]
    wb_exists = os.path.exists(wb_path)
    wb_sha_now = sha256_file(wb_path) if wb_exists else ""
    suffix = str(ctx.get("clean_suffix", ""))

    # ---- Upstream Prerequisites (dq-dimensions & dq-date-flags MUST pass first!)
    rule("PREREQ.dq_dimensions_files_exist", z3.BoolVal(dq_info["files_exist"]),
         "dq-dimensions outputs (dq_checks.json, dq_findings.csv, dq_z3_report.json, dq_profile.md) exist")
    rule("PREREQ.dq_dimensions_z3_pass", z3.BoolVal(dq_info["z3_pass"]),
         "dq-dimensions Z3 formal check has result PASS")
    rule("PREREQ.dq_dimensions_same_workbook", z3.BoolVal(dq_info["same_workbook"]),
         "dq-dimensions audited the same raw workbook as date_cleaning_plan.json")
    rule("PREREQ.dq_date_flags_files_exist", z3.BoolVal(fl_info["files_exist"]),
         "dq-date-flags outputs (date_rules.json, date_z3_report.json, date_audit_report.md) exist")
    rule("PREREQ.dq_date_flags_z3_pass", z3.BoolVal(fl_info["z3_pass"]),
         "dq-date-flags Z3 formal check has result PASS")
    rule("PREREQ.dq_date_flags_same_workbook", z3.BoolVal(fl_info["same_workbook"]),
         "dq-date-flags audited the same raw workbook as date_cleaning_plan.json")

    # ---- Policy & Immutability
    rule("POL.clean_into_labeled_columns", z3.BoolVal(ctx.get("policy") == "clean_into_labeled_columns"),
         "context.policy is 'clean_into_labeled_columns'")
    rule("POL.clean_suffix_valid", z3.BoolVal(bool(suffix.strip()) and suffix != "__raw"),
         "context.clean_suffix is non-empty and distinct from '__raw'")
    rule("POL.no_imputation_declared", z3.BoolVal(ctx.get("allow_imputation") is False),
         "context.allow_imputation is false")
    rule("IMM.workbook_exists", z3.BoolVal(wb_exists), "raw workbook exists")
    rule("IMM.workbook_unchanged",
         z3.BoolVal(wb_exists and manifest.get("workbook_sha256_before") == wb_sha_now
                    and manifest.get("workbook_sha256_after") == wb_sha_now),
         "raw workbook SHA-256 is unchanged before, after, and at verification time")

    # ---- Plan well-formedness & references
    dcs = rules_spec.get("date_columns", [])
    dc_set = {(dc["sheet"], dc["column"]) for dc in dcs}
    dcs_by_sheet = collections.defaultdict(list)
    for dc in dcs:
        dcs_by_sheet[dc["sheet"]].append(dc)
    ord_by_sheet = collections.defaultdict(list)
    ord_ids = set()
    for r in rules_spec.get("order_rules", []):
        ord_by_sheet[r["sheet"]].append(r)
        ord_ids.add(r["id"])
    hep_ids = {r["id"] for r in rules_spec.get("heaping_rules", [])}

    actions = plan.get("actions", [])
    act_ids = [a.get("id") for a in actions]
    rule("PLN.actions_nonempty_unique",
         z3.BoolVal(len(actions) > 0 and len(act_ids) == len(set(act_ids))),
         "plan declares at least one action with unique IDs")

    swap_partners = collections.defaultdict(lambda: collections.defaultdict(set))
    locale_cols = collections.defaultdict(set)

    for a in actions:
        aid, kind = a.get("id", ""), a.get("kind", "")
        rule(f"PLN.{aid}.kind_valid", z3.BoolVal(kind in VALID_KINDS), f"{aid}: valid cleaning action kind")
        rule(f"PLN.{aid}.has_reason", z3.BoolVal(bool(str(a.get("reason", "")).strip())),
             f"{aid}: states a non-empty reason for why changes are made")
        if kind == "swap_columns":
            sh, ca, cb = a.get("sheet"), a.get("col_a"), a.get("col_b")
            rule(f"PLN.{aid}.swap_cols_valid",
                 z3.BoolVal((sh, ca) in dc_set and (sh, cb) in dc_set and ca != cb),
                 f"{aid}: swap columns ({ca}, {cb}) are distinct date columns in {sh}")
            if (sh, ca) in dc_set and (sh, cb) in dc_set:
                swap_partners[sh][ca].add(cb)
                swap_partners[sh][cb].add(ca)
        elif kind == "clear_on_heap_conflict":
            sh, col, hid = a.get("sheet"), a.get("column"), a.get("heaping_rule")
            rule(f"PLN.{aid}.heap_refs_valid",
                 z3.BoolVal((sh, col) in dc_set and hid in hep_ids
                            and a.get("scope", "conflict_only") in ("conflict_only", "all_heap_day")
                            and all(oid in ord_ids for oid in a.get("order_rules", []))),
                 f"{aid}: heap column, heaping_rule, scope, and linked order_rules are valid")
        elif kind == "parse_ambiguous_locale":
            loc = a.get("locale", "clear")
            rule(f"PLN.{aid}.locale_valid", z3.BoolVal(loc in ("dmy", "mdy", "clear")),
                 f"{aid}: locale is 'dmy', 'mdy', or 'clear'")
            if loc in ("dmy", "mdy"):
                target_shs = list(dcs_by_sheet.keys()) if a.get("sheet") == "*" else [a.get("sheet")]
                for tsh in target_shs:
                    cols_ = [dc["column"] for dc in dcs_by_sheet[tsh]] if a.get("columns") == "*" else a.get("columns", [])
                    locale_cols[tsh].update(cols_)

    # ---- Z3-solved temporal & swap coherence
    data_end = z3.Int("data_end")
    fact(data_end == day(rules_spec["context"]["data_end"]))
    dvar = {}

    def dv(sh, col):
        return dvar.setdefault((sh, col), z3.Int(f"{sh}__{col}__clean_date"))

    dc_ranges = {}
    for dc in dcs:
        sh, col = dc["sheet"], dc["column"]
        lo, hi = day(dc["min_date"]), day(dc["max_date"])
        dc_ranges[(sh, col)] = (lo, hi)
        rule(f"TIM.{sh}.{col}.range_consistent", z3.And(dv(sh, col) >= lo, dv(sh, col) <= hi, z3.IntVal(hi) <= data_end),
             f"{sh}.{col} cleaned target range [{dc['min_date']}, {dc['max_date']}] <= data_end", solve=True)

    for r_ord in rules_spec.get("order_rules", []):
        sh, e, l_ = r_ord["sheet"], r_ord["earlier"], r_ord["later"]
        rule(f"ORD.{r_ord['id']}.target_consistent", dv(sh, e) <= dv(sh, l_),
             f"{r_ord['id']}: cleaned {sh}.{e} <= {sh}.{l_}", solve=True)

    for a in actions:
        if a.get("kind") == "swap_columns":
            aid, sh, ca, cb = a["id"], a["sheet"], a["col_a"], a["col_b"]
            if (sh, ca) in dc_set and (sh, cb) in dc_set:
                sv = {col: z3.Int(f"swap_{aid}__{sh}__{col}") for s_, col in dc_set if s_ == sh}
                conj = [sv[ca] > sv[cb]]
                for (s_, col), (lo, hi) in dc_ranges.items():
                    if s_ == sh:
                        conj.append(z3.And(sv[col] >= lo, sv[col] <= hi))
                for ro in ord_by_sheet.get(sh, []):
                    ce, cl = ro["earlier"], ro["later"]
                    ve = sv[cb] if ce == ca else (sv[ca] if ce == cb else sv[ce])
                    vl = sv[cb] if cl == ca else (sv[ca] if cl == cb else sv[cl])
                    conj.append(ve <= vl)
                rule(f"PLN.{aid}.swap_sound", z3.And(*conj),
                     f"{aid}: swapping ({ca}, {cb}) when {ca} > {cb} produces a valid {sh} timeline", solve=True)

    # ---- Change log uniqueness & row-level empirical verification
    chg_keys = [(r["sheet"], int(r["excel_row"]), r["column"]) for r in change_rows]
    rule("AUD.changelog_unique_per_cell", z3.BoolVal(len(chg_keys) == len(set(chg_keys))),
         "date_change_log.csv has at most one entry per (sheet, excel_row, column)")
    valid_act_ids = set(act_ids)
    rule("AUD.changelog_valid_rule_ids",
         z3.BoolVal(all(r["rule_id"] in valid_act_ids and bool(r["reason"].strip()) for r in change_rows)),
         "every entry in date_change_log.csv cites a declared plan rule_id and non-empty reason")
    rule("AUD.manifest_change_total",
         z3.BoolVal(int(manifest.get("total_cells_changed", -1)) == len(change_rows)),
         "date_cleaning_manifest.json total_cells_changed equals date_change_log.csv row count")
    rule("AUD.manifest_unresolved_total",
         z3.BoolVal(int(manifest.get("total_unresolved_items", -1)) == len(unresolved_rows)),
         "date_cleaning_manifest.json total_unresolved_items equals date_unresolved_log.csv row count")

    chg_by_cell = {(r["sheet"], int(r["excel_row"]), r["column"]): r for r in change_rows}
    unr_by_sheet = collections.defaultdict(set)
    for r in unresolved_rows:
        unr_by_sheet[r["sheet"]].add(int(r["excel_row"]))

    id_cols_all = {(c["sheet"], c["column"]) for c in rules_spec.get("identifying_columns", [])}
    if dq_info.get("dq_spec"):
        for c in dq_info["dq_spec"].get("columns", []):
            if c.get("kind") in ("id", "name") or c.get("identifying"):
                id_cols_all.add((c["sheet"], c["column"]))

    for sh in sorted(dcs_by_sheet.keys()):
        csv_path = os.path.join(outdir, f"cleaned_dates_{sh}.csv")
        id_cols_sh = {col for s_, col in id_cols_all if s_ == sh}
        vr = verify_cleaned_sheet(
            sh, wb_data[sh], dcs_by_sheet[sh], ord_by_sheet.get(sh, []),
            swap_partners.get(sh, {}), locale_cols.get(sh, set()), suffix,
            csv_path, id_cols_sh, chg_by_cell, unr_by_sheet.get(sh, set())
        )
        rule(f"AUD.{sh}.csv_exists", z3.BoolVal(vr["exists"]), f"cleaned_dates_{sh}.csv exists")
        rule(f"AUD.{sh}.row_count_matches_raw", z3.BoolVal(vr["row_count_match"]),
             f"cleaned_dates_{sh}.csv row count matches raw sheet {sh}")
        rule(f"IMM.{sh}.zero_raw_cells_modified", z3.BoolVal(vr["zero_raw_modified"]),
             f"cleaned_dates_{sh}.csv preserves every raw date cell verbatim (modified: {vr['n_raw_mod']})")
        rule(f"POL.{sh}.zero_imputed_dates", z3.BoolVal(vr["zero_imputed"]),
             f"cleaned_dates_{sh}.csv imputes 0 blank/placeholder dates (imputed: {vr['n_imputed']})")
        rule(f"POL.{sh}.no_invented_dates", z3.BoolVal(vr["no_invented_dates"]),
             f"every cleaned date in {sh} traces to row's raw values (invented: {vr['n_invented']})")
        rule(f"POST.{sh}.all_clean_strict_iso", z3.BoolVal(vr["all_clean_strict_iso"]),
             f"every non-blank cleaned date in {sh} is strict ISO YYYY-MM-DD (bad: {vr['n_bad_iso']})")
        rule(f"POST.{sh}.non_unresolved_rows_valid", z3.BoolVal(vr["post_valid_rows_clean"]),
             f"every non-unresolved row in {sh} satisfies all range and order rules (bad: {vr['n_post_bad']})")
        rule(f"AUD.{sh}.unresolved_rows_logged", z3.BoolVal(vr["unresolved_rows_logged"]),
             f"every unresolved row in {sh} is listed in date_unresolved_log.csv")
        rule(f"AUD.{sh}.no_silent_edits", z3.BoolVal(vr["no_silent_edits"]),
             f"zero undocumented cell edits in {sh} (silent: {vr['n_silent']})")
        rule(f"AUD.{sh}.changelog_matches_csv", z3.BoolVal(vr["changelog_matches_csv"]),
             f"date_change_log.csv matches cleaned_dates_{sh}.csv 1:1 (mismatches: {vr['n_log_mismatch']})")
        rule(f"PRV.{sh}.no_identifying_columns", z3.BoolVal(vr["no_id_columns"]),
             f"cleaned_dates_{sh}.csv contains no identifying columns")

    # ---- Privacy scan on logs & manifest
    id_vals = collect_identifying_values(wb_data, id_cols_all)
    text_blobs = {
        "date_change_log.csv": open(os.path.join(outdir, "date_change_log.csv"), encoding="utf-8").read(),
        "date_unresolved_log.csv": open(os.path.join(outdir, "date_unresolved_log.csv"), encoding="utf-8").read(),
        "date_cleaning_manifest.json": open(os.path.join(outdir, "date_cleaning_manifest.json"), encoding="utf-8").read(),
    }
    for fname, blob in text_blobs.items():
        leaked = any(v in blob for v in id_vals)
        rule(f"PRV.{slug(fname)}.no_identifying_values", z3.BoolVal(not leaked),
             f"{fname}: contains no names or alphanumeric identifiers from identifying columns")

    return s, rules, facts


def render_report(plan, rules_spec, manifest, change_rows, unresolved_rows, rules, plan_sha):
    ctx = plan["context"]
    suffix = ctx.get("clean_suffix", "__clean")
    act_by_id = {a["id"]: a for a in plan.get("actions", [])}

    out = [
        f"# Date Cleaning Report: `{ctx['workbook']}`",
        "",
        f"Policy: **`{ctx['policy']}`** — cleaned dates written to labeled **`<col>{suffix}`** columns alongside unmodified **`<col>__raw`** columns; "
        f"**raw workbook SHA-256 unchanged** (`{manifest['workbook_sha256_before'][:16]}`); **0 dates imputed**.",
        "",
        f"**Upstream prerequisites:** `dq-dimensions` (**PASS**, `{ctx['dq_dir']}`) and `dq-date-flags` (**PASS**, `{ctx['flags_dir']}`).",
        "",
        f"**Z3 check: PASS.** {len(rules)} rules hold (Z3 {z3.get_version_string()}): upstream prerequisites passed, raw immutability, "
        f"zero imputation or invented dates, logical plan coherence, post-cleaning ISO/range/order validity, exact 1:1 change-log accounting, "
        f"and zero personal data leakage. Checked: `date_cleaning_plan.json` (sha256 `{plan_sha[:16]}`); formalisation in `date_cleaning_plan.smt2`.",
        "",
        f"**{manifest['total_cells_changed']:,} cell changes logged across {len(manifest['sheets'])} sheets; "
        f"{manifest['total_unresolved_items']:,} unresolved item(s) remaining.**",
        "",
        "## Changes made and why (by rule)",
        "",
        "| Rule ID | Action kind | Cells changed | Reason |",
        "|---|---|---:|---|",
    ]
    for a in plan.get("actions", []):
        cnt = int(manifest["changes_by_rule"].get(a["id"], 0))
        out.append(f"| `{a['id']}` | `{a['kind']}` | {cnt:,} | {a['reason']} |")

    out += [
        "",
        "## Before vs after cleaning (chronological & range integrity)",
        "",
        "| Sheet | Output file | Cleaned columns | Out-of-range (before -> after) | Order violations (before -> after) |",
        "|---|---|---|---:|---:|",
    ]
    for sh, info in manifest["sheets"].items():
        ccols = ", ".join(f"`{c}`" for c in info["clean_columns"])
        out.append(
            f"| `{sh}` | `{info['output_csv']}` | {ccols} | "
            f"{info['before']['out_of_range_cells']:,} -> {info['after']['out_of_range_cells']:,} | "
            f"{info['before']['total_order_violations']:,} -> {info['after']['total_order_violations']:,} |"
        )

    out += ["", "## Order-rule detail (before vs after)", ""]
    any_ord = False
    for sh, info in manifest["sheets"].items():
        b_ord = info["before"]["order_violations"]
        a_ord = info["after"]["order_violations"]
        if not b_ord:
            continue
        any_ord = True
        out += [
            f"### Sheet `{sh}`",
            "",
            "| Order rule | Violations before | Violations after |",
            "|---|---:|---:|",
        ]
        for oid in b_ord:
            out.append(f"| `{oid}` | {b_ord[oid]:,} | {a_ord.get(oid, 0):,} |")
        out.append("")
    if not any_ord:
        out += ["No chronological order rules were configured.", ""]

    out += ["## Row-level `clean_status` breakdown", ""]
    for sh, info in manifest["sheets"].items():
        n_tot = info["n_rows"] or 1
        out += [
            f"### Sheet `{sh}` ({info['n_rows']:,} rows)",
            "",
            "| `clean_status` | Rows | Share |",
            "|---|---:|---:|",
        ]
        for k, v in sorted(info["clean_status_breakdown"].items(), key=lambda kv: -kv[1]):
            out.append(f"| `{k}` | {v:,} | {100.0 * v / n_tot:.2f}% |")
        out.append("")

    if change_rows:
        out += [
            "## Sample documented cell changes (PII-free, by Excel row)",
            "",
            "| Sheet | Excel row | Column | Old raw | New clean | Action | Rule ID | Trigger |",
            "|---|---:|---|---|---|---|---|---|",
        ]
        # Show up to 5 samples per distinct action type
        per_act = collections.Counter()
        for r in change_rows:
            if per_act[r["action"]] < 5:
                per_act[r["action"]] += 1
                out.append(
                    f"| `{r['sheet']}` | {r['excel_row']} | `{r['column']}` | `{r['old_raw']}` | "
                    f"`{r['new_clean'] or '(blank)'}` | `{r['action']}` | `{r['rule_id']}` | `{r['trigger_flags']}` |"
                )
        out.append("")

    if unresolved_rows:
        out += [
            "## Remaining unresolved anomalies (`date_unresolved_log.csv`)",
            "",
            "| Sheet | Issue class | Rows | Sample Excel rows |",
            "|---|---|---:|---|",
        ]
        grp = collections.defaultdict(list)
        for r in unresolved_rows:
            grp[(r["sheet"], r["issue_class"])].append(r["excel_row"])
        for (sh, cls), erows in sorted(grp.items(), key=lambda kv: -len(kv[1])):
            out.append(f"| `{sh}` | `{cls}` | {len(erows):,} | {', '.join(erows[:10])} |")
        out.append("")

    if manifest.get("not_cleaned"):
        out += [
            "## Issues intentionally left unchanged",
            "",
            "| Sheet | Columns | Issue | Reason |",
            "|---|---|---|---|",
        ]
        for nc in manifest["not_cleaned"]:
            cols_s = ", ".join(f"`{c}`" for c in nc.get("columns", []))
            out.append(f"| `{nc.get('sheet', '')}` | {cols_s} | {nc.get('issue', '')} | {nc.get('reason', '')} |")
        out.append("")

    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--outdir", default=None)
    args = ap.parse_args()

    outdir = args.outdir or os.path.dirname(os.path.abspath(args.plan))
    try:
        plan_sha = sha256_file(args.plan)
        plan = json.load(open(args.plan, encoding="utf-8"))
        for k in ("context", "actions"):
            assert k in plan, f"missing top-level key '{k}'"
        for k in ("workbook", "dq_dir", "date_rules", "flags_dir", "policy"):
            assert k in plan["context"], f"missing context.{k}"
        rules_spec = json.load(open(plan["context"]["date_rules"], encoding="utf-8"))
        change_rows = list(csv.DictReader(open(os.path.join(outdir, "date_change_log.csv"), encoding="utf-8")))
        unresolved_rows = list(csv.DictReader(open(os.path.join(outdir, "date_unresolved_log.csv"), encoding="utf-8")))
        manifest = json.load(open(os.path.join(outdir, "date_cleaning_manifest.json"), encoding="utf-8"))
    except (json.JSONDecodeError, AssertionError, OSError) as e:
        print(f"UNREADABLE input: {e}")
        sys.exit(2)

    ctx = plan["context"]
    wb_norm = norm_path(ctx["workbook"])

    # Inspect dq-dimensions prerequisite
    dq_dir = ctx["dq_dir"]
    dq_req = ["dq_checks.json", "dq_findings.csv", "dq_z3_report.json", "dq_profile.md"]
    dq_files_ok = all(os.path.exists(os.path.join(dq_dir, f)) for f in dq_req)
    dq_z3_ok = False
    dq_same_wb = False
    dq_spec = None
    if dq_files_ok:
        dq_z3_ok = json.load(open(os.path.join(dq_dir, "dq_z3_report.json"), encoding="utf-8")).get("result") == "PASS"
        dq_spec = json.load(open(os.path.join(dq_dir, "dq_checks.json"), encoding="utf-8"))
        dq_same_wb = norm_path(dq_spec.get("context", {}).get("workbook")) == wb_norm
    dq_info = {"files_exist": dq_files_ok, "z3_pass": dq_z3_ok, "same_workbook": dq_same_wb, "dq_spec": dq_spec}

    # Inspect dq-date-flags prerequisite
    fl_dir = ctx["flags_dir"]
    fl_req = ["date_rules.json", "date_z3_report.json", "date_audit_report.md"]
    fl_files_ok = all(os.path.exists(os.path.join(fl_dir, f)) for f in fl_req)
    fl_z3_ok = False
    fl_same_wb = False
    if fl_files_ok:
        fl_z3_ok = json.load(open(os.path.join(fl_dir, "date_z3_report.json"), encoding="utf-8")).get("result") == "PASS"
        fl_same_wb = norm_path(rules_spec.get("context", {}).get("workbook")) == wb_norm
    fl_info = {"files_exist": fl_files_ok, "z3_pass": fl_z3_ok, "same_workbook": fl_same_wb}

    need_sheets = sorted(
        {dc["sheet"] for dc in rules_spec.get("date_columns", [])}
        | {c["sheet"] for c in rules_spec.get("identifying_columns", [])}
        | ({c["sheet"] for c in dq_spec.get("columns", []) if c.get("kind") in ("id", "name") or c.get("identifying")}
           if dq_spec else set())
    )
    wb_data = read_workbook(ctx["workbook"], sheets=need_sheets)

    s, rules, facts = build(plan, rules_spec, dq_info, fl_info, wb_data, change_rows, unresolved_rows, manifest, outdir)
    smt_path = os.path.join(outdir, "date_cleaning_plan.smt2")
    with open(smt_path, "w", encoding="utf-8") as fh:
        fh.write(f"; Z3 formalisation of {os.path.basename(args.plan)} (sha256 {plan_sha})\n{s.sexpr()}(check-sat)\n")

    result = s.check()
    labels = {lab: txt for lab, _, txt, _ in rules}
    report = {
        "result": "PASS" if result == z3.sat else "FAIL",
        "z3_version": z3.get_version_string(),
        "plan_sha256": plan_sha,
        "n_rules": len(rules),
        "total_cells_changed": len(change_rows),
        "total_unresolved_items": len(unresolved_rows),
    }

    md_path = os.path.join(outdir, "date_cleaning_report.md")
    if result == z3.sat:
        with open(md_path, "w", encoding="utf-8") as fh:
            fh.write(render_report(plan, rules_spec, manifest, change_rows, unresolved_rows, rules, plan_sha))
        print(f"PASS: all {len(rules)} rules hold. Wrote date_cleaning_report.md and date_cleaning_plan.smt2.")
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
        print(f"FAIL: {len(failed)} rule(s) broken. No date_cleaning_report.md written.")
        for f in failed[:60]:
            print(f"  - {f}: {labels.get(f, '')}")
        if len(failed) > 60:
            print(f"  ... and {len(failed) - 60} more (see date_clean_z3_report.json)")

    with open(os.path.join(outdir, "date_clean_z3_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    sys.exit(0 if result == z3.sat else 1)


if __name__ == "__main__":
    main()
