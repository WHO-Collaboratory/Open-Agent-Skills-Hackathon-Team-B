"""Shared functions of the pipeline harness: layout, contracts, hashing, records, log, Z3.

Imported by harness.py, approve.py, lint_skills.py and the validators. Standard library plus
PyYAML and z3-solver (openpyxl only where a validator reads a workbook).
"""
from __future__ import annotations

import csv
import datetime as _dt
import fnmatch
import glob
import hashlib
import json
import os
import re
import sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
REF_DIR = os.path.join(SKILL_DIR, "references")

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))


def _yaml():
    try:
        import yaml  # noqa
        return yaml
    except ImportError:
        sys.exit("PyYAML is needed: python -m pip install pyyaml")


# ---------------------------------------------------------------- layout and contracts
def load_layout(path=None):
    path = path or os.environ.get("PIPELINE_LAYOUT") or os.path.join(REF_DIR, "layout.yaml")
    return _yaml().safe_load(open(path, encoding="utf-8"))


def load_contracts(path=None):
    return _yaml().safe_load(open(path or os.path.join(REF_DIR, "contracts.yaml"), encoding="utf-8"))


def stage_index(layout):
    return {s["id"]: s for s in layout["stages"]}


def stage_order(layout):
    return [s["id"] for s in layout["stages"]]


def ancestors(layout, sid):
    """Every stage id reachable through `reads` (inputs excluded)."""
    idx, seen, todo = stage_index(layout), set(), [sid]
    order = stage_order(layout)
    while todo:
        cur = todo.pop()
        reads = idx[cur].get("reads", [])
        if reads == ["*"]:
            reads = order[: order.index(cur)]
        for r in reads:
            if r in idx and r not in seen:
                seen.add(r)
                todo.append(r)
    return [s for s in order if s in seen]


def direct_reads(layout, sid):
    idx = stage_index(layout)
    order = stage_order(layout)
    reads = idx[sid].get("reads", [])
    if reads == ["*"]:
        return [s for s in order[: order.index(sid)] if s != "pipeline"], []
    return [r for r in reads if r in idx], [r for r in reads if r in layout.get("inputs", {})]


class Project:
    """Paths of one project (the repository root, or a test-run folder)."""

    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.layout = load_layout()
        self.contracts = load_contracts()
        self.out = os.path.join(self.root, self.layout["outputs_root"])
        self.pipe = os.path.join(self.out, stage_index(self.layout)["pipeline"]["folder"])

    def stage(self, sid):
        idx = stage_index(self.layout)
        if sid not in idx:
            raise SystemExit(f"unknown stage '{sid}'. Stages: {', '.join(idx)}")
        return idx[sid]

    def stage_dir(self, sid):
        return os.path.join(self.out, self.stage(sid)["folder"])

    def contract(self, sid):
        c = (self.contracts.get("stages") or {}).get(sid)
        if c is None:
            dom = self.stage(sid)["domain"]
            c = (self.contracts.get("defaults") or {}).get(f"domain{dom}", {})
        return c

    def rel(self, p):
        return os.path.relpath(p, self.root).replace(os.sep, "/")

    def resolve(self, template):
        """`${name}` from the run's settings, else layout.yaml's defaults."""
        vals = {**(self.layout.get("defaults") or {}), **{k: v for k, v in self.settings().items() if isinstance(v, str)}}
        return re.sub(r"\$\{(\w+)\}", lambda m: str(vals.get(m.group(1), m.group(0))), template)

    def read_only(self):
        return [self.resolve(r).rstrip("/") for r in self.layout["read_only"]]

    def input_files(self, iid):
        spec = self.layout["inputs"][iid]
        excl = spec.get("exclude", ["~$*"])
        return sorted(f for f in glob.glob(os.path.join(self.root, self.resolve(spec["path"]))) if os.path.isfile(f)
                      and not any(fnmatch.fnmatch(os.path.basename(f), e) for e in excl))

    def settings(self):
        p = os.path.join(self.pipe, "settings.json")
        return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}

    def record_path(self, sid):
        return os.path.join(self.pipe, "stages", f"{sid}.json")

    def record(self, sid):
        p = self.record_path(sid)
        return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None

    def approval(self, sid):
        p = os.path.join(self.pipe, "approvals", f"{sid}.json")
        return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


# ---------------------------------------------------------------- hashing
def sha256_file(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def files_under(folder, skip=("~$",)):
    out = []
    for dp, dn, fn in os.walk(folder):
        dn[:] = sorted(d for d in dn if d != "__pycache__")
        for f in sorted(fn):
            if any(f.startswith(s) for s in skip):
                continue
            out.append(os.path.join(dp, f))
    return out


def digest_folder(folder, root):
    """{relative path: sha256} of every file in a folder, and one digest over all of them."""
    files = {os.path.relpath(f, root).replace(os.sep, "/"): sha256_file(f) for f in files_under(folder)}
    return files, digest_map(files)


def digest_map(m):
    return hashlib.sha256(json.dumps(m, sort_keys=True).encode()).hexdigest()


def now():
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------- hash-chained log
def log_event(project, event, stage=None, **detail):
    os.makedirs(project.pipe, exist_ok=True)
    path = os.path.join(project.pipe, "log.jsonl")
    prev, seq = "0" * 64, 0
    if os.path.exists(path):
        lines = [l for l in open(path, encoding="utf-8").read().splitlines() if l.strip()]
        if lines:
            last = json.loads(lines[-1])
            prev, seq = last["hash"], last["seq"] + 1
    entry = {"seq": seq, "time": now(), "event": event, "stage": stage, "detail": detail, "prev_hash": prev}
    entry["hash"] = hashlib.sha256((prev + json.dumps(entry, sort_keys=True)).encode()).hexdigest()
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry


def verify_log(project):
    path = os.path.join(project.pipe, "log.jsonl")
    if not os.path.exists(path):
        return False, "no log"
    prev, n = "0" * 64, 0
    for i, line in enumerate(l for l in open(path, encoding="utf-8").read().splitlines() if l.strip()):
        e = json.loads(line)
        h = e.pop("hash")
        if e["prev_hash"] != prev or e["seq"] != i:
            return False, f"chain broken at entry {i}"
        if hashlib.sha256((prev + json.dumps(e, sort_keys=True)).encode()).hexdigest() != h:
            return False, f"entry {i} was changed"
        prev, n = h, i + 1
    return True, f"{n} entries, chain intact"


# ---------------------------------------------------------------- tables
def read_csv(path, limit=None):
    with open(path, encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f)
        header = next(r, [])
        rows = []
        for i, row in enumerate(r):
            if limit is not None and i >= limit:
                break
            rows.append(row)
    return header, rows


def csv_header(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return next(csv.reader(f), [])


def ident(s):
    """A string as an SMT-LIB symbol fragment."""
    return re.sub(r"[^A-Za-z0-9_]", "_", str(s))


ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T]00:00(?::00(?:\.0+)?)?)?$")


def iso_day(v):
    """Days since 1970-01-01 for an ISO date string (or datetime), else None."""
    if v is None:
        return None
    if isinstance(v, (_dt.datetime, _dt.date)):
        d = v.date() if isinstance(v, _dt.datetime) else v
        return (d - _dt.date(1970, 1, 1)).days
    m = ISO.match(str(v).strip())
    if not m:
        return None
    try:
        return (_dt.date(int(m[1]), int(m[2]), int(m[3])) - _dt.date(1970, 1, 1)).days
    except ValueError:
        return None


def canon_cell(v):
    """How a workbook or CSV cell is compared: text, trimmed; datetimes as ISO; 12.0 as 12."""
    if v is None:
        return ""
    if isinstance(v, _dt.datetime):
        return v.date().isoformat() if v.time() == _dt.time(0) else v.isoformat(sep=" ")
    if isinstance(v, _dt.date):
        return v.isoformat()
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    s = str(v).strip()
    m = ISO.match(s)
    return f"{m[1]}-{m[2]}-{m[3]}" if m else s


# ---------------------------------------------------------------- workbook (read only)
def workbook_sheets(path):
    """{sheet: (header, data rows)} with trailing empty rows dropped. Opened read only."""
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = {}
    for ws in wb.worksheets:
        it = ws.iter_rows(values_only=True)
        header = next(it, None)
        if header is None:
            out[ws.title] = ([], [])
            continue
        rows = [r for r in it if any(c is not None and str(c).strip() != "" for c in r)]
        while header and header[-1] is None:
            header = header[:-1]
        out[ws.title] = ([canon_cell(h) for h in header], rows)
    wb.close()
    return out


def read_table_file(path):
    """{table: (header, data rows)} for one data file: every sheet of an .xlsx/.xlsm, or the file
    itself for .csv/.tsv (table = file stem). Other formats raise ValueError (not checkable)."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        return workbook_sheets(path)
    if ext in (".csv", ".tsv", ".txt"):
        with open(path, encoding="utf-8-sig", newline="") as f:
            r = csv.reader(f, delimiter="\t" if ext == ".tsv" else ",")
            header = [canon_cell(h) for h in next(r, [])]
            rows = [row for row in r if any(c.strip() for c in row)]
        return {os.path.splitext(os.path.basename(path))[0]: (header, rows)}
    raise ValueError(f"{os.path.basename(path)}: format {ext or '(none)'} is not readable by the gate's validators")


# ---------------------------------------------------------------- personal data fingerprints
PII_HEADER = re.compile(r"(^|_)(name|names|id|phone|tel|email|e_mail|address|from|to|named_by|participant_id|nid)$", re.I)


def fingerprint(salt, value):
    v = re.sub(r"\s+", " ", str(value).strip()).casefold()
    if len(v) < 4 or (v.isdigit() and len(v) < 6) or v in {"none", "true", "false", "null", "unknown"}:
        return None
    return hashlib.sha256((salt + "|" + v).encode()).hexdigest()[:24]


# ---------------------------------------------------------------- Z3 / SMT-LIB
def smt_value(v):
    if isinstance(v, bool):
        return "Bool", "true" if v else "false"
    if isinstance(v, int):
        return "Int", str(v) if v >= 0 else f"(- {-v})"
    if isinstance(v, float):
        fr = Fraction(v).limit_denominator(10**9)
        num = f"{abs(fr.numerator)}.0"
        s = num if fr.denominator == 1 else f"(/ {num} {fr.denominator}.0)"
        return "Real", s if fr.numerator >= 0 else f"(- {s})"
    raise TypeError(f"fact must be bool, int or float, got {type(v).__name__}")


def expand_obligation(ob, facts):
    """An obligation with `each: <prefix>` is the conjunction of its expression over every fact
    key `<prefix>__<k>`; `{k}` in the expression is replaced by k."""
    expr = ob["expr"]
    each = ob.get("each")
    if not each:
        return expr
    keys = sorted({k[len(each) + 2:] for k in facts if k.startswith(each + "__")})
    if not keys:
        return "true" if ob.get("vacuous_ok") else "false"
    parts = [expr.replace("{k}", k) for k in keys]
    return parts[0] if len(parts) == 1 else "(and " + " ".join(parts) + ")"


def write_smt(path, stage, facts, obligations):
    """Self-contained SMT-LIB 2.6 file: facts as constants, then one push/pop block per obligation.
    consistency/witness: assert the statement, expect sat. theorem: assert its negation, expect unsat."""
    lines = [f"; formal obligations of stage '{stage}', written by pipeline-harness", "(set-logic ALL)"]
    for k in sorted(facts):
        sort, val = smt_value(facts[k])
        lines.append(f"(define-fun {k} () {sort} {val})")
    blocks = []
    for ob in obligations:
        expr = expand_obligation(ob, facts)
        kind = ob.get("kind", "theorem")
        assertion = expr if kind in ("consistency", "witness") else f"(not {expr})"
        expect = "sat" if kind in ("consistency", "witness") else "unsat"
        lines += [f";; @obligation id={ob['id']} kind={kind} expect={expect}",
                  f";; @desc {ob.get('desc', '')}", "(push 1)", f'(echo "@obligation {ob["id"]}")',
                  f"(assert {assertion})", "(check-sat)", "(pop 1)"]
        blocks.append((ob["id"], kind, expect, ob.get("desc", ""), assertion))
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return blocks


def run_smt(path, blocks, facts):
    """Discharge every obligation with the z3 Python API. Returns a list of results."""
    import z3
    decls = "(set-logic ALL)\n" + "\n".join(
        f"(define-fun {k} () {smt_value(v)[0]} {smt_value(v)[1]})" for k, v in sorted(facts.items()))
    results = []
    for oid, kind, expect, desc, assertion in blocks:
        s = z3.Solver()
        s.set("timeout", 30000)
        try:
            s.from_string(decls + f"\n(assert {assertion})")
            got = str(s.check())
        except z3.Z3Exception as e:
            got = f"error: {e}"
        results.append({"id": oid, "kind": kind, "expected": expect, "got": got,
                        "passed": got == expect, "desc": desc})
    return results, z3.get_version_string()
