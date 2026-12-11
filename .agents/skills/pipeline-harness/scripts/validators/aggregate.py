"""Domains 2-4: outputs are tables, figures and documents of aggregates. Checked here:
- every CSV parses with a non-empty header;
- one denominator: in an end-to-end run (settings.analysis_input == "export") the stage's
  _inputs.json (written by `harness.py inputs`) names the published dataset with the checksum it
  has now, and the record count the stage used equals the published count, so no skill
  re-deduplicated or filtered the data silently;
- no record-level arrays: no list of individual ages or dates of birth embedded in a page,
  JSON or table (the privacy scan finds names and ids; this finds what it cannot).
The gate itself scans every file for identifying values."""
import json
import os
import re

from pipeline_lib import read_csv, sha256_file

ARRAY_KEY = re.compile(r"""["']?\b(ages?|age_years|ages_list|dobs?|date_of_birth|birth_?dates?|birth_?years?)\b["']?\s*[:=]\s*\[""", re.I)
NUMBER_OR_DATE = re.compile(r"""\s*["']?(-?\d+(\.\d+)?|\d{4}-\d{2}-\d{2})["']?\s*""")
TEXT = (".html", ".htm", ".json", ".js", ".md", ".txt", ".csv")


def record_arrays(path, limit):
    """Arrays under an age/birth key holding more than `limit` single values."""
    text = open(path, encoding="utf-8", errors="replace").read()
    n = 0
    for m in ARRAY_KEY.finditer(text):
        end = text.find("]", m.end())
        if end < 0:
            continue
        items = [x for x in text[m.end():end].split(",") if x.strip()]
        if len(items) > limit and all(NUMBER_OR_DATE.fullmatch(x) for x in items[:200]):
            n += 1
    return n


def validate(ctx):
    bad = n = 0
    for p in ctx.files("**/*.csv"):
        n += 1
        try:
            h, _ = read_csv(p, limit=5)
            if not h or any(not c.strip() for c in h):
                bad += 1
        except Exception:
            bad += 1
    ctx.fact("n_csv", n)
    ctx.fact("n_csv_malformed", bad)
    ctx.check("csv_well_formed", bad == 0, f"{bad} of {n} CSV file(s) without a proper header")

    # one denominator
    required = ctx.settings.get("analysis_input") == "export"
    ctx.fact("inputs_required", required)
    manifests = ctx.files("**/_inputs.json")
    ctx.fact("n_inputs_manifest_missing", 0 if manifests else 1)
    mism, det = 0, []
    pub = os.path.join(ctx.p.stage_dir("export"), "published")
    schema_p = os.path.join(pub, "schema.json")
    schema = json.load(open(schema_p, encoding="utf-8")) if os.path.exists(schema_p) else {"tables": {}}
    for mp in manifests:
        m = json.load(open(mp, encoding="utf-8"))
        ds = os.path.join(ctx.p.root, m.get("dataset", ""))
        if not os.path.exists(ds) or sha256_file(ds) != m.get("sha256"):
            mism += 1
            det.append(f"{ctx.p.rel(mp)}: dataset missing or changed since it was read")
            continue
        if required and not os.path.abspath(ds).startswith(os.path.abspath(pub)):
            mism += 1
            det.append(f"{ctx.p.rel(mp)}: read {m.get('dataset')}, not the published dataset")
        for t, used in (m.get("records_used") or {}).items():
            want = schema["tables"].get(t, {}).get("rows")
            if required and want is not None and int(used) != int(want):
                mism += 1
                det.append(f"{ctx.p.rel(mp)}: used {used} records of '{t}', the published dataset has {want}"
                           + (f" (reason given: {m['reason'].get(t)})" if isinstance(m.get("reason"), dict) and m["reason"].get(t) else ""))
    ctx.fact("n_inputs_mismatch", mism)
    if required or manifests:
        ctx.check("one_denominator", (manifests or not required) and mism == 0, "; ".join(det[:5]) or
                  ("no _inputs.json (write it with harness.py inputs)" if required and not manifests else ""))

    # record-level arrays
    limit = int(ctx.settings.get("max_value_list", 20))
    arrays = 0
    for p in ctx.files("**/*"):
        if p.lower().endswith(TEXT) and os.path.isfile(p) and os.path.getsize(p) < 200 * 2**20:
            k = record_arrays(p, limit)
            if k:
                arrays += k
                det.append(f"{ctx.p.rel(p)}: {k} list(s) of individual ages or birth dates")
    ctx.fact("n_record_level_arrays", arrays)
    ctx.check("no_record_level_arrays", arrays == 0, "; ".join(d for d in det if "individual" in d)[:400])
