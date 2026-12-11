"""Reference extraction used only by the probes (stands in for the agent-written extraction script)."""
import csv, os, sys, json, datetime as dt, openpyxl
src, out = sys.argv[1], sys.argv[2]
for f in sorted(os.listdir(src)):
    if not f.endswith(".xlsx") or f.startswith("~$"): continue
    stem = f[:-5]; d = os.path.join(out, stem); os.makedirs(d, exist_ok=True)
    wb = openpyxl.load_workbook(os.path.join(src, f), read_only=True, data_only=True)
    for ws in wb.worksheets:
        with open(os.path.join(d, ws.title + ".csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            for r in ws.iter_rows(values_only=True):
                if not any(c is not None and str(c).strip() for c in r): continue
                w.writerow(["" if c is None else (c.date().isoformat() if isinstance(c, dt.datetime) else c) for c in r])
    json.dump({"source": f}, open(os.path.join(d, "_manifest.json"), "w"))
    open(os.path.join(d, "_extraction_advisory.md"), "w").write("# Advisory\nFirst run.\n")
