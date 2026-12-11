"""07_clean_data: cleaned records partition the raw rows; uids unique; merges logged."""
import os
import re

from pipeline_lib import read_csv
from validators import sheet_key


def validate(ctx):
    wb = ctx.raw_workbooks()[0]
    sheets = ctx.data_sheets(wb)
    mh, mrows = read_csv(os.path.join(ctx.dir, "dedup_merge_log.csv"))
    merged_logged = set()
    if "sheet" in mh and "kept_excel_row" in mh:
        si, ki = mh.index("sheet"), mh.index("kept_excel_row")
        merged_logged = {(r[si], r[ki].strip()) for r in mrows}
    twice = unknown = uid_dup = merges_unlogged = missing = 0
    for sheet, (header, wrows) in sheets.items():
        p = os.path.join(ctx.dir, f"cleaned_{sheet}.csv")
        k = sheet_key(sheet)
        ctx.fact(f"sheet_rows__{k}", len(wrows))
        if not os.path.exists(p):
            missing += 1
            ctx.fact(f"covered_rows__{k}", 0)
            continue
        h, rows = read_csv(p)
        si, ui = h.index("source_excel_rows"), h.index("record_uid")
        valid = set(range(2, len(wrows) + 2))
        seen = set()
        for r in rows:
            nums = [int(x) for x in re.findall(r"\d+", r[si])]
            for n in nums:
                if n not in valid:
                    unknown += 1
                elif n in seen:
                    twice += 1
                seen.add(n)
            if len(nums) > 1 and not any((sheet, str(n)) in merged_logged for n in nums):
                merges_unlogged += 1
        uids = [r[ui] for r in rows]
        uid_dup += len(uids) - len(set(uids))
        ctx.fact(f"covered_rows__{k}", len(seen & valid))
    ctx.fact("n_rows_twice", twice)
    ctx.fact("n_rows_unknown", unknown)
    ctx.fact("n_uid_duplicates", uid_dup)
    ctx.fact("n_merges_unlogged", merges_unlogged)
    ctx.fact("n_sheets_missing", missing)
    ctx.check("rows_partitioned", twice == 0 and unknown == 0, f"{twice} rows twice, {unknown} unknown rows")
    ctx.check("merges_logged", merges_unlogged == 0, f"{merges_unlogged} multi-row record(s) without a merge log entry")
