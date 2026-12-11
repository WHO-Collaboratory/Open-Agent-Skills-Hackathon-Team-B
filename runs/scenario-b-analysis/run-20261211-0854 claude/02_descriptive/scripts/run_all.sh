#!/bin/sh
# Reproduce Stage 2 descriptive outputs. Run from anywhere; paths resolved relative to this folder.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../../../../.." && pwd)"; PY=/opt/anaconda3/bin/python3
cd "$HERE"
$PY dedup.py
$PY 01_case_counts.py
$PY 02a_epicurve_aggregate.py && Rscript 02b_epicurve_plot.R
$PY 03_attack_rate.py
$PY 04_presentation_delays.py
$PY 05_surveillance_cascade.py
$PY 06_vaccination.py
$PY 07_hospital_burden.py
cd "$ROOT"
OUT=runs/scenario-b-analysis/run-20261211-0854/02_descriptive/onset_to_outcome
Rscript .agents/skills/B2_epi_onset-to-outcome/scripts/onset_to_outcome.R --input=data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx \
  --sheet=linelist --censor-date=2026-04-28 --start-date=2026-03-06 \
  --official-counts=records=51673,confirmed=8642,suspected=1928,not_a_case=41103,deaths_confirmed_suspected=122 \
  --outdir=$OUT > $OUT/console_log.txt 2>&1
# PII scrub: the bundled script writes record ids into three logs; drop that column
$PY - "$OUT" <<'PYEOF'
import sys, os, pandas as pd
for f in ["data_quality_log.csv", "dedup_log.csv", "check_daymonth_transposition.csv"]:
    p = os.path.join(sys.argv[1], f); d = pd.read_csv(p)
    if "id" in d.columns: d.drop(columns=["id"]).to_csv(p, index=False)
PYEOF
