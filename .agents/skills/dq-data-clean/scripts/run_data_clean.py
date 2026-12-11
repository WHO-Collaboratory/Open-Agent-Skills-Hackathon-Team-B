#!/usr/bin/env python3
"""Execute data_cleaning_plan.json across all sheets without modifying raw data.

Usage (from the project root):
    python .agents/skills/dq-data-clean/scripts/run_data_clean.py \
        --plan outputs/07_clean_data/data_cleaning_plan.json \
        [--outdir outputs/07_clean_data]

Guarantees:
  - Enforces hard prerequisite gates: dq-dimensions PASS (and dq-date-clean PASS
    whenever the workbook has date columns).
  - Never modifies the raw workbook (SHA-256 verified before and after).
  - Never imputes missing values (except complementary blank coalescing from
    verified duplicate copies of the same record).
  - Processes identifying columns (id, name) strictly in memory, redacts PII in
    all logs, and strips all identifying columns from exported CSVs.
  - Writes cleaned_<sheet>.csv, data_change_log.csv, dedup_merge_log.csv,
    data_unresolved_log.csv, and data_cleaning_manifest.json.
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
from xlsx_reader import read_workbook, sha256_file  # noqa: E402

NUM_EXTRACT_RE = re.compile(r"[-+]?\d+(?:\.\d+)?")
NORM_RE = re.compile(r"[\W_]+")


def norm_key(s):
    return NORM_RE.sub("", str(s).strip().lower())


def value_shape(s):
    s = str(s)
    sh = re.sub(r"[0-9]+", "9", re.sub(r"[A-Za-z]+", "a", s.strip()))
    if re.match(r"^0[0-9]", s.strip()):
        sh = "0-padded-" + sh
    if s != s.strip():
        sh += " (spaces)"
    return sh


def osa_distance_bounded(a, b, max_d):
    """Optimal String Alignment (Damerau-Levenshtein) distance with early-exit bound.

    Counts insertions, deletions, substitutions, and adjacent transpositions each as cost 1
    (matching dq-dimensions' stringdist method='osa').
    """
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if abs(la - lb) > max_d:
        return max_d + 1
    if la > lb:
        a, b, la, lb = b, a, lb, la
    prev2 = None
    prev = list(range(la + 1))
    for j in range(1, lb + 1):
        curr = [j] + [0] * la
        bj = b[j - 1]
        row_min = j
        for i in range(1, la + 1):
            cost = 0 if a[i - 1] == bj else 1
            v = min(prev[i] + 1, curr[i - 1] + 1, prev[i - 1] + cost)
            if prev2 is not None and i > 1 and a[i - 1] == b[j - 2] and a[i - 2] == bj:
                v = min(v, prev2[i - 2] + 1)
            curr[i] = v
            if v < row_min:
                row_min = v
        if row_min > max_d:
            return max_d + 1
        prev2 = prev
        prev = curr
    return prev[la]


def str_cell(v):
    if v is None:
        return ""
    if isinstance(v, dt.datetime):
        return v.date().isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def load_geojson_values(path, prop):
    g = json.load(open(path, encoding="utf-8"))
    if isinstance(prop, list):
        return [
            "|".join(str(f.get("properties", {}).get(p, "")).strip() for p in prop)
            for f in g.get("features", [])
        ]
    return [str(f.get("properties", {}).get(prop, "")).strip() for f in g.get("features", [])]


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
    if ctx.get("policy") != "clean_into_new_files_only":
        sys.exit(f"Refusing to run: context.policy must be 'clean_into_new_files_only' (got {ctx.get('policy')!r}).")
    if ctx.get("allow_imputation") is not False:
        sys.exit("Refusing to run: context.allow_imputation must be false.")
    drop_id = ctx.get("drop_identifying_columns")
    pii_deferred_to = ctx.get("pii_deferred_to")
    if drop_id is not True and not (drop_id is False and pii_deferred_to == "pii-redaction"):
        sys.exit(
            "Refusing to run: context.drop_identifying_columns must be true "
            "(standalone mode), or false with context.pii_deferred_to == 'pii-redaction' "
            "(pipeline mode delegating deduplication/redaction to Steps 4-5)."
        )

    # ---- Hard prerequisite gate 1: dq-dimensions MUST have passed Z3
    dq_dir = ctx.get("dq_dir")
    if not dq_dir:
        sys.exit("Prerequisite error: context.dq_dir is required. Run 'dq-dimensions' first.")
    dq_req = ["dq_checks.json", "dq_findings.csv", "dq_z3_report.json", "dq_profile.md"]
    miss_dq = [f for f in dq_req if not os.path.exists(os.path.join(dq_dir, f))]
    if miss_dq:
        sys.exit(f"Prerequisite error: dq-dimensions incomplete in {dq_dir!r} (missing: {', '.join(miss_dq)}).")
    dq_z3 = json.load(open(os.path.join(dq_dir, "dq_z3_report.json"), encoding="utf-8"))
    if dq_z3.get("result") != "PASS":
        sys.exit(f"Prerequisite error: dq-dimensions Z3 check did not PASS (result={dq_z3.get('result')!r}).")
    dq_spec = json.load(open(os.path.join(dq_dir, "dq_checks.json"), encoding="utf-8"))

    date_cols_by_sheet = collections.defaultdict(list)
    id_cols_all = set()
    for c in dq_spec.get("columns", []):
        if c.get("kind") == "date":
            date_cols_by_sheet[c["sheet"]].append(c["column"])
        if c.get("kind") in ("id", "name") or c.get("identifying"):
            id_cols_all.add((c["sheet"], c["column"]))

    # ---- Hard prerequisite gate 2: dq-date-clean MUST have passed Z3 if workbook has date columns
    clean_dates_dir = ctx.get("clean_dates_dir")
    date_clean_manifest = None
    date_clean_suffix = "__clean"
    if date_cols_by_sheet:
        if not clean_dates_dir:
            sys.exit(
                "Prerequisite error: workbook has date columns, so context.clean_dates_dir is required. "
                "Run 'dq-date-flags' and 'dq-date-clean' first."
            )
        cd_req = ["date_cleaning_manifest.json", "date_clean_z3_report.json", "date_cleaning_report.md"]
        miss_cd = [f for f in cd_req if not os.path.exists(os.path.join(clean_dates_dir, f))]
        if miss_cd:
            sys.exit(
                f"Prerequisite error: dq-date-clean incomplete in {clean_dates_dir!r} "
                f"(missing: {', '.join(miss_cd)}). Run 'dq-date-clean' first."
            )
        cd_z3 = json.load(open(os.path.join(clean_dates_dir, "date_clean_z3_report.json"), encoding="utf-8"))
        if cd_z3.get("result") != "PASS":
            sys.exit(f"Prerequisite error: dq-date-clean Z3 check did not PASS (result={cd_z3.get('result')!r}).")
        date_clean_manifest = json.load(open(os.path.join(clean_dates_dir, "date_cleaning_manifest.json"), encoding="utf-8"))
        date_clean_suffix = date_clean_manifest.get("clean_suffix", "__clean")

    wb_path = ctx["workbook"]
    wb_sha_before = sha256_file(wb_path)
    wb_all = read_workbook(wb_path)

    # All data sheets from dq_spec (preserving order)
    data_sheets = list(dict.fromkeys(c["sheet"] for c in dq_spec.get("columns", [])))
    cols_by_sheet = collections.defaultdict(list)
    for c in dq_spec.get("columns", []):
        cols_by_sheet[c["sheet"]].append(c["column"])

    # Load every data sheet into mutable working records in memory (raw workbook untouched)
    tables = {}  # sheet -> list of {"excel_rows": [erow], "vals": {col: str}}
    raw_row_counts = {}
    for sh in data_sheets:
        sdata = wb_all.get(sh)
        if not sdata:
            sys.exit(f"Sheet {sh!r} not found in workbook {wb_path}")
        hdr = sdata["headers"]
        hdr_idx = {h: i for i, h in enumerate(hdr)}
        recs = []
        for erow, vals, _ in sdata["rows"]:
            row_dict = {}
            for col in cols_by_sheet[sh]:
                if col in hdr_idx:
                    row_dict[col] = str_cell(vals[hdr_idx[col]])
                else:
                    row_dict[col] = ""
            recs.append({"excel_rows": [erow], "vals": row_dict})
        tables[sh] = recs
        raw_row_counts[sh] = len(recs)

    change_log = []
    merge_log = []
    unresolved_log = []
    action_counts = collections.Counter()
    rule_counts = collections.Counter()
    dates_merged_sheets = set()

    def log_change(sh, erow, col, old_v, new_v, act_kind, rule_id, reason):
        is_pii = (sh, col) in id_cols_all
        action_counts[act_kind] += 1
        rule_counts[rule_id] += 1
        change_log.append({
            "sheet": sh,
            "excel_row": erow,
            "column": col,
            "old_value": f"[REDACTED_PII:{value_shape(old_v)}]" if is_pii else old_v,
            "new_value": f"[REDACTED_PII:{value_shape(new_v)}]" if is_pii else new_v,
            "action": act_kind,
            "rule_id": rule_id,
            "reason": reason,
        })

    # ---- Execute declared cleaning actions in order
    for act in plan.get("actions", []):
        aid = act["id"]
        kind = act["kind"]
        reason = act["reason"]

        if kind == "merge_clean_dates":
            if not clean_dates_dir:
                continue
            target_shs = data_sheets if act.get("sheet") == "*" else [act["sheet"]]
            for sh in target_shs:
                dcols = date_cols_by_sheet.get(sh, [])
                if not dcols:
                    continue
                cd_csv = os.path.join(clean_dates_dir, f"cleaned_dates_{sh}.csv")
                if not os.path.exists(cd_csv):
                    sys.exit(f"Missing cleaned dates table {cd_csv} required by {aid}")
                by_row = {}
                with open(cd_csv, encoding="utf-8", newline="") as fh:
                    for r in csv.DictReader(fh):
                        by_row[int(r["excel_row"])] = r
                for rec in tables[sh]:
                    erow = rec["excel_rows"][0]
                    cd_r = by_row.get(erow)
                    if cd_r is None:
                        continue
                    for col in dcols:
                        rec["vals"][col] = cd_r.get(f"{col}{date_clean_suffix}", "")
                dates_merged_sheets.add(sh)

        elif kind == "trim_whitespace":
            target_shs = data_sheets if act.get("sheet") == "*" else [act["sheet"]]
            for sh in target_shs:
                tcols = cols_by_sheet[sh] if act.get("columns", "*") == "*" else act["columns"]
                for rec in tables[sh]:
                    erow = rec["excel_rows"][0]
                    for col in tcols:
                        old_v = rec["vals"][col]
                        if old_v == "":
                            continue
                        new_v = re.sub(r"\s+", " ", old_v.strip())
                        if new_v != old_v:
                            rec["vals"][col] = new_v
                            log_change(sh, erow, col, old_v, new_v, "trim_whitespace", aid, reason)

        elif kind == "normalize_placeholders":
            target_shs = data_sheets if act.get("sheet") == "*" else [act["sheet"]]
            ph_set = {str(p).strip().lower() for p in act.get("placeholders", ["NA", "N/A", "null", "none", "-"])}
            repl = str(act.get("replace_with", ""))
            for sh in target_shs:
                tcols = cols_by_sheet[sh] if act.get("columns", "*") == "*" else act["columns"]
                for rec in tables[sh]:
                    erow = rec["excel_rows"][0]
                    for col in tcols:
                        old_v = rec["vals"][col]
                        if old_v != "" and old_v.strip().lower() in ph_set and old_v != repl:
                            rec["vals"][col] = repl
                            log_change(sh, erow, col, old_v, repl, "normalize_placeholders", aid, reason)

        elif kind == "map_categories":
            sh, col = act["sheet"], act["column"]
            allowed = list(act.get("allowed", []))
            syn_map = {}
            for canon in allowed:
                syn_map[norm_key(canon)] = canon
            for canon, variants in act.get("synonyms", {}).items():
                syn_map[norm_key(canon)] = canon
                for v in variants:
                    syn_map[norm_key(v)] = canon
            for rec in tables[sh]:
                erow = rec["excel_rows"][0]
                old_v = rec["vals"][col]
                if old_v == "":
                    continue
                k = norm_key(old_v)
                if k in syn_map:
                    new_v = syn_map[k]
                    if new_v != old_v:
                        rec["vals"][col] = new_v
                        log_change(sh, erow, col, old_v, new_v, "map_categories", aid, reason)

        elif kind == "fix_typos_to_allowed":
            sh, col = act["sheet"], act["column"]
            allowed = list(act.get("allowed", []))
            if act.get("allowed_geojson"):
                ag = act["allowed_geojson"]
                allowed += load_geojson_values(ag["path"], ag["property"])
            if act.get("allowed_ref"):
                ar = act["allowed_ref"]
                allowed += [r["vals"][ar["column"]] for r in tables[ar["sheet"]] if r["vals"][ar["column"]]]
            allowed = sorted(set(a for a in allowed if a))
            allowed_norm = {norm_key(a): a for a in allowed}
            typo_map = {norm_key(k): v for k, v in act.get("typo_map", {}).items()}
            max_d = int(act.get("max_edit_distance", 2))
            min_sim = float(act.get("min_similarity", 0.75))
            on_unmapped = act.get("on_unmapped", "leave_unresolved")

            for rec in tables[sh]:
                erow = rec["excel_rows"][0]
                old_v = rec["vals"][col]
                if old_v == "":
                    continue
                k = norm_key(old_v)
                if k in allowed_norm:
                    canon = allowed_norm[k]
                    if canon != old_v:
                        rec["vals"][col] = canon
                        log_change(sh, erow, col, old_v, canon, "fix_typos_to_allowed", aid, reason)
                    continue
                if k in typo_map:
                    canon = typo_map[k]
                    rec["vals"][col] = canon
                    log_change(sh, erow, col, old_v, canon, "fix_typos_to_allowed", aid, reason)
                    continue
                # Bounded unique edit-distance fallback
                best = []
                low_v = old_v.strip().lower()
                for cand in allowed:
                    d = osa_distance_bounded(low_v, cand.lower(), max_d)
                    if d <= max_d:
                        sim = 1.0 - d / max(len(low_v), len(cand), 1)
                        if sim >= min_sim:
                            best.append((d, -sim, cand))
                best.sort()
                if len(best) == 1 or (len(best) >= 2 and best[0][0] < best[1][0]):
                    canon = best[0][2]
                    rec["vals"][col] = canon
                    log_change(sh, erow, col, old_v, canon, "fix_typos_to_allowed", aid, reason)
                else:
                    if on_unmapped == "clear":
                        rec["vals"][col] = ""
                        log_change(sh, erow, col, old_v, "", "clear_invalid_category", aid, f"{reason} (unmapped invalid value cleared)")
                    unresolved_log.append({
                        "sheet": sh,
                        "excel_row": erow,
                        "columns": col,
                        "issue_class": "unmapped_invalid_category",
                        "reason_unresolved": f"Value outside allowed set with no unique match under rule {aid}",
                    })

        elif kind == "extract_numeric":
            sh, col = act["sheet"], act["column"]
            lo = act.get("min", None)
            hi = act.get("max", None)
            as_int = bool(act.get("integer", False))
            on_inv = act.get("on_invalid", "clear")
            for rec in tables[sh]:
                erow = rec["excel_rows"][0]
                old_v = rec["vals"][col]
                if old_v == "":
                    continue
                m = NUM_EXTRACT_RE.search(old_v)
                val_num = None
                if m:
                    try:
                        val_num = float(m.group(0))
                    except ValueError:
                        val_num = None
                in_bounds = (
                    val_num is not None
                    and (lo is None or val_num >= float(lo))
                    and (hi is None or val_num <= float(hi))
                )
                if in_bounds:
                    if as_int and val_num.is_integer():
                        new_v = str(int(val_num))
                    else:
                        new_v = str(int(val_num)) if val_num.is_integer() else f"{val_num:g}"
                    if new_v != old_v:
                        rec["vals"][col] = new_v
                        log_change(sh, erow, col, old_v, new_v, "extract_numeric", aid, reason)
                else:
                    if on_inv == "clear":
                        rec["vals"][col] = ""
                        log_change(sh, erow, col, old_v, "", "clear_invalid_numeric", aid, f"{reason} (unparseable or out-of-range)")
                    unresolved_log.append({
                        "sheet": sh,
                        "excel_row": erow,
                        "columns": col,
                        "issue_class": "invalid_or_out_of_range_numeric",
                        "reason_unresolved": f"Numeric extraction/bounds [{lo}, {hi}] failed under rule {aid}",
                    })

        elif kind == "normalize_id_in_memory":
            sh, col = act["sheet"], act["column"]
            pref_re = re.compile(act["strip_prefix_regex"]) if act.get("strip_prefix_regex") else None
            strip_dot0 = bool(act.get("strip_trailing_dot_zero", True))
            strip_lead0 = bool(act.get("strip_leading_zeros", False))
            for rec in tables[sh]:
                erow = rec["excel_rows"][0]
                old_v = rec["vals"][col]
                if old_v == "":
                    continue
                new_v = old_v.strip()
                if pref_re:
                    new_v = pref_re.sub("", new_v).strip()
                if strip_dot0 and re.match(r"^\d+\.0+$", new_v):
                    new_v = new_v.split(".")[0]
                if strip_lead0 and re.match(r"^0+\d+$", new_v):
                    new_v = new_v.lstrip("0") or "0"
                if new_v != old_v:
                    rec["vals"][col] = new_v
                    log_change(sh, erow, col, old_v, new_v, "normalize_id_in_memory", aid, reason)

        elif kind == "validate_pair_lookup":
            sh, ca, cb = act["sheet"], act["col_a"], act["col_b"]
            valid_pairs = set()
            if act.get("ref_geojson"):
                rg = act["ref_geojson"]
                for p in load_geojson_values(rg["path"], rg["properties"]):
                    parts = p.split("|")
                    if len(parts) == 2:
                        valid_pairs.add((norm_key(parts[0]), norm_key(parts[1])))
            for rec in tables[sh]:
                va, vb = rec["vals"][ca], rec["vals"][cb]
                if va and vb and (norm_key(va), norm_key(vb)) not in valid_pairs:
                    unresolved_log.append({
                        "sheet": sh,
                        "excel_row": rec["excel_rows"][0],
                        "columns": f"{ca};{cb}",
                        "issue_class": "pair_lookup_mismatch",
                        "reason_unresolved": f"Pair ({ca}, {cb}) not found in reference under rule {aid}",
                    })

        elif kind == "deduplicate_staged":
            sh = act["sheet"]
            req_nonconf = bool(act.get("require_non_conflicting", True))
            default_min_shared = int(act.get("min_shared_nonblank", 1))
            all_cols = cols_by_sheet[sh]
            recs = tables[sh]
            alive = [True] * len(recs)

            def compare_records(r1, r2, fuzzy_specs=None, min_shared=1):
                f_map = {fs["column"]: fs for fs in (fuzzy_specs or [])}
                shared = 0
                conflicts = []
                for c in all_cols:
                    v1, v2 = r1["vals"][c], r2["vals"][c]
                    if v1 == "" or v2 == "":
                        continue
                    shared += 1
                    if v1 == v2:
                        continue
                    if c in f_map:
                        fs = f_map[c]
                        md = int(fs.get("max_edit_distance", 2))
                        ms = float(fs.get("min_similarity", 0.85))
                        s1, s2 = v1.lower(), v2.lower()
                        d = osa_distance_bounded(s1, s2, md)
                        sim = 1.0 - d / max(len(s1), len(s2), 1)
                        if d <= md and sim >= ms:
                            continue
                    conflicts.append(c)
                if req_nonconf and conflicts:
                    return False, shared, conflicts
                if shared < min_shared:
                    return False, shared, []
                return True, shared, []

            def do_merge(idx_keep, idx_drop, stage_id, shared):
                r_keep, r_drop = recs[idx_keep], recs[idx_drop]
                blanks_rec = 0
                for c in all_cols:
                    if r_keep["vals"][c] == "" and r_drop["vals"][c] != "":
                        r_keep["vals"][c] = r_drop["vals"][c]
                        blanks_rec += 1
                r_keep["excel_rows"].extend(r_drop["excel_rows"])
                alive[idx_drop] = False
                merge_log.append({
                    "sheet": sh,
                    "stage_id": stage_id,
                    "kept_excel_row": r_keep["excel_rows"][0],
                    "merged_excel_rows": ";".join(str(x) for x in r_drop["excel_rows"]),
                    "shared_nonblank_cols": shared,
                    "blanks_recovered": blanks_rec,
                    "rule_id": aid,
                    "reason": reason,
                })

            for stg in act.get("stages", []):
                sid = stg["stage_id"]
                mode = stg["mode"]
                stg_min_shared = int(stg.get("min_shared_nonblank", default_min_shared))
                fuzzy_specs = stg.get("fuzzy_cols", [])
                flag_conf = bool(stg.get("flag_conflicts", False))

                if mode == "exact_row":
                    seen_exact = {}
                    for i, rec in enumerate(recs):
                        if not alive[i]:
                            continue
                        key = tuple(rec["vals"][c] for c in all_cols)
                        if key in seen_exact:
                            shared = sum(1 for c in all_cols if rec["vals"][c] != "")
                            do_merge(seen_exact[key], i, sid, shared)
                        else:
                            seen_exact[key] = i

                elif mode == "blocking_key":
                    bkeys = stg["keys"]
                    norm_keys = bool(stg.get("normalize_keys", False))
                    buckets = collections.defaultdict(list)
                    for i, rec in enumerate(recs):
                        if not alive[i]:
                            continue
                        vals_k = tuple(rec["vals"][k] for k in bkeys)
                        if any(v == "" for v in vals_k):
                            continue
                        if norm_keys:
                            vals_k = tuple(norm_key(v) for v in vals_k)
                        buckets[vals_k].append(i)
                    for idxs in buckets.values():
                        if len(idxs) < 2:
                            continue
                        for pos_a in range(len(idxs)):
                            ia = idxs[pos_a]
                            if not alive[ia]:
                                continue
                            for pos_b in range(pos_a + 1, len(idxs)):
                                ib = idxs[pos_b]
                                if not alive[ib]:
                                    continue
                                ok, shared, confs = compare_records(recs[ia], recs[ib], fuzzy_specs, stg_min_shared)
                                if ok:
                                    do_merge(ia, ib, sid, shared)
                                elif flag_conf and confs:
                                    unresolved_log.append({
                                        "sheet": sh,
                                        "excel_row": recs[ib]["excel_rows"][0],
                                        "columns": ";".join(bkeys),
                                        "issue_class": "conflicting_duplicate_key",
                                        "reason_unresolved": (
                                            f"Shares key ({', '.join(bkeys)}) with Excel row {recs[ia]['excel_rows'][0]} "
                                            f"but conflicts on {len(confs)} field(s); not merged under {sid}"
                                        ),
                                    })

                elif mode == "fuzzy_name_block":
                    ncol = stg["name_col"]
                    bkeys = stg["block_keys"]
                    md = int(stg.get("max_edit_distance", 2))
                    ms = float(stg.get("min_similarity", 0.85))
                    f_specs_all = list(fuzzy_specs) + [{"column": ncol, "max_edit_distance": md, "min_similarity": ms}]
                    buckets = collections.defaultdict(list)
                    for i, rec in enumerate(recs):
                        if not alive[i]:
                            continue
                        if rec["vals"][ncol] == "":
                            continue
                        vals_k = tuple(rec["vals"][k] for k in bkeys)
                        if any(v == "" for v in vals_k):
                            continue
                        buckets[vals_k].append(i)
                    for idxs in buckets.values():
                        if len(idxs) < 2:
                            continue
                        for pos_a in range(len(idxs)):
                            ia = idxs[pos_a]
                            if not alive[ia]:
                                continue
                            na = recs[ia]["vals"][ncol].lower()
                            for pos_b in range(pos_a + 1, len(idxs)):
                                ib = idxs[pos_b]
                                if not alive[ib]:
                                    continue
                                nb = recs[ib]["vals"][ncol].lower()
                                d = osa_distance_bounded(na, nb, md)
                                if d > md:
                                    continue
                                sim = 1.0 - d / max(len(na), len(nb), 1)
                                if sim < ms:
                                    continue
                                ok, shared, _ = compare_records(recs[ia], recs[ib], f_specs_all, stg_min_shared)
                                if ok:
                                    do_merge(ia, ib, sid, shared)

            tables[sh] = [rec for rec, keep in zip(recs, alive) if keep]

    # ---- Optional cross-sheet link key pseudonymization (in-memory sequential tokens, zero PII)
    link_tokens_by_sheet = collections.defaultdict(list)  # sheet -> [(out_col, [token_per_row])]
    for grp in plan.get("link_key_groups", []):
        prefix = grp.get("token_prefix", "LINK_")
        val_to_tok = {}
        next_id = 1
        for col_spec in grp.get("columns", []):
            sh, col, out_col = col_spec["sheet"], col_spec["column"], col_spec["output_column"]
            toks = []
            for rec in tables[sh]:
                raw_v = rec["vals"].get(col, "")
                if raw_v == "":
                    toks.append("")
                else:
                    k = norm_key(raw_v)
                    if k not in val_to_tok:
                        val_to_tok[k] = f"{prefix}{next_id:06d}"
                        next_id += 1
                    toks.append(val_to_tok[k])
            link_tokens_by_sheet[sh].append((out_col, toks))

    # ---- Reconcile validation targets (D11)
    reconciliation = []
    for tgt in plan.get("validation_targets", []):
        sh = tgt["sheet"]
        metric = tgt["metric"]
        recs = tables[sh]
        if metric == "row_count":
            obs = len(recs)
        elif metric == "count_where":
            col = tgt["column"]
            want = {norm_key(v) for v in tgt["values"]}
            obs = sum(1 for r in recs if norm_key(r["vals"].get(col, "")) in want)
        elif metric == "count_where_multi":
            conds = tgt["conditions"]
            obs = 0
            for r in recs:
                ok = True
                for cond in conds:
                    val_k = norm_key(r["vals"].get(cond["column"], ""))
                    if "values" in cond and val_k not in {norm_key(v) for v in cond["values"]}:
                        ok = False
                        break
                    if "not_values" in cond and val_k in {norm_key(v) for v in cond["not_values"]}:
                        ok = False
                        break
                if ok:
                    obs += 1
        elif metric == "sum":
            col = tgt["column"]
            obs = sum(float(r["vals"].get(col, 0) or 0) for r in recs)
            if obs.is_integer():
                obs = int(obs)
        else:
            obs = 0
        exp = tgt["expected"]
        diff = obs - exp
        pct_diff = round(100.0 * abs(diff) / exp, 3) if exp else 0.0
        reconciliation.append({
            "id": tgt["id"],
            "sheet": sh,
            "label": tgt.get("label", tgt["id"]),
            "observed": obs,
            "expected": exp,
            "difference": diff,
            "abs_pct_diff": pct_diff,
            "tolerance_pct": tgt.get("tolerance_pct", None),
        })

    # ---- Write cleaned_<sheet>.csv for every data sheet
    sheet_manifest = {}
    for sh in data_sheets:
        recs = tables[sh]
        dcols_sh = set(date_cols_by_sheet.get(sh, []))
        export_cols = (
            [c for c in cols_by_sheet[sh] if (sh, c) not in id_cols_all]
            if drop_id
            else list(cols_by_sheet[sh])
        )
        link_cols = link_tokens_by_sheet.get(sh, [])

        out_headers = ["record_uid", "source_excel_rows", "n_source_rows"]
        for c in export_cols:
            out_headers.append(f"{c}{date_clean_suffix}" if c in dcols_sh else c)
        for out_c, _ in link_cols:
            out_headers.append(out_c)

        out_csv = os.path.join(outdir, f"cleaned_{sh}.csv")
        sh_pref = re.sub(r"[^A-Z0-9]+", "_", sh.upper()).strip("_")[:6]
        with open(out_csv, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(out_headers)
            for idx, rec in enumerate(recs, start=1):
                erows_sorted = sorted(rec["excel_rows"])
                row_out = [
                    f"{sh_pref}_{idx:06d}",
                    ";".join(str(x) for x in erows_sorted),
                    len(erows_sorted),
                ]
                for c in export_cols:
                    row_out.append(rec["vals"][c])
                for _, toks in link_cols:
                    row_out.append(toks[idx - 1])
                w.writerow(row_out)

        n_before = raw_row_counts[sh]
        n_after = len(recs)
        n_merged = n_before - n_after
        blanks_rec_sh = sum(m["blanks_recovered"] for m in merge_log if m["sheet"] == sh)
        seen_mem = set()
        rem_exact_mem = 0
        for rec in recs:
            tup = tuple(rec["vals"][c] for c in cols_by_sheet[sh])
            if tup in seen_mem:
                rem_exact_mem += 1
            else:
                seen_mem.add(tup)
        sheet_manifest[sh] = {
            "output_csv": os.path.basename(out_csv),
            "rows_before": n_before,
            "rows_after": n_after,
            "rows_merged_away": n_merged,
            "remaining_exact_duplicates_in_memory": rem_exact_mem,
            "blanks_recovered_by_dedup": blanks_rec_sh,
            "dates_merged_from_clean_dates": sh in dates_merged_sheets,
            "identifying_columns_stripped": sorted(c for c in cols_by_sheet[sh] if (sh, c) in id_cols_all) if drop_id else [],
            "identifying_columns_deferred": [] if drop_id else sorted(c for c in cols_by_sheet[sh] if (sh, c) in id_cols_all),
            "exported_columns": out_headers,
        }

    # ---- Write audit logs & manifest
    chg_path = os.path.join(outdir, "data_change_log.csv")
    with open(chg_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["sheet", "excel_row", "column", "old_value", "new_value", "action", "rule_id", "reason"])
        w.writeheader()
        w.writerows(change_log)

    mrg_path = os.path.join(outdir, "dedup_merge_log.csv")
    with open(mrg_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["sheet", "stage_id", "kept_excel_row", "merged_excel_rows", "shared_nonblank_cols", "blanks_recovered", "rule_id", "reason"])
        w.writeheader()
        w.writerows(merge_log)

    unr_path = os.path.join(outdir, "data_unresolved_log.csv")
    with open(unr_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["sheet", "excel_row", "columns", "issue_class", "reason_unresolved"])
        w.writeheader()
        w.writerows(unresolved_log)

    wb_sha_after = sha256_file(wb_path)
    manifest = {
        "policy": ctx["policy"],
        "allow_imputation": False,
        "drop_identifying_columns": drop_id,
        "pii_deferred_to": pii_deferred_to if not drop_id else None,
        "workbook": wb_path,
        "workbook_sha256_before": wb_sha_before,
        "workbook_sha256_after": wb_sha_after,
        "workbook_unchanged": wb_sha_before == wb_sha_after,
        "plan_sha256": plan_sha,
        "dq_dir": dq_dir,
        "clean_dates_dir": clean_dates_dir,
        "date_clean_suffix": date_clean_suffix,
        "total_cells_changed": len(change_log),
        "total_duplicate_merges": len(merge_log),
        "total_unresolved_items": len(unresolved_log),
        "changes_by_action": dict(action_counts),
        "changes_by_rule": dict(rule_counts),
        "merges_by_stage": dict(collections.Counter(m["stage_id"] for m in merge_log)),
        "sheets": sheet_manifest,
        "reconciliation": reconciliation,
        "not_cleaned": plan.get("not_cleaned", []),
    }
    with open(os.path.join(outdir, "data_cleaning_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)

    tot_merged = sum(v["rows_merged_away"] for v in sheet_manifest.values())
    pii_note = "PII-free CSVs" if drop_id else "pipeline staging CSVs (PII redaction deferred to pii-redaction)"
    print(
        f"Cleaned {len(data_sheets)} sheets into {pii_note}: "
        f"{len(change_log):,} cell changes logged, {tot_merged:,} duplicate rows merged, "
        f"{len(unresolved_log):,} unresolved item(s), raw workbook unchanged."
    )


if __name__ == "__main__":
    main()
