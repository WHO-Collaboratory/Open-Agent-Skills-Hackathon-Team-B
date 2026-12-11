---
name: B2_epi_onset-to-outcome
description: >-
  Describes the time from symptom onset to outcome (death and recovery)
  among confirmed cases, with pending cases censored at the extract date and
  death and recovery as competing outcomes, bootstrap 95% intervals, fits
  adjusted for recent cases, data-quality checks and sensitivity analyses.
  Writes CSVs. Use when asked for onset to outcome, onset to recovery, time to
  recovery, duration of illness, or the full distribution of onset to death.
  The case fatality ratio belongs to B2_epi_cfr_skill.
---

# Time from onset to outcome

How long after symptom onset do confirmed cases die or recover? `B2_epi_time-to-death`
gives one gamma mean for deaths only; this skill describes both outcomes together
and the checks behind them. Do not turn its results into a case fatality ratio;
`B2_epi_cfr_skill` does that.

In a growing outbreak many cases have no outcome yet at the time of the extract.
Medians computed only from cases with an outcome are biased short, because recent
cases with long delays have not had time to die or recover. This skill treats
pending cases as right-censored, and death and recovery as competing outcomes.

These methods assume that "no outcome yet" really means pending. Processed line
lists often break that assumption in ways that pass every simple date check: one
district stops entering outcomes, a hospital enters a week of deaths on one day,
a death notification creates a second record under a new id, day and month are
swapped before the date became a stored date. The script looks for these
patterns, and the agent must read its checks before reporting any estimate.

## Inputs

- De-duplicated line list: if `outputs/descriptive-epi/B2_epi_confirmed-count/linelist_deduplicated.xlsx`
  exists, read its `linelist` sheet instead of the processed workbook's `linelist` sheet.
  It is the same line list with duplicate records of the same person removed and names
  dropped (`B2_epi_confirmed-count`). Say which one was used. Without names the script's
  own check for re-registrations under a new id cannot run; `B2_epi_confirmed-count`
  has already flagged those.
- Otherwise: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`,
  sheet `linelist`. Do not use the raw workbook, not even to check a suspicion: the
  analysis must stand on the processed data.
- Columns (the script's defaults match): `id`, `case_type`, `sex`, `age`,
  `health_zone`, `ward`, `hospital`, `date_onset`, `date_reporting`,
  `date_admission`, `outcome`, `date_outcome`.
- Censor date: 2026-04-28, the last day the extract covers (README). Outbreak
  start: 2026-03-06, the earliest known onset (README).
- Official totals (README): records 51,673; confirmed 8,642; suspected 1,928;
  not a case 41,103; 122 deaths among alerts not ruled out.
- Main population: confirmed cases. Sensitivity: confirmed plus suspected. Never
  include "Not a case" (other illnesses); count their deaths and say so.
- Do not copy names into any output.

The script also works on other line lists: every column and label can be mapped
(`--col-...=`, `--died-values=` and similar; `--help` lists them), and
`--max-delay` (default 90), `--min-n` (10), `--tau-min-risk` (25) and `--boot`
(200) can be changed.

## Tools and resources
- R with readxl, dplyr, ggplot2, survival and jsonlite. These are all required. Do
  not install packages. Competing risks use `survival::survfit` with a
  multi-state factor event, so cmprsk and tidycmprsk are not needed.
- `scripts/onset_to_outcome.R` (in this skill folder) does the whole analysis. Run
  it with `--help` for all options. Columns are mapped with `--col-onset=...` and
  similar options. Labels are mapped with `--died-values=...`,
  `--confirmed-values=...` and similar options (comma-separated, case-insensitive).
- Every check and every analysis section runs separately: if one fails, the script
  logs it and continues. The data-quality files and `results.json` are written
  before the long analyses start.

## Instructions
1. **Look before running.** Read the data dictionary and the documentation. List
   the sheet's columns and the distinct values of classification, outcome and every
   place, facility or source column. Write down, each with its source:
   - the column mapping, including all place, facility and source columns
   - the value labels: which values mean confirmed, suspected, not a case, died
     and recovered
   - the censor date, the outbreak start date and the official totals
   Use confirmed cases as the main population and confirmed plus suspected as a
   sensitivity analysis. Never include "not a case" or ruled-out records (other
   illnesses); report how many of them died.
2. **Run the script** from the project root. Never write into the data folder or
   change the source file; all fixes happen in memory and are logged.
   ```bash
   mkdir -p outputs/descriptive-epi/B2_epi_onset-to-outcome
   Rscript .agents/skills/B2_epi_onset-to-outcome/scripts/onset_to_outcome.R \
     --input=outputs/descriptive-epi/B2_epi_confirmed-count/linelist_deduplicated.xlsx \
     --sheet=linelist --censor-date=2026-04-28 --start-date=2026-03-06 \
     --official-counts=records=51673,confirmed=8642,suspected=1928,not_a_case=41103,deaths_confirmed_suspected=122 \
     --outdir=outputs/descriptive-epi/B2_epi_onset-to-outcome \
     > outputs/descriptive-epi/B2_epi_onset-to-outcome/console_log.txt 2>&1
   ```
   Use the processed workbook as `--input` if the de-duplicated file does not
   exist. It takes about a minute. The script writes the exact command to
   `run_command.sh` in the output folder; quote it in the report.
3. **Read `checks_summary.csv` first.** Rows are sorted STOP, FAILED, FLAG, not run,
   ok. Every STOP, FAILED and FLAG row must appear in the report with what you did
   about it. Then read the `error` and `warning` rows of `data_quality_summary.csv`.
   If a label was "unrecognised" (for example `Dead`, `Conf.`), check whether it is a
   variant; if so, add it to the mapping and run again.

   What the checks look for, and what to do when one fires:

   | Check (output file) | Signature in the data | Primary analysis | Sensitivity |
   |---|---|---|---|
   | Outcome recording by unit (`check_outcome_recording_by_unit.csv`) | a zone, ward, facility or source with far fewer outcomes in the last 7 or 14 days than its share of recent cases predicts, no outcome after a date well before the censor date, or many more pending cases among onsets 14-21 days old | kept (flagged) | unit-specific censor date (its last outcome date), and unit excluded |
   | Outcome-date heaping (`check_outcome_date_heaping.csv`, `check_outcome_date_concentration.csv`, figure `outcome_dates_by_day.png`) | a day with 3x more outcomes than the days around it; a unit whose deaths fall on 1-2 dates although onsets are spread out | kept as given (flagged) | date set to midpoint and to earliest possible date; records dropped (biases the death CIF low; report all) |
   | Delays and equal dates by unit (`check_delay_by_unit.csv`, `check_date_equalities_by_unit.csv`) | a unit whose onset-to-outcome or admission-to-outcome delay differs from the rest; a unit where outcome date = reporting date, or onset = admission date, far more often than elsewhere (entry dates used as event dates) | kept (flagged) | outcome dates equal to an entry date treated like heaped dates; unit excluded |
   | Day/month transposition (`check_daymonth_transposition.csv`, `check_onset_day_of_month.csv`) | onset out of window or with an abnormal onset-to-reporting delay, and swapping day and month gives a plausible date | onset invalid (excluded) | swapped date used |
   | Early onsets (`data_quality_log.csv`) | onset before `--start-date`, or isolated onsets before a gap of 14+ days | excluded | included |
   | Cross-id duplicates (`check_crossid_duplicates.csv`) | same name, sex, age and place plus the same outcome date or admission date, under different ids (often a death notification with onset = admission and reporting = outcome date) | one record: earliest plausible onset kept, missing outcome filled | both copies kept (as given) |
   | Stale pending | still pending long after almost all cases have resolved | censored at censor date | censored at last known date |
   | Reconciliation (`reconciliation.csv`) | counts differ from official totals | - | - |

   **Reconciliation is a search, not a footnote.** If analysed deaths exceed the
   official count, look for duplicates under new ids (`check_crossid_duplicates.csv`,
   then by hand: same name and age with a different id). If they fall short, look
   for outcome-recording gaps and unrecognised labels. Explain every difference.

   **Look at the data yourself too.** The checks cover common failures, not all of
   them. Open `figures/delay_vs_onset_date.png` (points piling up on the dashed line
   = outcome dates set to a recent entry date), `figures/outcome_dates_by_day.png`
   and `categories_by_unit_confirmed.csv`. Ask of any column that identifies where
   or how a record entered: does any one value of it behave differently from the
   rest? If a problem has no automatic remedy, run the script on a filtered copy
   (written outside the data folder) as a sensitivity analysis.

   If more than about 5% of confirmed cases are affected, or a pattern points to a
   systematic problem, describe it to the user **before** the results, and show
   as-given and corrected results side by side.
4. **Report the estimates in this order.**
   - **Primary: Aalen-Johansen (AJ) estimates** with pending cases censored, from
     `delay_summary.csv`, method "Aalen-Johansen". For death and for recovery give
     the median, IQR and 5th/95th percentiles of the delay among those who reach
     that outcome, each with its bootstrap 95% CI (`*_ci` columns). Also give the
     cumulative incidence of death and of recovery at fixed days
     (`cumulative_incidence_*.csv`) with CIs and the number at risk. The quantiles
     come from the AJ cumulative incidence divided by its value at tau, the last day
     with at least `--tau-min-risk` still at risk; tau is held fixed in the
     bootstrap. Say that the tail beyond tau cannot be estimated.
   - **Parametric: right-truncation-adjusted fits** (`parametric_fits.csv`): gamma,
     lognormal and Weibull with daily interval censoring and right truncation at the
     censor date. Report the best-AIC fit with its parameters, mean, median and 95th
     percentile, each with a bootstrap CI; mention others with delta-AIC below 2.
     Give these to modellers.
   - **Naive complete-case estimate**: for comparison only, labelled "biased short".
   - Cumulative incidence of death at tau among confirmed cases is a
     censoring-adjusted proportion who died within tau days. It is not an
     infection fatality ratio, and it can still rise if deaths happen after tau.
5. **Cross-checks and STOP rules** (`crosscheck.csv`, `checks_summary.csv`).
   - The AJ median and the truncation-fit median should agree within about 3 days
     or 30%; the naive medians of early onsets and of the complete-follow-up cohort
     should be close to the AJ median.
   - The script raises **STOP** when: the two medians disagree; tau exceeds the
     span from outbreak start to censor date; the complete-follow-up cohort is
     mostly flagged records; a fitted mean or median exceeds the longest observed
     delay; or a bootstrap upper limit is more than 10x its estimate; or analysed
     deaths exceed the official count. Never report a STOP result without comment.
   - **Before choosing an explanation for a disagreement, rule out in this order,
     with a table for each:** (a) outcome-date heaping or batch entry (check 2);
     (b) outcome recording gaps by place or source (check 1); (c) onset date errors
     (transpositions, early onsets, onset = admission); (d) a change in delay over
     time (`delay_by_onset_period.csv`); (e) duplicates under new ids. Then see
     whether the disagreement goes away in the matching sensitivity scenario. Only
     when all are ruled out may you call it weak identifiability or chance.
6. **Sensitivity analyses** (`sensitivity_analyses.csv`). Report every scenario
   and say whether the main conclusions hold. The script runs one for each
   exclusion group (outcome without date, date without outcome, missing onset,
   over-long delays, early onsets, conflicting and possible duplicates), one for
   each flagged problem (see the table in step 3), "all flagged problems corrected
   together", the complete-follow-up cohort, and confirmed plus suspected. A
   failed scenario is listed with "FAILED" in the note; say so.
7. **Small numbers.** Every table row and figure panel must show its n. The script
   suppresses quantiles when an outcome has fewer than `min-n` events. Do not
   compute them by hand.
   - Fewer than 10 deaths: report counts and cumulative incidence only.
   - Age groups (`by_age_group_confirmed.csv`): describe differences only where
     each group has enough deaths.
8. **Who is excluded.** Use `excluded_vs_analysed_confirmed.csv` (age, sex, onset,
   deaths, admission by category) and `categories_by_unit_confirmed.csv` to say
   whether excluded records differ from analysed ones.
9. **Optional: hospital pathway.** If admission dates exist, `results.json` has
   `hospital_pathway_confirmed` (onset-to-admission, AJ admission-to-outcome,
   deaths without admission). Report it only as an extension.
10. **If the script fails or does not fit the data,** fix the arguments (mapping,
   sheet, censor date) rather than the data. If you must write your own code, keep
   the same rules: the fixed deduplication procedure, censoring at the censor date,
   AJ competing risks (`survfit(Surv(time, factor(event, levels=c("censor","died","recovered"))) ~ 1)`),
   bootstrap CIs, an n on every estimate, logged exclusions, and the checks in step 3.

## Outputs
All in `outputs/descriptive-epi/B2_epi_onset-to-outcome/`:
- `checks_summary.csv` (read first), `data_quality_summary.csv`, `data_quality_log.csv`
  (one row per source row and issue), `dedup_log.csv`, `check_*.csv`, `reconciliation.csv`
- `delay_summary.csv`, `cumulative_incidence_<pop>.csv`, `aj_curve_<pop>.csv`,
  `parametric_fits.csv`, `crosscheck.csv`, `sensitivity_analyses.csv`
- `completeness_by_onset_week.csv` (every record, including no-date and no-onset),
  `delay_by_onset_period.csv`, `by_age_group_confirmed.csv`,
  `record_categories_by_class.csv`, `excluded_vs_analysed_confirmed.csv`,
  `categories_by_unit_confirmed.csv`, `outcome_dates_by_day.csv`
- `results.json` (settings, exact command, R version, counts, checks), `run_command.sh`,
  `console_log.txt`
- `figures/`: `cumulative_incidence_confirmed.png` (stops at tau, n at risk),
  `observed_delays_confirmed.png`, `delay_vs_onset_date.png`,
  `outcome_dates_by_day.png`, `outcome_completeness_by_week.png`

Write a short report, `onset_to_outcome.md`, in the same folder. It must contain:
- the exact command (from `run_command.sh`) and R version; data source, extract and censor
  dates, outbreak start, population definitions, column and value mapping
- **data problems first**: every STOP / FLAG / FAILED check, what it means and what
  was done, and the reconciliation with official totals
- the deduplication procedure with counts and a table of records excluded or
  altered, by reason
- the primary results table (AJ and truncation fit, both outcomes, with CI and n),
  and the naive estimate labelled as biased; as-given vs corrected side by side
  when a systematic problem was found
- the sensitivity table, with one sentence on robustness
- the figures, limitations, and the items for human review

## Success criteria
- Pending cases are censored at a stated censor date; death and recovery are
  competing risks; the naive estimate is never the headline.
- Every median, quantile, cumulative incidence and fit parameter has a 95% CI and
  an n; quantiles with fewer than `min-n` events are suppressed.
- Every check in `checks_summary.csv` is accounted for in the report; every STOP is
  resolved or explained with the diagnostic tables of step 5; counts are reconciled
  with the official totals.
- Every excluded, altered or flagged record is counted by reason and each group has
  a sensitivity analysis. "Not a case" deaths are excluded and counted.
- The run can be repeated from `run_command.sh`, from the project root.
- No personal names appear in the output folder.

## Limitations and human review

Known gaps, found by testing this version on line lists with planted problems.
Check these by hand, because the script does not:
- **Heaping in delays and onset dates.** The script looks for heaping in outcome
  dates only. Tabulate onset-to-outcome delays by day (a spike at, for example,
  exactly 14 days means a rule-based recovery date) and onsets by date (a spike on
  the first of a month means month-only onsets completed as day 1, usually with a
  long onset-to-reporting delay). Treat such dates as unknown, not as observed.
- **Outcome mix by unit.** Tabulate the share who died among resolved cases by
  hospital and by zone, and by period. A unit with almost only deaths, or almost
  only recoveries, may have outcome codes reversed, not a recording gap.
- **Conflicting records of the same person** (for example a readmission entered
  as a second row with the same id: recovered at discharge, then died). The script
  sets the conflicting outcome to missing, so a recorded death can become pending.
  Look at `dedup_log.csv`, keep the final outcome, and say so.
- **Reconciliation with official totals.** A small net difference can hide errors
  in both directions. Explain each component, not only the net figure.

- The checks find patterns that are large relative to the noise. A small unit, a
  short recording lag or a few batch-entered dates may pass unflagged; a large
  genuine change (a new hospital, a surge) may be flagged. A person who knows the
  surveillance system must confirm every flagged unit and date.
- The remedies are bounds, not corrections: a unit-specific censor date assumes
  nothing after that date could be observed; imputed heaped dates assume the true
  date lay between onset or admission and the recorded date.
- The methods assume the delay distribution is the same for early and recent
  onsets. With rapid growth tau may be short and the long tail of deaths uncertain.
- Dates are recorded to the day; a delay of 0 means the same day.
- Deduplication is rule-based. Check the cross-id duplicates, possible duplicates
  not merged, ambiguous matches and conflicting duplicates in `data_quality_log.csv`.
- Before the results are used, check the censor date, the label mapping, any
  date-format assumption, and whether excluded records differ from analysed records.


## Assumptions Checklist
Record all onset-to-outcome assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `checks_summary.csv` / report and verify:
- [ ] **Non-informative censoring & competing risks (`origin: Analyst choice`)**: Pending records truly represent ongoing follow-up rather than stopped reporting or blanked outcomes; for IPW blanking-adjusted CFR, use `severity-estimation` (`handling: Bias-Analysis`).
- [ ] **Stationary delay distribution (`origin: Data-dictated`)**: Onset-to-death and onset-to-recovery distributions assumed constant across early vs recent cohorts (`handling: Sensitivity`).
- [ ] **Day-level interval censoring & `max-delay` cutoff (`origin: Analyst choice`)**: Same-day events coded as day 0; plausibility cutoff (`max-delay = 90d`) and tail unidentifiability beyond $\tau$ documented (`handling: Sensitivity`).
- [ ] **Anomaly sensitivity bounds (`origin: Data-dictated`)**: Unit-level recording dropout, outcome-date heaping, and date transpositions bounded via `sensitivity_analyses.csv` (`handling: Sensitivity`).
