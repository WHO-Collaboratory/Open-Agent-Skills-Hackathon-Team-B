# Stage 2: Descriptive epidemiology, Scenario B (H5N12, Kirmi City). Data cut-off 28 Apr 2026

**Data:**
- Source: processed workbook, used as a fallback because Stage 1 was not ready (see `DATA_SOURCE_LOG.md`).
- De-duplicated in memory: 52,957 rows become 51,684 records (`dedup_audit.csv`).
- Reproduce with `scripts/run_all.sh`.
- Aggregates only; no names or ids anywhere.

All CIs are 95%. Recent onsets (from about 16 Apr) are right-truncated. **Never read the late fall as a decline.**

## Key numbers
| quantity | estimate (95% CI) | method / file |
|---|---|---|
| Records / confirmed / suspected / not a case | 51,684 / 8,642 / 1,928 / 41,114 (briefing: 51,673 / 8,642 / 1,928 / 41,103) | `case_counts/` |
| Deaths, confirmed + suspected | 120 (116 + 4), against the 122 anchor; 122 death rows include 2 duplicate records. Not a case: 46 deaths | `case_counts/` |
| Proportion confirmed among tested | 17.4% (17.0-17.7), n=49,756; by zone from Ostan 11.2% to Lifelo 23.7% | Clopper-Pearson |
| Attack rate, confirmed | 10.07 per 1,000 (9.86-10.29). Confirmed + suspected: 12.32 (12.09-12.56). Age-standardised: 9.54 (9.34-9.75) | Wilson; direct standardisation with Fay-Feuer CI |
| Top wards (confirmed AR per 1,000) | Feka 33.1 (24.6-44.3; pop 1,300); Dabel 29.7 (28.3-31.1); Nosmi 16.8 (13.9-20.4) and Ilvelko 16.8 (16.0-17.7) | `attack_rate/attack_rates_geo.csv` |
| Zones (per 1,000) | Lifelo 14.2, Mita 12.5, Renna 9.4, Renren 8.2, Ostan 5.7. ARR Lifelo vs Ostan 2.47 (2.30-2.65) | Katz |
| Age (AR per 1,000; ARR vs 15-64) | 0-4: 17.5, ARR 2.78 (2.62-2.95). 5-14: 15.7, ARR 2.49 (2.37-2.62). 15-64: 6.3. 65+: 6.7, ARR 1.07 (0.97-1.19) | `attack_rate/attack_rates_age.csv` |
| Secondary attack rate (contacts) | 10.5% (9.7-11.3), excluding lost/unknown. All-contact lower bound 9.2% (8.5-9.9). Children 0-4: 20.8% | Wilson |
| Infection SAR (serosurvey, n=542) | Rogan-Gladen 29.8% (25.5-34.0); about 3 times the clinical SAR | Se 0.873, Sp 0.989, bootstrap |
| Onset to reporting (confirmed) | RT-MLE lognormal: median 4.85 d (4.75-4.95), mean 6.13 (5.96-6.31), p95 15.0. Untruncated median 5 (IQR 3-7). Naive 4 (biased) | `delays/` |
| Onset to admission | gamma: median 2.55 (2.49-2.62), mean 2.70 (2.63-2.77) | `delays/` |
| Onset to test / reporting to test | gamma median 6.26 (6.16-6.35) / Weibull median 1.41 (1.39-1.44) | `delays/` |
| Onset to death (AJ, competing risks) | median 12 d (11-13), IQR 9-15. Gamma truncation fit: mean 13.4 (11.7-16.7) | `onset_to_outcome/` |
| Onset to recovery (AJ) | median 9 d (9-9), IQR 6-13. Gamma mean 10.1 (9.8-10.5) | `onset_to_outcome/` |
| CIF of death at tau = 23 d (confirmed) | 2.81% (2.28-3.55). This is not a CFR | `onset_to_outcome/` |
| Surveillance cascade (city) | investigated/alerts 93.4%; validated/investigated 58.0%; listed/validated 80.5%; tested/validated 77.5%; confirmed/tested 17.4%. Every CI is narrower than ±0.5 points | `surveillance/` |
| Vaccination coverage at 28 Apr | 154,440 doses, 18.0% of the population (17.9-18.1; assumes 1 dose per person). Zones: Mita 20.5%, Lifelo 18.8%, Renna 17.9%, Renren 17.9%, Ostan 14.9% | `vaccination/` |
| Hospital | 1,392 confirmed + suspected admissions; 14.4% (13.6-15.1) of confirmed were admitted (censored). 840 outbreak beds. Estimated occupancy peaked at 695 beds (83%) on 26 Apr; 663 (79%) on 28 Apr, or 626 with pending stays capped | `hospital/` |

## Interpretation notes
- **Truncation:** the epidemic curves are still rising to about 23 Apr. After that, onset counts are incomplete: below 95% expected reported from 16 Apr and below 90% from 18 Apr.
- **Reporting curve:** it is still rising at the cut-off. The suspected cases awaiting test (1,825 reported in the week of 27 Apr) are concentrated in the last 3 days.
- **Surveillance weak spots:**
  - **Validation:** only 58% of investigated alerts are validated. This is expected, because other illnesses do not pass validation.
  - **Investigation** is lowest in the Ostan wards: Dateri 0.82, Velbelfe 0.83, Feumlo 0.84. Feka 0.83 and Ostsa 0.85 are also low.
  - **Testing completeness** is lowest in Lilo (0.69), Nosmi (0.70), Koli (0.71), Torve (0.72) and Ostsa (0.72).
  - Weekly validation rose from 56% to 77%.
  - The low attack rate in Ostan may partly be ascertainment.
- **Delays:** onset to reporting is slowest in Lifelo and Ostan (about 6.2 d) and fastest in Mita (4.5 d; Kruskal-Wallis p=1e-7). The slowest wards are Dukir, Torve, Feka and Marte (8-8.6 d).
  67.6% of admitted cases were admitted before they were reported.
- **Vaccination:** ward coverage ranges from Nosmi 10.4% (which has a high attack rate) to Dabel 22.9%.
  Of confirmed cases, 13.9% (13.1-14.6) are recorded as vaccinated, but only 320 were vaccinated 14 days or more before onset.
  Contacts vaccinated 14 days or more before exposure had a SAR of 3.5% (2.0-6.2), against 11.3% for unvaccinated contacts. This is descriptive and is not an estimate of vaccine effectiveness.
- **Hospital:**
  - The referral hospital Ilvelko is at about 98% of 242 beds, and 49% of its admissions come from other wards.
  - Nosmi (8 beds) is at 125% and has been over capacity on 7 days. Renlo and Veil are at 100% or more.
  - Dabel has the most admissions per bed (2.19).
  - Occupancy is estimated from outcome dates, used as a discharge proxy, with pending patients counted as still in hospital. It is an upper bound.

## Deviations from skills
1. **Data source:** the processed workbook instead of Stage 1 outputs (see `DATA_SOURCE_LOG.md`). No `B2_epi_confirmed-count` de-duplicated file existed. The fixed de-duplication from the bundled onset-to-outcome script was ported to Python (`scripts/dedup.py`) and gives the same counts as the R script.
2. **Case counts** were computed in Python with scipy (Clopper-Pearson via beta quantiles, equivalent to `binom.test`) rather than in R. Output paths were adapted to `02_descriptive/<topic>/`.
3. **Epi-curve:** counts were aggregated in Python, then plotted in R with incidence2 using `counts=`. Python is used only so that individual-level data are never written to disk.
4. **Onset-to-outcome:** after the bundled script ran, the `id` column was removed from 3 log CSVs (PII rule). No package was installed; cmprsk was not needed.
5. **Attack rate:**
   - No sex-specific ARs, because there are no sex denominators.
   - The standardised AR excludes cases with missing age (456 confirmed).
   - The Rogan-Gladen CI does not propagate Se/Sp uncertainty.
6. **Presentation delays:** 200 bootstraps (not more). Stratum RT-MLE uses the gamma distribution only. There is no outpatient visit date, so "presentation" here means reporting, admission or test.
7. **Additional summaries** (cascade, vaccination, hospital) come from my own scripts. Vaccination coverage CIs are nominal binomial intervals around register counts.

## File index (relative to this folder)
- `DATA_SOURCE_LOG.md`, `dedup_audit.csv`, `scripts/` (`dedup.py`, `common.py`, `01_case_counts.py`, `02a_epicurve_aggregate.py`, `02b_epicurve_plot.R`, `03_attack_rate.py`, `04_presentation_delays.py`, `05_surveillance_cascade.py`, `06_vaccination.py`, `07_hospital_burden.py`, `run_all.sh`)
- `case_counts/`: `case_counts.csv`, `case_counts.md`
- `epi_curve/`: `decision_log.md`, `epicurve_01_overall_onset_daily.png`, `epicurve_02_overall_reporting_daily.png`, `epicurve_03_by_health_zone_onset.png`, `epicurve_04_by_outcome_onset.png`, `epicurve_05_deaths_by_date_of_death.png`, `epicurve_summary_counts.csv`, `truncation_window.csv`, `onset_to_report_completeness.csv`, `date_audit.csv`, `missing_by_graph.csv`, `software_versions.txt`
- `attack_rate/`: `attack_rate_report.md`, `attack_rates_geo.csv`, `attack_rates_age.csv`, `cases_by_sex.csv`, `cases_conf_susp_by_age_sex.csv`, `secondary_attack_rates.csv`, `attack_rate_audit.csv`, `fig_attack_rate_by_ward.png`, `fig_attack_rate_choropleth.png`, `fig_attack_rate_by_age.png`, `fig_sar_comparison.png`
- `delays/`: `time_to_clinical_presentation_report.md`, `presentation_delays_summary.csv`, `parametric_delay_fits.csv`, `presentation_delays_by_stratum.csv`, `presentation_delays_tests.csv`, `delay_data_audit.csv`, `admission_vs_reporting_order.csv`, `onset_to_reporting_by_onset_week.csv`, `fig_delay_distributions.png`, `fig_temporal_truncation.png`, `fig_spatial_delays.png`, `fig_demographic_clinical_delays.png`
- `onset_to_outcome/`: `onset_to_outcome.md`, `checks_summary.csv`, `delay_summary.csv`, `parametric_fits.csv`, `cumulative_incidence_*.csv`, `sensitivity_analyses.csv`, `reconciliation.csv`, plus the other `check_*`/QA CSVs, `results.json`, `run_command.sh`, `console_log.txt`, and `figures/` (5 PNGs)
- `surveillance/`: `surveillance_cascade.csv`, `surveillance_cascade_weekly.csv`, `fig_surveillance_cascade.png`, `fig_surveillance_completeness_map.png`
- `vaccination/`: `vaccination_coverage_city_daily.csv`, `vaccination_coverage_health_zone_daily.csv`, `vaccination_coverage_by_ward.csv`, `vaccination_coverage_by_health_zone.csv`, `linelist_vaccination_status.csv`, `fig_vaccination_coverage.png`, `fig_coverage_vs_attack_rate.png`
- `hospital/`: `hospital_audit.csv`, `hospital_burden_by_facility.csv`, `hospital_burden_by_ward.csv`, `hospital_daily_city.csv`, `hospital_daily_admissions_by_hospital.csv`, `hospital_daily_occupancy_by_hospital.csv`, `length_of_stay_naive.csv`, `fig_hospital_admissions_occupancy.png`, `fig_admissions_per_bed_by_hospital.png`
