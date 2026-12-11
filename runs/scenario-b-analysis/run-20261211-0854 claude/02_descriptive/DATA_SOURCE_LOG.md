# Stage 2 data source log

**Decision:** Stage 2 used the canonical processed workbook
`data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx` (sheets linelist, contacts, vaccinations,
serosurvey, alerts, facilities, population, data_dictionary) and `data-scenario-B/processed/areas.geojson`,
`data-scenario-B/processed/health_zones.geojson`. It did **not** use Stage 1 (`../01_data_management/`) outputs.

**Why (fallback):**
1. Stage 1 cleaning was still running in parallel and had no outputs ready when Stage 2 started (`01_data_management/` was empty).
2. The Stage 2 skills (B2_epi_case-counts, epi-curve, b2-attack-rate, b2-time-to-clinical-presentation,
   B2_epi_onset-to-outcome) expect the canonical column names and the cross-sheet linkage of the processed
   workbook. Stage 1 outputs use suffixed or renamed columns.
3. The README says Domains 2-4 should use the processed workbook.

**De-duplication (in memory, aggregate audit only):** the processed linelist sheet has 52,957 rows, compared with the
51,673 records in the briefing. The fixed procedure from the bundled `B2_epi_onset-to-outcome` script was
ported to `scripts/dedup.py` and is used by every Stage 2 script:
(1) 482 exact duplicate rows removed;
(2)+(3) 791 rows merged into existing records, either by sharing a non-missing id or, for rows with no id, by a unique compatible match:
same name and ward with at least 2 of sex, age, onset and reporting agreeing, or (with no name) same ward, onset, sex, age and reporting.
721 rows with no id joined a record (28 of them had no name). 1 ambiguous row was kept separate. No merged record had conflicting values.
Result: **51,684 records**. Confirmed 8,642 and Suspected 1,928 match the briefing exactly. Not a case is 41,114, which is 11 more than the briefing.
Deaths among confirmed and suspected: the processed sheet has **122 death rows**, which equals the briefing anchor. Two of those rows are
duplicate records, so there are **120** de-duplicated deaths (116 confirmed, 4 suspected); 46 deaths are among Not a case.
The bundled onset-to-outcome script, which de-duplicates on its own, gives the same counts (`onset_to_outcome/reconciliation.csv`).
Full table: `dedup_audit.csv`.

**Read-only:** nothing was written into `data-scenario-B/` or `.agents/skills/`. Names and ids are dropped in
memory (`dedup.py`) and never written. The bundled R script writes record ids into `data_quality_log.csv`,
`dedup_log.csv` and `check_daymonth_transposition.csv`. That `id` column was removed after the run
(this step is part of `scripts/run_all.sh`). A scan of all output files for name and participant-id values found none.

**Other notes:** the census population is 857,900 (`population` sheet = `areas.geojson`); the briefing rounds it to 858,000.
No packages were installed. cmprsk was not needed: the onset-to-outcome script uses `survival::survfit` multi-state AJ.
