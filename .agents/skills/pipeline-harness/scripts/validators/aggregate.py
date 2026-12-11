"""Domains 2-4: outputs are tables and documents of aggregates. Checked: every CSV parses with a
non-empty header and no blank column name; the gate itself scans for identifying values."""
import os

from pipeline_lib import read_csv


def validate(ctx):
    bad = 0
    n = 0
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
