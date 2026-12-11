"""12_export: each published table, read back, equals its source table (header and row multiset)."""
import collections
import hashlib
import os

from pipeline_lib import canon_cell, read_csv

BLANK = {"", "na", "nan", "null", "none", "<na>"}


def _canon_rows(path):
    h, rows = read_csv(path)
    def c(v):
        v = canon_cell(v)
        return "" if v.lower() in BLANK else v
    cnt = collections.Counter(hashlib.sha1("\x1f".join(c(v) for v in r).encode()).hexdigest() for r in rows)
    return [x.strip() for x in h], cnt


def _source(ctx, stem):
    pats = [("pii", f"**/{stem}.csv"), ("dedup", f"{stem}_deduplicated.csv"), ("dedup", f"{stem}.csv")]
    for sid, pat in pats:
        hit = [p for p in ctx.files(pat, ctx.upstream_dir(sid)) if not os.path.basename(p).startswith("_")]
        if hit:
            return sid, hit[0]
    return None, None


def validate(ctx):
    rec = ctx.p.record("pii")
    pii_ran = bool(rec and rec.get("status") in ("passed", "approved"))
    unmatched = mismatch = from_unredacted = 0
    det = []
    for p in ctx.files("**/*.csv"):
        stem = os.path.basename(p)[:-4]
        if stem.startswith("_") or stem in ("data_dictionary",):
            continue
        sid, src = _source(ctx, stem)
        if src is None:
            unmatched += 1
            det.append(f"{stem}: no source")
            continue
        if pii_ran and sid != "pii":
            from_unredacted += 1
        if _canon_rows(p) != _canon_rows(src):
            mismatch += 1
            det.append(f"{stem}: differs from {ctx.p.rel(src)}")
    ctx.fact("pii_stage_ran", pii_ran)
    ctx.fact("n_exports_unmatched", unmatched)
    ctx.fact("n_content_mismatch", mismatch)
    ctx.fact("n_exports_from_unredacted", from_unredacted)
    ctx.check("read_back_equal", unmatched == 0 and mismatch == 0, "; ".join(det[:6]))
