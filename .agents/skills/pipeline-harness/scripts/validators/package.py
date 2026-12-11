"""90_package: recompute the crate's checksums and coverage from the files, not from package_report.json."""
import json
import os

from pipeline_lib import sha256_file


def validate(ctx):
    crate = os.path.join(ctx.dir, "crate")
    meta = json.load(open(os.path.join(crate, "ro-crate-metadata.json"), encoding="utf-8"))
    graph = {e["@id"]: e for e in meta.get("@graph", [])}
    files = set()
    for dp, _, fn in os.walk(crate):
        for f in fn:
            rel = os.path.relpath(os.path.join(dp, f), crate).replace(os.sep, "/")
            if rel not in ("ro-crate-metadata.json", "ro-crate-preview.html"):
                files.add(rel)
    ents = {i for i, e in graph.items() if "File" in (e.get("@type") if isinstance(e.get("@type"), list) else [e.get("@type")])
            and not i.startswith("#") and not i.startswith("http")}
    bad = 0
    for f in files & ents:
        e = graph[f]
        p = os.path.join(crate, f)
        if e.get("sha256") != sha256_file(p) or int(e.get("contentSize", -1)) != os.path.getsize(p):
            bad += 1
    settings = ctx.settings
    allow = settings.get("row_level_data", "reference_only") == "include"
    row_dirs = [x["folder"] for x in ctx.p.layout["stages"] if x.get("row_level")]
    raw_roots = list(ctx.p.layout["read_only"])
    def row_level(f):
        return (any(f.startswith(f"outputs/{d}/") for d in row_dirs) or any(f.startswith(r + "/") for r in raw_roots)) \
            and f.endswith((".csv", ".xlsx", ".parquet"))
    leaks = 0 if allow else sum(1 for f in files if row_level(f))
    passed = {s for s in (x["id"] for x in ctx.p.layout["stages"]) if (ctx.p.record(s) or {}).get("status") in ("passed", "approved")}
    acted = {e.get("identifier") for e in graph.values() if e.get("@type") == "CreateAction"}
    approvals = [s for s in passed if ctx.p.approval(s)]
    reviewed = {e.get("stage") for e in graph.values() if e.get("@type") == "ReviewAction"}
    missing = len(passed - acted - {"package", "pipeline"}) + len(set(approvals) - reviewed)
    ctx.fact("n_files_undescribed", len(files - ents))
    ctx.fact("n_entities_without_file", len(ents - files))
    ctx.fact("n_checksum_mismatch", bad)
    ctx.fact("n_row_level_leaks", leaks)
    ctx.fact("n_stages_without_action", missing)
    ctx.check("crate_files_described", files == ents, f"{len(files - ents)} undescribed, {len(ents - files)} without file")
    ctx.check("checksums_recomputed", bad == 0, f"{bad} mismatch(es)")
