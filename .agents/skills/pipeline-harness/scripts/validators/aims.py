"""01_aims: recount what check_aims.py states, from aims.json itself."""
import json
import os

from pipeline_lib import iso_day


def validate(ctx):
    a = json.load(open(os.path.join(ctx.dir, "aims.json"), encoding="utf-8"))
    aims, reqs = a.get("aims", []), a.get("requirements", [])
    ctx.fact("n_aims", len(aims))
    ctx.fact("n_requirements", len(reqs))
    c = a.get("context", {})
    s0, s1 = iso_day(c.get("study_start")), iso_day(c.get("data_end"))
    ctx.check("context_dates_parse", s0 is not None and s1 is not None and s0 <= s1,
              f"study_start={c.get('study_start')} data_end={c.get('data_end')}")
    outside = 0
    for aim in aims:
        t = (aim.get("picot") or {}).get("T") or {}
        a0, a1 = iso_day(t.get("start")), iso_day(t.get("end"))
        if None in (a0, a1, s0, s1) or a0 < s0 or a1 > s1 or a0 > a1:
            outside += 1
        if aim.get("type") == "predictive":
            h = iso_day(t.get("horizon_end"))
            if h is None or s1 is None or h <= s1:
                outside += 1
    ctx.fact("n_windows_outside", outside)
    served = {r for aim in aims for r in aim.get("requirements", [])}
    oos = {o.get("requirement") for o in a.get("out_of_scope", []) if (o.get("reason") or "").strip()}
    unserved = [r["id"] for r in reqs if r.get("id") not in served | oos]
    ctx.fact("n_requirements_unserved", len(unserved))
    ctx.check("requirements_served", not unserved, ",".join(unserved))
    ctx.check("windows_within_data", outside == 0)
