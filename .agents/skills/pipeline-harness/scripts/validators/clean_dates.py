"""06_clean_dates: raw kept verbatim, every change logged, clean dates in the study window.

Raw values are recomputed from the raw workbook; a change is any cell whose __clean value
differs from its raw value (both compared as text, dates as ISO). The change log must list
exactly those cells, with the clean value.
"""
import os

from pipeline_lib import canon_cell, iso_day, read_csv
from validators import sheet_key


def validate(ctx):
    wb = ctx.raw_workbooks()[0]
    sheets = ctx.workbook(wb)
    s0, s1 = ctx.aims_window()
    logged = {}
    lh, lrows = read_csv(os.path.join(ctx.dir, "date_change_log.csv"))
    ix = {c: lh.index(c) for c in ("sheet", "excel_row", "column", "new_clean")}
    for r in lrows:
        logged[(r[ix["sheet"]], r[ix["excel_row"]].strip(), r[ix["column"]])] = r[ix["new_clean"]].strip()
    changed = {}
    not_verbatim, days = 0, []
    for p in ctx.files("cleaned_dates_*.csv"):
        sheet = os.path.basename(p)[len("cleaned_dates_"):-4]
        h, rows = read_csv(p)
        k = sheet_key(sheet)
        header, wrows = sheets.get(sheet, ([], []))
        ctx.fact(f"sheet_rows__{k}", len(wrows))
        ctx.fact(f"clean_rows__{k}", len(rows))
        er = h.index("excel_row")
        cols = [c[:-7] for c in h if c.endswith("__clean")]
        for col in cols:
            ir, ic = h.index(col + "__raw") if col + "__raw" in h else None, h.index(col + "__clean")
            wj = header.index(col) if col in header else None
            for r in rows:
                row_no = r[er].strip()
                clean = r[ic].strip()
                raw_csv = r[ir] if ir is not None else ""
                if wj is not None and row_no.isdigit() and 0 <= int(row_no) - 2 < len(wrows):
                    wv = wrows[int(row_no) - 2]
                    if canon_cell(wv[wj] if wj < len(wv) else None) != canon_cell(raw_csv):
                        not_verbatim += 1
                if clean != canon_cell(raw_csv):
                    changed[(sheet, row_no, col)] = clean
                if clean:
                    d = iso_day(clean)
                    days.append(d if d is not None else -10**6)
    unlogged = sum(1 for key, v in changed.items() if logged.get(key) != v)
    extra = sum(1 for key in logged if key not in changed)
    ctx.fact("n_raw_not_verbatim", not_verbatim)
    ctx.fact("n_changes_recomputed", len(changed))
    ctx.fact("n_changes_unlogged", unlogged)
    ctx.fact("n_log_without_change", extra)
    has = s0 is not None and s1 is not None and bool(days)
    ctx.fact("has_window", has)
    ctx.fact("min_clean_day", min(days) if days else 0)
    ctx.fact("max_clean_day", max(days) if days else 0)
    ctx.fact("study_start_day", s0 or 0)
    ctx.fact("data_end_day", s1 or 0)
    ctx.check("raw_verbatim", not_verbatim == 0, f"{not_verbatim} cell(s) differ from the workbook")
    ctx.check("changes_logged", unlogged == 0 and extra == 0,
              f"{len(changed)} changed cells; {unlogged} not logged as such; {extra} log rows without a change")
