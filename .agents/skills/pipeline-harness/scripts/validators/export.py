"""12_export: the published dataset is what the approved mapping says, nothing else, and still joins.

Scenario-agnostic. Recomputed from outputs/03_mapping (the approved configs), the stage's
sources (09_pii, 08_dedup, 07_clean_data; 02_extract for reference and metadata tables) and
roles.yaml, never from publish_manifest.json. Written independently of publish_dataset.py.
"""
import collections
import glob
import json
import os
import re

from pipeline_lib import canon_cell, read_csv, workbook_sheets

TOKEN = re.compile(r"^(PER|REC|TEL|EML|ADR|NID)-[0-9a-f]{12}$")
PIPELINE = {"row_id", "pii_key", "record_uid", "source_excel_rows", "excel_row", "n_source_rows"}


def _roles(ctx):
    import yaml
    return set(yaml.safe_load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                                 "references", "roles.yaml"), encoding="utf-8"))["roles"])


def _source(ctx, t, drole):
    out = ctx.p.out
    c = [os.path.join(out, "09_pii", f"{t}.csv")] + sorted(glob.glob(os.path.join(out, "09_pii", "*", f"{t}.csv")))
    c += [os.path.join(out, "08_dedup", f"{t}_deduplicated.csv"), os.path.join(out, "08_dedup", f"{t}.csv"),
          os.path.join(out, "07_clean_data", f"cleaned_{t}.csv")]
    if drole in ("reference", "metadata"):
        c += sorted(glob.glob(os.path.join(out, "02_extract", "*", f"{t}.csv")))
    if ctx.settings.get("publish_source"):
        s = os.path.join(ctx.p.root, ctx.settings["publish_source"])
        c = [os.path.join(s, f"{t}.csv"), os.path.join(s, f"{t}_deduplicated.csv"), os.path.join(s, f"cleaned_{t}.csv")] + c
    return next((x for x in c if os.path.exists(x)), None)


def _same(a, b):
    """Equal as text, or as numbers (a workbook keeps 0.0994 for the text 0.09940)."""
    a, b = canon_cell(a), canon_cell(b)
    if a == b:
        return True
    try:
        return float(a) == float(b)
    except ValueError:
        return False


def _norm(v):
    return re.sub(r"\s+", " ", v.strip()).lower()


def validate(ctx):
    pub = os.path.join(ctx.dir, "published")
    schema = json.load(open(os.path.join(pub, "schema.json"), encoding="utf-8"))
    roles = _roles(ctx)
    configs = {}
    for p in glob.glob(os.path.join(ctx.p.stage_dir("mapping"), "*.json")):
        if not os.path.basename(p).startswith("_"):
            c = json.load(open(p, encoding="utf-8"))
            configs[c["dataset_name"].lower()] = c
    files = {os.path.basename(p)[:-4] for p in glob.glob(os.path.join(pub, "*.csv")) if not os.path.basename(p).startswith("_")}
    st = schema.get("tables", {})
    f = collections.Counter()
    f["n_tables_unlisted"] = len(files ^ set(st))
    f["n_tables_unmapped"] = len(set(configs) ^ set(st))
    det = []
    published = {}
    for t, spec in st.items():
        cols = spec.get("columns", [])
        names = [c["name"] for c in cols]
        f["n_columns_without_role"] += sum(1 for c in cols if c.get("role") not in roles or not c.get("type"))
        f["n_pipeline_columns"] += sum(1 for n in names if "__" in n or n in PIPELINE)
        cfg = configs.get(t)
        if cfg:
            want = [(c["target_column"], c.get("semantic_role"), c.get("links_to"), bool(c.get("contains_pii"))) for c in cfg["columns"]]
            have = [(c["name"], c.get("role"), c.get("links_to"), bool(c.get("pseudonymised"))) for c in cols]
            if want != have:
                f["n_schema_differs_from_mapping"] += 1
                det.append(f"{t}: schema.json differs from the approved mapping config")
        p = os.path.join(pub, f"{t}.csv")
        if not os.path.exists(p):
            continue
        h, rows = read_csv(p)
        published[t] = (h, rows)
        if h != names:
            f["n_header_mismatch"] += 1
            det.append(f"{t}: header differs from schema.json")
            continue
        # record ids unique
        rid = spec.get("record_id")
        if rid in h:
            vals = [r[h.index(rid)] for r in rows if r[h.index(rid)]]
            f["n_record_id_duplicates"] += len(vals) - len(set(vals))
        # source: rows and values
        src = _source(ctx, t, spec.get("dataset_role"))
        if src is None:
            f["n_tables_without_source"] += 1
            det.append(f"{t}: no source table found")
            continue
        sh, srows = read_csv(src)
        six = {x: i for i, x in enumerate(sh)}
        if len(srows) != len(rows):
            f["n_rows_mismatch"] += 1
            det.append(f"{t}: {len(rows)} rows published, {len(srows)} in {ctx.p.rel(src)}")
            continue
        for j, c in enumerate(cols):
            cand = [n for n in (f"{c['name']}__clean", c["name"], f"{c.get('source_column')}__clean", c.get("source_column")) if n in six]
            pv = [r[j] if j < len(r) else "" for r in rows]
            if c.get("pseudonymised"):
                f["n_identifiers_not_pseudonymised"] += sum(1 for v in pv if v and not TOKEN.match(v))
                if cand:  # the same source value must always give the same token, and different ones different tokens
                    sv = [_norm(r[six[cand[0]]]) for r in srows]
                    fwd, back = collections.defaultdict(set), collections.defaultdict(set)
                    for a, b in zip(sv, pv):
                        if a and b:
                            fwd[a].add(b)
                            back[b].add(a)
                    f["n_token_inconsistent"] += sum(1 for v in fwd.values() if len(v) > 1) + sum(1 for v in back.values() if len(v) > 1)
                continue
            if not cand:
                f["n_columns_without_source"] += 1
                det.append(f"{t}.{c['name']}: no matching source column")
                continue
            sv = [canon_cell(r[six[cand[0]]]) if six[cand[0]] < len(r) else "" for r in srows]
            bad = sum(1 for a, b in zip(sv, pv) if a != canon_cell(b))
            if bad:
                f["n_value_mismatch"] += bad
                det.append(f"{t}.{c['name']}: {bad} value(s) differ from {ctx.p.rel(src)}")
    # joins: every declared link joins at least as well as in the sources (pseudonymisation kept links)
    for jn in schema.get("joins", []):
        ft, fc = jn["from"].split(".", 1)
        tt, tc = jn["to"].split(".", 1)
        if ft not in published or tt not in published:
            f["n_joins_unresolvable"] += 1
            continue
        fh, fr = published[ft]
        th, tr = published[tt]
        if fc not in fh or tc not in th:
            f["n_joins_unresolvable"] += 1
            continue
        target = {r[th.index(tc)] for r in tr if r[th.index(tc)]}
        vals = [r[fh.index(fc)] for r in fr if r[fh.index(fc)]]
        rate_pub = sum(v in target for v in vals) / len(vals) if vals else 1.0
        # the same link in the sources, compared as names
        fs, ts = _source(ctx, ft, st[ft].get("dataset_role")), _source(ctx, tt, st[tt].get("dataset_role"))
        rate_src = None
        if fs and ts:
            sfh, sfr = read_csv(fs)
            sth, str_ = read_csv(ts)
            fcol = next((n for n in (fc, next((c.get("source_column") for c in st[ft]["columns"] if c["name"] == fc), None)) if n in sfh), None)
            tcol = next((n for n in (tc, next((c.get("source_column") for c in st[tt]["columns"] if c["name"] == tc), None)) if n in sth), None)
            if fcol and tcol:
                stgt = {_norm(r[sth.index(tcol)]) for r in str_ if r[sth.index(tcol)].strip()}
                svals = [_norm(r[sfh.index(fcol)]) for r in sfr if r[sfh.index(fcol)].strip()]
                rate_src = sum(v in stgt for v in svals) / len(svals) if svals else 1.0
        ctx.fact(f"join_rate_pub__{ft}_{fc}__{tt}_{tc}", round(1000 * rate_pub))
        if rate_src is not None:
            ctx.fact(f"join_rate_src__{ft}_{fc}__{tt}_{tc}", round(1000 * rate_src))
            if rate_pub + 0.005 < rate_src:
                f["n_joins_weakened"] += 1
                det.append(f"join {jn['from']} -> {jn['to']}: {rate_pub:.1%} published vs {rate_src:.1%} in the sources")
    # the workbook, if any, holds the same tables
    for book in glob.glob(os.path.join(pub, "*.xlsx")):
        sheets = workbook_sheets(book)
        for t, (h, rows) in published.items():
            if t[:31] not in sheets:
                f["n_xlsx_mismatch"] += 1
                continue
            bh, brows = sheets[t[:31]]
            if bh != h or len(brows) != len(rows):
                f["n_xlsx_mismatch"] += 1
                continue
            if any(not _same(a, b) for br, r in zip(brows, rows) for a, b in zip(br, r)):
                f["n_xlsx_mismatch"] += 1
                det.append(f"{os.path.basename(book)}: sheet {t} differs from {t}.csv")
    # optional: a reference layout given for this scenario (e.g. an organisers' processed workbook)
    ref = ctx.settings.get("reference_schema")
    ctx.fact("reference_check_on", bool(ref))
    if ref:
        rp = os.path.join(ctx.p.root, ref)
        if rp.endswith(".json"):
            rs = {t: [c["name"] for c in v["columns"]] for t, v in json.load(open(rp, encoding="utf-8"))["tables"].items()}
        else:
            rs = {t: h for t, (h, _) in workbook_sheets(rp).items()}
        f["n_reference_mismatch"] = sum(1 for t in set(rs) | set(published)
                                        if t not in rs or t not in published or rs[t] != published[t][0])
    for k in ("n_tables_unlisted", "n_tables_unmapped", "n_columns_without_role", "n_pipeline_columns",
              "n_schema_differs_from_mapping", "n_header_mismatch", "n_record_id_duplicates", "n_tables_without_source",
              "n_rows_mismatch", "n_identifiers_not_pseudonymised", "n_token_inconsistent", "n_columns_without_source",
              "n_value_mismatch", "n_joins_unresolvable", "n_joins_weakened", "n_xlsx_mismatch", "n_reference_mismatch"):
        ctx.fact(k, int(f[k]))
    ctx.fact("n_joins_declared", len(schema.get("joins", [])))
    ctx.check("published_matches_mapping_and_sources", not any(f[k] for k in f), "; ".join(det[:8]))
