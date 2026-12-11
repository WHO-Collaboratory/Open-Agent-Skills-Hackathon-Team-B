# Time to clinical presentation (skill b2-time-to-clinical-presentation)

**Inputs:** processed linelist, de-duplicated in memory to 51,684 records. Cut-off T = 28 Apr 2026, taken from the briefing.
Primary cohort: confirmed cases (n=8,642). Sensitivity cohort: confirmed + suspected (n=10,570). Not a case records are excluded.
Script: `../scripts/04_presentation_delays.py` (Python, scipy).

**What each date means:** there is no outpatient visit date. `date_reporting` is the date the alert was investigated and entered,
so onset to reporting combines care-seeking with surveillance lag and is **not** pure patient behaviour.
`date_admission` is hospital admission, which is severe presentation. `date_test` is the laboratory test date.

**Missing and negative values** (`delay_data_audit.csv`, confirmed cases):

| interval | missing either date | negative delays |
|---|---:|---:|
| onset to reporting | 10.8% | 0 |
| onset to admission | 86.4% (only admitted cases have it) | 0 |
| onset to test | 5.4% | 0 |
| reporting to test | 5.7% | 0 |

The STOP rules did not trigger.

**Care-pathway order** (`admission_vs_reporting_order.csv`): of 1,315 admitted cases with both dates, **67.6% were admitted before
surveillance reporting**, 17.0% on the same day and 15.4% after. The median of admission minus reporting is -2 d.
Hospitals admit before surveillance entry, so reporting is not the first contact with care for severe cases.

**Estimates, confirmed cases** (full tables: `presentation_delays_summary.csv`, `parametric_delay_fits.csv`).
RT-MLE is the right-truncated, daily interval-censored discrete MLE, with 200 multinomial bootstrap resamples on aggregated (delay, T) cells.

| interval | naive median (biased) | untruncated cohort median (IQR), n | best RT-MLE (dAIC to next) | RT-MLE mean (95% CI) | RT-MLE median (95% CI) | RT-MLE p95 (95% CI) |
|---|---|---|---|---|---|---|
| onset to reporting | 4 | 5 (3-7), 915 | lognormal meanlog 1.58 (1.56-1.60), sdlog 0.69 (0.67-0.70); gamma +58 | 6.13 (5.96-6.31) | 4.85 (4.75-4.95) | 15.0 (14.3-15.6) |
| onset to admission | 2 | 2 (1-3), 411 | gamma shape 5.93 (5.46-6.44), scale 0.45 (0.41-0.50); lognormal +18 | 2.70 (2.63-2.77) | 2.55 (2.49-2.62) | 4.74 (4.59-4.89) |
| onset to test | 4 | 6 (4-8), 977 | gamma shape 3.81 (3.68-3.94), scale 1.80 (1.73-1.88); lognormal +80 | 6.85 (6.73-6.96) | 6.26 (6.16-6.35) | 13.4 (13.1-13.7) |
| reporting to test | 1 | 1 (0-2), 1,432 | Weibull shape 2.01 (1.97-2.06), scale 1.70 (1.68-1.72) | 1.50 (1.49-1.52) | 1.41 (1.39-1.44) | 2.93 (2.91-2.96) |

- The naive estimates are 1-2 days shorter than the RT-MLE estimates, which is right-truncation bias.
- Timeliness in the untruncated cohort (onset to reporting): 21.6% within 2 d, 60.2% within 5 d, 23.6% over 7 d.
- Confirmed + suspected onset to reporting has a lognormal mean of 7.14 (6.89-7.33). It is longer because suspected cases are recently entered and include long delays.
- Bootstrap CIs reflect sampling error only. The model is stationary in time, and the lognormal tail beyond about 21 d rests on few observations.

**For modellers:** use onset to reporting lognormal(meanlog 1.58, sdlog 0.69) for nowcasting, and gamma onset to admission.
Check the tail before use.

**Heterogeneity** (truncation-controlled: untruncated-cohort empirical values plus stratum RT-MLE gamma means; `presentation_delays_by_stratum.csv`, tests in `presentation_delays_tests.csv`):
- Onset to reporting differs by health zone (Kruskal-Wallis p=1e-7). Mita is fastest (gamma mean 4.5 d, untruncated median 3). Lifelo and Ostan are slowest (about 6.2-6.3 d, median 5).
- By ward (p=2e-10), the slowest are Dukir 8.6, Torve 8.1, Feka 8.0 and Marte 7.8 d. The fastest are Lira 3.8, Kopolko 4.2 and Ilvelko 4.2 d.
- There are no significant differences by age, sex, hospitalisation, outcome or vaccination status (p>0.3).
- Onset to admission shows no geographic difference (p=0.67).
- Strata with untruncated n<20 are flagged `low_precision`.

**Temporal:** raw weekly delays shrink near the cut-off, which is a truncation artefact (shaded in `fig_temporal_truncation.png`).
Weekly RT-MLE means are in `onset_to_reporting_by_onset_week.csv`.

**Figures:**
- `fig_delay_distributions.png`
- `fig_temporal_truncation.png`
- `fig_spatial_delays.png`: ranked wards and map.
- `fig_demographic_clinical_delays.png`

**Human review:**
- Confirm what `date_reporting` represents in this surveillance workflow.
- Read slow wards (Dukir, Torve, Feka, Marte) together with their investigation completeness.
- The intervals are treated as single-interval censored. Double censoring could slightly bias the 0-1 d delays.
