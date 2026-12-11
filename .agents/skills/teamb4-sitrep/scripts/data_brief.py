#!/usr/bin/env python3
"""Write the data brief: every figure of this skill's own that the report may cite, with its placeholder.

Usage:

    python3 data_brief.py --workdir WORK [--out WORK/../data-brief.md]

Reads WORK/indicators/indicators.json (written by epi_indicators.py for whatever data the
mapping described) and lists what is in it. Nothing here knows the dataset: the brief shows
the figures this dataset has, and no others. Standard library only.
"""
import argparse
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_report import Refs, date_range, fnum, long_date  # noqa: E402

SECTIONS = [("counts", "Counts"), ("severity", "Severity"), ("surveillance", "Surveillance and laboratory"), ("vaccination", "Vaccination"),
            ("contacts", "Contact tracing"), ("serosurvey", "Serosurvey"), ("growth", "Growth (descriptive, not a reproduction number)"),
            ("completeness", "Share of records with the field filled in, %")]


def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"] + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]


def brief(data):
    refs, m = Refs(data), data["meta"]
    labels = m.get("labels") or {}
    o = [f"# Data brief: {m.get('disease') or 'outbreak'}, {m.get('place') or 'place not given'}", "",
         "Read this before writing the report. It holds every figure this skill counted from the data it was given.",
         "To cite one, write its placeholder, for example `{{counts.cases}}`: the build puts the figure in and the check can trace it.",
         "A percentage placeholder gives the number only: write the % sign after it. Add `.days` to a number of days to get \"1 day\" or \"4 days\".", "",
         "## Dates", ""]
    o += table(["placeholder", "prints"], [["`{{cut_off}}`", refs.text("cut_off")], ["`{{period}}`", refs.text("period")], ["`{{previous_period}}`", refs.text("previous_period")],
                                           ["`{{meta.period_days}}`", m.get("period_days")], ["`{{meta.incomplete_days}}`", m.get("incomplete_days")],
                                           ["`{{meta.pending_test_days}}`", m.get("pending_test_days")]])
    o += ["", f"Counts by onset date for the last {m.get('incomplete_days')} days are incomplete, and counts by reporting date for the last "
              f"{m.get('pending_test_days')} days still include records awaiting a test. Neither shows a decline.", "",
          "## Headline indicators", "",
          "`{{headline.ID.cumulative}}`, `.period`, `.previous`, and `{{headline.ID.trend}}`, which prints the direction and size of the change together (do not type \"up\" or \"down\" yourself).", ""]
    o += table(["ID", "indicator", "cumulative", "this period", "previous period", "trend", "no date", "note"],
               [[h["id"], h["label"]] + [fnum(h[k]) if h.get(k) is not None else "" for k in ("cumulative", "period", "previous")]
                + [refs.text(f"headline.{h['id']}.trend") if h.get("period") is not None else "", h.get("undated") or "", h.get("note") or ""] for h in data.get("headline") or []])
    for key, title in SECTIONS:
        block = data.get(key)
        if not isinstance(block, dict):
            continue
        rows = [[f"`{{{{{key}.{k}}}}}`", fnum(v) if not isinstance(v, list) else ", ".join(str(x) for x in v)] for k, v in block.items() if v is not None and not isinstance(v, dict)]
        if rows:
            o += ["", f"## {title}", ""] + table(["placeholder", "value"], rows)
    delays = {k: v for k, v in (data.get("delays") or {}).items() if v}
    if delays:
        o += ["", "## Delays in days", "", "`{{delays.NAME.median}}`, `.q25`, `.q75`, `.n` (the number of records it rests on).", ""]
        o += table(["NAME", "median", "lower quartile", "upper quartile", "records"], [[k] + [fnum(x) for x in v] for k, v in delays.items()])
    if (data.get("person") or {}).get("median_age"):
        ma = data["person"]["median_age"]
        o += ["", f"Median age of cases: `{{{{person.median_age.median}}}}` = {fnum(ma[0])} (quartiles {fnum(ma[1])} to {fnum(ma[2])}, {fnum(ma[3])} with age recorded)."]
    areas = data.get("areas") or []
    if areas:
        keys = [k for k in ("pop", "cases", "rate", "cases_period", "cases_prev", "suspected", "deaths", "admissions", "investigation_rate", "coverage", "contacts")
                if all(r.get(k) is not None for r in areas)]
        o += ["", f"## By {(labels.get('area2') or 'area').lower()}", "", "`{{area:NAME.KEY}}`, where KEY is a column heading below. `rate` is cases per 100,000.", ""]
        o += table(["NAME"] + ([labels.get("area1") or "group"] if len({str(r.get("area1")) for r in areas}) > 1 else []) + keys,
                   [[r["area2"]] + ([r.get("area1")] if len({str(x.get("area1")) for x in areas}) > 1 else []) + [fnum(r[k]) for k in keys] for r in areas])
    if data.get("hospitals"):
        o += ["", "## Read only: hospitals", ""] + table(["hospital", "type", "beds", "estimated patients (admitted, no outcome recorded)"],
                                                         [[h["hospital"], h.get("type") or "", fnum(h.get("beds")), fnum(h.get("estimated_in_hospital"))] for h in data["hospitals"]])
    if data.get("flags"):
        o += ["", "## How to read these figures", ""] + [f"- {f}" for f in data["flags"]]
    dd = m.get("dedup") or {}
    if dd:
        o += ["", "## Records", "", f"{fnum(dd.get('rows_in'))} rows read, {fnum(dd.get('records_out'))} records after duplicates were merged (`{{{{meta.records}}}}` = {fnum(m.get('records'))})."]
    o += ["", "## Figures from other analyses", "",
          "This brief holds only what this skill counted itself. It gives no reproduction number, projection, adjusted fatality or intervention effect.",
          "Take those from the outputs of the analyses that estimated them, when they exist: type the figure with its interval, and cite the file",
          "that holds it with a data-source attribute (references/composing.md). If no analysis supplied one, do not give one.", ""]
    return "\n".join(str(x) for x in o)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--out", help="default: data-brief.md beside the work folder")
    a = ap.parse_args()
    path = os.path.join(a.workdir, "indicators", "indicators.json")
    if not os.path.isfile(path):
        sys.exit(f"No indicators file at {path}. Run epi_indicators.py first.")
    with open(path, encoding="utf-8") as f:
        text = brief(json.load(f))
    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.workdir)), "data-brief.md")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"Wrote {out} ({len(text.splitlines())} lines). Read it before writing the report.")


if __name__ == "__main__":
    main()
