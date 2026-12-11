#!/usr/bin/env python3
"""Re-check the Z3 results shipped in an RO-Crate of the Team B pipeline.

  python formal/verify_formal.py            (from the crate's root folder)

For every outputs/00_pipeline/formal/<stage>.smt2 it runs each obligation block again and
compares the answer with outputs/00_pipeline/formal/<stage>.json. Uses the z3 command if it is
on the PATH, else the z3-solver Python package. Exit 0 if every recorded result is reproduced.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
for _s in (sys.stdout, sys.stderr):  # Windows consoles and pipes may not be UTF-8: never crash on a symbol
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def blocks(text):
    head = text.split("(push 1)")[0]
    out = []
    for m in re.finditer(r";; @obligation id=(\S+) kind=(\S+) expect=(\S+)\n;; @desc [^\n]*\n\(push 1\)\n\(echo [^\n]*\)\n(\(assert .*?\))\n\(check-sat\)", text, re.S):
        out.append((m.group(1), m.group(3), head + m.group(4) + "\n(check-sat)\n"))
    return out


def solve(src):
    exe = shutil.which("z3")
    if exe:
        r = subprocess.run([exe, "-in"], input=src, capture_output=True, text=True, timeout=120)
        return r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "error"
    import z3
    s = z3.Solver()
    s.from_string(src.replace("(check-sat)", ""))
    return str(s.check())


def main():
    bad = n = 0
    for smt in sorted(glob.glob(os.path.join(ROOT, "outputs", "00_pipeline", "formal", "*.smt2"))):
        res_p = smt[:-5] + ".json"
        recorded = {}
        if os.path.exists(res_p):
            recorded = {r["id"]: r["got"] for r in json.load(open(res_p, encoding="utf-8")).get("results", [])}
        for oid, expect, src in blocks(open(smt, encoding="utf-8").read()):
            got = solve(src)
            n += 1
            ok = got == expect and recorded.get(oid, got) == got
            bad += not ok
            if not ok:
                print(f"✗ {os.path.basename(smt)} {oid}: expected {expect}, recorded {recorded.get(oid)}, got {got}")
    print(f"{n} obligations re-checked, {bad} differ")
    return 0 if n and not bad else 1


if __name__ == "__main__":
    sys.exit(main())
