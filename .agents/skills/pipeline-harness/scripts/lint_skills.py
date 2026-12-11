#!/usr/bin/env python3
"""Check skills against layout.yaml: installed, folder named, no legacy or unregistered paths.

  python lint_skills.py [--project .] [--strict]

Errors (exit 1): a Domain 1 or pipeline skill that still writes to a legacy path, or names a
folder under outputs/ that belongs to another stage. Warnings: everything else, including
Domains 2-4 skills that write outside their registered folder (they get it from
`harness.py paths <stage> --skill <name>` when run by the full-pipeline skill).
"""
import argparse
import os
import re
import sys
for _s in (sys.stdout, sys.stderr):  # Windows consoles and pipes may not be UTF-8: never crash on a symbol
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass

sys.dont_write_bytecode = True  # keep skill folders free of caches (their digests are recorded)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pipeline_lib as L  # noqa: E402

SECTIONS = ["## Inputs", "## Outputs", "## Success criteria", "## Limitations and human review"]
TEXT = (".md", ".py", ".R", ".r", ".mjs", ".js")
OUT_RX = re.compile(r"(?<![\w.-])outputs/([A-Za-z0-9_-]+)")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=".")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args(argv)
    P = L.Project(a.project)
    skills_dir = os.path.dirname(L.SKILL_DIR)
    lay = P.layout
    folders = {s["folder"]: s["id"] for s in lay["stages"]}
    owner = {}
    for s in lay["stages"]:
        for sk in s.get("skills", []):
            owner.setdefault(sk, []).append(s)
    legacy = {l.rstrip("/"): s["id"] for s in lay["stages"] for l in s.get("legacy", [])}
    leg_rx = re.compile(r"(?<![\w/.-])(" + "|".join(re.escape(k) for k in sorted(legacy, key=len, reverse=True)) + r")(?![\w-])") if legacy else None
    errors, warns = [], []
    installed = {d for d in os.listdir(skills_dir) if os.path.isfile(os.path.join(skills_dir, d, "SKILL.md"))}
    for sk in sorted(owner):
        if sk not in installed:
            warns.append(f"{sk}: named in layout.yaml but not installed")
    for sk in sorted(installed):
        d = os.path.join(skills_dir, sk)
        md = open(os.path.join(d, "SKILL.md"), encoding="utf-8").read()
        m = re.search(r"^name:\s*(\S+)", md, re.M)
        if not m or m.group(1) != sk:
            warns.append(f"{sk}: front matter name differs from folder name")
        stages = owner.get(sk)
        if not stages:
            if sk not in ("skill-template", "ai-hackathon-testing", "epiaware-packages", "semantic-check"):
                warns.append(f"{sk}: not registered in layout.yaml (which stage does it fill?)")
            continue
        strict_skill = any(s["domain"] in (0, 1) for s in stages)
        mine = {s["folder"] for s in stages}
        reads = set()
        if any(s["id"] == "pipeline" or s.get("reads") == ["*"] for s in stages):
            reads = set(folders)          # orchestrators and the package may name every folder
        for s in stages:
            for r in s.get("reads", []):
                if r in {x["id"] for x in lay["stages"]}:
                    reads.add(P.stage(r)["folder"])
        if strict_skill:
            for sec in SECTIONS:
                if sec not in md:
                    warns.append(f"{sk}: SKILL.md lacks '{sec}'")
        for f in L.files_under(d):
            if not f.endswith(TEXT):
                continue
            rel = os.path.relpath(f, skills_dir)
            if rel.replace(os.sep, "/").startswith("pipeline-harness/tests/"):
                continue  # the fault probes plant wrong paths on purpose
            for i, line in enumerate(open(f, encoding="utf-8", errors="replace"), 1):
                if leg_rx:
                    for mm in leg_rx.finditer(line):
                        msg = f"{rel}:{i}: legacy path '{mm.group(1)}' (now outputs/{P.stage(legacy[mm.group(1)])['folder']})"
                        (errors if strict_skill else warns).append(msg)
                for mm in OUT_RX.finditer(line):
                    fo = mm.group(1)
                    if fo in mine or fo in reads or fo == "00_pipeline":
                        continue
                    if fo in folders:
                        msg = f"{rel}:{i}: uses outputs/{fo}, which belongs to stage '{folders[fo]}' and is not one it reads"
                        (errors if strict_skill and folders[fo] != "package" else warns).append(msg)
                    elif not (leg_rx and leg_rx.search(line)):
                        warns.append(f"{rel}:{i}: writes or reads outputs/{fo}, not a registered folder")
    for e in errors:
        print(f"ERROR {e}")
    for w in warns:
        print(f"warn  {w}")
    print(f"lint: {len(errors)} error(s), {len(warns)} warning(s)")
    return 1 if errors or (a.strict and warns) else 0


if __name__ == "__main__":
    sys.exit(main())
