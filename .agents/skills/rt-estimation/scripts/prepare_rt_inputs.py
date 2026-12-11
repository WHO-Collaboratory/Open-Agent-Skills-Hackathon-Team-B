#!/usr/bin/env python3
"""Flat input files for rt-estimation's R scripts, from the pipeline's published dataset.

  python .agents/skills/rt-estimation/scripts/prepare_rt_inputs.py
      --published outputs/12_export/published --out outputs/32_rt/inputs
      [--case-table linelist] [--confirmed "Confirmed case"] [--negative "Not a case"] [--suspected "Suspected case"]

Scenario-agnostic: columns are found by their role in published/schema.json
(pipeline-harness/references/roles.yaml), never by name. The case table is the table with an
onset_date and a classification column (or --case-table). Classification values are matched
case-insensitively: by default "confirm" means confirmed, "not a case"/"negative"/"ruled out"
negative, "suspect" suspected; give the exact values with the options when they differ.

Writes (all PII-free: dates, classes and counts only):
  cases_confirmed.csv   onset_date, report_date            -> estimate_rt.R --input --date-col onset_date --report-col report_date
  incidence.csv         date, cases (confirmed, by onset)  -> estimate_rt.R --incidence
  si_pairs.csv          onset_infector, onset_infectee     -> fit_delay.R --primary onset_infector --secondary onset_infectee
  incubation.csv        exposure_start, exposure_end, onset -> fit_delay.R --primary-lower/--primary-upper/--secondary
  tests.csv             date_onset, result                 -> check_ascertainment.R --tests
  pending.csv           date_reporting                     -> check_ascertainment.R --pending
  prepare_rt_inputs_report.json   what was found, used and dropped, and why
Infector-infectee pairs come from every table with a person_link column whose links_to is the
case table's person column, together with that table's own person column: both people must be
found exactly once in the case table with an onset date; ambiguous names are dropped and counted.
"""
import argparse
import collections
import csv
import json
import os
import re
import sys

sys.dont_write_bytecode = True
csv.field_size_limit(min(sys.maxsize, 2**31 - 1))
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def read(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        return list(r)


def by_role(spec, role):
    return [c["name"] for c in spec["columns"] if c.get("role") == role]


def write(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    return len(rows)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--published", default="outputs/12_export/published")
    ap.add_argument("--out", default="outputs/32_rt/inputs")
    ap.add_argument("--case-table")
    ap.add_argument("--confirmed", action="append")
    ap.add_argument("--negative", action="append")
    ap.add_argument("--suspected", action="append")
    a = ap.parse_args(argv)
    schema = json.load(open(os.path.join(a.published, "schema.json"), encoding="utf-8"))
    tables = schema["tables"]
    case_t = a.case_table or next((t for t, s in tables.items() if by_role(s, "onset_date") and by_role(s, "classification")), None)
    if not case_t:
        sys.exit("no table with an onset_date and a classification column in schema.json: give --case-table")
    cs = tables[case_t]
    col = {r: (by_role(cs, r) or [None])[0] for r in ("onset_date", "report_date", "classification", "test_date",
                                                     "exposure_start", "exposure_end", "person_name", "record_id")}
    rows = read(os.path.join(a.published, cs["file"]))

    def cls(v):
        v = (v or "").strip().lower()
        if a.confirmed:
            if v in {x.lower() for x in a.confirmed}:
                return "confirmed"
        elif "confirm" in v:
            return "confirmed"
        if a.negative:
            if v in {x.lower() for x in a.negative}:
                return "negative"
        elif v in ("not a case", "negative", "ruled out") or "not a case" in v or "ruled" in v:
            return "negative"
        if a.suspected:
            if v in {x.lower() for x in a.suspected}:
                return "suspected"
        elif "suspect" in v:
            return "suspected"
        return "other"

    def d(r, k):
        v = (r.get(col[k]) or "").strip() if col[k] else ""
        return v if ISO.match(v) else ""

    os.makedirs(a.out, exist_ok=True)
    rep = {"published": a.published, "case_table": case_t, "columns_by_role": col, "classes": collections.Counter(), "files": {}}
    conf = []
    for r in rows:
        k = cls(r.get(col["classification"]))
        rep["classes"][k] += 1
        if k == "confirmed":
            conf.append(r)
    rep["files"]["cases_confirmed.csv"] = write(os.path.join(a.out, "cases_confirmed.csv"), ["onset_date", "report_date"],
                                                [[d(r, "onset_date"), d(r, "report_date")] for r in conf])
    inc = collections.Counter(d(r, "onset_date") for r in conf if d(r, "onset_date"))
    rep["files"]["incidence.csv"] = write(os.path.join(a.out, "incidence.csv"), ["date", "cases"], sorted(inc.items()))
    rep["confirmed_without_onset"] = sum(1 for r in conf if not d(r, "onset_date"))
    # incubation: exposure window and onset
    if col["exposure_start"] and col["exposure_end"]:
        inc_rows = [[d(r, "exposure_start"), d(r, "exposure_end"), d(r, "onset_date")] for r in conf
                    if d(r, "exposure_start") and d(r, "exposure_end") and d(r, "onset_date")]
        rep["files"]["incubation.csv"] = write(os.path.join(a.out, "incubation.csv"), ["exposure_start", "exposure_end", "onset"], inc_rows)
    # tests and pending
    test_rows = []
    for r in rows:
        k = cls(r.get(col["classification"]))
        if k in ("confirmed", "negative"):
            dt_ = d(r, "test_date") or d(r, "onset_date")
            if dt_:
                test_rows.append([dt_, "positive" if k == "confirmed" else "negative"])
    rep["files"]["tests.csv"] = write(os.path.join(a.out, "tests.csv"), ["date_onset", "result"], test_rows)
    rep["files"]["pending.csv"] = write(os.path.join(a.out, "pending.csv"), ["date_reporting"],
                                        [[d(r, "report_date")] for r in rows if cls(r.get(col["classification"])) == "suspected" and d(r, "report_date")])
    # serial-interval pairs through declared links
    pairs, dropped = [], collections.Counter()
    pcol = col["person_name"]
    if pcol:
        onset_of = collections.defaultdict(list)
        for r in rows:
            if r.get(pcol):
                onset_of[r[pcol]].append(d(r, "onset_date"))
        for t, s in tables.items():
            links = [c for c in s["columns"] if c.get("role") == "person_link" and c.get("links_to") == f"{case_t}.{pcol}"]
            own = by_role(s, "person_name")
            if t == case_t or not links or not own:
                continue
            for r in read(os.path.join(a.published, s["file"])):
                a_tok, b_tok = r.get(links[0]["name"], ""), r.get(own[0], "")
                if not a_tok or not b_tok:
                    dropped["missing_person"] += 1
                    continue
                oa, ob = onset_of.get(a_tok, []), onset_of.get(b_tok, [])
                if len(oa) != 1 or len(ob) != 1:
                    dropped["not_found_once_in_case_table"] += 1
                    continue
                if not oa[0] or not ob[0]:
                    dropped["no_onset_date"] += 1
                    continue
                pairs.append([oa[0], ob[0]])
            rep.setdefault("pair_tables", []).append(t)
    rep["files"]["si_pairs.csv"] = write(os.path.join(a.out, "si_pairs.csv"), ["onset_infector", "onset_infectee"], pairs)
    rep["pairs_dropped"] = dict(dropped)
    rep["classes"] = dict(rep["classes"])
    json.dump(rep, open(os.path.join(a.out, "prepare_rt_inputs_report.json"), "w", encoding="utf-8"), indent=2)
    for k, v in rep["files"].items():
        print(f"  {k}: {v} rows")
    print(f"  classes in {case_t}: {rep['classes']}; pairs dropped: {rep['pairs_dropped']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
