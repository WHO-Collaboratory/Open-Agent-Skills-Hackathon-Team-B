"""03_mapping: every extracted CSV and every column of it is mapped; headers read from the CSVs."""
import json
import os

from pipeline_lib import csv_header


def validate(ctx):
    ext = ctx.upstream_dir("extract")
    csvs = [p for p in ctx.files("*/*.csv", ext) if not os.path.basename(p).startswith("_")]
    configs = {}
    for p in ctx.files("*.json"):
        if os.path.basename(p).startswith("_"):
            continue
        cfg = json.load(open(p, encoding="utf-8"))
        configs[cfg.get("dataset_name") or os.path.splitext(os.path.basename(p))[0]] = cfg
    unmapped_ds = cols_unmapped = dup = review = pii_missing = 0
    det = []
    for p in csvs:
        name = os.path.splitext(os.path.basename(p))[0].lower()
        cfg = configs.get(name)
        if cfg is None:
            unmapped_ds += 1
            det.append(f"no config for {name}")
            continue
        src = {c.get("source_column") for c in cfg.get("columns", [])}
        miss = [h for h in csv_header(p) if h not in src]
        cols_unmapped += len(miss)
        if miss:
            det.append(f"{name}: {len(miss)} column(s) unmapped")
    for name, cfg in configs.items():
        tg = [c.get("target_column") for c in cfg.get("columns", [])]
        dup += len(tg) - len(set(tg))
        review += sum(c.get("status") == "needs_review" for c in cfg.get("columns", []))
        pii_missing += sum(not isinstance(c.get("contains_pii"), bool) for c in cfg.get("columns", []))
    ctx.fact("n_datasets_extracted", len(csvs))
    ctx.fact("n_datasets_unmapped", unmapped_ds)
    ctx.fact("n_columns_unmapped", cols_unmapped)
    ctx.fact("n_target_duplicates", dup)
    ctx.fact("n_needs_review", review)
    ctx.fact("n_pii_flag_missing", pii_missing)
    ctx.check("extract_found", len(csvs) > 0, f"{len(csvs)} extracted CSVs")
    ctx.check("all_mapped", unmapped_ds == 0 and cols_unmapped == 0, "; ".join(det[:6]))
    ctx.check("no_needs_review", review == 0, f"{review} column(s) need review")
