#!/usr/bin/env python3
"""Check a data-quality check list and its findings with the Z3 solver.

Usage (from the project root):
    python .agents/skills/dq-dimensions/scripts/check_dq.py \
        --checks outputs/02_quality/dq_checks.json \
        --findings outputs/02_quality/dq_findings.csv \
        [--custom outputs/02_quality/dq_custom.R]

What it checks
  Coverage     every column is checked on every dimension that applies to its
               kind, and every sheet on every sheet-level dimension, or the gap
               is marked not applicable with a reason.
  Required     every date column has a spike check, every id and name column a
               typo check, every sheet of people a staged near-duplicate check,
               or a not-applicable reason; their parameters are sensible.
  Consistency  the rules do not contradict each other: number ranges overlap,
               allowed-value lists for one column share a value, no allowed date
               lies after the extract, and the date ranges and date orders of
               each sheet can all hold for one record at once (Z3 solves this).
  Findings     every check has exactly one finding, status agrees with the
               count, and no finding shows a value from a column that
               identifies people.

PASS -> writes dq_profile.md (and always dq_checks.smt2, dq_z3_report.json).
FAIL -> lists every broken rule; any old dq_profile.md is removed.
Exit code: 0 pass, 1 rules broken, 2 input unreadable.
Requires: python -m pip install z3-solver openpyxl
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import sys

try:
    import z3
except ImportError:
    sys.exit("z3-solver is not installed: run  python -m pip install z3-solver openpyxl")

DIMS = {"D01": "Structure", "D02": "Representation", "D03": "Validity", "D04": "Completeness",
        "D05": "Dependent completeness", "D06": "Uniqueness", "D07": "Within-record consistency",
        "D08": "Cross-sheet consistency", "D09": "Plausibility", "D10": "Timeliness and truncation",
        "D11": "Agreement with the briefing", "D12": "Personal data"}
COLUMN_DIMS = {  # column-level dimension -> kinds it applies to (references/dimensions.md)
    "D02": {"id", "name", "category", "number", "count", "date", "coordinate"},
    "D03": {"category", "number", "count", "share", "date", "flag", "coordinate"},
    "D04": {"id", "name", "category", "number", "count", "share", "date", "flag", "coordinate", "text"},
    "D09": {"number", "count", "share", "date"},
    "D12": {"id", "name"},
}
SHEET_DIMS = ["D01", "D05", "D06", "D07", "D08", "D10"]
# Specific checks every relevant column must have (or a not-applicable entry with
# "requirement": <name> and a reason). Column found through the helper's arguments.
REQUIRED = {
    "spike": ({"date"}, {"dq_spike"},
              "is checked for days with far more records than the days around them (dq_spike)"),
    "typo": ({"id", "name"}, {"dq_dup_disagree", "dq_near_miss"},
             "is checked for typing errors (dq_dup_disagree within duplicates, or dq_near_miss against a reference)"),
}
# helper -> arguments that name columns of the check's sheet
COLUMN_ARGS = {"dq_near_dup": ["blocks", "name", "key", "numeric", "ignore"],
               "dq_dup_disagree": ["blocks", "name", "key", "numeric", "ignore", "column"],
               "dq_dup_key": ["key"]}
DUP_ARGS = ["blocks", "name", "key", "min_shared", "threshold", "synonyms", "numeric", "ignore", "max_block"]
KINDS = set().union(*COLUMN_DIMS.values())
VALUE_FREE_NOTE = "values not shown"
SEV = {"high": 0, "medium": 1, "low": 2}


def norm(s):
    return re.sub(r"[\W_]+", "", str(s).lower())


def day(s):
    return dt.date.fromisoformat(str(s)).toordinal()


def read_dictionary(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True)
    pairs = [(str(r[0]).strip(), str(r[1]).strip())
             for r in wb["data_dictionary"].iter_rows(min_row=2, values_only=True) if r[0] and r[1]]
    return wb, pairs


def identifying_values(wb, cols):
    vals = set()
    for sheet, col in cols:
        ws = wb[sheet]
        hdr = [c for c in next(ws.iter_rows(max_row=1, values_only=True))]
        if col not in hdr:
            continue
        j = hdr.index(col)
        for r in ws.iter_rows(min_row=2, values_only=True):
            v = r[j]
            if v is not None and len(str(v).strip()) >= 4:
                vals.add(str(v).strip())
    return vals


def expand(ck, dict_cols):
    """The finding ids and columns a check produces (for_each runs once per column)."""
    fe = ck.get("for_each")
    if fe is None:
        return [(ck["id"], [c for c in ck.get("columns", []) if (ck["sheet"], c) in dict_cols])]
    cols = [c for s, c in dict_cols if s == ck["sheet"]] if fe == "all" else list(fe)
    return [(f"{ck['id']}:{c}", [c]) for c in cols]


def arg_cols(args):
    """Every {"col": X} / {"cols": [...]} named in a check's arguments."""
    out = []
    if isinstance(args, dict):
        for k, v in args.items():
            if k == "col" and isinstance(v, str):
                out.append(v)
            elif k == "cols" and isinstance(v, list):
                out += v
            elif k not in ("ref", "sheet_col", "geojson", "count_where", "count_distinct", "sum"):
                out += arg_cols(v)
    elif isinstance(args, list):
        for v in args:
            out += arg_cols(v)
    return out


def other_refs(args):
    """(sheet, column) pairs a check reads from other sheets."""
    out = []
    if isinstance(args, dict):
        for k, v in args.items():
            if k in ("ref", "sheet_col") and isinstance(v, dict) and "sheet" in v:
                out.append((v["sheet"], v["column"]))
            elif k in ("count_where", "count_distinct", "sum") and isinstance(v, dict) and "sheet" in v:
                out.append((v["sheet"], v["column"]))
            else:
                out += other_refs(v)
    elif isinstance(args, list):
        for v in args:
            out += other_refs(v)
    return out


def check_column(ck):
    """The column of its own sheet a single-column check is about, or None."""
    a = ck.get("args") or {}
    if ck.get("helper") == "dq_dup_disagree":
        return a.get("column")
    x = a.get("x")
    return x.get("col") if isinstance(x, dict) else None


def build(spec, findings, dict_pairs, helpers, custom_fns, id_vals):
    s = z3.Solver()
    s.set(unsat_core=True)
    rules, facts = [], []

    def fact(*e):
        s.add(*e)
        facts.extend(e)

    def rule(label, expr, text, solve=False):
        # solve=True: the rule has free variables (an ideal value or date) that Z3 must find;
        # such rules can only fail together, so they are reported through the unsat core.
        s.assert_and_track(expr, z3.Bool(label))
        rules.append((label, expr, text, solve))

    ctx = spec["context"]
    dict_cols = set(dict_pairs)
    cols = spec.get("columns", [])
    kind = {(c["sheet"], c["column"]): c.get("kind") for c in cols}
    sheets = sorted({sh for sh, _ in dict_pairs})
    checks = spec.get("checks", [])
    na = spec.get("not_applicable", [])

    # ---- context
    data_end, study_start = z3.Int("data_end"), z3.Int("study_start")
    fact(data_end == day(ctx["data_end"]), study_start == day(ctx["study_start"]))
    rule("CTX.study_start_before_data_end", study_start <= data_end, "study_start is on or before data_end")
    rule("CTX.workbook_exists", z3.BoolVal(os.path.exists(ctx["workbook"])), "context.workbook exists")

    # ---- columns: one kind for every dictionary column, nothing else
    listed = [(c["sheet"], c["column"]) for c in cols]
    rule("COL.every_dictionary_column_has_a_kind", z3.BoolVal(dict_cols <= set(listed)),
         "every column in the data dictionary is listed in columns with a kind")
    rule("COL.only_dictionary_columns", z3.BoolVal(set(listed) <= dict_cols),
         "columns lists only columns that are in the data dictionary")
    rule("COL.listed_once", z3.BoolVal(len(listed) == len(set(listed))), "each column is listed once")
    for (sh, c), k in kind.items():
        rule(f"COL.{sh}.{c}.kind_valid", z3.BoolVal(k in KINDS), f"{sh}.{c}: kind is one of {sorted(KINDS)}")

    # ---- checks: well formed
    ids = [c["id"] for c in checks]
    rule("CHK.ids_unique", z3.BoolVal(len(ids) == len(set(ids)) and ids), "check ids are unique, at least one check")
    for ck in checks:
        cid, sh = ck["id"], ck.get("sheet")
        rule(f"{cid}.dimension_valid", z3.BoolVal(ck.get("dimension") in DIMS), f"{cid}: dimension is D01 to D12")
        rule(f"{cid}.sheet_exists", z3.BoolVal(sh in sheets), f"{cid}: sheet is in the data dictionary")
        h = ck.get("helper")
        ok = h in helpers or (h == "custom" and ck.get("function") in custom_fns)
        rule(f"{cid}.helper_exists", z3.BoolVal(ok),
             f"{cid}: helper is defined in dq_helpers.R, or is a custom function defined in the custom file")
        rule(f"{cid}.rule_and_severity", z3.BoolVal(bool(str(ck.get("rule", "")).strip()) and ck.get("severity") in SEV),
             f"{cid}: has a rule in words and a severity (high, medium, low)")
        refs = [c for c in arg_cols(ck.get("args", {})) if c != "$column"]
        fe = ck.get("for_each")
        if isinstance(fe, list):
            refs += fe
        for an in COLUMN_ARGS.get(h, []):
            v = (ck.get("args") or {}).get(an)
            for item in (v if isinstance(v, list) else [v]):
                refs += [x for x in (item if isinstance(item, list) else [item]) if isinstance(x, str)]
        bad = [c for c in refs if (sh, c) not in dict_cols]
        other = [r_ for r_ in other_refs(ck.get("args", {})) if r_ not in dict_cols]
        rule(f"{cid}.references_exist", z3.BoolVal(not other),
             f"{cid}: every column it reads on another sheet exists" +
             (f" (not found: {', '.join(a + '.' + b for a, b in other)})" if other else ""))
        rule(f"{cid}.columns_exist", z3.BoolVal(not bad),
             f"{cid}: every column it reads is in its sheet" + (f" (not found: {', '.join(bad)})" if bad else ""))

    # ---- coverage
    covered = set()
    for ck in checks:
        for _, cs in expand(ck, dict_cols):
            for c in cs:
                covered.add((ck.get("dimension"), ck["sheet"], c))
    na_set = {(n.get("dimension"), n.get("sheet"), n.get("column")) for n in na if str(n.get("reason", "")).strip()}
    for (sh, c), k in kind.items():
        for d, kinds in COLUMN_DIMS.items():
            if k in kinds:
                rule(f"COV.{d}.{sh}.{c}", z3.BoolVal((d, sh, c) in covered or (d, sh, c) in na_set),
                     f"{sh}.{c} ({k}) is checked for {DIMS[d]} ({d}) or marked not applicable with a reason")
    for sh in sheets:
        for d in SHEET_DIMS:
            have = any(ck.get("dimension") == d and ck["sheet"] == sh for ck in checks)
            rule(f"COV.{d}.{sh}", z3.BoolVal(have or (d, sh, None) in na_set),
                 f"sheet {sh} is checked for {DIMS[d]} ({d}) or marked not applicable with a reason")
    rule("COV.D11", z3.BoolVal(any(ck.get("dimension") == "D11" for ck in checks) or ("D11", "*", None) in na_set),
         "the data is compared with the briefing (D11), or that is marked not applicable")

    # ---- required checks: spikes in dates, typos in names and ids, staged duplicates
    na_req = {(n.get("requirement"), n.get("sheet"), n.get("column"))
              for n in na if n.get("requirement") and str(n.get("reason", "")).strip()}
    have_req = set()
    for ck in checks:
        for req, (_, helpers_, _) in REQUIRED.items():
            if ck.get("helper") in helpers_:
                col = check_column(ck)
                cols_ = [c for _, cs in expand(ck, dict_cols) for c in cs] if col == "$column" else [col]
                have_req |= {(req, ck["sheet"], c) for c in cols_ if c}
    for (sh, c), k in kind.items():
        for req, (kinds, _, text) in REQUIRED.items():
            if k in kinds:
                rule(f"REQ.{req}.{sh}.{c}", z3.BoolVal((req, sh, c) in have_req or (req, sh, c) in na_req),
                     f"{sh}.{c} ({k}) {text}, or this is marked not applicable with a reason")
    record_sheets = sorted({sh for (sh, _), k in kind.items() if k in ("id", "name")})
    for sh in record_sheets:
        staged = [ck for ck in checks if ck["sheet"] == sh and ck.get("helper") == "dq_near_dup"
                  and len((ck.get("args") or {}).get("blocks") or []) >= 2]
        rule(f"REQ.staged_duplicates.{sh}",
             z3.BoolVal(bool(staged) or ("staged_duplicates", sh, None) in na_req),
             f"sheet {sh} holds people, so it has a staged near-duplicate check (dq_near_dup with two or more "
             f"blocks), or this is marked not applicable with a reason")
    # ---- parameters of the new checks are sensible (Z3 checks each bound)
    for ck in checks:
        a, cid, h = ck.get("args") or {}, ck["id"], ck.get("helper")
        if h in ("dq_near_dup", "dq_dup_disagree"):
            thr, ms = z3.Real(f"{cid}__threshold"), z3.Int(f"{cid}__min_shared")
            fact(thr == z3.RealVal(str(a.get("threshold", 0.8))), ms == int(a.get("min_shared", 6)))
            n_cmp = len([c for s_, c in dict_pairs if s_ == ck["sheet"]]) - len(a.get("ignore") or [])
            rule(f"{cid}.threshold_in_0_1", z3.And(thr > 0, thr <= 1), f"{cid}: name similarity threshold is in (0, 1]")
            rule(f"{cid}.min_shared_sensible", z3.And(ms >= 3, ms <= n_cmp),
                 f"{cid}: min_shared is at least 3 and at most the {n_cmp} columns compared")
        if h == "dq_dup_disagree":
            same = [o for o in checks if o.get("helper") == "dq_near_dup" and o["sheet"] == ck["sheet"]
                    and all((o.get("args") or {}).get(k) == a.get(k) for k in DUP_ARGS)]
            rule(f"{cid}.same_groups_as_a_duplicate_check", z3.BoolVal(bool(same)),
                 f"{cid}: uses exactly the arguments of a dq_near_dup check on the same sheet, so it looks inside "
                 f"the duplicate groups that check reports")
        if h == "dq_spike":
            hw, zz, mr = z3.Int(f"{cid}__half_window"), z3.Real(f"{cid}__z"), z3.Real(f"{cid}__min_ratio")
            fact(hw == int(a.get("half_window", 3)), zz == z3.RealVal(str(a.get("z", 4))),
                 mr == z3.RealVal(str(a.get("min_ratio", 0.25))))
            rule(f"{cid}.spike_parameters", z3.And(hw >= 2, zz > 0, mr >= 0),
                 f"{cid}: half_window >= 2 days, z > 0, min_ratio >= 0")
        if h == "dq_near_miss":
            md = z3.Int(f"{cid}__max_dist")
            fact(md == int(a.get("max_dist", 1)))
            rule(f"{cid}.max_dist_1_or_2", z3.And(md >= 1, md <= 2),
                 f"{cid}: max_dist is 1 or 2 edits (more would match different people)")

    # ---- consistency: ranges, allowed values, dates (Z3 solves these)
    num_var = {}
    for ck in checks:
        if ck.get("helper") != "dq_range":
            continue
        a = ck.get("args", {})
        col = (a.get("x") or {}).get("col")
        if col in (None, "$column"):
            continue
        v = num_var.setdefault((ck["sheet"], col), z3.Real(f"{ck['sheet']}__{col}__value"))
        lo, hi = a.get("min"), a.get("max")
        if lo is not None:
            rule(f"{ck['id']}.range_min", v >= lo, f"{ck['id']}: {ck['sheet']}.{col} >= {lo}", True)
        if hi is not None:
            rule(f"{ck['id']}.range_max", v <= hi, f"{ck['id']}: {ck['sheet']}.{col} <= {hi}", True)
    allowed = {}
    for ck in checks:
        if ck.get("helper") == "dq_not_in" and isinstance((ck.get("args") or {}).get("allowed"), list):
            col = ((ck["args"].get("x") or {}).get("col"))
            allowed.setdefault((ck["sheet"], col), []).append((ck["id"], {norm(x) for x in ck["args"]["allowed"]}))
    for (sh, col), lst in allowed.items():
        inter = set.intersection(*[v for _, v in lst])
        rule(f"ALW.{sh}.{col}", z3.BoolVal(bool(inter)),
             f"{sh}.{col}: the allowed-value lists of {', '.join(i for i, _ in lst)} share at least one value")
    dvar = {}

    def dv(sheet, col):
        return dvar.setdefault((sheet, col), z3.Int(f"{sheet}__{col}__date"))
    for ck in checks:
        a = ck.get("args", {})
        if ck.get("helper") == "dq_date_range":
            col = (a.get("x") or {}).get("col")
            cols_ = [c for s_, c in dict_pairs if s_ == ck["sheet"] and kind.get((s_, c)) == "date"] \
                if col == "$column" and ck.get("for_each") == "all" else \
                (list(ck["for_each"]) if col == "$column" else [col])
            try:
                lo, hi = day(a["min"]), day(a["max"])
            except (KeyError, ValueError):
                rule(f"{ck['id']}.dates_iso", z3.BoolVal(False), f"{ck['id']}: min and max are ISO dates")
                continue
            rule(f"{ck['id']}.max_not_after_extract", z3.IntVal(hi) <= data_end,
                 f"{ck['id']}: no allowed date lies after data_end")
            for c in cols_:
                rule(f"{ck['id']}.{c}.in_range", z3.And(dv(ck["sheet"], c) >= lo, dv(ck["sheet"], c) <= hi),
                     f"{ck['id']}: {ck['sheet']}.{c} between {a['min']} and {a['max']}", True)
        if ck.get("helper") == "dq_date_order":
            e, l_ = (a.get("earlier") or {}).get("col"), (a.get("later") or {}).get("col")
            if e and l_:
                rule(f"{ck['id']}.order", dv(ck["sheet"], e) <= dv(ck["sheet"], l_),
                     f"{ck['id']}: {ck['sheet']}.{e} on or before {l_}", True)
        if ck.get("helper") == "dq_delay":
            rule(f"{ck['id']}.max_days_nonnegative", z3.BoolVal((a.get("max_days", 0) or 0) >= 0),
                 f"{ck['id']}: max_days is 0 or more")

    # ---- findings
    fids = [f["check_id"] for f in findings]
    expected = [fid for ck in checks for fid, _ in expand(ck, dict_cols)]
    missing = sorted(set(expected) - set(fids))
    extra = sorted(set(fids) - set(expected))
    rule("FND.every_check_has_a_finding", z3.BoolVal(not missing),
         "every check has a finding" + (f" (missing: {', '.join(missing[:8])})" if missing else ""))
    rule("FND.no_finding_without_check", z3.BoolVal(not extra),
         "every finding belongs to a check" + (f" (unknown: {', '.join(extra[:8])})" if extra else ""))
    rule("FND.one_finding_per_check", z3.BoolVal(len(fids) == len(set(fids))), "no check has two findings")
    count_like = {ck["id"] for ck in checks if ck.get("helper") in ("dq_total", "dq_structure", "custom", "dq_spike")}
    id_cols = {(sh, c) for (sh, c), k in kind.items() if k in ("id", "name")} | \
              {(c["sheet"], c["column"]) for c in cols if c.get("identifying")}
    for f in findings:
        fid = f["check_id"]
        n, nc = int(f["n_affected"]), int(f["n_checked"] or 0)
        rule(f"FND.{fid}.status_matches_count", z3.BoolVal((f["status"] == "present") == (n > 0)),
             f"{fid}: status is present exactly when n_affected > 0")
        if fid.split(":")[0] not in count_like:
            rule(f"FND.{fid}.count_within_rows", z3.BoolVal(0 <= n <= nc), f"{fid}: 0 <= n_affected <= n_checked")
        touches_id = any((f["sheet"], c) in id_cols for c in f["columns"].split(";"))
        leaked = touches_id and VALUE_FREE_NOTE not in f["examples"] and \
            any(v in f["examples"] for v in id_vals)
        rule(f"FND.{fid}.no_identifying_values", z3.BoolVal(not leaked),
             f"{fid}: shows no value from a column that identifies people")
    return s, rules, facts


def render(spec, findings, rules, ck_hash, args):
    dims_of = {ck["id"]: ck for ck in spec["checks"]}
    kind = {(c["sheet"], c["column"]): c["kind"] for c in spec["columns"]}
    na = {(n.get("dimension") or n.get("requirement"), n["sheet"], n.get("column")): n["reason"]
          for n in spec.get("not_applicable", [])}
    base = lambda fid: dims_of[fid.split(":")[0]]
    ctx = spec["context"]
    pres = [f for f in findings if f["status"] == "present"]
    out = [f"# Data-quality profile: `{ctx['workbook']}`", "",
           f"Data up to {ctx['data_end']}; study period from {ctx['study_start']}. "
           f"Nothing in the data has been changed.", "",
           f"**Z3 check: PASS.** {len(rules)} rules hold (Z3 {z3.get_version_string()}): every column is checked on "
           f"every dimension that applies to it or marked not applicable; dates are checked for spikes, names and ids "
           f"for typos, and sheets of people for staged duplicates, or marked not applicable; the rules do not "
           f"contradict each other; "
           f"and no finding shows identifying values. Checked: `dq_checks.json` (sha256 `{ck_hash[:16]}`); "
           f"formalisation in `dq_checks.smt2`.", "",
           f"**{len(findings)} checks, {len(pres)} problems present.**", "",
           "## By dimension", "", "| Dimension | Checks | Present | Absent | Not applicable |", "|---|---|---|---|---|"]
    for d, name in DIMS.items():
        fs = [f for f in findings if f["dimension"] == d]
        nna = sum(1 for k in na if k[0] == d)
        out.append(f"| {d} {name} | {len(fs)} | {sum(f['status'] == 'present' for f in fs)} | "
                   f"{sum(f['status'] == 'absent' for f in fs)} | {nna} |")
    out += ["", "## Columns against dimensions", "",
            "Rows affected per column. `0` checked and clean; `n/a` marked not applicable; `·` does not apply "
            "to this kind of column.", ""]
    cell = {}
    for f in findings:
        for c in f["columns"].split(";"):
            key = (f["dimension"], f["sheet"], c)
            cell[key] = cell.get(key, 0) + int(f["n_affected"])
    for sh in dict.fromkeys(c["sheet"] for c in spec["columns"]):
        out += [f"**{sh}**", "", "| Column | Kind | " + " | ".join(f"{d} {DIMS[d]}" for d in COLUMN_DIMS) + " |",
                "|---|---|" + "---|" * len(COLUMN_DIMS)]
        for c in [c for c in spec["columns"] if c["sheet"] == sh]:
            row = []
            for d, kinds in COLUMN_DIMS.items():
                if c["kind"] not in kinds:
                    row.append("·")
                elif (d, sh, c["column"]) in cell:
                    v = cell[(d, sh, c["column"])]
                    row.append(f"**{v:,}**" if v else "0")
                else:
                    row.append("n/a")
            out.append(f"| {c['column']} | {c['kind']} | " + " | ".join(row) + " |")
        out.append("")
    out += ["## Sheets against sheet-level dimensions", "",
            "| Sheet | " + " | ".join(f"{d} {DIMS[d]}" for d in SHEET_DIMS + ['D11']) + " |",
            "|---|" + "---|" * (len(SHEET_DIMS) + 1)]
    for sh in dict.fromkeys(c["sheet"] for c in spec["columns"]):
        row = []
        for d in SHEET_DIMS + ["D11"]:
            fs = [f for f in findings if f["dimension"] == d and f["sheet"] == sh]
            if not fs:
                row.append("n/a" if (d, sh, None) in na else "·")
            else:
                p = sum(f["status"] == "present" for f in fs)
                row.append(f"**{p} of {len(fs)}**" if p else f"0 of {len(fs)}")
        out.append(f"| {sh} | " + " | ".join(row) + " |")
    out += ["", "Cells give how many of the sheet's checks found a problem.", "", "## Problems found", ""]
    pres.sort(key=lambda f: (SEV.get(base(f["check_id"]).get("severity"), 3), f["dimension"], -float(f["pct"] or 0)))
    for f in pres:
        ck = base(f["check_id"])
        out += [f"### {f['check_id']}: {ck['rule']}", "",
                f"{f['dimension']} {DIMS[f['dimension']]} · `{f['sheet']}` · {f['columns'] or 'whole sheet'} · "
                f"severity {ck['severity']}", "",
                f"**{int(f['n_affected']):,}** of {int(f['n_checked'] or 0):,}"
                + (f" ({f['pct']}%)" if f["pct"] not in ("", None) else "") + ".", ""]
        if f["examples"]:
            out += [f"{f['examples']}", ""]
        if f["excel_rows"]:
            out += [f"Excel rows, first few: {f['excel_rows'].replace(';', ', ')}", ""]
    qs = [(f["check_id"], base(f["check_id"])["question"]) for f in pres if base(f["check_id"]).get("question")]
    if qs:
        out += ["## Questions to settle before cleaning", ""] + [f"- **{i}.** {q}" for i, q in dict(qs).items()] + [""]
    out += ["## Not applicable", "", "| Dimension | Sheet | Column | Reason |", "|---|---|---|---|"]
    out += [f"| {d} | {s_} | {c or '(sheet)'} | {r} |" for (d, s_, c), r in na.items()]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--checks", required=True)
    ap.add_argument("--findings", required=True)
    ap.add_argument("--custom", default=None)
    ap.add_argument("--outdir", default=None)
    args = ap.parse_args()
    outdir = args.outdir or os.path.dirname(os.path.abspath(args.checks))
    raw = open(args.checks, "rb").read()
    ck_hash = hashlib.sha256(raw).hexdigest()
    try:
        spec = json.loads(raw)
        for k in ("context", "columns", "checks"):
            assert k in spec, f"missing top-level key '{k}'"
        for k in ("workbook", "data_end", "study_start"):
            assert k in spec["context"], f"missing context.{k}"
        findings = list(csv.DictReader(open(args.findings, encoding="utf-8")))
    except (json.JSONDecodeError, AssertionError, OSError) as e:
        print(f"UNREADABLE input: {e}")
        sys.exit(2)

    here = os.path.dirname(os.path.abspath(__file__))
    helpers = set(re.findall(r"^(dq_\w+) <- function", open(os.path.join(here, "dq_helpers.R")).read(), re.M))
    custom_fns = set(re.findall(r"^(\w+) <- function", open(args.custom).read(), re.M)) \
        if args.custom and os.path.exists(args.custom) else set()
    wb, dict_pairs = read_dictionary(spec["context"]["workbook"])
    id_cols = [(c["sheet"], c["column"]) for c in spec["columns"] if c.get("kind") in ("id", "name") or c.get("identifying")]
    id_vals = identifying_values(wb, id_cols)

    s, rules, facts = build(spec, findings, dict_pairs, helpers, custom_fns, id_vals)
    with open(os.path.join(outdir, "dq_checks.smt2"), "w", encoding="utf-8") as fh:
        fh.write(f"; Z3 formalisation of {os.path.basename(args.checks)} (sha256 {ck_hash})\n{s.sexpr()}(check-sat)\n")
    result = s.check()
    labels = {lab: txt for lab, _, txt, _ in rules}
    report = {"result": "PASS" if result == z3.sat else "FAIL", "z3_version": z3.get_version_string(),
              "checks_sha256": ck_hash, "n_rules": len(rules), "n_checks": len(spec["checks"]),
              "n_findings": len(findings)}
    profile = os.path.join(outdir, "dq_profile.md")
    if result == z3.sat:
        open(profile, "w", encoding="utf-8").write(render(spec, findings, rules, ck_hash, args))
        print(f"PASS: all {len(rules)} rules hold. Wrote dq_profile.md and dq_checks.smt2.")
    else:
        # rules on fixed values: evaluate each against the facts
        fs = z3.Solver()
        fs.add(*facts)
        fs.check()
        m = fs.model()
        failed = [lab for lab, e, _, solve in rules if not solve and z3.is_false(m.eval(e, model_completion=True))]
        # rules with free variables: ask Z3 which of them cannot hold together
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
        if os.path.exists(profile):
            os.remove(profile)
        print(f"FAIL: {len(failed)} rule(s) broken. No dq_profile.md written.")
        for f in failed[:60]:
            print(f"  - {f}: {labels.get(f, '')}")
        if len(failed) > 60:
            print(f"  ... and {len(failed) - 60} more (see dq_z3_report.json)")
    json.dump(report, open(os.path.join(outdir, "dq_z3_report.json"), "w", encoding="utf-8"), indent=2)
    sys.exit(0 if result == z3.sat else 1)


if __name__ == "__main__":
    main()
