"""02_extract: every sheet of every raw workbook, as a CSV with the same rows, header and values.

Recomputed from the raw data files (read only); any scenario, any number of workbooks. Raw files
that are already flat tables (CSV, TSV) need no extraction and are not expected here. The
extraction script itself is written by the agent (R or Python); this check does not use it.
"""
import os

from pipeline_lib import canon_cell, read_csv, read_table_file
from validators import sheet_key

WORKBOOK = (".xlsx", ".xlsm", ".xls")


def validate(ctx):
    missing = header_bad = nonblank_bad = 0
    details = []
    wbs = [f for f in ctx.raw_files() if f.lower().endswith(WORKBOOK)]
    ctx.check("raw_data_found", bool(ctx.raw_files()), f"{len(ctx.raw_files())} raw data file(s), {len(wbs)} workbook(s)")
    for wb in wbs:
        stem = os.path.splitext(os.path.basename(wb))[0]
        folder = os.path.join(ctx.dir, stem)
        try:
            tables = read_table_file(wb)
        except ValueError as e:
            ctx.check("raw_format_readable", False, str(e))
            continue
        for sheet, (header, rows) in tables.items():
            k = sheet_key(f"{stem}__{sheet}")
            ctx.fact(f"source_rows__{k}", len(rows))
            path = os.path.join(folder, f"{sheet}.csv")
            if not os.path.exists(path):
                missing += 1
                ctx.fact(f"extracted_rows__{k}", -1)
                details.append(f"missing {stem}/{sheet}.csv")
                continue
            h, crow = read_csv(path)
            ctx.fact(f"extracted_rows__{k}", len(crow))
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
