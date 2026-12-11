#!/usr/bin/env python3
"""Publish Domain 1's result as ONE dataset that Domains 2-4 read, described by schema.json.

  python .agents/skills/export-data/scripts/publish_dataset.py [--project .] [--source <folder>]
      [--key-file ~/.pii-vault/<project>.key] [--extract-date YYYY-MM-DD] [--no-xlsx]

Scenario-agnostic: nothing here names a sheet or column. What to publish comes from the mapping
configs a person approved at the `mapping` checkpoint (outputs/03_mapping/*.json): one table per
config, its columns under their `target_column` names, each with its `semantic_role`
(pipeline-harness/references/roles.yaml) and, for columns that refer to another table, `links_to`.

Writes outputs/12_export/published/:
  <table>.csv                   one per table, columns in mapping order, plain names
  published_<extract>.xlsx      the same tables as sheets (unless --no-xlsx)
  schema.json                   tables, columns, types, roles, record keys, joins: what later skills read
  _data_dictionary.csv          table, column, role, type, description of every published column
  _record_map_<table>.csv       published row -> the pipeline's record key and raw rows (provenance)
  publish_manifest.json         sources with sha256, rows, what was tokenised or recovered
Sources, per table, first that exists: --source, 09_pii (pseudonymised), 08_dedup, 07_clean_data;
reference and metadata tables may come from 02_extract. Per column: <target>__clean, <target>,
<source>__clean, <source>. A column marked contains_pii holds a pseudonymous token computed as
pii-redaction does (its spec, section 5), so equal values get equal tokens in every table and
declared links still join; a source that stripped such a column gets it back from the extracted
table (via source_excel_rows) and tokenised. Missing roles, missing sources or a column with no
source are errors: nothing is guessed or filled in.
Exit 0 published · 1 something could not be sourced · 4 usage.
"""
import argparse
import base64
import csv
import datetime as dt
import glob
import hashlib
import hmac
import json
import os
import re
import sys

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
csv.field_size_limit(min(sys.maxsize, 2**31 - 1))

TOKEN = re.compile(r"^(PER|REC|TEL|EML|ADR|NID)-[0-9a-f]{12}$")
ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
NUM = re.compile(r"^-?\d+(\.\d+)?$")
PIPELINE_COLS = {"row_id", "pii_key", "record_uid", "source_excel_rows", "excel_row", "n_source_rows"}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read_csv(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f)
        h = next(r, [])
        return [c.strip() for c in h], list(r)


def load_yaml(p):
    import yaml
    return yaml.safe_load(open(p, encoding="utf-8"))


class Tokeniser:
    """pii-redaction spec, section 5."""

    def __init__(self, key_file):
        self.k, self.key_id = None, None
        p = os.path.expanduser(key_file) if key_file else None
        if p and os.path.exists(p):
            raw = base64.b64decode(open(p).read().strip())
            if len(raw) != 32:
                sys.exit("the key file does not hold 32 bytes")
            self.k = hmac.new(raw, b"pii-redaction/v1/token", hashlib.sha256).digest()
            self.key_id = hmac.new(raw, b"pii-redaction/v1/key-id", hashlib.sha256).hexdigest()[:16]

    def __call__(self, value, domain):
        if value == "" or TOKEN.match(value):
            return value
        if self.k is None:
            raise LookupError("a key is needed to pseudonymise: give --key-file (pii-redaction's key)")
        if domain.startswith("record_identifier:"):
            norm, prefix = value.strip(), "REC"
        else:
            norm, prefix = re.sub(r"\s+", " ", value.strip()).lower(), "PER"
        if not norm:
            return ""
        d = hmac.new(self.k, domain.encode() + b"\x1f" + norm.encode(), hashlib.sha256).hexdigest()
        return f"{prefix}-{d[:12]}"


def source_for(out_root, table, role, override):
    c = []
    if override:
        c += [os.path.join(override, f"{table}.csv"), os.path.join(override, f"{table}_deduplicated.csv"),
              os.path.join(override, f"cleaned_{table}.csv")]
    c += [os.path.join(out_root, "09_pii", f"{table}.csv")] + sorted(glob.glob(os.path.join(out_root, "09_pii", "*", f"{table}.csv")))
    c += [os.path.join(out_root, "08_dedup", f"{table}_deduplicated.csv"), os.path.join(out_root, "08_dedup", f"{table}.csv"),
          os.path.join(out_root, "07_clean_data", f"cleaned_{table}.csv")]
    if role in ("reference", "metadata"):
        c += sorted(glob.glob(os.path.join(out_root, "02_extract", "*", f"{table}.csv")))
    return next((x for x in c if os.path.exists(x)), None)


def typed(v, ctype):
    if v == "":
        return None
    if ctype in ("date", "datetime") and ISO.match(v):
        y, m, d = map(int, v.split("-"))
        return dt.date(y, m, d)
    if v in ("TRUE", "FALSE") and ctype == "boolean":
        return v == "TRUE"
    if ctype in ("integer", "float") and NUM.match(v):
        return float(v) if "." in v else int(v)
    return v


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=".")
    ap.add_argument("--source")
    ap.add_argument("--key-file")
    ap.add_argument("--extract-date")
    ap.add_argument("--no-xlsx", action="store_true")
    a = ap.parse_args(argv)
    root = os.path.abspath(a.project)
    out_root = os.path.join(root, "outputs")
    sp = os.path.join(out_root, "00_pipeline", "settings.json")
    settings = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
    here = os.path.dirname(os.path.abspath(__file__))
    roles_p = os.path.join(os.path.dirname(os.path.dirname(here)), "pipeline-harness", "references", "roles.yaml")
    roles = load_yaml(roles_p)["roles"]
    configs = []
    for p in sorted(glob.glob(os.path.join(out_root, "03_mapping", "*.json"))):
        if not os.path.basename(p).startswith("_"):
            configs.append(json.load(open(p, encoding="utf-8")))
    if not configs:
        print("no mapping configs in outputs/03_mapping/: run data-mapping-configs first")
        return 4
    extract = a.extract_date or settings.get("extract_date") or ""
    key_file = a.key_file or settings.get("pii_key_file") or os.path.join("~", ".pii-vault", os.path.basename(root) + ".key")
    tok = Tokeniser(key_file)
    # domains for tokens: a column linking to a record id shares that id's domain, so links join
    cols_by = {(c["dataset_name"].lower(), col["target_column"]): col for c in configs for col in c.get("columns", [])}

    def domain(table, col):
        tgt = col.get("links_to")
        if tgt:
            t2, c2 = tgt.split(".", 1)
            tcol = cols_by.get((t2, c2), {})
            if tcol.get("semantic_role") == "record_id":
                return f"record_identifier:{t2}.{c2}"
            return "person_name"
        return f"record_identifier:{table}.{col['target_column']}" if col.get("semantic_role") == "record_id" else "person_name"

    problems = []
    for c in configs:
        t = c["dataset_name"].lower()
        for col in c.get("columns", []):
            r = col.get("semantic_role")
            if r not in roles:
                problems.append(f"{t}.{col['target_column']}: semantic_role {r!r} is not in roles.yaml")
            lt = col.get("links_to")
            if lt and tuple(lt.split(".", 1)) not in cols_by:
                problems.append(f"{t}.{col['target_column']}: links_to {lt} names no mapped column")
    if problems:
        for p in problems:
            print(f"✗ {p}")
        print("Give every column a role (and links) in its mapping config, at the mapping checkpoint.")
        return 1
    pub = os.path.join(out_root, "12_export", "published")
    os.makedirs(pub, exist_ok=True)
    extract_cache, tables = {}, {}
    manifest = {"created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "extract_date": extract,
                "key_id": tok.key_id, "roles_sha256": sha256(roles_p), "tables": {}}
    schema = {"version": "1.0", "extract_date": extract, "roles": "pipeline-harness/references/roles.yaml",
              "tables": {}, "joins": []}
    for c in configs:
        t, drole = c["dataset_name"].lower(), c.get("dataset_role", "transactional")
        cols = c.get("columns", [])
        n_problems = len(problems)
        src = source_for(out_root, t, drole, a.source)
        if src is None:
            problems.append(f"{t}: no source table (09_pii, 08_dedup, 07_clean_data{', 02_extract' if drole != 'transactional' else ''})")
            continue
        h, rows = read_csv(src)
        ix = {x: i for i, x in enumerate(h)}
        key_col = next((k for k in ("record_uid", "row_id", "pii_key") if k in ix), None)
        ser = ix.get("source_excel_rows")
        pick, recover = [], []
        for col in cols:
            tgt, s = col["target_column"], col["source_column"]
            j = next((ix[n] for n in (f"{tgt}__clean", tgt, f"{s}__clean", s) if n in ix), None)
            if j is None and col.get("contains_pii"):
                recover.append(col)
            elif j is None:
                problems.append(f"{t}.{tgt}: no column {tgt}/{s} (or __clean) in {os.path.relpath(src, root)}")
            pick.append(j)
        if recover:
            ext = os.path.join(root, c.get("source_file", ""))
            if ser is None or not os.path.exists(ext):
                problems.append(f"{t}: {', '.join(x['target_column'] for x in recover)} stripped, and no "
                                f"source_excel_rows or extracted table ({c.get('source_file')}) to recover them")
                continue
            if ext not in extract_cache:
                extract_cache[ext] = read_csv(ext)
        if len(problems) > n_problems:
            continue
        out_rows, rmap, tokenised = [], [], set()
        try:
            for n, r in enumerate(rows, start=1):
                vals = []
                for col, j in zip(cols, pick):
                    if j is not None:
                        v = r[j].strip()
                    else:
                        eh, erows = extract_cache[os.path.join(root, c["source_file"])]
                        exl = [int(x) for x in re.findall(r"\d+", r[ser])]
                        k = eh.index(col["source_column"])
                        v = erows[exl[0] - 2][k].strip() if exl and 0 <= exl[0] - 2 < len(erows) else ""
                    if col.get("contains_pii") and v and not TOKEN.match(v):
                        v = tok(v, domain(t, col))
                        tokenised.add(col["target_column"])
                    vals.append(v)
                out_rows.append(vals)
                rmap.append([n, r[ix[key_col]] if key_col else "", r[ser] if ser is not None else ""])
        except LookupError as e:
            problems.append(f"{t}: {e}")
            continue
        tables[t] = (cols, out_rows, rmap, key_col)
        rec_id = next((x["target_column"] for x in cols if x.get("semantic_role") == "record_id"), None)
        schema["tables"][t] = {"file": f"{t}.csv", "dataset_role": drole, "rows": len(out_rows), "record_id": rec_id,
                               "description": c.get("description", ""),
                               "columns": [{"name": x["target_column"], "source_column": x["source_column"],
                                            "type": x.get("inferred_type"), "role": x.get("semantic_role"),
                                            "pseudonymised": bool(x.get("contains_pii")),
                                            **({"links_to": x["links_to"]} if x.get("links_to") else {})} for x in cols]}
        for x in cols:
            if x.get("links_to"):
                schema["joins"].append({"from": f"{t}.{x['target_column']}", "to": x["links_to"]})
        manifest["tables"][t] = {"source": os.path.relpath(src, root).replace(os.sep, "/"), "source_sha256": sha256(src),
                                 "rows": len(out_rows), "tokenised": sorted(tokenised),
                                 "recovered": [x["target_column"] for x in recover]}
    if problems:
        for p in problems:
            print(f"✗ {p}")
        print("Nothing published: fix the sources (or the stage that should have made them) and run again.")
        return 1
    # descriptions for the dictionary: the extracted data dictionary, else the mapping notes
    desc = {}
    for p in glob.glob(os.path.join(out_root, "02_extract", "*", "data_dictionary.csv")):
        h, rows = read_csv(p)
        if {"sheet", "column", "description"} <= set(h):
            for r in rows:
                d = dict(zip(h, r))
                desc[(d["sheet"].strip().lower(), d["column"].strip())] = d["description"].strip()
    for t, (cols, rows, rmap, key_col) in tables.items():
        with open(os.path.join(pub, f"{t}.csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow([x["target_column"] for x in cols])
            w.writerows(rows)
        if key_col or any(m[2] for m in rmap):
            with open(os.path.join(pub, f"_record_map_{t}.csv"), "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["published_row", key_col or "source_key", "source_excel_rows"])
                w.writerows(rmap)
    with open(os.path.join(pub, "_data_dictionary.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["table", "column", "role", "type", "pseudonymised", "links_to", "description"])
        for t, (cols, *_rest) in tables.items():
            for x in cols:
                w.writerow([t, x["target_column"], x.get("semantic_role"), x.get("inferred_type"), bool(x.get("contains_pii")),
                            x.get("links_to") or "", desc.get((t, x["source_column"])) or x.get("notes") or ""])
    if not a.no_xlsx:
        import openpyxl
        wb = openpyxl.Workbook(write_only=True)
        for t, (cols, rows, *_r) in tables.items():
            ws = wb.create_sheet(t[:31])
            ws.append([x["target_column"] for x in cols])
            for r in rows:
                ws.append([typed(v, x.get("inferred_type")) for v, x in zip(r, cols)])
        book = os.path.join(pub, f"published_{extract or 'undated'}.xlsx")
        wb.save(book)
        manifest["workbook"] = os.path.relpath(book, root).replace(os.sep, "/")
    json.dump(schema, open(os.path.join(pub, "schema.json"), "w", encoding="utf-8"), indent=2)
    json.dump(manifest, open(os.path.join(pub, "publish_manifest.json"), "w", encoding="utf-8"), indent=2)
    for t, m in manifest["tables"].items():
        extra = (f"; tokenised {', '.join(m['tokenised'])}" if m["tokenised"] else "") + \
                (f"; recovered {', '.join(m['recovered'])}" if m["recovered"] else "")
        print(f"  {t}: {m['rows']} rows from {m['source']}{extra}")
    print(f"published {len(tables)} table(s) and schema.json → {os.path.relpath(pub, root)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
