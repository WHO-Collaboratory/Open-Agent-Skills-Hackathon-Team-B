#!/usr/bin/env python3
"""pipeline-harness: one data file system and one gate for every stage of the Team B pipeline.

  python harness.py init    [--project .] [--set key=value ...]        start a run
  python harness.py paths   <stage> [--skill NAME]                      where a stage reads and writes
  python harness.py gate    <stage> [--skill NAME]                      check a finished stage
  python harness.py skip    <stage> --reason "..."                      skip an optional stage
  python harness.py set     key=value ...                               change a run setting (logged)
  python harness.py inputs  <stage> [--skill NAME] --dataset F --records table=N   what a Domain 2-4 stage read
  python harness.py status                                              table of every stage
  python harness.py verify                                              re-check the whole run
  python harness.py layout  [--scan]                                    prove layout.yaml; find drift

Exit codes: 0 passed · 1 failed · 2 passed, awaiting a person's approval · 3 integrity failure
(inputs or upstream outputs changed) · 4 usage or layout error.
Evaluation runs only: --eval --disable validator,z3,semantic,privacy,integrity (recorded, never silent).
"""
from __future__ import annotations

import argparse
import fnmatch
import glob
import json
import os
import platform
import re
import secrets
import subprocess
import sys
for _s in (sys.stdout, sys.stderr):  # Windows consoles and pipes may not be UTF-8: never crash on a symbol
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass

sys.dont_write_bytecode = True  # keep skill folders free of caches (their digests are recorded)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pipeline_lib as L  # noqa: E402
import validators  # noqa: E402

COMPONENTS = ["validator", "z3", "semantic", "privacy", "integrity"]
TEXT_EXT = (".csv", ".tsv", ".json", ".md", ".txt", ".html", ".htm", ".smt2", ".yaml", ".yml", ".jsonl")


def die(msg, code=4):
    print(msg, file=sys.stderr)
    sys.exit(code)


def wjson(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False, default=str)


# ================================================================ init
def tree_snapshot(P):
    snap = {"top_level": sorted(os.listdir(P.root)), "read_only": {}}
    for ro in P.read_only():
        base = os.path.join(P.root, ro)
        if os.path.isdir(base):
            for f in L.files_under(base):
                snap["read_only"][P.rel(f)] = L.sha256_file(f)
    return snap


def pii_columns(P, header, sheet):
    cols = set(P.settings().get("pii_columns", []))
    mp = os.path.join(P.stage_dir("mapping"))
    if os.path.isdir(mp):
        for f in glob.glob(os.path.join(mp, "*.json")):
            try:
                cfg = json.load(open(f, encoding="utf-8"))
            except Exception:
                continue
            if (cfg.get("dataset_name") or "").lower() == sheet.lower():
                cols |= {c.get("source_column") for c in cfg.get("columns", []) if c.get("contains_pii")}
    return [h for h in header if h and (h in cols or L.PII_HEADER.search(h))]


def build_fingerprints(P, salt):
    fps, nfps, cols_used = set(), set(), {}
    for iid in ("raw_data", "processed_data"):
        for wb in P.input_files(iid):
            try:
                tables = L.read_table_file(wb)
            except ValueError as e:
                print(f"  note: {e}; its identifying values are not fingerprinted")
                continue
            for sheet, (header, rows) in tables.items():
                if sheet.lower() in ("data_dictionary",):
                    continue
                cols = pii_columns(P, header, sheet)
                if cols:
                    cols_used[f"{os.path.basename(wb)}:{sheet}"] = cols
                for c in cols:
                    j = header.index(c)
                    for r in rows:
                        if j < len(r) and r[j] is not None:
                            v = L.canon_cell(r[j])
                            fp = L.fingerprint(salt, v)
                            if fp:
                                (nfps if v.strip().isdigit() else fps).add(fp)
    # numeric identifiers collide with counts and byte sizes in prose: they are matched only in
    # CSV columns whose header looks like an identifier; names and codes are matched everywhere
    return {"salt": salt, "columns": cols_used, "n": len(fps) + len(nfps), "fingerprints": sorted(fps),
            "numeric_fingerprints": sorted(nfps)}


def package_versions():
    out = {"python": platform.python_version()}
    for m in ("z3", "openpyxl", "yaml", "rdflib", "pyshacl", "owlrl"):
        try:
            mod = __import__(m)
            out[m] = getattr(mod, "__version__", None) or (mod.get_version_string() if m == "z3" else "?")
        except Exception:
            out[m] = None
    return out


def git_commit(root):
    try:
        return subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True,
                              timeout=10).stdout.strip() or None
    except Exception:
        return None


def skills_digest(P):
    skills_root = os.path.dirname(L.SKILL_DIR)
    out = {}
    for name in sorted(os.listdir(skills_root)):
        d = os.path.join(skills_root, name)
        if os.path.isfile(os.path.join(d, "SKILL.md")):
            out[name] = L.digest_folder(d, d)[1]
    return out


def cmd_init(P, a):
    if os.path.exists(os.path.join(P.pipe, "manifest.json")) and not a.resume_ok:
        die(f"A run already exists in {P.rel(P.pipe)}. Use `status`, or move outputs/ away to start a new run.")
    settings = P.settings()
    for kv in a.set or []:
        k, _, v = kv.partition("=")
        try:
            settings[k] = json.loads(v)
        except json.JSONDecodeError:
            settings[k] = v
    settings.setdefault("row_level_data", "reference_only")
    settings.setdefault("clean_exclude_sheets", ["data_dictionary"])
    settings["run_id"] = settings.get("run_id") or L.now().replace(":", "").replace("-", "")
    settings["eval"] = bool(a.eval)
    wjson(os.path.join(P.pipe, "settings.json"), settings)
    inputs = {}
    for iid, spec in P.layout["inputs"].items():
        inputs[iid] = {P.rel(f): {"sha256": L.sha256_file(f), "bytes": os.path.getsize(f)} for f in P.input_files(iid)}
    if not inputs.get("raw_data") and not inputs.get("processed_data"):
        die(f"No input data found in {P.resolve('${raw_dir}')} or {P.resolve('${processed_dir}')}. "
            "Set the folders: init --set raw_dir=<folder> --set processed_dir=<folder>.")
    wjson(os.path.join(P.pipe, "input_manifest.json"), {"created": L.now(), "inputs": inputs})
    wjson(os.path.join(P.pipe, "tree_snapshot.json"), tree_snapshot(P))
    fp = build_fingerprints(P, secrets.token_hex(16))
    wjson(os.path.join(P.pipe, "pii_fingerprints.json"), fp)
    manifest = {"run_id": settings["run_id"], "created": L.now(), "project": os.path.basename(P.root),
                "git_commit": git_commit(P.root), "platform": platform.platform(), "packages": package_versions(),
                "layout_sha256": L.sha256_file(os.path.join(L.REF_DIR, "layout.yaml")),
                "contracts_sha256": L.sha256_file(os.path.join(L.REF_DIR, "contracts.yaml")),
                "skills": skills_digest(P), "eval": bool(a.eval)}
    wjson(os.path.join(P.pipe, "manifest.json"), manifest)
    L.log_event(P, "init", "pipeline", run_id=settings["run_id"], n_inputs=sum(len(v) for v in inputs.values()),
                pii_fingerprints=fp["n"])
    rec = {"stage": "pipeline", "status": "passed", "time": L.now(), "outputs_digest": None}
    wjson(P.record_path("pipeline"), rec)
    print(f"run {settings['run_id']} started in {P.rel(P.pipe)}")
    print(f"  inputs snapshotted: {sum(len(v) for v in inputs.values())} file(s); identifying-value fingerprints: {fp['n']}")
    print("  next: python harness.py paths aims")
    return 0


# ================================================================ paths
def cmd_paths(P, a):
    st = P.stage(a.stage)
    out = P.stage_dir(a.stage)
    if len(st.get("skills", [])) > 1 and a.skill:
        out = os.path.join(out, a.skill)
    sreads, ireads = L.direct_reads(P.layout, a.stage)
    info = {"stage": a.stage, "write_to": P.rel(out), "read_stages": {s: P.rel(P.stage_dir(s)) for s in sreads},
            "read_inputs": {i: [P.rel(f) for f in P.input_files(i)] for i in ireads},
            "pii_policy": st.get("pii"), "checkpoint": bool(st.get("checkpoint")),
            "never_write": P.read_only()}
    if a.mkdir:
        os.makedirs(out, exist_ok=True)
    print(json.dumps(info, indent=2))
    return 0


# ================================================================ gate
def contract_check(P, sid, base, contract):
    missing, bad_cols, det = 0, 0, []
    for o in contract.get("outputs", []):
        hits = [h for h in glob.glob(os.path.join(base, o["glob"]), recursive=True) if os.path.isfile(h)]
        hits = [h for h in hits if os.path.getsize(h) > 0]
        if len(hits) < o.get("min", 1):
            missing += 1
            det.append(f"missing or empty: {o['glob']}")
            continue
        for h in hits:
            if o.get("columns") and h.endswith(".csv"):
                head = [c.strip() for c in L.csv_header(h)]
                lack = [c for c in o["columns"] if c not in head]
                if lack:
                    bad_cols += 1
                    det.append(f"{P.rel(h)}: lacks {', '.join(lack)}")
    return missing, bad_cols, det


def stray_writes(P):
    snap_p = os.path.join(P.pipe, "tree_snapshot.json")
    if not os.path.exists(snap_p):
        return 0, ["no tree snapshot (run init)"]
    snap = json.load(open(snap_p, encoding="utf-8"))
    det = []
    allowed_top = set(snap["top_level"]) | {P.layout["outputs_root"]} | set(P.layout.get("scratch", []))
    allowed_top |= {w["path"].strip("/").split("/")[0] for w in P.layout.get("external_writes", [])}
    for name in os.listdir(P.root):
        if name not in allowed_top:
            det.append(f"new at project root: {name}")
    for ro in P.read_only():
        base = os.path.join(P.root, ro)
        if os.path.isdir(base):
            for f in L.files_under(base):
                r = P.rel(f)
                if r not in snap["read_only"]:
                    det.append(f"new file under read-only {ro}: {r}")
                elif snap["read_only"][r] != L.sha256_file(f):
                    det.append(f"changed under read-only {ro}: {r}")
    folders = {s["folder"] for s in P.layout["stages"]}
    if os.path.isdir(P.out):
        for name in os.listdir(P.out):
            if name not in folders:
                det.append(f"unregistered folder in {P.layout['outputs_root']}/: {name}")
    return len(det), det


def text_candidates(text):
    pieces = re.split(r"[,;|\t\r\n\"<>{}\[\]()=]+", text)
    out = set()
    for pc in pieces:
        pc = pc.strip(" :.'`*_")
        if not pc:
            continue
        out.add(pc)
        words = pc.split()
        for n in (2, 3):
            for i in range(len(words) - n + 1):
                out.add(" ".join(words[i:i + n]))
    return out


def privacy_scan(P, base):
    fp_p = os.path.join(P.pipe, "pii_fingerprints.json")
    if not os.path.exists(fp_p):
        return 0, ["no fingerprints (run init)"]
    fp = json.load(open(fp_p, encoding="utf-8"))
    salt, fps, nfps = fp["salt"], set(fp["fingerprints"]), set(fp.get("numeric_fingerprints", []))
    hits, det = 0, []
    for f in L.files_under(base):
        if not f.lower().endswith(TEXT_EXT) or os.path.getsize(f) > 300 * 2**20 or f.endswith(".enc.json"):
            continue
        n = 0
        try:
            if f.lower().endswith((".csv", ".tsv")):
                import csv
                with open(f, encoding="utf-8-sig", newline="", errors="replace") as fh:
                    rd = csv.reader(fh, delimiter="\t" if f.endswith(".tsv") else ",")
                    header = next(rd, [])
                    idcols = {j for j, h in enumerate(header) if L.PII_HEADER.search(h.strip())}
                    for row in rd:
                        for j, cell in enumerate(row):
                            if not cell:
                                continue
                            h = L.fingerprint(salt, cell)
                            if h in fps or (j in idcols and h in nfps):
                                n += 1
            else:
                text = open(f, encoding="utf-8", errors="replace").read()
                n = sum(1 for c in text_candidates(text) if L.fingerprint(salt, c) in fps)
        except Exception as e:
            det.append(f"{P.rel(f)}: not scanned ({e})")
            continue
        if n:
            hits += n
            det.append(f"{P.rel(f)}: {n} identifying value(s) (values not shown)")
    return hits, det


def integrity(P, sid):
    det, n_in, n_up = [], 0, 0
    man_p = os.path.join(P.pipe, "input_manifest.json")
    man = json.load(open(man_p, encoding="utf-8"))
    for iid, files in man["inputs"].items():
        for rel, meta in files.items():
            p = os.path.join(P.root, rel)
            if not os.path.exists(p) or L.sha256_file(p) != meta["sha256"]:
                n_in += 1
                det.append(f"input changed or gone: {rel}")
    for up in L.ancestors(P.layout, sid):
        rec = P.record(up)
        if not rec or rec.get("status") not in ("passed", "approved") or not rec.get("outputs_digest"):
            continue
        cur = L.digest_folder(P.stage_dir(up), P.root)[1]
        if cur != rec["outputs_digest"]:
            n_up += 1
            det.append(f"outputs of '{up}' changed after its gate")
    return n_in, n_up, det


def upstream_state(P, sid):
    st = P.stage(sid)
    sreads, _ = L.direct_reads(P.layout, sid)
    not_passed, unapproved, det = 0, 0, []
    for up in sreads:
        rec = P.record(up)
        ust = P.stage(up)
        present = os.path.isdir(P.stage_dir(up)) and bool(L.files_under(P.stage_dir(up)))
        required = st["domain"] in (0, 1) and up != "pipeline" and not ust.get("optional") and st["id"] != "package"
        if rec is None and not present and not required:
            continue
        status = (rec or {}).get("status")
        if status not in ("passed", "approved", "skipped", "awaiting_approval"):
            not_passed += 1
            det.append(f"upstream '{up}' has not passed its gate (status: {status or 'never gated'})")
    for up in L.ancestors(P.layout, sid):
        ust, rec = P.stage(up), P.record(up)
        if not ust.get("checkpoint") or not rec or rec.get("status") == "skipped":
            continue
        appr = P.approval(up)
        if not appr or appr.get("outputs_digest") != rec.get("outputs_digest"):
            unapproved += 1
            det.append(f"checkpoint '{up}' not approved for its current outputs (scripts/approve.py {up})")
    return not_passed, unapproved, det


def run_semantic(P, sid, set_name):
    script = os.path.join(os.path.dirname(L.SKILL_DIR), "semantic-check", "scripts", "check.py")
    if not os.path.exists(script):
        return False, "semantic-check skill not installed", None
    outdir = os.path.join(P.pipe, "semantic")
    r = subprocess.run([sys.executable, "-I", script, set_name, "--project", P.root, "--out", outdir],
                       capture_output=True, text=True)
    res_p = os.path.join(outdir, f"{set_name}.json")
    res = json.load(open(res_p, encoding="utf-8")) if os.path.exists(res_p) else None
    ok = r.returncode == 0 and res is not None and res.get("passed") is True
    return ok, (r.stdout + r.stderr).strip()[-1500:], res


def cmd_gate(P, a):
    sid = a.stage
    st = P.stage(sid)
    if not os.path.exists(os.path.join(P.pipe, "manifest.json")):
        die("No run: start one with `harness.py init`.")
    settings = P.settings()
    disabled = set(x for x in (a.disable or "").split(",") if x)
    if disabled and not (a.eval and settings.get("eval")):
        die("--disable is allowed only in evaluation runs (init --eval, gate --eval).")
    if disabled - set(COMPONENTS):
        die(f"unknown component(s): {', '.join(disabled - set(COMPONENTS))}")
    base = P.stage_dir(sid)
    if len(st.get("skills", [])) > 1 and a.skill:
        base = os.path.join(base, a.skill)
    if not os.path.isdir(base):
        die(f"No outputs: {P.rel(base)} does not exist. Run the stage's skill first (harness.py paths {sid}).", 1)
    contract = P.contract(sid)
    nonce = secrets.token_hex(8)
    tag = f"{sid}__{a.skill}" if (a.skill and len(st.get("skills", [])) > 1) else sid
    facts, checks, det = {}, [], {}

    # 1 layout
    n_stray, d = stray_writes(P)
    facts["n_stray_writes"] = n_stray
    det["layout"] = d
    # 2 contract
    miss, badc, d = contract_check(P, sid, base, contract)
    facts.update(n_missing_outputs=miss, n_bad_columns=badc,
                 n_output_files=len([f for f in L.files_under(base)]))
    det["contract"] = d
    # 3 own formal report
    of = contract.get("own_formal")
    facts["own_formal_required"] = bool(of)
    own_ok = False
    if of:
        p = os.path.join(base, of["file"])
        try:
            own_ok = json.load(open(p, encoding="utf-8")).get(of["key"]) == of["value"]
        except Exception:
            own_ok = False
    facts["own_formal_passed"] = own_ok
    # 4 validator
    vname = contract.get("validator", "aggregate")
    if "validator" in disabled:
        vname = None
    ctx = validators.Ctx(P, sid, base)
    if vname:
        if miss == 0:
            ctx = validators.run(P, sid, vname, base)
        else:
            ctx.check("validator_ran", False, "not run: contracted outputs missing")
    checks += ctx.checks
    vfacts = ctx.facts
    facts.update(vfacts)
    # 5 privacy
    pii_on = st.get("pii", "forbidden") in ("forbidden", "pseudonymised") and "privacy" not in disabled
    facts["pii_check_on"] = pii_on
    hits, d = privacy_scan(P, base) if pii_on else (0, [])
    facts["n_pii_hits"] = hits
    det["privacy"] = d
    # 6 integrity and upstream
    if "integrity" in disabled:
        n_in = n_up = 0
        d = ["integrity disabled (evaluation run)"]
    else:
        n_in, n_up, d = integrity(P, sid)
    facts.update(n_inputs_changed=n_in, n_upstream_changed=n_up)
    det["integrity"] = d
    n_np, n_ua, d = upstream_state(P, sid)
    facts.update(n_upstream_not_passed=n_np, n_upstream_unapproved=n_ua)
    det["upstream"] = d

    # 7 Z3
    obligations = list(P.contracts.get("common_formal", [])) + list(contract.get("formal", []))
    # obligations whose facts the validator could not produce fail, rather than vanish
    formal_dir = os.path.join(P.pipe, "formal")
    os.makedirs(formal_dir, exist_ok=True)
    smt_path = os.path.join(formal_dir, f"{tag}.smt2")
    if "z3" in disabled:
        z3_results, z3v, z3_ok = [], None, True
    else:
        usable = []
        for ob in obligations:
            expr = L.expand_obligation(ob, facts)
            names = set(re.findall(r"(?<![\w.])([A-Za-z][A-Za-z0-9_]*)\b", expr)) - {
                "and", "or", "not", "true", "false", "ite", "distinct", "let"}
            lack = sorted(n for n in names if n not in facts)
            if lack or expr == "false":
                checks.append({"id": f"formal:{ob['id']}", "passed": False,
                               "detail": f"facts not produced: {', '.join(lack) or ob.get('each', '') + '__*'}"})
            else:
                usable.append(ob)
        blocks = L.write_smt(smt_path, sid, facts, usable)
        z3_results, z3v = L.run_smt(smt_path, blocks, facts)
        z3_ok = all(r["passed"] for r in z3_results) and len(usable) == len(obligations)
        wjson(os.path.join(formal_dir, f"{tag}.json"),
              {"stage": sid, "nonce": nonce, "z3_version": z3v, "passed": z3_ok, "results": z3_results})
    # 8 semantic
    sem_ok, sem_res = True, None
    if contract.get("semantic") and "semantic" not in disabled:
        sem_ok, sem_out, sem_res = run_semantic(P, sid, contract["semantic"])
        checks.append({"id": f"semantic:{contract['semantic']}", "passed": sem_ok, "detail": sem_out[-400:]})

    checks_ok = all(c["passed"] for c in checks)
    passed = checks_ok and z3_ok and sem_ok
    integrity_fail = n_in > 0 or n_up > 0
    digest_files, digest = L.digest_folder(P.stage_dir(sid), P.root)
    status = "failed"
    if passed:
        status = "awaiting_approval" if st.get("checkpoint") else "passed"
    validation = {"stage": sid, "nonce": nonce, "time": L.now(), "validator": vname, "passed": checks_ok,
                  "checks": checks, "facts": facts, "details": det, "disabled": sorted(disabled)}
    wjson(os.path.join(P.pipe, "validation", f"{tag}.json"), validation)
    rec = {"stage": sid, "skill": a.skill, "status": status, "time": L.now(), "nonce": nonce,
           "folder": P.rel(P.stage_dir(sid)), "outputs": digest_files, "outputs_digest": digest,
           "upstream": {u: (P.record(u) or {}).get("outputs_digest") for u in L.ancestors(P.layout, sid)},
           "validation": f"validation/{tag}.json", "formal": None if "z3" in disabled else f"formal/{tag}.json",
           "semantic": f"semantic/{contract['semantic']}.json" if contract.get("semantic") and "semantic" not in disabled else None,
           "components": {c: c not in disabled for c in COMPONENTS}}
    if tag != sid:  # several skills fill this stage: keep each skill's gate, fail if any failed
        prev = (P.record(sid) or {}).get("skills", {})
        prev[a.skill] = {"status": status, "time": rec["time"], "nonce": nonce,
                         "validation": rec["validation"], "formal": rec["formal"]}
        rec["skills"] = prev
        if any(v["status"] == "failed" for v in prev.values()):
            rec["status"] = status = "failed"
    wjson(P.record_path(sid), rec)
    L.log_event(P, "gate", sid, status=status, outputs_digest=digest, nonce=nonce,
                failed_checks=[c["id"] for c in checks if not c["passed"]],
                failed_obligations=[r["id"] for r in z3_results if not r["passed"]])

    # report
    print(f"gate {sid}: {status.upper()}  ({P.rel(base)})")
    for c in checks:
        if not c["passed"]:
            print(f"  ✗ check {c['id']}: {c['detail']}")
    for r in z3_results:
        mark = "✓" if r["passed"] else "✗"
        if not r["passed"] or a.verbose:
            print(f"  {mark} Z3 {r['id']} ({r['kind']}: expected {r['expected']}, got {r['got']}) {r['desc']}")
    for k, d in det.items():
        for line in d[:10]:
            print(f"  · {k}: {line}")
    if passed:
        print(f"  {len(z3_results)} obligations discharged; {len(checks)} validator checks passed.")
        if st.get("checkpoint"):
            print(f"  CHECKPOINT: a person reviews {P.rel(base)} and runs, in their own terminal:")
            print(f"    python {P.rel(os.path.join(HERE, 'approve.py'))} {sid} --by \"Name\"")
    if integrity_fail:
        return 3
    if not passed:
        return 1
    return 2 if st.get("checkpoint") else 0


# ================================================================ inputs of a Domain 2-4 stage
def cmd_inputs(P, a):
    st = P.stage(a.stage)
    base = P.stage_dir(a.stage)
    if len(st.get("skills", [])) > 1 and a.skill:
        base = os.path.join(base, a.skill)
    ds = os.path.join(P.root, a.dataset)
    if not os.path.isfile(ds):
        die(f"no such file: {a.dataset} (give the file the skill read, e.g. outputs/12_export/published/<table>.csv)")
    used, reasons = {}, {}
    for kv in a.records or []:
        t, _, n = kv.partition("=")
        used[t] = int(n)
    for kv in a.reason or []:
        t, _, r = kv.partition("=")
        reasons[t] = r
    m = {"stage": a.stage, "skill": a.skill, "dataset": P.rel(ds), "sha256": L.sha256_file(ds),
         "records_used": used, "reason": reasons, "written": L.now()}
    wjson(os.path.join(base, "_inputs.json"), m)
    print(f"{P.rel(os.path.join(base, '_inputs.json'))}: {m['dataset']} ({', '.join(f'{k}={v}' for k, v in used.items()) or 'no counts'})")
    return 0


# ================================================================ settings
def cmd_set(P, a):
    settings = P.settings()
    if not settings:
        die("No run: start one with `harness.py init`.")
    changed = {}
    for kv in a.pairs:
        k, _, v = kv.partition("=")
        try:
            settings[k] = json.loads(v)
        except json.JSONDecodeError:
            settings[k] = v
        changed[k] = settings[k]
    wjson(os.path.join(P.pipe, "settings.json"), settings)
    L.log_event(P, "settings", "pipeline", changed=sorted(changed))
    print(f"settings updated: {', '.join(sorted(changed))}")
    return 0


# ================================================================ skip, status, verify
def cmd_skip(P, a):
    st = P.stage(a.stage)
    if not st.get("optional"):
        die(f"'{a.stage}' is not optional; it cannot be skipped.")
    if not (a.reason or "").strip():
        die("A reason is required.")
    wjson(P.record_path(a.stage), {"stage": a.stage, "status": "skipped", "reason": a.reason, "time": L.now(),
                                   "outputs_digest": None})
    L.log_event(P, "skip", a.stage, reason=a.reason)
    print(f"{a.stage}: skipped ({a.reason})")
    return 0


def cmd_status(P, a):
    rows = []
    for s in P.layout["stages"]:
        rec = P.record(s["id"])
        appr = P.approval(s["id"])
        if rec is None and not os.path.isdir(P.stage_dir(s["id"])):
            continue
        state = (rec or {}).get("status", "not gated")
        if appr and rec and appr.get("outputs_digest") == rec.get("outputs_digest"):
            state = f"approved by {appr.get('by')}"
        rows.append((s["folder"], s["id"], state, (rec or {}).get("time", "")))
    if not rows:
        print("no run yet")
        return 0
    w = max(len(r[0]) for r in rows)
    for r in rows:
        print(f"{r[0]:<{w}}  {r[1]:<15} {r[2]:<32} {r[3]}")
    return 0


def cmd_verify(P, a):
    bad = []
    ok, msg = L.verify_log(P)
    print(f"log: {msg}")
    if not ok:
        bad.append(msg)
    n_in, _, d = integrity(P, "pipeline")
    bad += d
    for s in P.layout["stages"]:
        rec = P.record(s["id"])
        if not rec or rec.get("status") not in ("passed", "approved", "awaiting_approval"):
            continue
        if s["id"] == "pipeline":
            continue
        cur = L.digest_folder(P.stage_dir(s["id"]), P.root)[1]
        if cur != rec.get("outputs_digest"):
            bad.append(f"{s['id']}: outputs changed after the gate")
        appr = P.approval(s["id"])
        if s.get("checkpoint") and (not appr or appr.get("outputs_digest") != rec.get("outputs_digest")):
            bad.append(f"{s['id']}: checkpoint not approved for its outputs")
        fr = os.path.join(P.pipe, "formal", f"{s['id']}.json")
        if rec.get("formal") and (not os.path.exists(fr) or not json.load(open(fr, encoding="utf-8")).get("passed")):
            bad.append(f"{s['id']}: formal result missing or failed")
    for b in bad:
        print(f"  ✗ {b}")
    print("verify: " + ("OK" if not bad else f"{len(bad)} problem(s)"))
    return 0 if not bad else 3


# ================================================================ layout proof and drift scan
def cmd_layout(P, a):
    import z3
    lay = P.layout
    ids = [s["id"] for s in lay["stages"]]
    idx = {s: i for i, s in enumerate(ids)}
    inputs = set(lay.get("inputs", {}))
    folders = [s["folder"] for s in lay["stages"]]
    facts = {"n_duplicate_ids": len(ids) - len(set(ids)), "n_duplicate_folders": len(folders) - len(set(folders))}
    unknown, backward, d24_bad, d24_rowlevel, ext_bad = [], [], [], [], []
    edges = []
    for s in lay["stages"]:
        reads = s.get("reads", [])
        if reads == ["*"]:
            continue
        for r in reads:
            if r in idx:
                edges.append((r, s["id"]))
                if idx[r] >= idx[s["id"]]:
                    backward.append(f"{s['id']} reads later stage {r}")
            elif r not in inputs:
                unknown.append(f"{s['id']} reads unknown {r}")
        if s["domain"] >= 2:
            for r in reads:
                if r in ("raw_data", "raw_boundaries") or (r in idx and P.stage(r)["domain"] == 1 and r not in ("export", "aims")):
                    d24_bad.append(f"{s['id']} (domain {s['domain']}) reads {r}")
            if s.get("row_level"):
                d24_rowlevel.append(s["id"])
    for w in lay.get("external_writes", []):
        if any(w["path"].startswith(ro) for ro in P.read_only()):
            ext_bad.append(w["path"])
    facts.update(n_unknown_reads=len(unknown), n_backward_reads=len(backward), n_domain24_reads_unpublished=len(d24_bad),
                 n_domain24_row_level=len(d24_rowlevel), n_external_writes_into_read_only=len(ext_bad),
                 n_publishing_stages=sum(1 for s in lay["stages"] if s.get("publishes")),
                 n_stages_without_contract=sum(1 for s in lay["stages"] if s["domain"] in (0, 1)
                                               and s["id"] not in (P.contracts.get("stages") or {})
                                               and s["id"] not in ("linked",)))
    # acyclicity proved by Z3 itself: an order exists in which every read precedes its reader
    o = {s: z3.Int(f"ord_{s}") for s in ids}
    solv = z3.Solver()
    solv.add(z3.Distinct(*o.values()))
    for r, s in edges:
        solv.add(o[r] < o[s])
    acyclic = solv.check() == z3.sat
    obligations = [
        {"id": "facts_consistent", "kind": "consistency", "expr": "true", "desc": "vacuity guard"},
        {"id": "ids_and_folders_unique", "kind": "theorem", "expr": "(and (= n_duplicate_ids 0) (= n_duplicate_folders 0))",
         "desc": "one folder per stage, one stage per folder"},
        {"id": "reads_resolve", "kind": "theorem", "expr": "(= n_unknown_reads 0)", "desc": "every read names a stage or an input"},
        {"id": "reads_point_backwards", "kind": "theorem", "expr": "(= n_backward_reads 0)",
         "desc": "a stage reads only stages listed before it (the listed order is an execution order)"},
        {"id": "domains_2_4_read_published_data", "kind": "theorem", "expr": "(= n_domain24_reads_unpublished 0)",
         "desc": "Domains 2-4 read the published export, the aims or the organisers' processed files; never raw data or Domain 1 intermediates"},
        {"id": "domains_2_4_aggregate_only", "kind": "theorem", "expr": "(= n_domain24_row_level 0)",
         "desc": "no Domain 2-4 stage writes record-level data"},
        {"id": "read_only_roots_respected", "kind": "theorem", "expr": "(= n_external_writes_into_read_only 0)",
         "desc": "no declared write lies under a read-only root"},
        {"id": "one_published_dataset", "kind": "theorem", "expr": "(= n_publishing_stages 1)",
         "desc": "exactly one stage publishes the dataset Domains 2-4 read"},
        {"id": "domain1_contracted", "kind": "theorem", "expr": "(= n_stages_without_contract 0)",
         "desc": "every Domain 1 and pipeline stage has a contract"},
    ]
    if os.path.isdir(P.pipe):
        os.makedirs(os.path.join(P.pipe, "formal"), exist_ok=True)
        smt = os.path.join(P.pipe, "formal", "layout.smt2")
    else:
        import tempfile
        smt = os.path.join(tempfile.gettempdir(), "layout.smt2")
    blocks = L.write_smt(smt, "layout", facts, obligations)
    res, _ = L.run_smt(smt, blocks, facts)
    res.append({"id": "reads_acyclic", "kind": "witness", "expected": "sat", "got": "sat" if acyclic else "unsat",
                "passed": acyclic, "desc": "Z3 finds an execution order in which every read precedes its reader"})
    ok = all(r["passed"] for r in res)
    for r in res:
        print(f"  {'✓' if r['passed'] else '✗'} {r['id']}: {r['desc']}")
    for line in unknown + backward + d24_bad + [f"row-level: {x}" for x in d24_rowlevel] + ext_bad:
        print(f"    · {line}")
    print("layout: " + ("PROVED" if ok else "BROKEN"))
    rc = 0 if ok else 4
    if a.scan:
        sys.path.insert(0, HERE)
        import lint_skills
        rc = max(rc, lint_skills.main(["--project", P.root]))
    return rc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default=".")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("--set", action="append"); p.add_argument("--eval", action="store_true")
    p.add_argument("--resume-ok", action="store_true", help=argparse.SUPPRESS)
    p = sub.add_parser("paths"); p.add_argument("stage"); p.add_argument("--skill"); p.add_argument("--mkdir", action="store_true")
    p = sub.add_parser("gate"); p.add_argument("stage"); p.add_argument("--skill"); p.add_argument("--eval", action="store_true")
    p.add_argument("--disable"); p.add_argument("-v", "--verbose", action="store_true")
    p = sub.add_parser("skip"); p.add_argument("stage"); p.add_argument("--reason", required=True)
    p = sub.add_parser("set"); p.add_argument("pairs", nargs="+", metavar="key=value")
    p = sub.add_parser("inputs"); p.add_argument("stage"); p.add_argument("--skill"); p.add_argument("--dataset", required=True)
    p.add_argument("--records", action="append", metavar="table=N"); p.add_argument("--reason", action="append", metavar="table=text")
    sub.add_parser("status"); sub.add_parser("verify")
    p = sub.add_parser("layout"); p.add_argument("--scan", action="store_true")
    a = ap.parse_args(argv)
    P = L.Project(a.project)
    return {"init": cmd_init, "paths": cmd_paths, "gate": cmd_gate, "skip": cmd_skip, "status": cmd_status,
            "verify": cmd_verify, "layout": cmd_layout, "set": cmd_set,
            "inputs": cmd_inputs}[a.cmd](P, a)


if __name__ == "__main__":
    sys.exit(main())
