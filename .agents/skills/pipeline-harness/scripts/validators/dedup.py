"""08_dedup: rows in = kept + removed per table, counted from the upstream table itself."""
import os

from pipeline_lib import read_csv
from validators import sheet_key


def _upstream_table(ctx, table):
    cands = [os.path.join(ctx.upstream_dir("clean_data"), f"cleaned_{table}.csv")]
    cands += ctx.files(f"*/{table}.csv", ctx.upstream_dir("extract"))
    src = ctx.settings.get("dedup_input")
    if src:
        cands.insert(0, os.path.join(ctx.p.root, src, f"{table}.csv"))
    return next((c for c in cands if os.path.exists(c)), None)


def validate(ctx):
    dup_ids = overlap = 0
    for p in ctx.files("*_deduplicated.csv"):
        table = os.path.basename(p)[: -len("_deduplicated.csv")]
        k = sheet_key(table)
        h, kept = read_csv(p)
        rp = os.path.join(ctx.dir, f"{table}_duplicates_removed.csv")
        rh, removed = read_csv(rp) if os.path.exists(rp) else ([], [])
        src = _upstream_table(ctx, table)
        ctx.check(f"upstream_found__{k}", src is not None, ctx.p.rel(src) if src else f"no upstream table for {table}")
        ctx.fact(f"input_rows__{k}", len(read_csv(src)[1]) if src else -1)
        ctx.fact(f"kept_rows__{k}", len(kept))
        ctx.fact(f"removed_rows__{k}", len(removed))
        ki = h.index("row_id")
        kid = [r[ki] for r in kept]
        dup_ids += len(kid) - len(set(kid))
        if "row_id" in rh:
            overlap += len(set(kid) & {r[rh.index("row_id")] for r in removed})
    ctx.fact("n_kept_id_duplicates", dup_ids)
    ctx.fact("n_kept_removed_overlap", overlap)
