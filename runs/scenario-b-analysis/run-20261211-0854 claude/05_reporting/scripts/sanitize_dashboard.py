"""Post-process the teamb4-sitrep dashboard.html (work copy, not the skill) before build_report.py.

Why: build_interactive.py embeds every confirmed case's age per ward ("ages": [...]),
an individual-level array forbidden by this run's PII rule, and stamps "extract"
with the build date (datetime.now) instead of the data extract date.

Fix (aggregate-only, keeps the dashboard's median/IQR working):
- each ward's ages array -> k evenly spaced quantiles of that ward's ages,
  k = max(1, round(n / 10)), rounded to whole years. Each value summarises ~10 cases,
  and multi-ward selections stay approximately size-weighted.
- "extract": <build date> -> the scenario extract date 2026-04-29.
Usage: python sanitize_dashboard.py <dashboard.html> [extract_date]
"""
import re, sys
import numpy as np

path = sys.argv[1]
extract = sys.argv[2] if len(sys.argv) > 2 else "2026-04-29"
html = open(path, encoding="utf-8").read()
n_arrays = n_vals_before = n_vals_after = 0

def repl(m):
    global n_arrays, n_vals_before, n_vals_after
    vals = [int(v) for v in m.group(2).split(",") if v.strip()]
    n_arrays += 1; n_vals_before += len(vals)
    if not vals:
        return m.group(0)
    k = max(1, round(len(vals) / 10))
    probs = (np.arange(k) + 0.5) / k
    qs = [int(round(x)) for x in np.quantile(vals, probs)]
    n_vals_after += len(qs)
    return f'{m.group(1)}[{",".join(map(str, qs))}]'

html2 = re.sub(r'((?:\\?")ages(?:\\?")\s*:\s*)\[([0-9,\s]*)\]', repl, html)
html2, n_ext = re.subn(r'((?:\\?")extract(?:\\?")\s*:\s*(?:\\?"))\d{4}-\d{2}-\d{2}', r'\g<1>' + extract, html2)
open(path, "w", encoding="utf-8").write(html2)
print(f"ages arrays summarised: {n_arrays} (individual values {n_vals_before} -> quantile values {n_vals_after}); extract date fields set: {n_ext}")
