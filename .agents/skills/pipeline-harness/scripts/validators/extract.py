"""02_extract: every sheet of every raw workbook, as a CSV with the same rows, header and values.

Recomputed from the raw workbook with openpyxl (read only). The extraction script itself is
written by the agent (R or Python); this check does not use it.
"""
import os

from pipeline_lib import canon_cell, read_csv
from validators import sheet_key


def validate(ctx):
    missing = header_bad = nonblank_bad = 0
    details = []
    wbs = ctx.raw_workbooks()
    ctx.check("raw_workbook_found", bool(wbs), f"{len(wbs)} workbook(s)")
    for wb in wbs:
        stem = os.path.splitext(os.path.basename(wb))[0]
        folder = os.path.join(ctx.dir, stem)
        for sheet, (header, rows) in ctx.workbook(wb).items():
            k = sheet_key(f"{stem}__{sheet}")
            ctx.fact(f"xlsx_rows__{k}", len(rows))
            path = os.path.join(folder, f"{sheet}.csv")
            if not os.path.exists(path):
                missing += 1
                ctx.fact(f"csv_rows__{k}", -1)
                details.append(f"missing {stem}/{sheet}.csv")
                continue
            h, crow = read_csv(path)
            ctx.fact(f"csv_rows__{k}", len(crow))
            if [c.strip() for c in h] != header:
                header_bad += 1
                details.append(f"{sheet}: header differs")
            # non-blank cells per column, workbook vs CSV
            n = min(len(header), len(h))
            for j in range(n):
                a = sum(1 for r in rows if j < len(r) and canon_cell(r[j]) != "")
                b = sum(1 for r in crow if j < len(r) and r[j].strip() != "")
                if a != b:
                    nonblank_bad += 1
                    details.append(f"{sheet}.{header[j]}: {a} non-blank in workbook, {b} in CSV")
    ctx.fact("n_sheets_missing", missing)
    ctx.fact("n_header_mismatch", header_bad)
    ctx.fact("n_nonblank_mismatch", nonblank_bad)
    ctx.check("sheets_extracted", missing == 0, "; ".join(d for d in details if d.startswith("missing")))
    ctx.check("headers_match", header_bad == 0)
    ctx.check("nonblank_counts_match", nonblank_bad == 0, "; ".join(details[:8]))
