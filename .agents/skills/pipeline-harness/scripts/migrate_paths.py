#!/usr/bin/env python3
"""Rewrite legacy output paths in skill folders to the folders of layout.yaml.

  python migrate_paths.py [--skills-dir .agents/skills] [--domain 1] [--apply]

Dry run by default: prints every replacement with file and line. All replacements are made in
one pass (old names are not re-matched after being rewritten). Only paths listed as `legacy`
in layout.yaml are touched; anything else is reported by lint_skills.py for a person to fix.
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

TEXT = (".md", ".py", ".R", ".r", ".mjs", ".js", ".json", ".yaml", ".yml", ".txt", ".sh", ".cmd")


def mapping(layout):
    out = {}
    root = layout["outputs_root"]
    for s in layout["stages"]:
        for leg in s.get("legacy", []):
            out[leg.rstrip("/")] = f"{root}/{s['folder']}"
    return out


def pattern(m):
    keys = sorted(m, key=len, reverse=True)
    alt = "|".join(re.escape(k) for k in keys)
    return re.compile(rf"(?<![\w/.-])({alt})(?![\w-])")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--skills-dir", default=os.path.dirname(L.SKILL_DIR))
    ap.add_argument("--domain", type=int, action="append")
    ap.add_argument("--skill", action="append", help="only these skill folders")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    lay = L.load_layout()
    m = mapping(lay)
    rx = pattern(m)
    domains = set(a.domain or [1])
    skills = set(a.skill or [])
    if not skills:
        for s in lay["stages"]:
            if s["domain"] in domains or (s["domain"] == 0 and 1 in domains):
                skills |= set(s.get("skills", []))
    skills.discard("pipeline-harness")
    n = 0
    for sk in sorted(skills):
        d = os.path.join(a.skills_dir, sk)
        if not os.path.isdir(d):
            continue
        for f in L.files_under(d):
            if not f.endswith(TEXT):
                continue
            text = open(f, encoding="utf-8").read()
            new_lines, changed = [], False
            for i, line in enumerate(text.split("\n"), 1):
                nl = rx.sub(lambda mm: m[mm.group(1)], line)
                if nl != line:
                    changed = True
                    n += 1
                    print(f"{os.path.relpath(f, a.skills_dir)}:{i}: {line.strip()[:110]}")
                    print(f"{'':>{len(os.path.relpath(f, a.skills_dir)) + len(str(i)) + 2}}→ {nl.strip()[:110]}")
                new_lines.append(nl)
            if changed and a.apply:
                open(f, "w", encoding="utf-8", newline="").write("\n".join(new_lines))
    print(f"{n} line(s) {'rewritten' if a.apply else 'would change (dry run; --apply to write)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
