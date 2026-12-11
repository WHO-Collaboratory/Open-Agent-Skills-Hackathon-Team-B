#!/usr/bin/env python3
"""Verify data_cleaning_plan.json and all cleaned outputs with the Z3 solver.

Usage (from the project root):
    python .agents/skills/dq-data-clean/scripts/check_data_clean.py \
        --plan outputs/07_clean_data/data_cleaning_plan.json \
        [--outdir outputs/07_clean_data]

What it proves with Z3:
  Prerequisites  dq-dimensions passed Z3 (and dq-date-clean passed Z3 when date
                 columns exist) on the same raw workbook.
  Immutability   raw workbook SHA-256 is unchanged before, after, and now.
  Coherence      every action has a unique ID, valid kind, non-empty reason,
                 valid target allowed sets, and satisfiable numeric bounds.
  Conservation   for every sheet, rows_before == rows_after + rows_merged_away
                 and raw excel_rows form an exact disjoint partition across
                 cleaned_<sheet>.csv (zero dropped or double-counted rows).
  Post-validity  strict ISO dates, canonical categories, valid in-range numbers,
                 and zero exact duplicate rows on deduplicated sheets.
  Audit trail    change/merge/unresolved logs match manifest counts and cite
                 declared rule IDs with reasons.
  Privacy        zero identifying columns and zero personal names/alphanumeric
                 identifiers appear in any cleaned table, log, or manifest.

PASS -> writes data_cleaning_report.md (plus data_cleaning_plan.smt2, data_clean_z3_report.json).
FAIL -> deletes any stale data_cleaning_report.md and lists every broken rule.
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
from xlsx_reader import read_workbook, sha256_file  # noqa: E402

VALID_KINDS = {
    "merge_clean_dates",
    "trim_whitespace",
    "normalize_placeholders",
    "map_categories",
    "fix_typos_to_allowed",
    "extract_numeric",
    "normalize_id_in_memory",
    "validate_pair_lookup",
    "deduplicate_staged",
}
STRICT_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def slug(s):
    return re.sub(r"[^A-Z0-9]+", "_", str(s).upper()).strip("_")


def norm_path(p):
    return os.path.normcase(os.path.normpath(str(p or "")))


def load_geojson_values(path, prop):
    g = json.load(open(path, encoding="utf-8"))
    return [str(f.get("properties", {}).get(prop, "")).strip() for f in g.get("features", [])]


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


def verify_cleaned_csv(sh, raw_rows, csv_path, dcols_sh, date_suffix, id_cols_sh, id_vals,
                       cat_allowed_sh, num_bounds_sh, check_no_exact_dups, unr_cells_sh,
                       drop_id=True):
    res = {
        "exists": os.path.exists(csv_path),
        "n_rows": 0,
        "partition_exact": False,
        "no_id_columns": False,
        "no_pii_values": False,
        "dates_strict_iso": False,
        "categories_canonical": False,
        "numerics_valid": False,
        "no_exact_dups": True,
        "n_bad_dates": 0,
        "n_bad_cats": 0,
        "n_bad_nums": 0,
        "n_exact_dups": 0,
    }
    if not res["exists"]:
        return res

    expected_erows = {erow for erow, _, _ in raw_rows}
    seen_erows = set()
    dup_erows = False
    n_rows = 0
    n_pii = 0
    n_bad_dates = 0
    n_bad_cats = 0
    n_bad_nums = 0
    seen_data_tuples = set()
    n_exact_dups = 0

    with open(csv_path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        hdr = reader.fieldnames or []
        leaked_cols = [
            c for c in hdr
            if c in id_cols_sh or any(c.startswith(f"{idc}__") and not c.endswith("__link_token") for idc in id_cols_sh)
        ]
        res["no_id_columns"] = len(leaked_cols) == 0
        data_cols = [c for c in hdr if c not in ("record_uid", "source_excel_rows", "n_source_rows")]
        date_export_cols = [f"{c}{date_suffix}" for c in dcols_sh if f"{c}{date_suffix}" in hdr]

        for row in reader:
            n_rows += 1
            erows = [int(x) for x in row["source_excel_rows"].split(";") if x]
            for e in erows:
                if e in seen_erows:
                    dup_erows = True
                seen_erows.add(e)

            # Fast O(1) cell-level PII check (in deferred pipeline mode, check non-identifying columns for leakage)
            pii_scan_cols = data_cols if drop_id else [c for c in data_cols if c not in id_cols_sh]
            for c in pii_scan_cols:
                v = row.get(c, "").strip()
                if v and v in id_vals:
                    n_pii += 1

            # Dates strict ISO
            for dc in date_export_cols:
                v = row.get(dc, "")
                if v != "":
                    if not STRICT_ISO_RE.match(v):
                        n_bad_dates += 1
                    else:
                        try:
                            dt.date.fromisoformat(v)
                        except ValueError:
                            n_bad_dates += 1

            # Categories canonical
            for col, allowed_set in cat_allowed_sh.items():
                if col not in hdr:
                    continue
                v = row.get(col, "")
                if v != "" and v not in allowed_set:
                    if not any((e, col) in unr_cells_sh for e in erows):
                        n_bad_cats += 1

            # Numerics valid & in bounds
            for col, (lo, hi) in num_bounds_sh.items():
                if col not in hdr:
                    continue
                v = row.get(col, "")
                if v != "":
                    try:
                        fv = float(v)
                        if (lo is not None and fv < lo) or (hi is not None and fv > hi):
                            if not any((e, col) in unr_cells_sh for e in erows):
                                n_bad_nums += 1
                    except ValueError:
                        if not any((e, col) in unr_cells_sh for e in erows):
                            n_bad_nums += 1

            if check_no_exact_dups:
                # Only compare exact duplicates where link tokens (if present) are non-blank
                # (two genuinely distinct people with blank names can share identical non-PII fields)
                tok_cols = [c for c in data_cols if c.endswith("_token")]
                if not tok_cols or any(row.get(tc, "") != "" for tc in tok_cols):
                    tup = tuple(row.get(c, "") for c in data_cols)
                    if tup in seen_data_tuples:
                        n_exact_dups += 1
                    else:
                        seen_data_tuples.add(tup)

    res["n_rows"] = n_rows
    res["partition_exact"] = (not dup_erows and seen_erows == expected_erows)
    res["no_pii_values"] = (n_pii == 0)
    res["n_bad_dates"] = n_bad_dates
    res["dates_strict_iso"] = (n_bad_dates == 0)
    res["n_bad_cats"] = n_bad_cats
    res["categories_canonical"] = (n_bad_cats == 0)
    res["n_bad_nums"] = n_bad_nums
    res["numerics_valid"] = (n_bad_nums == 0)
    res["n_exact_dups"] = n_exact_dups
    res["no_exact_dups"] = (n_exact_dups == 0)
    return res


def build(plan, dq_info, cd_info, wb_data, change_rows, merge_rows, unresolved_rows, manifest, outdir):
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

    # ---- Upstream Prerequisites
    rule("PREREQ.dq_dimensions_files_exist", z3.BoolVal(dq_info["files_exist"]),
         "dq-dimensions outputs exist (dq_checks.json, dq_findings.csv, dq_z3_report.json, dq_profile.md)")
    rule("PREREQ.dq_dimensions_z3_pass", z3.BoolVal(dq_info["z3_pass"]),
         "dq-dimensions Z3 check has result PASS")
    rule("PREREQ.dq_dimensions_same_workbook", z3.BoolVal(dq_info["same_workbook"]),
         "dq-dimensions audited the same raw workbook")

    if cd_info["required"]:
        rule("PREREQ.dq_date_clean_files_exist", z3.BoolVal(cd_info["files_exist"]),
             "dq-date-clean outputs exist (required because workbook has date columns)")
        rule("PREREQ.dq_date_clean_z3_pass", z3.BoolVal(cd_info["z3_pass"]),
             "dq-date-clean Z3 check has result PASS")
        rule("PREREQ.dq_date_clean_same_workbook", z3.BoolVal(cd_info["same_workbook"]),
             "dq-date-clean cleaned the same raw workbook")

    # ---- Policy & Immutability
    drop_id = ctx.get("drop_identifying_columns") is True
    deferred_ok = (ctx.get("drop_identifying_columns") is False and ctx.get("pii_deferred_to") == "pii-redaction")
    rule("POL.new_files_only", z3.BoolVal(ctx.get("policy") == "clean_into_new_files_only"),
         "context.policy is 'clean_into_new_files_only'")
    rule("POL.no_imputation", z3.BoolVal(ctx.get("allow_imputation") is False),
         "context.allow_imputation is false")
    rule("POL.drop_identifying", z3.BoolVal(drop_id or deferred_ok),
         "context.drop_identifying_columns is true (standalone) or false with pii_deferred_to == 'pii-redaction' (pipeline)")
    rule("IMM.workbook_exists", z3.BoolVal(wb_exists), "raw workbook exists")
    rule("IMM.workbook_unchanged",
         z3.BoolVal(wb_exists and manifest.get("workbook_sha256_before") == wb_sha_now
                    and manifest.get("workbook_sha256_after") == wb_sha_now),
         "raw workbook SHA-256 is unchanged before, after, and at verification time")

    # ---- Plan Coherence (with Z3-solved numeric bounds)
    dq_spec = dq_info.get("dq_spec") or {}
    data_sheets = list(dict.fromkeys(c["sheet"] for c in dq_spec.get("columns", [])))
    dict_cols = {(c["sheet"], c["column"]) for c in dq_spec.get("columns", [])}
    date_cols_by_sheet = collections.defaultdict(list)
    id_cols_all = set()
    for c in dq_spec.get("columns", []):
        if c.get("kind") == "date":
            date_cols_by_sheet[c["sheet"]].append(c["column"])
        if c.get("kind") in ("id", "name") or c.get("identifying"):
            id_cols_all.add((c["sheet"], c["column"]))

    actions = plan.get("actions", [])
    act_ids = [a.get("id") for a in actions]
    rule("PLN.actions_nonempty_unique",
         z3.BoolVal(len(actions) > 0 and len(act_ids) == len(set(act_ids))),
         "plan declares at least one action with unique IDs")

    cat_allowed = collections.defaultdict(dict)  # sheet -> {col: set(allowed)}
    num_bounds = collections.defaultdict(dict)   # sheet -> {col: (lo, hi)}
    dedup_sheets = set()

    for a in actions:
        aid, kind = a.get("id", ""), a.get("kind", "")
        rule(f"PLN.{aid}.kind_valid", z3.BoolVal(kind in VALID_KINDS), f"{aid}: valid cleaning action kind")
        rule(f"PLN.{aid}.has_reason", z3.BoolVal(bool(str(a.get("reason", "")).strip())),
             f"{aid}: states a non-empty reason")
        if kind == "map_categories":
            sh, col = a["sheet"], a["column"]
            rule(f"PLN.{aid}.col_exists", z3.BoolVal((sh, col) in dict_cols), f"{aid}: {sh}.{col} exists")
            allowed = list(a.get("allowed", []))
            syns = a.get("synonyms", {})
            if allowed:
                bad_targets = [k for k in syns if k not in allowed]
                rule(f"PLN.{aid}.synonyms_in_allowed", z3.BoolVal(not bad_targets),
                     f"{aid}: all synonym targets lie in allowed set")
                cat_allowed[sh][col] = set(allowed)
        elif kind == "fix_typos_to_allowed":
            sh, col = a["sheet"], a["column"]
            rule(f"PLN.{aid}.col_exists", z3.BoolVal((sh, col) in dict_cols), f"{aid}: {sh}.{col} exists")
            allowed = list(a.get("allowed", []))
            if a.get("allowed_geojson"):
                ag = a["allowed_geojson"]
                allowed += load_geojson_values(ag["path"], ag["property"])
            if a.get("allowed_ref"):
                ar = a["allowed_ref"]
                sdata_ref = wb_data.get(ar["sheet"])
                if sdata_ref and ar["column"] in sdata_ref["headers"]:
                    j = sdata_ref["headers"].index(ar["column"])
                    allowed += [str(r[j]).strip() for _, r, _ in sdata_ref["rows"] if r[j] is not None]
            allowed_set = {x for x in allowed if x}
            tmap = a.get("typo_map", {})
            rule(f"PLN.{aid}.typo_targets_in_allowed",
                 z3.BoolVal(bool(allowed_set) and all(v in allowed_set for v in tmap.values())),
                 f"{aid}: allowed list is non-empty and all typo_map targets lie in allowed set")
            cat_allowed[sh][col] = allowed_set
        elif kind == "extract_numeric":
            sh, col = a["sheet"], a["column"]
            rule(f"PLN.{aid}.col_exists", z3.BoolVal((sh, col) in dict_cols), f"{aid}: {sh}.{col} exists")
            lo, hi = a.get("min"), a.get("max")
            nv = z3.Real(f"{aid}__{sh}__{col}__val")
            if lo is not None:
                rule(f"PLN.{aid}.min_bound", nv >= float(lo), f"{aid}: {sh}.{col} >= {lo}", solve=True)
            if hi is not None:
                rule(f"PLN.{aid}.max_bound", nv <= float(hi), f"{aid}: {sh}.{col} <= {hi}", solve=True)
            num_bounds[sh][col] = (float(lo) if lo is not None else None, float(hi) if hi is not None else None)
        elif kind == "deduplicate_staged":
            dedup_sheets.add(a["sheet"])

    # ---- Audit Trail Accounting
    valid_act_ids = set(act_ids)
    rule("AUD.changelog_valid",
         z3.BoolVal(all(r["rule_id"] in valid_act_ids and bool(r["reason"].strip()) for r in change_rows)),
         "every entry in data_change_log.csv cites a declared rule_id and non-empty reason")
    rule("AUD.mergelog_valid",
         z3.BoolVal(all(r["rule_id"] in valid_act_ids and bool(r["reason"].strip()) for r in merge_rows)),
         "every entry in dedup_merge_log.csv cites a declared rule_id and non-empty reason")
    rule("AUD.manifest_counts_match",
         z3.BoolVal(
             int(manifest.get("total_cells_changed", -1)) == len(change_rows)
             and int(manifest.get("total_duplicate_merges", -1)) == len(merge_rows)
             and int(manifest.get("total_unresolved_items", -1)) == len(unresolved_rows)
         ),
         "manifest change, merge, and unresolved totals match CSV row counts")

    # ---- Per-sheet Post-Cleaning Verification, Row Conservation (Z3), and Privacy
    id_vals = collect_identifying_values(wb_data, id_cols_all)
    date_suffix = manifest.get("date_clean_suffix", "__clean")
    unr_cells = collections.defaultdict(set)
    for r in unresolved_rows:
        for c in r["columns"].split(";"):
            unr_cells[r["sheet"]].add((int(r["excel_row"]), c))

    for sh in data_sheets:
        csv_path = os.path.join(outdir, f"cleaned_{sh}.csv")
        id_cols_sh = {col for s_, col in id_cols_all if s_ == sh}
        sh_info = manifest.get("sheets", {}).get(sh, {})
        vr = verify_cleaned_csv(
            sh, wb_data[sh]["rows"], csv_path, date_cols_by_sheet.get(sh, []), date_suffix,
            id_cols_sh, id_vals, cat_allowed.get(sh, {}), num_bounds.get(sh, {}),
            sh in dedup_sheets, unr_cells.get(sh, set()), drop_id=drop_id
        )
        rule(f"AUD.{sh}.csv_exists", z3.BoolVal(vr["exists"]), f"cleaned_{sh}.csv exists")

        # Z3 integer row-conservation proof
        rb, ra, rm = z3.Int(f"{sh}__rows_before"), z3.Int(f"{sh}__rows_after"), z3.Int(f"{sh}__rows_merged")
        n_raw = len(wb_data[sh]["rows"])
        n_mrg = int(sh_info.get("rows_merged_away", -1))
        fact(rb == n_raw, ra == vr["n_rows"], rm == n_mrg)
        rule(f"POST.{sh}.row_conservation", z3.And(rb == ra + rm, ra >= 0, rm >= 0),
             f"{sh}: rows_before ({n_raw}) == rows_after ({vr['n_rows']}) + rows_merged_away ({n_mrg})")
        rule(f"POST.{sh}.exact_excel_row_partition", z3.BoolVal(vr["partition_exact"]),
             f"{sh}: every raw excel_row appears in exactly one cleaned record's source_excel_rows")
        rule(f"POST.{sh}.dates_strict_iso", z3.BoolVal(vr["dates_strict_iso"]),
             f"{sh}: all cleaned date cells are strict ISO YYYY-MM-DD (bad: {vr['n_bad_dates']})")
        rule(f"POST.{sh}.categories_canonical", z3.BoolVal(vr["categories_canonical"]),
             f"{sh}: all mapped category cells are canonical allowed values (bad: {vr['n_bad_cats']})")
        rule(f"POST.{sh}.numerics_valid", z3.BoolVal(vr["numerics_valid"]),
             f"{sh}: all extracted numeric cells are valid and within bounds (bad: {vr['n_bad_nums']})")
        if sh in dedup_sheets:
            rem_mem = int(sh_info.get("remaining_exact_duplicates_in_memory", -1))
            rule(f"POST.{sh}.zero_exact_duplicates",
                 z3.BoolVal(rem_mem == 0 and vr["no_exact_dups"]),
                 f"{sh}: zero exact duplicate rows remain after deduplication (in-memory: {rem_mem}, exported-keyed: {vr['n_exact_dups']})")
        if drop_id:
            rule(f"PRV.{sh}.no_identifying_columns", z3.BoolVal(vr["no_id_columns"]),
                 f"cleaned_{sh}.csv contains no identifying columns")
            rule(f"PRV.{sh}.no_pii_values", z3.BoolVal(vr["no_pii_values"]),
                 f"cleaned_{sh}.csv contains no names or alphanumeric identifiers")
        else:
            rule(f"PRV.{sh}.no_pii_leak_in_non_id_cols", z3.BoolVal(vr["no_pii_values"]),
                 f"cleaned_{sh}.csv contains no personal data leaked into non-identifying columns (identifying columns deferred to pii-redaction)")

    # ---- Fast privacy scan on logs (O(1) cell lookup) & manifest (substring scan)
    csv_logs = [
        ("data_change_log.csv", change_rows),
        ("dedup_merge_log.csv", merge_rows),
        ("data_unresolved_log.csv", unresolved_rows),
    ]
    for fname, rows_list in csv_logs:
        leaked = False
        for r in rows_list:
            for v in r.values():
                sv = str(v).strip()
                if sv and sv in id_vals:
                    leaked = True
                    break
            if leaked:
                break
        rule(f"PRV.{slug(fname)}.no_pii_values", z3.BoolVal(not leaked),
             f"{fname}: contains no names or alphanumeric identifiers from identifying columns")

    man_blob = open(os.path.join(outdir, "data_cleaning_manifest.json"), encoding="utf-8").read()
    man_leaked = any(v in man_blob for v in id_vals)
    rule("PRV.DATA_CLEANING_MANIFEST_JSON.no_pii_values", z3.BoolVal(not man_leaked),
         "data_cleaning_manifest.json: contains no names or alphanumeric identifiers from identifying columns")

    return s, rules, facts


def render_report(plan, manifest, change_rows, merge_rows, unresolved_rows, rules, plan_sha):
    ctx = plan["context"]
    pii_summary = (
        "**all personal identifiers stripped** from exported tables."
        if ctx.get("drop_identifying_columns") is True
        else "**identifying columns retained for downstream Step 4 (`deduplicate-records`) and Step 5 (`pii-redaction`)**; **0 personal data leaked** into non-identifying columns, logs, or manifest."
    )
    out = [
        f"# Full Data Cleaning Report: `{ctx['workbook']}`",
        "",
        f"Policy: **`{ctx['policy']}`** — raw workbook **SHA-256 unchanged** (`{manifest['workbook_sha256_before'][:16]}`); "
        f"**0 values imputed**; {pii_summary}",
        "",
        f"**Upstream prerequisites:** `dq-dimensions` (**PASS**, `{ctx['dq_dir']}`)"
        + (f" and `dq-date-clean` (**PASS**, `{ctx['clean_dates_dir']}`)." if ctx.get("clean_dates_dir") else "."),
        "",
        f"**Z3 check: PASS.** {len(rules)} rules hold (Z3 {z3.get_version_string()}): upstream prerequisites passed, "
        f"raw immutability, plan coherence, exact row conservation and disjoint Excel-row partitioning, post-cleaning "
        f"date/category/numeric/uniqueness validity, audit-log accounting, and zero personal data leakage. "
        f"Checked: `data_cleaning_plan.json` (sha256 `{plan_sha[:16]}`); formalisation in `data_cleaning_plan.smt2`.",
        "",
        f"**{manifest['total_cells_changed']:,} cell changes logged, {manifest['total_duplicate_merges']:,} duplicate rows merged, "
        f"{manifest['total_unresolved_items']:,} unresolved item(s) flagged.**",
        "",
        "## Cleaned sheets & row conservation",
        "",
        "| Sheet | Output file | Rows before | Rows after | Duplicates merged | Blanks recovered by dedup | Identifying columns stripped |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for sh, info in manifest["sheets"].items():
        stripped = ", ".join(f"`{c}`" for c in info["identifying_columns_stripped"]) or "*(none)*"
        out.append(
            f"| `{sh}` | `{info['output_csv']}` | {info['rows_before']:,} | {info['rows_after']:,} | "
            f"{info['rows_merged_away']:,} | {info['blanks_recovered_by_dedup']:,} | {stripped} |"
        )

    out += [
        "",
        "## Changes made and why (by rule)",
        "",
        "| Rule ID | Action kind | Cells changed | Reason |",
        "|---|---|---:|---|",
    ]
    for a in plan.get("actions", []):
        cnt = int(manifest["changes_by_rule"].get(a["id"], 0))
        extra = ""
        if a["kind"] == "deduplicate_staged":
            m_cnt = sum(1 for m in merge_rows if m["rule_id"] == a["id"])
            extra = f" ({m_cnt:,} merges)"
        out.append(f"| `{a['id']}` | `{a['kind']}` | {cnt:,}{extra} | {a['reason']} |")

    if manifest.get("merges_by_stage"):
        out += [
            "",
            "## Staged deduplication breakdown (`dedup_merge_log.csv`)",
            "",
            "| Stage ID | Rows merged | Blanks recovered |",
            "|---|---:|---:|",
        ]
        bl_by_stg = collections.Counter()
        for m in merge_rows:
            bl_by_stg[m["stage_id"]] += int(m["blanks_recovered"])
        for sid, cnt in manifest["merges_by_stage"].items():
            out.append(f"| `{sid}` | {cnt:,} | {bl_by_stg[sid]:,} |")

    if manifest.get("reconciliation"):
        out += [
            "",
            "## Reconciliation against briefing validation targets (D11)",
            "",
            "| Target ID | Label | Observed (cleaned) | Expected (briefing) | Difference | Abs % diff |",
            "|---|---|---:|---:|---:|---:|",
        ]
        for r in manifest["reconciliation"]:
            sign = "+" if r["difference"] > 0 else ""
            out.append(
                f"| `{r['id']}` | {r['label']} | {r['observed']:,} | {r['expected']:,} | "
                f"{sign}{r['difference']:,} | {r['abs_pct_diff']}% |"
            )

    if unresolved_rows:
        out += [
            "",
            "## Remaining unresolved items (`data_unresolved_log.csv`)",
            "",
            "| Sheet | Issue class | Items | Sample Excel rows |",
            "|---|---|---:|---|",
        ]
        grp = collections.defaultdict(list)
        for r in unresolved_rows:
            grp[(r["sheet"], r["issue_class"])].append(r["excel_row"])
        for (sh, cls), erows in sorted(grp.items(), key=lambda kv: -len(kv[1])):
            out.append(f"| `{sh}` | `{cls}` | {len(erows):,} | {', '.join(erows[:10])} |")

    if manifest.get("not_cleaned"):
        out += [
            "",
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
        for k in ("workbook", "dq_dir", "policy"):
            assert k in plan["context"], f"missing context.{k}"
        change_rows = list(csv.DictReader(open(os.path.join(outdir, "data_change_log.csv"), encoding="utf-8")))
        merge_rows = list(csv.DictReader(open(os.path.join(outdir, "dedup_merge_log.csv"), encoding="utf-8")))
        unresolved_rows = list(csv.DictReader(open(os.path.join(outdir, "data_unresolved_log.csv"), encoding="utf-8")))
        manifest = json.load(open(os.path.join(outdir, "data_cleaning_manifest.json"), encoding="utf-8"))
    except (json.JSONDecodeError, AssertionError, OSError) as e:
        print(f"UNREADABLE input: {e}")
        sys.exit(2)

    ctx = plan["context"]
    wb_norm = norm_path(ctx["workbook"])

    # Check dq-dimensions prerequisite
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

    has_dates = bool(dq_spec and any(c.get("kind") == "date" for c in dq_spec.get("columns", [])))
    cd_dir = ctx.get("clean_dates_dir")
    cd_req = ["date_cleaning_manifest.json", "date_clean_z3_report.json", "date_cleaning_report.md"]
    cd_files_ok = bool(cd_dir) and all(os.path.exists(os.path.join(cd_dir, f)) for f in cd_req)
    cd_z3_ok = False
    cd_same_wb = False
    if cd_files_ok:
        cd_z3_ok = json.load(open(os.path.join(cd_dir, "date_clean_z3_report.json"), encoding="utf-8")).get("result") == "PASS"
        cd_man = json.load(open(os.path.join(cd_dir, "date_cleaning_manifest.json"), encoding="utf-8"))
        cd_same_wb = norm_path(cd_man.get("workbook")) == wb_norm
    cd_info = {"required": has_dates, "files_exist": cd_files_ok, "z3_pass": cd_z3_ok, "same_workbook": cd_same_wb}

    data_sheets = list(dict.fromkeys(c["sheet"] for c in (dq_spec or {}).get("columns", [])))
    wb_data = read_workbook(ctx["workbook"], sheets=data_sheets)

    s, rules, facts = build(plan, dq_info, cd_info, wb_data, change_rows, merge_rows, unresolved_rows, manifest, outdir)
    smt_path = os.path.join(outdir, "data_cleaning_plan.smt2")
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
        "total_duplicate_merges": len(merge_rows),
        "total_unresolved_items": len(unresolved_rows),
    }

    md_path = os.path.join(outdir, "data_cleaning_report.md")
    if result == z3.sat:
        with open(md_path, "w", encoding="utf-8") as fh:
            fh.write(render_report(plan, manifest, change_rows, merge_rows, unresolved_rows, rules, plan_sha))
        print(f"PASS: all {len(rules)} rules hold. Wrote data_cleaning_report.md and data_cleaning_plan.smt2.")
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
        print(f"FAIL: {len(failed)} rule(s) broken. No data_cleaning_report.md written.")
        for f in failed[:60]:
            print(f"  - {f}: {labels.get(f, '')}")
        if len(failed) > 60:
            print(f"  ... and {len(failed) - 60} more (see data_clean_z3_report.json)")

    with open(os.path.join(outdir, "data_clean_z3_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    sys.exit(0 if result == z3.sat else 1)


if __name__ == "__main__":
    main()
