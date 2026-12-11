#!/usr/bin/env python3
"""Write the data brief: every figure the narrative may cite, with its placeholder.

Usage:

    python3 data_brief.py --indicators indicators.json --out data-brief.md

The brief is what the writer reads before writing the narrative. It lists each
indicator with its value as the report will show it, its definition and caveats,
and the placeholder that cites it. It also shows the weekly series for reading.

Standard library only. Reads only the indicators file.
"""
import argparse
import os
import sys

sys.dont_write_bytecode = True  # leave no __pycache__ in the skill folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # this script's own folder, for build_report
from build_report import Refs, date_range, fmt, long_date, short_date  # noqa: E402

SKIP = {"name", "value", "format", "definition", "caveats", "provisional", "period", "change_pct", "window", "since"}
GROUPS = [("C", "Cases"), ("P", "Person"), ("S", "Severity and hospital capacity"), ("V", "Surveillance and laboratory"),
          ("X", "Vaccination"), ("T", "Contact tracing"), ("K", "Context: survey of contacts")]
META_REFS = ["rows_read", "duplicate_rows_removed", "records_after_deduplication", "population", "wards", "health_zones",
             "confirmed_without_onset_date"]


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out


def indicator_lines(iid, e, refs):
    flag = " (provisional)" if e.get("provisional") else ""
    lines = [f"- `{{{{{iid}}}}}` = **{refs.text(iid)}**: {e['name']}{flag}"]
    subs = []
    if "days" in e["name"].lower().split() or e["name"].lower().endswith("days"):
        subs.append(f"`{{{{{iid}.days}}}}` = {refs.text(iid + '.days')} (the value with its unit)")
    if "change_pct" in e:
        c = e["change_pct"]
        word = "no change" if abs(c) < 0.5 else ("up" if c > 0 else "down")
        subs.append(f"`{{{{{iid}.trend}}}}` = {refs.text(iid + '.trend')} (change on the previous period, with its direction: use this in a sentence)")
        subs.append(f"`{{{{{iid}.change}}}}` = {refs.text(iid + '.change')} (size only, direction: {word})")
    for k, v in e.items():
        if k in SKIP:
            continue
        if isinstance(v, dict):
            subs += [f"`{{{{{iid}.{k}.{kk}}}}}` = {refs.text(f'{iid}.{k}.{kk}')}" for kk in v]
        else:
            subs.append(f"`{{{{{iid}.{k}}}}}` = {refs.text(f'{iid}.{k}')}")
    if subs:
        lines.append("  - " + "; ".join(subs))
    if "window" in e:
        lines.append(f"  - Calculated over {date_range(e['window'])}.")
    lines.append(f"  - Definition: {e['definition']}")
    lines += [f"  - Caveat: {c}" for c in e["caveats"]]
    return lines


def brief(data):
    refs = Refs(data)
    m, ind = data["meta"], data["indicators"]
    o = ["# Data brief", "",
         "Read this before writing the narrative. It is the only source of figures for the report.", "",
         "**To cite a figure, write its placeholder, never the number.** The build script puts the figure in. "
         "A placeholder that is not in this brief stops the build. Tables marked *read only* have no placeholders: "
         "describe what they show in words (rising, falling, highest, lowest) and let the report's charts and tables carry the numbers.", "",
         "## Dates and counts", "",
         f"- `{{{{cut_off}}}}` = {refs.text('cut_off')} (data are complete to the end of this day)",
         f"- `{{{{period}}}}` = {refs.text('period')} (the reporting period)",
         f"- `{{{{previous_period}}}}` = {refs.text('previous_period')} (the comparison period)"]
    o += [f"- `{{{{param:{k}}}}}` = {refs.text('param:' + k)}" for k in m["parameters"]]
    o += [f"- `{{{{meta:{k}}}}}` = {refs.text('meta:' + k)}" for k in META_REFS if k in m]
    o += [f"- Counts by date of onset are incomplete from {long_date(m['onset_provisional_from'])}: reports are still arriving.",
          f"- Counts by date of reporting are incomplete from {long_date(m['reporting_provisional_from'])}: tests are still pending.",
          f"- Vaccination began on {long_date(m['vaccination_start'])}.", ""]

    o += ["## Indicators", ""]
    seen = set()
    for prefix, title in GROUPS:
        ids = [i for i in ind if i.startswith(prefix)]
        if not ids:
            continue
        o += [f"### {title}", ""]
        for iid in ids:
            o += indicator_lines(iid, ind[iid], refs)
            seen.add(iid)
        o.append("")
    rest = [i for i in ind if i not in seen]
    if rest:
        o += ["### Other", ""]
        for iid in rest:
            o += indicator_lines(iid, ind[iid], refs)
        o.append("")

    def cells(prefix, key, row, cols):
        return [fmt(row[c], Refs.col_kind(c)) if row.get(c) is not None else "n/a" for c in cols]

    o += ["## Tables you can cite", "",
          "Cite a cell as `{{table:row.column}}`, with the row name exactly as shown and the column name from the heading. "
          "Examples are under each table.", ""]
    zcols = ["population", "confirmed", "rate_per_100k", "confirmed_period", "confirmed_previous", "suspected", "admissions", "deaths",
             "investigation_rate_pct", "doses", "coverage_pct", "contacts"]
    zones = data["by_zone"]
    o += ["### Health zones (`zone:`)", ""] + table(["health zone"] + zcols, [[z["health_zone"]] + cells("zone", "health_zone", z, zcols) for z in zones])
    if zones:
        o += ["", f"Example: `{{{{zone:{zones[0]['health_zone']}.rate_per_100k}}}}`", ""]
    wcols = ["population", "confirmed", "rate_per_100k", "confirmed_period", "confirmed_previous", "deaths", "investigation_rate_pct", "coverage_pct"]
    wards = sorted(data["by_ward"], key=lambda r: (-r["confirmed"], r["ward"]))
    o += ["### Wards (`ward:`), most confirmed cases first", ""] + table(["ward", "health zone"] + wcols, [[w["ward"], w["health_zone"]] + cells("ward", "ward", w, wcols) for w in wards])
    if wards:
        o += ["", f"Example: `{{{{ward:{wards[0]['ward']}.confirmed}}}}`. Other columns that can be cited: suspected, admissions, alerts, investigated, validated, doses, contacts.",
              "Rates in wards with small populations move a long way on a few cases; say so if you single one out.", ""]
    acols = ["confirmed", "population", "rate_per_100k", "admitted", "admitted_pct", "deaths"]
    o += ["### Age groups (`age:`), confirmed cases", ""] + table(["age group"] + acols, [[a["age_group"]] + cells("age", "age_group", a, acols) for a in data["by_age_group"]])
    o += ["", "Example: `{{age:0-4.rate_per_100k}}`. Do not cite a cell shown as n/a.", ""]
    o += ["### Sex (`sex:`), confirmed cases", ""] + table(["sex", "confirmed"], [[r["sex"], fmt(r["confirmed"], "int")] for r in data["by_sex"]])
    o += ["", "Example: `{{sex:Female.confirmed}}`", ""]
    hcols = ["hospitals", "beds", "estimated_patients", "use_pct"]
    o += ["### Hospitals (`hospital:`), estimated from the line list", ""] + table(["group"] + hcols, [[h["group"]] + cells("hospital", "group", h, hcols) for h in data["hospitals"]])
    o += ["", "Example: `{{hospital:Referral hospital.use_pct}}`. These are estimates, not bed returns; say so wherever they are cited.", ""]

    o += ["## Read only: week by week", "",
          "Weeks start on Monday. A part week has fewer than seven days of data and cannot be compared with a full week. "
          "Weeks marked incomplete will rise as reports and test results arrive: **never describe them as a fall**.", ""]
    rows = []
    for w in data["series"]["weekly"]:
        notes = []
        if w["partial_week"]:
            notes.append(f"part week, {w['days_in_extract']} days")
        if w["onset_provisional"]:
            notes.append("onset counts incomplete")
        if w["reporting_provisional"]:
            notes.append("reporting counts incomplete")
        rows.append([short_date(w["week_start"]), fmt(w["confirmed_by_onset"], "int"), fmt(w["confirmed_by_reporting"], "int"), fmt(w["suspected_by_reporting"], "int"),
                     fmt(w["validated"], "int"), fmt(w["admissions"], "int"), fmt(w["deaths"], "int"), fmt(w["doses"], "int"),
                     fmt(w["positivity_by_reporting_pct"], "pct"), "; ".join(notes)])
    o += table(["week starting", "confirmed by onset", "confirmed by reporting", "awaiting test by reporting", "validated alerts", "admissions", "deaths",
                "vaccine doses", "tests positive", "notes"], rows)
    o += ["", "## Read only: from alert to confirmed case", ""]
    o += table(["stage", "cumulative", "this period"], [[f["stage"], fmt(f["cumulative"], "int"), fmt(f["period"], "int")] for f in data["funnel"]])
    o += ["", "## Read only: contacts by status in the register", ""]
    o += table(["status", "contacts"], [[c["status"], fmt(c["contacts"], "int")] for c in data["contacts_by_status"]])
    o += ["", "## Figures from other analyses", "",
          "This brief holds only what this skill counted itself. It gives no reproduction number, projection, adjusted fatality or vaccine effect.",
          "Take those from the outputs of the analyses that estimated them, when they exist: type the figure with its interval, and cite the file",
          "that holds it with a data-source attribute (references/composing.md). If no analysis supplied one, do not give one.", ""]
    return "\n".join(o)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--indicators", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    import json
    with open(a.indicators, encoding="utf-8") as f:
        text = brief(json.load(f))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"Wrote {a.out} ({len(text.splitlines())} lines). Read it before writing the report.")


if __name__ == "__main__":
    main()
