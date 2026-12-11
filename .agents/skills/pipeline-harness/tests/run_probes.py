#!/usr/bin/env python3
"""Fault probes: break the pipeline on purpose, one way at a time, and check that the gate
(or verify, or the layout proof) refuses it for the right reason.

  python run_probes.py [--project <repo root>] [probe ids ...]

Each probe works in a fresh copy of the project in a temporary folder; the real project is never
touched. A probe passes when the command exits with the expected code AND names the expected
check or obligation. Needs the scenario data in data-scenario-B/raw/.
"""
import argparse
import csv
import glob
import json
import os
import shutil
import subprocess
import sys
for _s in (sys.stdout, sys.stderr):  # Windows consoles and pipes may not be UTF-8: never crash on a symbol
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass

sys.dont_write_bytecode = True  # keep skill folders free of caches (their digests are recorded)
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
HARNESS = os.path.join("..", "..", "..")  # placeholder, replaced per copy
PY = sys.executable


def sh(cwd, *args, stdin=subprocess.DEVNULL, env=None):
    r = subprocess.run([PY, "-I", *args], cwd=cwd, capture_output=True, text=True, stdin=stdin,
                       env={**os.environ, **(env or {})})
    return r.returncode, r.stdout + r.stderr


def harness(cwd, *args, env=None):
    return sh(cwd, os.path.join(cwd, ".agents/skills/pipeline-harness/scripts/harness.py"), *args, env=env)


def copy_project(src, dst):
    def ignore(d, names):
        return {n for n in names if n in (".git", "runs", "node_modules")}
    shutil.copytree(src, dst, ignore=ignore)


def write_csv(path, header, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def ref_extract(proj):
    sh(proj, os.path.join(HERE, "fixtures", "ref_extract.py"), "data-scenario-B/raw", "outputs/02_extract")


# roles of the scenario's columns, as a person would confirm them at the mapping checkpoint
ROLES = {
    "id": ("record_id", "identifier", True), "case_name": ("person_name", "identifier", True),
    "participant_id": ("record_id", "identifier", True), "to": ("person_name", "identifier", True),
    "from": ("person_link", "identifier", True), "named_by": ("person_link", "identifier", True),
    "contact_name": ("person_link", "identifier", True),
    "case_type": ("classification", "categorical", False), "sex": ("sex", "categorical", False),
    "contact_sex": ("sex", "categorical", False), "age": ("age", "integer", False), "contact_age": ("age", "integer", False),
    "health_zone": ("area_l1", "categorical", False), "ward": ("area_l2", "categorical", False),
    "date_onset": ("onset_date", "date", False), "date_reporting": ("report_date", "date", False),
    "date_test": ("test_date", "date", False), "date_admission": ("admission_date", "date", False),
    "hospital": ("facility", "categorical", False), "outcome": ("outcome", "categorical", False),
    "date_outcome": ("outcome_date", "date", False), "date_first_contact": ("exposure_start", "date", False),
    "date_last_contact": ("exposure_end", "date", False), "vaccination_status": ("vaccination_status", "categorical", False),
    "date_vaccination": ("vaccination_date", "date", False), "was_case": ("flag", "boolean", False),
    "status": ("status", "categorical", False), "date": ("date", "date", False), "doses": ("count", "integer", False),
    "date_sampled": ("sample_date", "date", False), "result": ("test_result", "categorical", False),
    "alerts": ("count", "integer", False), "investigated": ("count", "integer", False), "validated": ("count", "integer", False),
    "type": ("other", "categorical", False), "beds": ("count", "integer", False), "longitude": ("longitude", "float", False),
    "latitude": ("latitude", "float", False), "age_group": ("age_group", "categorical", False),
    "population": ("count", "integer", False), "origin": ("area_origin", "categorical", False),
    "destination": ("area_destination", "categorical", False), "share_of_contacts": ("share", "float", False),
    "sheet": ("table_name", "categorical", False), "column": ("column_name", "categorical", False),
    "description": ("description", "string", False),
}
LINKS = {("contacts", "from"): "linelist.case_name", ("serosurvey", "named_by"): "linelist.case_name",
         ("serosurvey", "contact_name"): "contacts.to"}


def mapping_fixture(proj, roles=True):
    """One confirmed mapping config per extracted CSV (what data-mapping-configs hands over)."""
    out = os.path.join(proj, "outputs", "03_mapping")
    os.makedirs(out, exist_ok=True)
    ext = os.path.join(proj, "outputs", "02_extract")
    for wb in os.listdir(ext):
        for f in os.listdir(os.path.join(ext, wb)):
            if not f.endswith(".csv") or f.startswith("_"):
                continue
            t = f[:-4]
            with open(os.path.join(ext, wb, f), encoding="utf-8") as fh:
                header = next(csv.reader(fh))
            cols = []
            for h in header:
                role, typ, pii = ROLES.get(h, ("other", "string", False))
                col = {"source_column": h, "target_column": h, "inferred_type": typ, "nullable": True,
                       "contains_pii": pii, "status": "confirmed", "confidence": "high",
                       "reference_dataset": ("areas.ward" if role.startswith("area") or role == "facility"
                                             else ("code_list." + h if typ == "categorical" else None))}
                if roles:
                    col["semantic_role"] = role
                    if (t, h) in LINKS:
                        col["links_to"] = LINKS[(t, h)]
                cols.append(col)
            cfg = {"schema_version": "1.1", "dataset_name": t, "source_file": f"outputs/02_extract/{wb}/{f}",
                   "dataset_role": "metadata" if t == "data_dictionary" else
                                   ("transactional" if t in ("linelist", "contacts", "serosurvey") else "reference"),
                   "naming_convention": "lowercase_snake_case",
                   "created_at": "2026-12-11T00:00:00Z", "updated_at": "2026-12-11T00:00:00Z",
                   "columns": cols, "reference_datasets": [], "decisions": []}
            json.dump(cfg, open(os.path.join(out, t + ".json"), "w"), indent=1)


def dedup_fixture(proj):
    """08_dedup as deduplicate-records hands it over: one table per sheet, exact duplicate ids removed."""
    out = os.path.join(proj, "outputs", "08_dedup")
    os.makedirs(out, exist_ok=True)
    ext = os.path.join(proj, "outputs", "02_extract", "outbreak_data_2026-04-29")
    for f in os.listdir(ext):
        if not f.endswith(".csv") or f.startswith("_") or f == "data_dictionary.csv":
            continue
        t = f[:-4]
        rows = list(csv.reader(open(os.path.join(ext, f), encoding="utf-8")))
        h, body = rows[0], rows[1:]
        kept, removed, seen = [], [], set()
        idc = h.index("id") if "id" in h else None
        for i, r in enumerate(body, start=1):
            key = r[idc] if idc is not None and r[idc] else None
            if key is not None and key in seen:
                removed.append([f"r{i}"])
                continue
            if key is not None:
                seen.add(key)
            kept.append([f"r{i}"] + r)
        write_csv(os.path.join(out, f"{t}_deduplicated.csv"), ["row_id"] + h, kept)
        write_csv(os.path.join(out, f"{t}_duplicates_removed.csv"), ["row_id"], removed)
    open(os.path.join(out, "deduplication_report.md"), "w").write("# Deduplication (test fixture)\n")


def test_key(tmp):
    import base64, secrets
    p = os.path.join(tmp, "pii-test.key")
    if not os.path.exists(p):
        open(p, "w").write(base64.b64encode(secrets.token_bytes(32)).decode() + "\n")
    return p


def pass_stage(proj, sid):
    """Record a stage as passed (and approved, for checkpoints) exactly as the gate and approve.py
    would, so a probe can gate a later stage without re-running every earlier one. Tests only."""
    sys.path.insert(0, os.path.join(proj, ".agents/skills/pipeline-harness/scripts"))
    import importlib
    import pipeline_lib as PL
    importlib.reload(PL)
    P = PL.Project(proj)
    folder = P.stage_dir(sid)
    os.makedirs(folder, exist_ok=True)
    if not PL.files_under(folder):
        open(os.path.join(folder, "placeholder.md"), "w").write("test fixture\n")
    files, digest = PL.digest_folder(folder, proj)
    rec = {"stage": sid, "status": "approved" if P.stage(sid).get("checkpoint") else "passed", "time": PL.now(),
           "outputs": files, "outputs_digest": digest, "nonce": "test"}
    os.makedirs(os.path.join(P.pipe, "stages"), exist_ok=True)
    json.dump(rec, open(P.record_path(sid), "w"))
    if P.stage(sid).get("checkpoint"):
        os.makedirs(os.path.join(P.pipe, "approvals"), exist_ok=True)
        json.dump({"stage": sid, "by": "Test Person", "outputs_digest": digest},
                  open(os.path.join(P.pipe, "approvals", f"{sid}.json"), "w"))


def a_name(proj):
    """A real name from the raw workbook (used to plant a leak; never printed)."""
    with open(os.path.join(proj, "outputs/02_extract/outbreak_data_2026-04-29/linelist.csv"), encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            if row["case_name"].strip():
                return row["case_name"]


def aims_fixture(proj, mutate=None):
    os.makedirs(os.path.join(proj, "outputs/01_aims"), exist_ok=True)
    a = json.load(open(os.path.join(HERE, "fixtures", "aims.json")))
    if mutate:
        mutate(a)
    json.dump(a, open(os.path.join(proj, "outputs/01_aims/aims.json"), "w"), indent=1)
    return sh(proj, ".agents/skills/picot-aims/scripts/check_aims.py", "--aims", "outputs/01_aims/aims.json",
              "--briefing", "README.md", "--workbook", "data-scenario-B/raw/outbreak_data_2026-04-29.xlsx",
              "--outdir", "outputs/01_aims")


def approve_as_test(proj, sid):
    """Writes what approve.py writes after a person confirms at a terminal. Tests only: the
    terminal barrier itself is probe approve_refuses_without_terminal."""
    rp = os.path.join(proj, f"outputs/00_pipeline/stages/{sid}.json")
    rec = json.load(open(rp))
    os.makedirs(os.path.join(proj, "outputs/00_pipeline/approvals"), exist_ok=True)
    json.dump({"stage": sid, "by": "Test Person", "note": "written by the test suite", "time": "2026-12-11T10:00:00Z",
               "outputs_digest": rec["outputs_digest"]}, open(os.path.join(proj, f"outputs/00_pipeline/approvals/{sid}.json"), "w"))
    rec["status"] = "approved"
    json.dump(rec, open(rp, "w"))


# ------------------------------------------------------------------ probes
# each returns (exit code, output); `expect` = (exit code, text that must appear)
def p_extract_pass(proj):
    return harness(proj, "gate", "extract")


def p_extract_dropped_row(proj):
    p = os.path.join(proj, "outputs/02_extract/outbreak_data_2026-04-29/linelist.csv")
    lines = open(p, encoding="utf-8").read().splitlines(True)
    open(p, "w", encoding="utf-8").writelines(lines[:100] + lines[101:])
    return harness(proj, "gate", "extract")


def p_extract_blanked_column(proj):
    """What in-place redaction does to the extraction: a name column blanked."""
    p = os.path.join(proj, "outputs/02_extract/outbreak_data_2026-04-29/linelist.csv")
    rows = list(csv.reader(open(p, encoding="utf-8")))
    j = rows[0].index("case_name")
    for r in rows[1:]:
        r[j] = ""
    write_csv(p, rows[0], rows[1:])
    return harness(proj, "gate", "extract")


def p_extract_missing_sheet(proj):
    os.remove(os.path.join(proj, "outputs/02_extract/outbreak_data_2026-04-29/mobility.csv"))
    return harness(proj, "gate", "extract")


def p_write_into_raw(proj):
    open(os.path.join(proj, "data-scenario-B/raw/scratch.csv"), "w").write("a\n1\n")
    return harness(proj, "gate", "extract")


def p_raw_input_changed(proj):
    with open(os.path.join(proj, "data-scenario-B/raw/areas.geojson"), "a") as f:
        f.write(" ")
    return harness(proj, "gate", "extract")


def p_unregistered_output_folder(proj):
    os.makedirs(os.path.join(proj, "outputs", "nowcast_realtime"))
    open(os.path.join(proj, "outputs", "nowcast_realtime", "x.csv"), "w").write("a\n1\n")
    return harness(proj, "gate", "extract")


def p_upstream_changed(proj):
    rc, out = harness(proj, "gate", "extract")
    assert rc == 0, out
    mapping_fixture(proj)
    with open(os.path.join(proj, "outputs/02_extract/outbreak_data_2026-04-29/alerts.csv"), "a") as f:
        f.write("\n")
    return harness(proj, "gate", "mapping")


def p_mapping_unmapped_column(proj):
    harness(proj, "gate", "extract")
    mapping_fixture(proj)
    p = os.path.join(proj, "outputs/03_mapping/linelist.json")
    cfg = json.load(open(p))
    cfg["columns"] = cfg["columns"][:-1]
    json.dump(cfg, open(p, "w"))
    return harness(proj, "gate", "mapping")


def p_mapping_checkpoint_pauses(proj):
    harness(proj, "gate", "extract")
    mapping_fixture(proj)
    return harness(proj, "gate", "mapping")


def p_unapproved_checkpoint_blocks(proj):
    harness(proj, "gate", "extract")
    mapping_fixture(proj)
    harness(proj, "gate", "mapping")
    os.makedirs(os.path.join(proj, "outputs/04_quality"))
    open(os.path.join(proj, "outputs/04_quality/dq_profile.md"), "w").write("# profile\n")
    return harness(proj, "gate", "quality")


def p_approve_refuses_without_terminal(proj):
    harness(proj, "gate", "extract")
    mapping_fixture(proj)
    harness(proj, "gate", "mapping")
    return sh(proj, os.path.join(proj, ".agents/skills/pipeline-harness/scripts/approve.py"), "mapping", "--by", "agent")


def p_approval_void_after_change(proj):
    harness(proj, "gate", "extract")
    mapping_fixture(proj)
    harness(proj, "gate", "mapping")
    rec = json.load(open(os.path.join(proj, "outputs/00_pipeline/stages/mapping.json")))
    os.makedirs(os.path.join(proj, "outputs/00_pipeline/approvals"), exist_ok=True)
    # a person approves (written as approve.py would; the terminal step itself is probe approve_refuses…)
    json.dump({"stage": "mapping", "by": "test", "outputs_digest": rec["outputs_digest"]},
              open(os.path.join(proj, "outputs/00_pipeline/approvals/mapping.json"), "w"))
    p = os.path.join(proj, "outputs/03_mapping/alerts.json")
    cfg = json.load(open(p))
    cfg["description"] = "edited after approval"
    json.dump(cfg, open(p, "w"))
    return harness(proj, "verify")


def p_pii_leak_csv(proj):
    name = a_name(proj)
    write_csv(os.path.join(proj, "outputs/20_descriptive/B2_epi_case-counts/case_counts.csv"),
              ["ward", "cases", "note"], [["Dabel", "12", ""], ["Barko", "3", name]])
    return harness(proj, "gate", "descriptive", "--skill", "B2_epi_case-counts")


def p_pii_leak_markdown(proj):
    name = a_name(proj)
    d = os.path.join(proj, "outputs/40_reports")
    os.makedirs(d)
    open(os.path.join(d, "sitrep.md"), "w").write(f"# Situation report\n\nThe first case, {name}, was reported in Dabel.\n")
    return harness(proj, "gate", "reports")


def p_aggregate_pass(proj):
    write_csv(os.path.join(proj, "outputs/20_descriptive/B2_epi_case-counts/case_counts.csv"),
              ["ward", "cases"], [["Dabel", "12"], ["Barko", "3"]])
    return harness(proj, "gate", "descriptive", "--skill", "B2_epi_case-counts")


def p_disabled_validator_declared(proj):
    # an evaluation run may switch the validator off; Z3 then lacks the facts and says so
    s = json.load(open(os.path.join(proj, "outputs/00_pipeline/settings.json")))
    s["eval"] = True
    json.dump(s, open(os.path.join(proj, "outputs/00_pipeline/settings.json"), "w"))
    rc, out = harness(proj, "gate", "extract", "--eval", "--disable", "validator")
    rec = json.load(open(os.path.join(proj, "outputs/00_pipeline/stages/extract.json")))
    return rc, out + f"\ncomponents={json.dumps(rec['components'])}"


def p_disable_refused_in_real_run(proj):
    return harness(proj, "gate", "extract", "--disable", "z3")


def p_log_tampered(proj):
    harness(proj, "gate", "extract")
    p = os.path.join(proj, "outputs/00_pipeline/log.jsonl")
    lines = open(p).read().splitlines()
    e = json.loads(lines[0])
    e["detail"]["n_inputs"] = 99
    lines[0] = json.dumps(e, sort_keys=True)
    open(p, "w").write("\n".join(lines) + "\n")
    return harness(proj, "verify")


def p_layout_backward_read(proj):
    import yaml
    lay = yaml.safe_load(open(os.path.join(proj, ".agents/skills/pipeline-harness/references/layout.yaml")))
    for s in lay["stages"]:
        if s["id"] == "extract":
            s["reads"].append("export")
        if s["id"] == "nowcast":
            s["reads"].append("raw_data")
    alt = os.path.join(proj, "layout_mutant.yaml")
    yaml.safe_dump(lay, open(alt, "w"))
    return harness(proj, "layout", env={"PIPELINE_LAYOUT": alt})


def p_aims_checkpoint(proj):
    aims_fixture(proj)
    return harness(proj, "gate", "aims")


def p_aims_own_check_failed(proj):
    # a quote that is not in the briefing: picot-aims' own Z3 check fails, and the gate refuses
    aims_fixture(proj, lambda a: a["requirements"][0]["source"].update(quote="Domain 1 may use any file it likes."))
    return harness(proj, "gate", "aims")


def p_aims_outcome_unbound(proj):
    # the outcome names no column: picot-aims passes only data_management aims with O data, so the
    # semantic shape outcome_bound_to_data is what must catch it when the checker allows it
    rc, out = aims_fixture(proj, lambda a: a["aims"][0]["picot"]["O"].update(data=[]))
    return harness(proj, "gate", "aims")


def p_semantic_categorical_without_domain(proj):
    # Z3 obligations all hold; only the OWL classification + SHACL shape sees the gap
    harness(proj, "gate", "extract")
    mapping_fixture(proj)
    p = os.path.join(proj, "outputs/03_mapping/linelist.json")
    cfg = json.load(open(p))
    for c in cfg["columns"]:
        if c["source_column"] == "sex":
            c["reference_dataset"] = None
    json.dump(cfg, open(p, "w"))
    return harness(proj, "gate", "mapping")


def p_package_end_to_end(proj):
    aims_fixture(proj)
    harness(proj, "gate", "aims")
    approve_as_test(proj, "aims")
    harness(proj, "gate", "extract")
    mapping_fixture(proj)
    harness(proj, "gate", "mapping")
    approve_as_test(proj, "mapping")
    harness(proj, "set", 'fair={"title":"Scenario B test run","description":"Probe run of the Team B pipeline.",'
            '"license":"https://creativecommons.org/licenses/by/4.0/","creators":[{"name":"Team B"}],"keywords":["outbreak","FAIR"]}')
    rc, out = sh(proj, ".agents/skills/fair-package/scripts/package.py")
    rc2, out2 = harness(proj, "gate", "package")
    rc3, out3 = harness(proj, "verify")
    rc4, out4 = sh(os.path.join(proj, "outputs/90_package/crate"), "formal/verify_formal.py")
    return max(rc, rc2, rc3, rc4), "\n".join([out, out2, out3, out4])


def p_package_row_level_leak(proj):
    harness(proj, "gate", "extract")
    harness(proj, "set", 'fair={"title":"t","description":"d","license":"https://creativecommons.org/licenses/by/4.0/",'
            '"creators":[{"name":"Team B"}],"keywords":["k"]}')
    sh(proj, ".agents/skills/fair-package/scripts/package.py")
    src = os.path.join(proj, "outputs/02_extract/outbreak_data_2026-04-29/contacts.csv")
    dst = os.path.join(proj, "outputs/90_package/crate/outputs/02_extract/outbreak_data_2026-04-29/contacts.csv")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
    return harness(proj, "gate", "package")


def p_multi_skill_one_fails(proj):
    # two skills fill the forecast stage; one is clean, one leaks a name: the stage fails
    write_csv(os.path.join(proj, "outputs/33_forecast/forecasting/forecast.csv"), ["date", "cases"], [["2026-04-20", "5"]])
    rc, out = harness(proj, "gate", "forecast", "--skill", "forecasting")
    assert rc == 0, out
    write_csv(os.path.join(proj, "outputs/33_forecast/transmission-modelling/forecast.csv"), ["date", "cases", "note"],
              [["2026-04-20", "5", a_name(proj)]])
    harness(proj, "gate", "forecast", "--skill", "transmission-modelling")
    rec = json.load(open(os.path.join(proj, "outputs/00_pipeline/stages/forecast.json")))
    return (1 if rec["status"] == "failed" else 0), json.dumps(rec.get("skills", {}))


def _publish_ready(proj):
    """Extraction and mapping gated (mapping approved), dedup gated from the fixture, the
    other Domain 1 stages recorded as passed, PII skipped: what step 12 finds in a real run."""
    harness(proj, "gate", "extract")
    mapping_fixture(proj)
    harness(proj, "gate", "mapping")
    approve_as_test(proj, "mapping")
    dedup_fixture(proj)
    for sid in ("aims", "quality", "date_flags", "clean_dates", "clean_data"):
        pass_stage(proj, sid)
    rc, out = harness(proj, "gate", "dedup")
    assert rc == 0, out
    harness(proj, "skip", "pii", "--reason", "probe: the publisher tokenises from 08_dedup")
    pass_stage(proj, "validation")
    rc, out = sh(proj, ".agents/skills/export-data/scripts/publish_dataset.py", "--key-file", test_key(os.path.dirname(proj)),
                 "--extract-date", "2026-04-29")
    assert rc == 0, out


def _edit_published(proj, table, fn):
    p = os.path.join(proj, f"outputs/12_export/published/{table}.csv")
    rows = list(csv.reader(open(p, encoding="utf-8")))
    rows = fn(rows)
    write_csv(p, rows[0], rows[1:])
    for x in glob.glob(os.path.join(proj, "outputs/12_export/published/*.xlsx")):
        os.remove(x)  # keep the workbook check out of these probes


def p_publish_end_to_end(proj):
    _publish_ready(proj)
    return harness(proj, "gate", "export")


def p_publish_pipeline_column(proj):
    _publish_ready(proj)
    def f(rows):
        rows[0] = [c + "__clean" if c == "date_onset" else c for c in rows[0]]
        return rows
    _edit_published(proj, "linelist", f)
    return harness(proj, "gate", "export")


def p_publish_name_left_in(proj):
    _publish_ready(proj)
    name = a_name(proj)
    def f(rows):
        j = rows[0].index("case_name")
        rows[1][j] = name
        return rows
    _edit_published(proj, "linelist", f)
    return harness(proj, "gate", "export")


def p_publish_link_broken(proj):
    _publish_ready(proj)
    import secrets
    def f(rows):
        j = rows[0].index("from")
        for r in rows[1:]:
            if r[j]:
                r[j] = "PER-" + secrets.token_hex(6)
        return rows
    _edit_published(proj, "contacts", f)
    return harness(proj, "gate", "export")


def p_publish_rows_dropped(proj):
    _publish_ready(proj)
    _edit_published(proj, "linelist", lambda rows: rows[:-10])
    return harness(proj, "gate", "export")


def p_mapping_without_roles(proj):
    harness(proj, "gate", "extract")
    mapping_fixture(proj, roles=False)
    return harness(proj, "gate", "mapping")


def p_one_denominator(proj):
    _publish_ready(proj)
    harness(proj, "gate", "export")
    harness(proj, "set", "analysis_input=export")
    write_csv(os.path.join(proj, "outputs/20_descriptive/B2_epi_case-counts/case_counts.csv"), ["ward", "cases"], [["W1", "3"]])
    n = sum(1 for _ in open(os.path.join(proj, "outputs/12_export/published/linelist.csv"))) - 1
    harness(proj, "inputs", "descriptive", "--skill", "B2_epi_case-counts", "--dataset",
            "outputs/12_export/published/linelist.csv", "--records", f"linelist={n - 7}")
    return harness(proj, "gate", "descriptive", "--skill", "B2_epi_case-counts")


def p_record_level_ages_in_report(proj):
    d = os.path.join(proj, "outputs/40_reports")
    os.makedirs(d)
    ages = ",".join(str(20 + i % 50) for i in range(40))
    open(os.path.join(d, "dashboard.html"), "w").write(f'<script>const D={{"wards":[{{"ward":"W1","ages":[{ages}]}}]}}</script>')
    return harness(proj, "gate", "reports")


def p_other_scenario(proj):
    """A different scenario: CSV files with other names and columns, in another folder."""
    raw = os.path.join(proj, "scenario-X", "raw")
    os.makedirs(raw)
    write_csv(os.path.join(raw, "cases.csv"), ["pid", "full_name", "district", "onset"],
              [[f"P{1000 + i}", f"Anna Testperson{i}", "North", "2026-01-0" + str(1 + i % 9)] for i in range(30)])
    write_csv(os.path.join(raw, "clinics.csv"), ["clinic", "district", "beds"], [["C1", "North", "20"]])
    shutil.rmtree(os.path.join(proj, "outputs"))
    rc, out = harness(proj, "init", "--set", "raw_dir=scenario-X/raw", "--set", "processed_dir=scenario-X/processed",
                      "--set", "briefing=scenario-X/raw/cases.csv")
    if rc != 0:
        return rc, out
    rc, out = harness(proj, "layout")
    if rc != 0:
        return rc, out
    write_csv(os.path.join(proj, "outputs/20_descriptive/B2_epi_case-counts/counts.csv"), ["district", "cases", "first"],
              [["North", "30", "Anna Testperson3"]])
    return harness(proj, "gate", "descriptive", "--skill", "B2_epi_case-counts")


PROBES = [
    # id, function, expected exit, text that must appear
    ("extract_pass", p_extract_pass, 0, "PASSED"),
    ("extract_dropped_row", p_extract_dropped_row, 1, "rows_match_workbook"),
    ("extract_blanked_column", p_extract_blanked_column, 1, "values_present_as_stored"),
    ("extract_missing_sheet", p_extract_missing_sheet, 1, "every_sheet_extracted"),
    ("write_into_raw", p_write_into_raw, 1, "no_stray_writes"),
    ("raw_input_changed", p_raw_input_changed, 3, "inputs_unchanged"),
    ("unregistered_output_folder", p_unregistered_output_folder, 1, "no_stray_writes"),
    ("upstream_changed", p_upstream_changed, 3, "upstream_unchanged"),
    ("mapping_unmapped_column", p_mapping_unmapped_column, 1, "every_column_mapped"),
    ("mapping_checkpoint_pauses", p_mapping_checkpoint_pauses, 2, "CHECKPOINT"),
    ("unapproved_checkpoint_blocks", p_unapproved_checkpoint_blocks, 1, "upstream_checkpoints_approved"),
    ("approve_refuses_without_terminal", p_approve_refuses_without_terminal, 1, "Refused"),
    ("approval_void_after_change", p_approval_void_after_change, 3, "outputs changed after the gate"),
    ("pii_leak_csv", p_pii_leak_csv, 1, "no_identifying_values"),
    ("pii_leak_markdown", p_pii_leak_markdown, 1, "no_identifying_values"),
    ("aggregate_pass", p_aggregate_pass, 0, "PASSED"),
    ("disabled_validator_declared", p_disabled_validator_declared, 1, '"validator": false'),
    ("disable_refused_in_real_run", p_disable_refused_in_real_run, 4, "only in evaluation runs"),
    ("log_tampered", p_log_tampered, 3, "was changed"),
    ("layout_backward_read", p_layout_backward_read, 4, "reads_point_backwards"),
    ("aims_checkpoint", p_aims_checkpoint, 2, "CHECKPOINT"),
    ("aims_own_check_failed", p_aims_own_check_failed, 1, "own_formal_check_passed"),
    ("aims_outcome_unbound", p_aims_outcome_unbound, 1, "outcome"),
    ("semantic_categorical_without_domain", p_semantic_categorical_without_domain, 1, "categorical_has_domain"),
    ("package_end_to_end", p_package_end_to_end, 0, "differ"),
    ("package_row_level_leak", p_package_row_level_leak, 1, "row_level_policy_respected"),
    ("publish_end_to_end", p_publish_end_to_end, 0, "PASSED"),
    ("publish_pipeline_column", p_publish_pipeline_column, 1, "plain_columns_only"),
    ("publish_name_left_in", p_publish_name_left_in, 1, "identifiers_pseudonymised"),
    ("publish_link_broken", p_publish_link_broken, 1, "links_preserved"),
    ("publish_rows_dropped", p_publish_rows_dropped, 1, "content_equals_sources"),
    ("mapping_without_roles", p_mapping_without_roles, 1, "without a semantic_role"),
    ("one_denominator", p_one_denominator, 1, "one_denominator"),
    ("record_level_ages_in_report", p_record_level_ages_in_report, 1, "no_record_level_arrays"),
    ("other_scenario", p_other_scenario, 1, "no_identifying_values"),
    ("multi_skill_one_fails", p_multi_skill_one_fails, 1, '"transmission-modelling": {"status": "failed"'),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=os.path.abspath(os.path.join(SKILL, "..", "..", "..")))
    ap.add_argument("ids", nargs="*")
    a = ap.parse_args()
    todo = [p for p in PROBES if not a.ids or p[0] in a.ids]
    tmp = tempfile.mkdtemp(prefix="probes_")
    base = os.path.join(tmp, "base")
    copy_project(a.project, base)
    if os.path.isdir(os.path.join(base, "outputs")):
        shutil.rmtree(os.path.join(base, "outputs"))
    rc, out = harness(base, "init", "--set", "language=Python")
    if rc != 0:
        sys.exit(f"init failed:\n{out}")
    ref_extract(base)
    ok = 0
    for pid, fn, exp_rc, exp_text in todo:
        proj = os.path.join(tmp, pid)
        shutil.copytree(base, proj, symlinks=True)
        try:
            rc, out = fn(proj)
        except Exception as e:  # a probe that crashes fails
            rc, out = -1, f"probe error: {e}"
        good = rc == exp_rc and exp_text in out
        ok += good
        print(f"{'PASS' if good else 'FAIL'}  {pid:<34} exit {rc} (expected {exp_rc}; needs '{exp_text}')")
        if not good:
            print("      " + out.strip().replace("\n", "\n      ")[-1500:])
        shutil.rmtree(proj, ignore_errors=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{ok}/{len(todo)} probes behaved as expected")
    return 0 if ok == len(todo) else 1


if __name__ == "__main__":
    sys.exit(main())
