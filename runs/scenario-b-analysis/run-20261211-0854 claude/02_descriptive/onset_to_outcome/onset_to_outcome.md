# Time from onset to outcome (skill B2_epi_onset-to-outcome, bundled script)

**Command** (`run_command.sh`; R 4.5.2, run from project root):
```
Rscript .agents/skills/B2_epi_onset-to-outcome/scripts/onset_to_outcome.R --input=data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx --sheet=linelist --censor-date=2026-04-28 --start-date=2026-03-06 --official-counts=records=51673,confirmed=8642,suspected=1928,not_a_case=41103,deaths_confirmed_suspected=122 --outdir=runs/scenario-b-analysis/run-20261211-0854/02_descriptive/onset_to_outcome
```

**Run settings:**
- Data: processed workbook, sheet `linelist`. No `B2_epi_confirmed-count` de-duplicated file existed, so the script de-duplicated the sheet itself.
- Extract 29 Apr 2026. Censor date 28 Apr 2026. Outbreak start 6 Mar 2026 (README).
- Populations: confirmed is primary; confirmed + suspected is a sensitivity analysis. Not a case is excluded (46 deaths among them, counted, not analysed).
- Column mapping: the script defaults, which match the canonical names.
- Labels: `Confirmed case` / `Suspected case` / `Not a case`; outcome `died` / `recovered`; blank = pending.
- No unrecognised labels.
- cmprsk was not needed: AJ is computed with `survival::survfit` multi-state. Nothing was installed.

**PII step after the run (deviation):** the script writes record ids into `data_quality_log.csv`, `dedup_log.csv` and
`check_daymonth_transposition.csv`. The `id` column was dropped from these files to meet the no-identifier rule. Row numbers are kept.

## Data problems first
- `checks_summary.csv`: **0 STOP, 0 FLAG, 0 FAILED**. All checks are ok:
  - no outcome-recording gaps by zone, ward or hospital;
  - no heaping of outcome dates;
  - no day/month transpositions;
  - no cross-id duplicates;
  - no stale pending cases.
- AJ and fit medians agree: death 12 vs 12.7 d, recovery 9 vs 9.2 d.
- `data_quality_summary.csv` warnings (rows across all classes; the confirmed count follows in brackets):
  - onset missing: 2,765 (465 confirmed);
  - outcome date without outcome: 2,206 (291);
  - outcome without date: 2,192 (279);
  - onset-to-reporting delay outside -2 to 14 d: 77 (49; kept);
  - notification signature: 3 (sensitivity removes them);
  - ambiguous id-less row: 1.
- Confirmed records by category (`record_categories_by_class.csv`):
  - 4,336 with an event;
  - 3,307 pending (censored);
  - 257 with outcome but no date;
  - 277 with a date but no outcome;
  - 465 with no onset.
  - Excluded records look like analysed records (`excluded_vs_analysed_confirmed.csv`): median age 13-14 in both, similar % died and % admitted.
- **Reconciliation** (`reconciliation.csv`):
  - records 51,684 vs 51,673 (+11, all Not a case);
  - confirmed 8,642 and suspected 1,928 match exactly;
  - deaths among confirmed and suspected: 120 vs 122. The anchor equals the count of death rows in the processed sheet, and 2 of those rows are duplicates of the same persons.
  - Of 116 confirmed deaths, 101 enter the primary AJ analysis. The other 15 have no onset or no outcome date; see the sensitivity table.
- De-duplication: 482 exact duplicate rows removed, then 791 rows merged (same id, or compatible match with no id), with 0 conflicts (`dedup_log.csv`).

## Primary results (confirmed, n=7,643 analysed)
Aalen-Johansen with pending censored, death and recovery as competing risks, 200 bootstrap resamples. tau = 23 d (last day with at least 25 at risk).

| outcome | events | median (95% CI) | IQR | p5 / p95 | CIF at tau (95% CI) |
|---|---:|---|---|---|---|
| death | 101 | **12 d (11-13)** | 9-15 | 4 / 18 | 2.81% (2.28-3.55) |
| recovery | 4,235 | **9 d (9-9)** | 6-13 | 3 / 20 | 93.7% (92.5-94.8) |

**Right-truncation-adjusted parametric fits** (`parametric_fits.csv`, best by AIC):
- death: gamma, shape 5.65 (4.22-7.59), rate 0.42 (0.26-0.64); mean 13.4 d (11.7-16.7), median 12.7 (11.2-15.4), p95 23.9 (20.0-31.5). Lognormal is within dAIC 1.5 (mean 15.4).
- recovery: gamma, shape 3.44 (3.30-3.60), rate 0.34 (0.32-0.36); mean 10.1 (9.8-10.5), median 9.2 (8.9-9.4), p95 20.5 (19.7-21.3).

**Naive complete-case medians (biased short):** death 9 d, recovery 7 d.

The CIF of death at tau is a censoring-adjusted proportion of cases who died within 23 days. It is **not** a CFR or IFR, and it can still rise after tau.
The tail beyond tau cannot be estimated.

**Cumulative incidence of death** (`cumulative_incidence_confirmed.csv`):
- day 7: 0.50%
- day 14: 2.08% (1.68-2.59)
- day 21: 2.81% (2.25-3.51)

**Hospital pathway** (extension): onset to admission median 2 d (IQR 1-3, n=1,171). From admission, the AJ median to death is 9 d and to recovery 6 d.
The CIF of death at tau = 15 d after admission is 11.8%. 27 of 116 deaths had no admission date.

**By age** (`by_age_group_confirmed.csv`), CIF of death at tau:
- 0-4: 4.9%
- 5-14: 2.4%
- 15-44: 1.7%
- 45-64: 1.8%
- 65+: 2.7%

Groups with fewer than 10 deaths have no death-delay quantiles.

## Sensitivity (`sensitivity_analyses.csv`)
The median onset to death stays at 12 d and recovery at 9 d in every scenario, except:
- the extreme bound where all 277 records with a date but no outcome are counted as deaths: death median 9 d, CIF 8.3%;
- complete-cases only, which is biased.

The CIF of death at tau ranges from 2.6% to 3.0% across plausible scenarios.
Delay by onset period is stable: recovery CIF at day 14 is 78-79%.
**Conclusion:** the main results are robust.

## Figures
`figures/`:
- `cumulative_incidence_confirmed.png`
- `observed_delays_confirmed.png`
- `delay_vs_onset_date.png`
- `outcome_dates_by_day.png`
- `outcome_completeness_by_week.png`

## Limitations and human review
- The delay distribution is assumed stationary.
- tau is short (23 d), so the late-death tail is uncertain.
- The script does not check heaping in delays or onset dates. Inspect `observed_delays_confirmed.png` for spikes.
- Outcome mix by hospital was not tabulated by hand. See `../hospital/hospital_burden_by_facility.csv` for deaths by hospital.
- The 2-death gap to the anchor comes from duplicate rows. Confirm this with Stage 1.
