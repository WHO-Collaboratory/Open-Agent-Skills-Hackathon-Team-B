"""11_validation: the read-only audit says ready."""
import json
import os


def validate(ctx):
    s = json.load(open(os.path.join(ctx.dir, "validation_summary.json"), encoding="utf-8"))
    rg = s.get("readiness_gate") or {}
    ok = rg.get("passed") is True
    ctx.fact("readiness_passed", ok)
    ctx.check("readiness_gate", ok, json.dumps(rg)[:300])
