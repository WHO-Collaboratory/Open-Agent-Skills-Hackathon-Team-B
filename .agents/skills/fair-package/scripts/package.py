#!/usr/bin/env python3
"""Package a pipeline run as an RO-Crate 1.2 (Process Run Crate conventions) in outputs/90_package/.

  python package.py [--project .]

Reads the run's settings (`fair` block: title, description, license, creators, keywords) and
every stage that passed its gate. Writes outputs/90_package/crate/ (files mirror the project's
paths), ro-crate-metadata.json, ro-crate-preview.html, README.md, formal/verify.py, and
outputs/90_package/package_report.json (result PASS only if the crate checks itself clean).
Row-level data (raw inputs, CSV/XLSX/Parquet of row-level stages) is withheld unless
settings.row_level_data == "include": a withheld file is described by path, size and sha256.
Exit 0 PASS · 1 FAIL · 4 missing settings (a person decides licence, creators, row-level policy).
"""
import argparse
import csv
import datetime as dt
import glob
import html
import json
import mimetypes
import os
import shutil
import sys
for _s in (sys.stdout, sys.stderr):  # Windows consoles and pipes may not be UTF-8: never crash on a symbol
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass

sys.dont_write_bytecode = True  # keep skill folders free of caches (their digests are recorded)

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SKILLS, "pipeline-harness", "scripts"))
import pipeline_lib as L  # noqa: E402

CTX = "https://w3id.org/ro/crate/1.2/context"
PROFILE = "https://w3id.org/ro/wfrun/process/0.5"
ROW_EXT = (".csv", ".tsv", ".xlsx", ".xls", ".parquet", ".feather", ".rds", ".sqlite", ".duckdb")
NEVER = ("pii_fingerprints.json",)          # salted hashes of names: never published
MIME = {".csv": "text/csv", ".md": "text/markdown", ".json": "application/json", ".smt2": "text/plain",
        ".nt": "application/n-triples", ".ttl": "text/turtle", ".jsonl": "application/jsonl",
        ".py": "text/x-python", ".R": "text/plain", ".yaml": "application/yaml", ".html": "text/html",
        ".geojson": "application/geo+json", ".png": "image/png", ".xlsx":
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".txt": "text/plain"}


def mime(p):
    ext = os.path.splitext(p)[1]
    return MIME.get(ext) or mimetypes.guess_type(p)[0] or "application/octet-stream"


def dictionary(P):
    """{(table, column): description} from the data dictionary, and the mapping configs' types."""
    desc, types = {}, {}
    hits = glob.glob(os.path.join(P.stage_dir("extract"), "*", "data_dictionary.csv"))
    if hits:
        with open(hits[0], encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if (r.get("column") or "").strip():
                    desc[(r["sheet"].strip().lower(), r["column"].strip())] = (r.get("description") or "").strip()
    for p in glob.glob(os.path.join(P.stage_dir("mapping"), "*.json")):
        try:
            cfg = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        t = (cfg.get("dataset_name") or "").lower()
        for c in cfg.get("columns", []):
            types[(t, c.get("source_column"))] = c.get("inferred_type")
            types[(t, c.get("target_column"))] = c.get("inferred_type")
            if c.get("target_column") and (t, c["source_column"]) in desc:
                desc.setdefault((t, c["target_column"]), desc[(t, c["source_column"])])
    return desc, types


def table_of(path):
    b = os.path.basename(path)[:-4].lower()
    for pre in ("cleaned_dates_", "cleaned_", "date_flags_"):
        if b.startswith(pre):
            b = b[len(pre):]
    return b.replace("_deduplicated", "")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=".")
    a = ap.parse_args(argv)
    P = L.Project(a.project)
    settings = P.settings()
    fair = settings.get("fair") or {}
    missing = [k for k in ("title", "description", "license", "creators", "keywords") if not fair.get(k)]
    if missing:
        print("A person decides these before packaging; set them with\n"
              "  harness.py init is done, so edit outputs/00_pipeline/settings.json → \"fair\": {...}\n"
              f"missing: {', '.join(missing)}")
        return 4
    if not str(fair["license"]).startswith(("http://", "https://")):
        print("fair.license must be an IRI, e.g. https://creativecommons.org/licenses/by/4.0/")
        return 4
    include_rows = settings.get("row_level_data", "reference_only") == "include"
    pkg = P.stage_dir("package")
    crate = os.path.join(pkg, "crate")
    if os.path.isdir(crate):
        shutil.rmtree(crate)
    os.makedirs(crate)
    lay = P.layout
    row_folders = {s["folder"] for s in lay["stages"] if s.get("row_level")}
    graph, parts, files = [], [], {}

    def add_file(src, rel, description, extra=None):
        dst = os.path.join(crate, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        e = {"@id": rel, "@type": "File", "name": os.path.basename(rel), "description": description,
             "encodingFormat": mime(rel), "contentSize": str(os.path.getsize(dst)), "sha256": L.sha256_file(dst)}
        if extra:
            e.update(extra)
        files[rel] = e
        parts.append({"@id": rel})
        return e

    def withheld(src, rel, why):
        e = {"@id": f"#withheld/{rel}", "@type": "CreativeWork", "name": rel,
             "description": f"Withheld from this crate ({why}). Identified by its checksum.",
             "contentSize": str(os.path.getsize(src)), "sha256": L.sha256_file(src),
             "conditionsOfAccess": "Row-level outbreak data: available from the data owner on request."}
        graph.append(e)
        parts.append({"@id": e["@id"]})

    desc, types = dictionary(P)
    variables = {}

    def measured(path, rel):
        t = table_of(path)
        out = []
        try:
            header = L.csv_header(path)
        except Exception:
            return None
        if not any((t, h) in desc for h in header):
            return None
        for h in header:
            base = h[:-7] if h.endswith("__clean") else (h[:-5] if h.endswith("__raw") else h)
            vid = f"#var/{t}/{h}"
            if vid not in variables:
                v = {"@id": vid, "@type": "PropertyValue", "name": h, "propertyID": f"{t}.{h}"}
                d = desc.get((t, h)) or desc.get((t, base))
                if d:
                    v["description"] = d
                if types.get((t, base)):
                    v["valueReference"] = types[(t, base)]
                variables[vid] = v
            out.append({"@id": vid})
        return out

    # ---- inputs: briefing and boundaries copied, workbooks withheld unless allowed
    man = json.load(open(os.path.join(P.pipe, "input_manifest.json"), encoding="utf-8"))
    for iid, fl in man["inputs"].items():
        spec = lay["inputs"][iid]
        for rel in fl:
            src = os.path.join(P.root, rel)
            if not os.path.exists(src):
                continue
            if spec.get("row_level") and not include_rows:
                withheld(src, rel, "raw or processed row-level data")
            else:
                add_file(src, rel, f"Input '{iid}' of the run", {"additionalType": iid})
    # ---- pipeline records
    for src in L.files_under(P.pipe):
        rel = P.rel(src)
        if os.path.basename(src) in NEVER:
            continue
        add_file(src, rel, "Pipeline record (settings, manifests, gate results, formal and semantic results, approvals, log)")
    # ---- stage outputs
    passed = []
    for s in lay["stages"]:
        sid = s["id"]
        if sid in ("pipeline", "package"):
            continue
        rec = P.record(sid)
        if not rec or rec.get("status") not in ("passed", "approved"):
            continue
        passed.append((s, rec))
        folder_rel = f"{lay['outputs_root']}/{s['folder']}/"
        graph.append({"@id": folder_rel, "@type": "Dataset", "name": f"Stage {sid} ({s['folder']})",
                      "description": f"Outputs of stage '{sid}' as its gate passed them (digest {rec['outputs_digest']})."})
        parts.append({"@id": folder_rel})
        for src in L.files_under(P.stage_dir(sid)):
            rel = P.rel(src)
            row = s.get("row_level") and src.lower().endswith(ROW_EXT)
            if row and not include_rows:
                withheld(src, rel, f"row-level output of stage '{sid}'")
                continue
            extra = {}
            if src.endswith(".csv"):
                vm = measured(src, rel)
                if vm:
                    extra["variableMeasured"] = vm
            add_file(src, rel, f"Output of stage '{sid}'", extra)
    # ---- research materials: the skills that ran, the harness, the semantic layer, this skill
    used = {"pipeline-harness", "semantic-check", "fair-package"}
    for s, rec in passed:
        used |= {rec.get("skill")} if rec.get("skill") else set(s.get("skills", []))
    for sk in sorted(x for x in used if x):
        d = os.path.join(SKILLS, sk)
        if not os.path.isdir(d):
            continue
        graph.append({"@id": f"#skill-{sk}", "@type": "SoftwareApplication", "name": sk,
                      "description": f"Agent skill '{sk}' (SKILL.md, scripts, references), as used in this run.",
                      "url": f"materials/skills/{sk}/"})
        for src in L.files_under(d):
            if "__pycache__" in src or "/tests/" in src.replace(os.sep, "/"):
                continue
            rel = "materials/skills/" + os.path.relpath(src, SKILLS).replace(os.sep, "/")
            add_file(src, rel, f"Research material: skill '{sk}'")
    # ---- formal re-check script
    vsrc = os.path.join(HERE, "verify_formal.py")
    add_file(vsrc, "formal/verify_formal.py", "Re-runs every Z3 obligation in outputs/00_pipeline/formal/*.smt2 and compares with the recorded results")
    # ---- provenance: one CreateAction per stage, one per gate, one ReviewAction per approval
    for s, rec in passed:
        sid = s["id"]
        sreads, ireads = L.direct_reads(lay, sid)
        obj = [{"@id": f"{lay['outputs_root']}/{P.stage(u)['folder']}/"} for u in sreads
               if (P.record(u) or {}).get("status") in ("passed", "approved")]
        for iid in ireads:
            for rel in man["inputs"].get(iid, {}):
                obj.append({"@id": rel if rel in files else f"#withheld/{rel}"})
        skill = rec.get("skill") or (s.get("skills") or ["unknown"])[0]
        graph.append({"@id": f"#stage-{sid}", "@type": "CreateAction", "identifier": sid,
                      "name": f"Run stage {sid}", "instrument": {"@id": f"#skill-{skill}"},
                      "object": obj, "result": [{"@id": f"{lay['outputs_root']}/{s['folder']}/"}],
                      "endTime": rec["time"], "actionStatus": {"@id": "http://schema.org/CompletedActionStatus"}})
        gate_res = [{"@id": r} for r in (f"outputs/00_pipeline/validation/{sid}.json", f"outputs/00_pipeline/formal/{sid}.json",
                                         f"outputs/00_pipeline/formal/{sid}.smt2") if r in files]
        graph.append({"@id": f"#gate-{sid}", "@type": "CreateAction", "name": f"Gate of stage {sid}",
                      "instrument": {"@id": "#skill-pipeline-harness"}, "object": [{"@id": f"#stage-{sid}"}],
                      "result": gate_res, "endTime": rec["time"],
                      "actionStatus": {"@id": "http://schema.org/CompletedActionStatus"}})
        appr = P.approval(sid)
        if appr:
            graph.append({"@id": f"#approver-{sid}", "@type": "Person", "name": appr.get("by")})
            graph.append({"@id": f"#approval-{sid}", "@type": "ReviewAction", "stage": sid,
                          "name": f"Approval of checkpoint {sid}", "agent": {"@id": f"#approver-{sid}"},
                          "object": {"@id": f"#stage-{sid}"}, "endTime": appr.get("time"),
                          "description": appr.get("note") or "approved"})
    # ---- root
    creators = []
    for i, c in enumerate(fair["creators"]):
        cid = c.get("orcid") or f"#creator-{i + 1}"
        graph.append({"@id": cid, "@type": "Person", "name": c["name"], **({"affiliation": c["affiliation"]} if c.get("affiliation") else {})})
        creators.append({"@id": cid})
    aims = os.path.join(P.stage_dir("aims"), "aims.json")
    root = {"@id": "./", "@type": "Dataset", "name": fair["title"], "description": fair["description"],
            "datePublished": dt.date.today().isoformat(), "license": {"@id": fair["license"]},
            "creator": creators, "keywords": fair["keywords"], "conformsTo": {"@id": PROFILE},
            "hasPart": parts, "mentions": [{"@id": f"#stage-{s['id']}"} for s, _ in passed]}
    if os.path.exists(aims) and P.rel(aims) in files:
        root["about"] = {"@id": P.rel(aims)}
    meta = {"@context": CTX, "@graph": [
        {"@id": "ro-crate-metadata.json", "@type": "CreativeWork", "conformsTo": {"@id": "https://w3id.org/ro/crate/1.2"},
         "about": {"@id": "./"}},
        root, {"@id": PROFILE, "@type": "CreativeWork", "name": "Process Run Crate", "version": "0.5"}]
        + list(files.values()) + list(variables.values()) + graph}
    json.dump(meta, open(os.path.join(crate, "ro-crate-metadata.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    # ---- preview and README
    rows = "".join(f"<tr><td>{html.escape(r)}</td><td>{html.escape(e['description'])}</td><td>{e['contentSize']}</td></tr>"
                   for r, e in sorted(files.items()) if not r.startswith("materials/"))
    open(os.path.join(crate, "ro-crate-preview.html"), "w", encoding="utf-8").write(
        f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{html.escape(fair['title'])}</title>"
        f"<script type='application/ld+json'>{json.dumps(meta)[:2_000_000]}</script></head><body>"
        f"<h1>{html.escape(fair['title'])}</h1><p>{html.escape(fair['description'])}</p>"
        f"<p>Licence: <a href='{html.escape(fair['license'])}'>{html.escape(fair['license'])}</a></p>"
        f"<table><tr><th>File</th><th>What</th><th>Bytes</th></tr>{rows}</table></body></html>")
    # ---- self-check (the gate repeats this independently)
    problems = []
    on_disk = set()
    for f in L.files_under(crate):
        rel = os.path.relpath(f, crate).replace(os.sep, "/")
        if rel not in ("ro-crate-metadata.json", "ro-crate-preview.html"):
            on_disk.add(rel)
    if on_disk != set(files):
        problems.append(f"files and entities differ: {sorted(on_disk ^ set(files))[:5]}")
    for rel, e in files.items():
        if L.sha256_file(os.path.join(crate, rel)) != e["sha256"]:
            problems.append(f"checksum differs: {rel}")
    report = {"result": "PASS" if not problems else "FAIL", "created": L.now(), "files": len(files),
              "withheld": sum(1 for g in graph if str(g.get("@id", "")).startswith("#withheld/")),
              "stages": [s["id"] for s, _ in passed], "row_level_data": "include" if include_rows else "reference_only",
              "problems": problems}
    json.dump(report, open(os.path.join(pkg, "package_report.json"), "w", encoding="utf-8"), indent=2)
    print(f"crate: {len(files)} files, {report['withheld']} withheld, {len(passed)} stages → {P.rel(crate)}  [{report['result']}]")
    for p in problems:
        print(f"  ✗ {p}")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
