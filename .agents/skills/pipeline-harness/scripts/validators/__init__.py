"""Independent stage validators.

Each module defines validate(ctx). A validator recomputes from upstream files (the raw
workbook, earlier stages' outputs) and never trusts counts a stage writes about itself.
It records named checks with ctx.check(id, ok, detail) and numeric facts with ctx.fact(name,
value); the gate turns the facts into Z3 obligations (references/contracts.yaml).
An exception inside a check fails that check; it never crashes the gate.
"""
import glob
import importlib
import json
import os
import re

from pipeline_lib import csv_header, read_csv, read_table_file, iso_day  # noqa: F401


class Ctx:
    def __init__(self, project, sid, base=None):
        self.p = project
        self.sid = sid
        self.dir = base or project.stage_dir(sid)
        self.settings = project.settings()
        self.checks, self.facts = [], {}
        self._wb = None

    # results
    def check(self, cid, ok, detail=""):
        self.checks.append({"id": cid, "passed": bool(ok), "detail": str(detail)[:500]})
        return ok

    def fact(self, name, value):
        self.facts[name] = value

    # paths
    def upstream_dir(self, sid):
        return self.p.stage_dir(sid)

    def files(self, pattern, base=None):
        return sorted(glob.glob(os.path.join(base or self.dir, pattern), recursive=True))

    def raw_files(self):
        return self.p.input_files("raw_data")

    def raw_tables(self):
        """{table: (header, rows)} over every raw data file (all sheets of a workbook, or the
        file itself for a CSV). Read once per gate, read only. Unreadable formats are a failed check."""
        if self._wb is None:
            out = {}
            for f in self.raw_files():
                try:
                    out.update(read_table_file(f))
                except ValueError as e:
                    self.check("raw_format_readable", False, str(e))
            self._wb = out
        return self._wb

    def data_tables(self):
        excl = set(self.settings.get("clean_exclude_sheets", ["data_dictionary"]))
        return {s: v for s, v in self.raw_tables().items() if s not in excl}

    def aims_window(self):
        p = os.path.join(self.p.stage_dir("aims"), "aims.json")
        if os.path.exists(p):
            c = json.load(open(p, encoding="utf-8")).get("context", {})
            return iso_day(c.get("study_start")), iso_day(c.get("data_end"))
        s = self.settings
        return iso_day(s.get("study_start")), iso_day(s.get("data_end"))


def run(project, sid, name, base=None):
    ctx = Ctx(project, sid, base)
    if name in (None, "none"):
        return ctx
    mod = importlib.import_module(f"validators.{name}")
    try:
        mod.validate(ctx)
    except Exception as e:  # a crash is a failed check, with the reason
        ctx.check(f"{name}_validator_ran", False, f"error: {type(e).__name__}: {e}")
    return ctx


def sheet_key(s):
    return re.sub(r"[^A-Za-z0-9_]", "_", s)
