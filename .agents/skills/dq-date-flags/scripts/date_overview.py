#!/usr/bin/env python3
"""Read-only, dataset-agnostic reconnaissance of all date columns in any workbook.

Usage (from the project root):
    python .agents/skills/dq-date-flags/scripts/date_overview.py \
        --workbook <path/to/workbook.xlsx> \
        --out outputs/05_date_flags/date_overview.md \
        [--dq-checks outputs/04_quality/dq_checks.json]

Auto-discovers date columns from dq_checks.json (if given), from data_dictionary
names/descriptions, AND by sampling cell values across every sheet so it works
on any workbook layout or naming convention. Never prints personal identifiers.
"""
import argparse
import collections
import datetime as dt
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from xlsx_reader import parse_date_cell, read_data_dictionary, read_workbook  # noqa: E402

DATE_NAME_RE = re.compile(r"(^|_)(date|dt|dob|day)(_|$)|date$|_dt$", re.I)


def discover_date_columns(workbook_path, dq_checks_path=None):
    """Identify date columns per sheet from dq_checks.json, data_dictionary, and cell sampling."""
    by_sheet = collections.defaultdict(list)
    seen = set()

    def add(sh, col):
        if (sh, col) not in seen:
            seen.add((sh, col))
            by_sheet[sh].append(col)

    if dq_checks_path and os.path.exists(dq_checks_path):
        spec = json.load(open(dq_checks_path, encoding="utf-8"))
        for c in spec.get("columns", []):
            if c.get("kind") == "date":
                add(c["sheet"], c["column"])
        if by_sheet:
            return dict(by_sheet)

    # 1. Dictionary name / description hints
    for sh, col, desc in read_data_dictionary(workbook_path):
        dl = desc.lower()
        if DATE_NAME_RE.search(col) or dl.startswith("date ") or "date of " in dl or "calendar date" in dl:
            add(sh, col)

    # 2. Value-based discovery across all sheets (catches unusually named date columns)
    wb = read_workbook(workbook_path)
    for sh, sdata in wb.items():
        if sh.lower() in ("data_dictionary", "dictionary", "readme", "notes", "metadata"):
            continue
        rows = sdata["rows"]
        if not rows:
            continue
        sample = rows[: min(len(rows), 250)]
        for j, col in enumerate(sdata["headers"]):
            if not col or (sh, col) in seen:
                continue
            n_non_blank = 0
            n_date_like = 0
            for _, vals, kinds in sample:
                _, st, _ = parse_date_cell(vals[j], kinds[j])
                if st in ("blank", "placeholder"):
                    continue
                n_non_blank += 1
                if st in ("excel_date", "text_iso", "text_non_iso", "ambiguous_format"):
                    n_date_like += 1
            if n_non_blank >= 5 and (n_date_like / n_non_blank) >= 0.5:
                add(sh, col)

    return dict(by_sheet)


def detect_spikes(counter, window_days=7, ratio_threshold=1.35, min_excess=20):
    """Find calendar days whose count spikes far above surrounding days."""
    if len(counter) < 5:
        return []
    dates = sorted(counter.keys())
    date_objs = [dt.date.fromisoformat(d) for d in dates]
    spikes = []
    for i, d_str in enumerate(dates):
        d_obj = date_objs[i]
        cnt = counter[d_str]
        neighbors = [
            counter[dates[j]]
            for j in range(len(dates))
            if j != i and 1 <= abs((date_objs[j] - d_obj).days) <= window_days
        ]
        if len(neighbors) < 4:
            continue
        med = statistics.median(neighbors)
        if med <= 0:
            continue
        ratio = cnt / med
        excess = cnt - med
        if ratio >= ratio_threshold and excess >= min_excess:
            spikes.append((d_str, cnt, round(med, 1), round(ratio, 2), round(excess, 1)))
    spikes.sort(key=lambda x: -x[3])
    return spikes


def detect_dom_heaping(counter):
    """Check whether 1st or 15th of the month has abnormal heaping across >= 30 distinct dates."""
    if len(counter) < 30:
        return []
    dom_counts = collections.Counter()
    for d_str, cnt in counter.items():
        dom_counts[int(d_str[8:10])] += cnt
    tot = sum(dom_counts.values())
    if tot < 100:
        return []
    med_dom = statistics.median(dom_counts.values())
    if med_dom <= 0:
        return []
    hits = []
    for dom in (1, 15):
        c = dom_counts.get(dom, 0)
        if c / med_dom >= 1.8 and (c - med_dom) >= 20:
            hits.append((dom, c, round(med_dom, 1), round(c / med_dom, 2)))
    return hits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workbook", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dq-checks", default=None)
    args = ap.parse_args()

    date_cols = discover_date_columns(args.workbook, args.dq_checks)
    if not date_cols:
        sys.exit("No date columns found in workbook or dq_checks.json.")

    wb = read_workbook(args.workbook, sheets=list(date_cols.keys()))
    lines = [
        f"# Date overview: `{args.workbook}`",
        "",
        "Read-only reconnaissance of date storage, format consistency, ranges, blanks, pairwise order, "
        "and daily/day-of-month spikes. No personal identifiers are read or shown. No data was modified.",
        "",
    ]

    for sh, cols in date_cols.items():
        sdata = wb.get(sh)
        if not sdata:
            continue
        hdr = sdata["headers"]
        rows = sdata["rows"]
        n_rows = len(rows)
        lines += [f"## Sheet `{sh}` ({n_rows:,} rows)", ""]
        lines += [
            "| Column | Excel date | ISO text | Non-ISO | Ambiguous | Unparseable | Blank | Placeholder | Min date | Max date |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---|---|",
        ]

        parsed_cols = {}
        day_counters = {}
        for col in cols:
            if col not in hdr:
                lines.append(f"| `{col}` | *(missing)* | | | | | | | | |")
                continue
            j = hdr.index(col)
            st_counts = collections.Counter()
            parsed = []
            day_cnt = collections.Counter()
            for _, vals, kinds in rows:
                iso, st, _ = parse_date_cell(vals[j], kinds[j])
                st_counts[st] += 1
                parsed.append(dt.date.fromisoformat(iso) if iso else None)
                if iso:
                    day_cnt[iso] += 1
            parsed_cols[col] = parsed
            day_counters[col] = day_cnt
            non_null = sorted(day_cnt.keys())
            dmin = non_null[0] if non_null else "—"
            dmax = non_null[-1] if non_null else "—"
            lines.append(
                f"| `{col}` | {st_counts['excel_date']:,} | {st_counts['text_iso']:,} | "
                f"{st_counts['text_non_iso']:,} | {st_counts['ambiguous_format']:,} | "
                f"{st_counts['unparseable']:,} | {st_counts['blank']:,} | "
                f"{st_counts['placeholder']:,} | {dmin} | {dmax} |"
            )
        lines.append("")

        present_cols = [c for c in cols if c in parsed_cols]
        if len(present_cols) >= 2:
            lines += [
                "### Pairwise date comparisons (`col_a` vs `col_b`)",
                "",
                "| `col_a` | `col_b` | Both present | `a < b` | `a == b` | `a > b` | Median `(b - a)` days | Range `(b - a)` |",
                "|---|---|---:|---:|---:|---:|---:|---|",
            ]
            for i in range(len(present_cols)):
                for k in range(i + 1, len(present_cols)):
                    ca, cb = present_cols[i], present_cols[k]
                    va, vb = parsed_cols[ca], parsed_cols[cb]
                    diffs = [(b - a).days for a, b in zip(va, vb) if a is not None and b is not None]
                    if not diffs:
                        continue
                    lt = sum(d > 0 for d in diffs)
                    eq = sum(d == 0 for d in diffs)
                    gt = sum(d < 0 for d in diffs)
                    med = statistics.median(diffs)
                    lines.append(
                        f"| `{ca}` | `{cb}` | {len(diffs):,} | {lt:,} | {eq:,} | {gt:,} | "
                        f"{med:g} | {min(diffs)} to {max(diffs)} |"
                    )
            lines.append("")

        spike_rows = []
        for col in present_cols:
            for d_str, cnt, med, ratio, excess in detect_spikes(day_counters[col]):
                spike_rows.append((col, d_str, cnt, med, ratio, excess))
        if spike_rows:
            lines += [
                "### Candidate daily-count spikes (potential batch-entry heaping)",
                "",
                "| Column | Date | Count | Local 7d median | Ratio | Excess rows |",
                "|---|---|---:|---:|---:|---:|",
            ]
            for col, d_str, cnt, med, ratio, excess in spike_rows[:25]:
                lines.append(f"| `{col}` | {d_str} | {cnt:,} | {med:,.1f} | {ratio:.2f}x | +{excess:,.1f} |")
            lines.append("")

        dom_rows = []
        for col in present_cols:
            for dom, cnt, med, ratio in detect_dom_heaping(day_counters[col]):
                dom_rows.append((col, dom, cnt, med, ratio))
        if dom_rows:
            lines += [
                "### Candidate day-of-month heaping (1st / 15th preference)",
                "",
                "| Column | Day of month | Count | Median day-of-month count | Ratio |",
                "|---|---:|---:|---:|---:|",
            ]
            for col, dom, cnt, med, ratio in dom_rows:
                lines.append(f"| `{col}` | {dom} | {cnt:,} | {med:,.1f} | {ratio:.2f}x |")
            lines.append("")

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"Wrote {args.out} ({sum(len(v) for v in date_cols.values())} date columns across {len(date_cols)} sheets).")


if __name__ == "__main__":
    main()
