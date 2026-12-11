"""04_quality: one finding per check (finding ids are <check id> or <check id>:<column>)."""
import json
import os

from pipeline_lib import read_csv


def validate(ctx):
    spec = json.load(open(os.path.join(ctx.dir, "dq_checks.json"), encoding="utf-8"))
    ids = {c["id"] for c in spec.get("checks", [])}
    h, rows = read_csv(os.path.join(ctx.dir, "dq_findings.csv"))
    j = h.index("check_id")
    fids = [r[j] for r in rows]
    base = {f.split(":", 1)[0] for f in fids}
    ctx.fact("n_checks", len(ids))
    ctx.fact("n_checks_without_finding", len(ids - base))
    ctx.fact("n_findings_without_check", len(base - ids))
    ctx.check("findings_match_checks", ids == base, f"{len(ids - base)} without finding, {len(base - ids)} unknown")
    ctx.check("finding_ids_unique", len(fids) == len(set(fids)))
