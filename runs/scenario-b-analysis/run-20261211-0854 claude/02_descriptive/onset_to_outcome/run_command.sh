#!/bin/sh
# R version 4.5.2 (2025-10-31); run 2026-12-11 08:55; run from the project root
Rscript .agents/skills/B2_epi_onset-to-outcome/scripts/onset_to_outcome.R --input=data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx --sheet=linelist --censor-date=2026-04-28 --start-date=2026-03-06 --official-counts=records=51673,confirmed=8642,suspected=1928,not_a_case=41103,deaths_confirmed_suspected=122 --outdir=runs/scenario-b-analysis/run-20261211-0854/02_descriptive/onset_to_outcome
