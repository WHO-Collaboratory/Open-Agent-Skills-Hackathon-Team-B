"""09_pii: rows kept, every column classed, row keys unique, nothing redacted in place.
(The scan for identifying values themselves is done by the gate for every stage.)"""
import glob
import os

from pipeline_lib import csv_header, read_csv
from validators import sheet_key


def _input_for(ctx, name):
    for sid, pat in (("dedup", f"{name}_deduplicated.csv"), ("dedup", f"{name}.csv"), ("extract", f"*/{name}.csv")):
        hit = ctx.files(pat, ctx.upstream_dir(sid))
        if hit:
            return hit[0]
    return None


def validate(ctx):
    ch, crow = read_csv(os.path.join(ctx.dir, "_pii_columns.csv"))
    classed = {(r[ch.index("file")], r[ch.index("column")]) for r in crow
               if r[ch.index("class")].strip() and r[ch.index("action")].strip()}
    unclassed = key_dup = 0
    for p in ctx.files("**/*.csv"):
        base = os.path.basename(p)
        if base.startswith("_"):
            continue
        name = base[:-4].replace("_deduplicated", "")
        k = sheet_key(name)
        h, rows = read_csv(p)
        src = _input_for(ctx, name)
        ctx.fact(f"input_rows__{k}", len(read_csv(src)[1]) if src else -1)
        ctx.fact(f"output_rows__{k}", len(rows))
        unclassed += sum(1 for c in h if c != "pii_key" and (base, c) not in classed)
        if "pii_key" in h:
            ks = [r[h.index("pii_key")] for r in rows]
            key_dup += len(ks) - len(set(ks))
    # in-place redaction: a vault or a pii_key column anywhere else under the project
    inplace = 0
    for p in glob.glob(os.path.join(ctx.p.root, "**", "_pii_vault.enc.json"), recursive=True):
        if os.path.abspath(os.path.dirname(p)) != os.path.abspath(ctx.dir) and "/runs/" not in p.replace(os.sep, "/"):
            inplace += 1
    for ro in ctx.p.layout["read_only"]:
        for p in glob.glob(os.path.join(ctx.p.root, ro, "**", "*.csv"), recursive=True):
            if "pii_key" in csv_header(p)[:1]:
                inplace += 1
    ctx.fact("n_columns_unclassed", unclassed)
    ctx.fact("n_pii_key_duplicates", key_dup)
    ctx.fact("n_inplace_redactions", inplace)
    ctx.check("vault_present", os.path.exists(os.path.join(ctx.dir, "_pii_vault.enc.json")))
    ctx.check("nothing_redacted_in_place", inplace == 0,
              f"{inplace} redacted file(s) or vault(s) outside {ctx.p.rel(ctx.dir)}")
