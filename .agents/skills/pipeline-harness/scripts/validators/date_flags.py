"""05_date_flags: one flag row per data row of each sheet, keyed by a valid excel_row."""
import os

from pipeline_lib import read_csv
from validators import sheet_key


def validate(ctx):
    wbs = ctx.raw_workbooks()
    bad = 0
    for wb in wbs:
        for sheet, (header, rows) in ctx.workbook(wb).items():
            p = os.path.join(ctx.dir, f"date_flags_{sheet}.csv")
            if not os.path.exists(p):
                continue  # a sheet without dates has no flag table; coverage is check_date_flags' rule
            h, fr = read_csv(p)
            k = sheet_key(sheet)
            ctx.fact(f"sheet_rows__{k}", len(rows))
            ctx.fact(f"flag_rows__{k}", len(fr))
            j = h.index("excel_row")
            er = [r[j] for r in fr]
            valid = {str(i) for i in range(2, len(rows) + 2)}
            bad += (len(er) - len(set(er))) + sum(e not in valid for e in er)
    ctx.fact("n_excel_row_bad", bad)
    ctx.check("excel_rows_valid", bad == 0, f"{bad} bad excel_row value(s)")
