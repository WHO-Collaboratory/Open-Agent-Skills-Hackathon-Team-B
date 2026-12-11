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


def mapping_fixture(proj):
    """One confirmed mapping config per extracted CSV (what data-mapping-configs hands over)."""
    out = os.path.join(proj, "outputs", "03_mapping")
    os.makedirs(out, exist_ok=True)
    ext = os.path.join(proj, "outputs", "02_extract")
    for wb in os.listdir(ext):
        for f in os.listdir(os.path.join(ext, wb)):
            if not f.endswith(".csv") or f.startswith("_"):
                continue
            with open(os.path.join(ext, wb, f), encoding="utf-8") as fh:
                header = next(csv.reader(fh))
            cat = {"case_type", "sex", "outcome", "vaccination_status", "status", "result", "type", "contact_sex",
                   "health_zone", "ward", "hospital", "age_group", "origin", "destination"}
            cfg = {"schema_version": "1.0", "dataset_name": f[:-4], "source_file": f"outputs/02_extract/{wb}/{f}",
                   "dataset_role": "metadata" if f == "data_dictionary.csv" else "transactional",
                   "naming_convention": "lowercase_snake_case",
                   "created_at": "2026-12-11T00:00:00Z", "updated_at": "2026-12-11T00:00:00Z",
                   "columns": [{"source_column": h, "target_column": h.lower().replace(" ", "_") or f"col{i}",
                                "inferred_type": "categorical" if h in cat else "string", "nullable": True,
                                "contains_pii": h in ("case_name", "id", "from", "to", "contact_name", "named_by", "participant_id"),
                                "status": "confirmed", "confidence": "high",
                                "reference_dataset": ("areas.ward" if h in ("ward", "health_zone", "origin", "destination", "hospital")
                                                      else ("code_list." + h if h in cat else None))}
                               for i, h in enumerate(header)],
                   "reference_datasets": [], "decisions": []}
            json.dump(cfg, open(os.path.join(out, f[:-4] + ".json"), "w"), indent=1)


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
            s["reads"].append("raw_workbook")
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
