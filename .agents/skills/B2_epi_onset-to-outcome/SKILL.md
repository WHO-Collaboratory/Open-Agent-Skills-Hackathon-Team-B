---
name: B2_epi_onset-to-outcome
description: >-
  Describes the time from symptom onset to outcome (death and recovery) among
  confirmed cases, with pending cases right-censored at the extract date, death
  and recovery as competing risks (Aalen-Johansen), bootstrap 95% intervals,
  right-truncation-adjusted fits, outcome-data anomaly diagnostics, and
  sensitivity analyses. Writes CSVs and a concise report. Use when asked for
  onset to outcome, onset to recovery, time to recovery, duration of illness, or
  the full distribution of onset to death. For crude and delay-adjusted CFR,
  use B2_epi_cfr_skill (or severity-estimation for IFR/HFR/blanking-adjusted
  severity); for onset to clinical presentation/admission, use
  b2-time-to-clinical-presentation; for production modelling delay handoffs, use
  delay-distribution.
---

# Time from Onset to Outcome (Illness Duration & Outcome-Data Diagnostics)

Single canonical Domain 2 skill for **symptom onset to death and recovery** (competing risks with pending cases right-censored at the extract date) and **systematic outcome-data anomaly diagnostics** (unit recording dropout, outcome-date heaping, equal entry/event dates, day/month transpositions, and cross-ID re-registrations).

**Clean boundaries:**
- **Crude & delay-adjusted CFR** → `B2_epi_cfr_skill`; **full severity pyramid (IFR / IHR / CHR / HFR / MCAR-blanking-adjusted severity)** → Domain 3 `severity-estimation` (do not turn this skill's cumulative incidence into a headline CFR or IFR).
- **Onset to clinical presentation, hospital admission, reporting, and lab turnaround** → `b2-time-to-clinical-presentation` (do not duplicate `onset → admission` here).
- **Production double-interval-censored / growth-adjusted delay PMFs** for downstream modelling → Domain 3 `delay-distribution`.

In a growing outbreak many cases have no outcome yet at the extract date. Medians computed only from cases with an outcome are biased short, because recent cases with long delays have not had time to die or recover. This skill treats pending cases as right-censored, death and recovery as competing outcomes, and audits processed line lists for recording failures that pass simple date checks (e.g., a unit stopping outcome entry, batch-entered death dates, death notifications creating second records under new IDs, or transposed day/month dates).

## Inputs

- **Case line list** (`.xlsx`, `.xls`, or `.csv` directly supported by `scripts/onset_to_outcome.R`; export from `.duckdb`/`.parquet` to temporary CSV in memory/scratch if needed):
  - **Pipeline / orchestrated mode:** Read Domain 1's gated, deduplicated export (`outputs/12_export/`) or the orchestrator's canonical deduplicated working table alongside `schema_mapping.json`. State explicitly which source was used and whether deduplication was already performed upstream (note that when `person_key`/names are stripped or pseudonymised, the script's name-based cross-ID check cannot inspect raw names—rely on Domain 1's `dedup_merge_log.csv` or pseudonymised `PER-` tokens instead).
  - **Standalone mode:** Use the cleaned/processed line list (never raw uncleaned exports unless cleaning is explicitly requested).
- **Required mapped columns** (mapped via `--col-*` flags from `schema_mapping.json` or data dictionary): `case_status` (`--col-case-type`), `onset_date` (`--col-onset`), `outcome` (`--col-outcome`), `outcome_date` (`--col-date-outcome`).
- **Optional mapped columns:** `record_id` (`--col-id`), `person_key` (`--col-name`, in memory only—never exported), `sex`, `age`, `geo_unit` (`--col-place`), `geo_parent` (`--col-zone`), `facility` (`--col-facility`), `source` (`--col-source`), `report_date` (`--col-reporting`), `admission_date` (`--col-admission`).
- **Required parameters:**
  - `--censor-date=YYYY-MM-DD`: extract / cutoff date ($T_{\text{cutoff}}$ from `schema_mapping.json`, metadata, or max event date).
  - `--outdir=<path>`: honor caller-supplied `--output-dir` / pipeline `write_to` (default `outputs/20_descriptive/B2_epi_onset-to-outcome`).
- **Optional parameters:** `--start-date=YYYY-MM-DD` (earliest plausible onset), `--official-counts=...` (only if official totals are provided in metadata/briefing for reconciliation), `--max-delay` (default `90`), `--min-n` (`10`), `--tau-min-risk` (`25`), `--boot` (`200`), and value-label flags (`--died-values=`, `--recovered-values=`, `--confirmed-values=`, `--suspected-values=`, `--notcase-values=`).
- **Main population:** Confirmed cases. **Sensitivity:** Confirmed + Probable/Suspected. Never include ruled-out `"Not a case"` records in illness-duration estimates; count their deaths separately and report them.
- **Privacy & harness rule (`row_level: false`, `pii: forbidden`):** Never write personal names into any output. When running under `pipeline-harness` (`outputs/20_descriptive/`), keep all aggregate CSVs and figures in `--outdir`, and either redact/omit raw record IDs from row-level diagnostic logs (`data_quality_log.csv`, `dedup_log.csv`, `check_crossid_duplicates.csv`) or write row-level logs to a scratch directory outside `outputs/20_descriptive/` while keeping aggregate counts in `checks_summary.csv` and `data_quality_summary.csv`.

## Tools and resources
- R with `readxl`, `dplyr`, `ggplot2`, `survival`, and `jsonlite` (required; do not install packages). Competing risks use `survival::survfit` with a multi-state factor event (`cmprsk`/`tidycmprsk` not needed).
- `scripts/onset_to_outcome.R` (in this skill folder) runs the full analysis and checks. Run `Rscript .agents/skills/B2_epi_onset-to-outcome/scripts/onset_to_outcome.R --help` for all options.
- Every check and analysis section runs inside isolated error handling: if one fails, the script logs it and continues.

## Instructions

1. **Resolve schema and parameters before running**
   - Load `schema_mapping.json` (when orchestrated) or inspect the sheet/table and data dictionary (standalone). Record:
     - column mapping (including place, facility, and reporting-source columns)
     - value-label mapping (confirmed, suspected/probable, not a case, died, recovered)
     - censor date ($T_{\text{cutoff}}$), optional outbreak start date, deduplication source (upstream vs. standalone), and any official totals for reconciliation.

2. **Run `scripts/onset_to_outcome.R`** from the project root (never writing into raw/processed data folders):
   ```bash
   mkdir -p <outdir>
   Rscript .agents/skills/B2_epi_onset-to-outcome/scripts/onset_to_outcome.R \
     --input=<deduplicated_or_processed_linelist> \
     --sheet=<sheet_if_xlsx> \
     --censor-date=<YYYY-MM-DD> \
     [--start-date=<YYYY-MM-DD>] \
     [--official-counts=<key=val,...>] \
     [--col-onset=<col> --col-outcome=<col> --col-date-outcome=<col> ...] \
     --outdir=<outdir> \
     > <outdir>/console_log.txt 2>&1
   ```
   *(Example for Scenario B standalone: `--censor-date=2026-04-28 --start-date=2026-03-06 --official-counts=records=51673,confirmed=8642,suspected=1928,not_a_case=41103,deaths_confirmed_suspected=122`.)*
   The script writes `run_command.sh` in `<outdir>`; quote it in the report. If running under `pipeline-harness`, verify no raw record IDs or names remain in `<outdir>` CSVs (move or strip row-level IDs from `data_quality_log.csv` / `dedup_log.csv` / `check_crossid_duplicates.csv` if needed to satisfy `pii: forbidden`).

3. **Read `checks_summary.csv` first**
   - Rows are sorted `STOP`, `FAILED`, `FLAG`, `not run`, `ok`. Every `STOP`, `FAILED`, and `FLAG` row must appear in the report with what was done. Check `data_quality_summary.csv` for unrecognised labels (e.g., `Dead`, `Conf.`); if found, add to the value-label flags and re-run.

   | Check (output file) | Signature in the data | Primary analysis | Sensitivity |
   |---|---|---|---|
   | Outcome recording by unit (`check_outcome_recording_by_unit.csv`) | Unit with far fewer outcomes in last 7–14d than expected, abrupt outcome cutoff before censor date, or excess pending among 14–21d-old onsets | kept (flagged) | unit-specific censor date; unit excluded |
   | Outcome-date heaping (`check_outcome_date_heaping.csv`, `check_outcome_date_concentration.csv`, `outcome_dates_by_day.png`) | Day with ≥3× surrounding outcomes; unit whose deaths pile onto 1–2 dates despite spread-out onsets | kept as given (flagged) | midpoint & earliest plausible date; records dropped (report all) |
   | Delays and equal dates by unit (`check_delay_by_unit.csv`, `check_date_equalities_by_unit.csv`) | Unit with anomalous onset/admission-to-outcome delay or high `outcome_date == report_date` / `onset_date == admission_date` | kept (flagged) | entry-date equals treated like heaped dates; unit excluded |
   | Day/month transposition (`check_daymonth_transposition.csv`, `check_onset_day_of_month.csv`) | Out-of-window onset or abnormal reporting delay fixed by swapping day & month | onset invalid (excluded) | swapped date used |
   | Early onsets | Onset before `--start-date` or isolated before a 14+ day gap | excluded | included |
   | Cross-ID duplicates | Same person + same outcome/admission date under different IDs (when not already resolved upstream) | earliest plausible onset kept, missing outcome filled | both copies kept |
   | Stale pending | Still pending long after almost all cases resolved | censored at censor date | censored at last known date |
   | Reconciliation (`reconciliation.csv`) | Counts differ from supplied official totals | — | — |

   - **Look at the data directly too:** Inspect `figures/delay_vs_onset_date.png` (diagonal pile-ups = outcome dates set to a recent entry date), `figures/outcome_dates_by_day.png`, and `categories_by_unit_confirmed.csv`. If `> 5%` of confirmed cases are affected by a systematic anomaly, describe it **before** presenting estimates and show as-given vs. corrected results side by side.

4. **Report estimates in this order**
   - **Primary — Aalen-Johansen (AJ) competing-risks estimates** (`delay_summary.csv`, method `"Aalen-Johansen"`): For death and recovery separately, report median, IQR, and 5th/95th percentiles with bootstrap 95% CIs (`*_ci`) and `n`, plus cumulative incidence at fixed horizons (`cumulative_incidence_*.csv`) with CIs and `n` at risk. State that quantiles are conditioned on reaching the outcome by $\tau$ (last day with $\ge$ `tau-min-risk` at risk) and that the tail beyond $\tau$ is unidentifiable.
   - **Descriptive parametric right-truncation fits** (`parametric_fits.csv`): Gamma, Log-normal, and Weibull with single-day interval censoring and right truncation at $T_{\text{cutoff}}$. Report best-AIC family (and runners-up with $\Delta\text{AIC} < 2$) with parameters, mean, median, 95th percentile, and bootstrap CIs. Note that production double-interval-censored / growth-adjusted delay PMFs for modelling should be produced via Domain 3 **`delay-distribution`**.
   - **Naive complete-case estimate**: For comparison only, explicitly labelled `"biased short"`.
   - Qualify that AJ cumulative incidence of death at $\tau$ is a censoring-adjusted descriptive proportion within $\tau$ days—**not** a final CFR or IFR (delegate descriptive CFR to **`B2_epi_cfr_skill`** and IFR/MCAR-blanking-adjusted severity to **`severity-estimation`**).

5. **Cross-checks and STOP rules (`crosscheck.csv`, `checks_summary.csv`)**
   - AJ median and truncation-fit median should agree within ~3 days or 30%; early-onset and complete-follow-up naive medians should sit close to AJ.
   - **STOP triggers:** median disagreement; $\tau$ exceeds outbreak span; complete-follow-up cohort mostly flagged; fitted mean/median exceeds longest observed delay; bootstrap upper limit `> 10×` estimate; or analysed deaths exceed official count. Never report a STOP result without diagnosing it.
   - Before attributing a disagreement to chance/weak identifiability, rule out in order with tables: (a) outcome-date heaping/batch entry, (b) unit recording dropout, (c) onset date errors, (d) delay change over time (`delay_by_onset_period.csv`), (e) cross-ID duplicates—and check whether the corresponding sensitivity scenario resolves it.

6. **Sensitivity analyses, small numbers, and exclusions**
   - Report every scenario in `sensitivity_analyses.csv` (and flag any `FAILED` scenario) with a clear robustness statement.
   - **Small numbers (Domain 2 standard):** Every row/panel shows `n`; suppress quantiles when `< 10` events (`--min-n=10`); flag age/unit strata with `< 5` deaths or `< 30` cases. Describe age-group differences (`by_age_group_confirmed.csv`) only where each group has sufficient deaths.
   - Use `excluded_vs_analysed_confirmed.csv` and `categories_by_unit_confirmed.csv` to assess whether excluded records differ systematically from analysed ones.
   - **Optional admission-to-outcome extension:** If `admission_date` exists and length of stay (`admission → outcome`) is requested, report only AJ `admission-to-outcome` from `results.json` as an extension—do **not** duplicate `onset → admission` here (owned by `b2-time-to-clinical-presentation`), and delegate hospital LOS/HFR modeling to `severity-estimation`.

7. **Fallback if the script cannot run on a non-standard format**
   - Fix CLI mapping arguments (or convert `.duckdb`/`.parquet` to a temporary CSV) rather than editing raw data. If writing custom code, preserve censoring at $T_{\text{cutoff}}$, AJ competing risks (`survfit(Surv(time, factor(event, levels=c("censor","died","recovered"))) ~ 1)`), bootstrap CIs, `n` on every estimate, logged exclusions, and the Step 3 checks.

## Outputs
Honor any caller-supplied `--output-dir` / pipeline `write_to` path. Default standalone output folder: `outputs/20_descriptive/B2_epi_onset-to-outcome/`.
- **Aggregate CSVs:** `checks_summary.csv` (read first), `data_quality_summary.csv`, `check_outcome_recording_by_unit.csv`, `check_outcome_date_heaping.csv`, `check_outcome_date_concentration.csv`, `check_delay_by_unit.csv`, `check_date_equalities_by_unit.csv`, `check_daymonth_transposition.csv`, `check_onset_day_of_month.csv`, `reconciliation.csv`, `delay_summary.csv`, `cumulative_incidence_<pop>.csv`, `aj_curve_<pop>.csv`, `parametric_fits.csv`, `crosscheck.csv`, `sensitivity_analyses.csv`, `completeness_by_onset_week.csv`, `delay_by_onset_period.csv`, `by_age_group_confirmed.csv`, `record_categories_by_class.csv`, `excluded_vs_analysed_confirmed.csv`, `categories_by_unit_confirmed.csv`, `outcome_dates_by_day.csv`.
- **Row-level diagnostic logs (standalone / scratch only—never expose raw IDs or PII under `outputs/20_descriptive/`):** `data_quality_log.csv`, `dedup_log.csv`, `check_crossid_duplicates.csv`.
- **Provenance & figures:** `results.json`, `run_command.sh`, `console_log.txt`, and `figures/` (`cumulative_incidence_confirmed.png`, `observed_delays_confirmed.png`, `delay_vs_onset_date.png`, `outcome_dates_by_day.png`, `outcome_completeness_by_week.png`).
- **Report (`onset_to_outcome.md`)** containing: exact command (`run_command.sh`), R version, data source, deduplication basis, censor/start dates, column & value mapping; **data problems first** (every STOP/FLAG/FAILED check and reconciliation); exclusion/alteration counts by reason; primary AJ + descriptive parametric + naive (labelled biased) results (and as-given vs. corrected side by side when systematic anomalies exist); sensitivity table; figures, limitations, and human-review items.

## Success criteria
- Pending cases are right-censored at a stated $T_{\text{cutoff}}$; death and recovery are competing risks; naive complete-case medians are never presented as the headline.
- Every median, quantile, cumulative incidence, and fit parameter has a 95% CI and `n`; quantiles with `< min-n` events are suppressed.
- Every `STOP`/`FLAG`/`FAILED` row in `checks_summary.csv` is reported and diagnosed via Step 5 tables; counts reconcile with upstream `confirmed_unique` (and official totals if provided).
- Every excluded/altered/flagged group is counted and evaluated in `sensitivity_analyses.csv`; `"Not a case"` deaths are excluded and counted separately.
- Reproducible from `run_command.sh`; zero personal names (and zero raw record IDs under `outputs/20_descriptive/`) appear in published outputs.

## Limitations and human review
Check manually (not automated by the script):
- **Heaping in delays and onset dates:** Check day-level spikes in `onset → outcome` delays (e.g., rule-based 14-day recovery) and 1st-of-month onset spikes; treat rule-based dates as unknown.
- **Outcome mix by unit:** Tabulate death share among resolved cases by facility/zone/period to catch reversed outcome codes.
- **Conflicting records of the same person:** When standalone deduplication encounters conflicting outcomes on the same ID (e.g., recovered then died on readmission), the script sets the outcome to missing; inspect `dedup_log.csv` (or rely on Domain 1 deduplication) and preserve the true final outcome.
- **Reconciliation:** A small net difference can mask offsetting errors—explain each component.
- **Method bounds & stationarity:** Unit-specific censor dates and imputed heaped dates are sensitivity bounds, not exact corrections; assumes stationary delay distributions across early and recent onsets; check censor date, label mapping, and excluded-vs-analysed balance before release.

## Assumptions Checklist
Record all onset-to-outcome assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `onset_to_outcome.md` and verify:
- [ ] **Non-informative censoring & competing risks (`origin: Analyst choice`)**: Pending records represent ongoing follow-up rather than stopped reporting or blanked outcomes; delegate IPW blanking-adjusted CFR/IFR to `severity-estimation` (`handling: Bias-Analysis`).
- [ ] **Stationary delay distribution (`origin: Data-dictated`)**: Onset-to-death and onset-to-recovery distributions assumed constant across early vs. recent cohorts (`handling: Sensitivity`).
- [ ] **Day-level interval censoring & `max-delay` cutoff (`origin: Analyst choice`)**: Same-day events coded as day 0; plausibility cutoff (`max-delay = 90d`) and tail unidentifiability beyond $\tau$ documented; delegate double-interval-censored modelling handoffs to `delay-distribution` (`handling: Sensitivity`).
- [ ] **Anomaly sensitivity bounds (`origin: Data-dictated`)**: Unit-level recording dropout, outcome-date heaping, and date transpositions bounded via `sensitivity_analyses.csv` (`handling: Sensitivity`).
