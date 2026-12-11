# Epi-curve decision log (skill epi-curve)

**Software:** R 4.5.2. incidence2 2.6.4 and ggplot2 4.0.3 were available and used. EpiCurve: see `software_versions.txt`.
Counts were prepared in Python 3 (pandas) by `../scripts/02a_epicurve_aggregate.py`. That script uses the shared
in-memory de-duplication and writes only aggregated daily counts. `../scripts/02b_epicurve_plot.R` builds the
incidence2 objects from those counts (`counts=`) and plots them. No individual records went to R.

**Data:** `outbreak_data_processed_2026-04-29.xlsx`, sheet `linelist`, extract 29 Apr 2026, cut-off 28 Apr 2026.
The sheet has 52,957 rows; 51,684 records remain after de-duplication (see `../dedup_audit.csv`).
No PII appears in figures or logs.

**Case definitions:** 41,114 `Not a case` records were excluded. The plots show Confirmed (8,642) and Suspected (1,928)
stacked, because the 1,928 untested suspected cases are concentrated in the last days. Total plotted: 10,570.

**Date audit** (`date_audit.csv`, among the 10,570 included records):

| column | missing | missing % | plausibility |
|---|---:|---:|---|
| onset | 566 | 5.4% | all on or after 6 Mar 2026 and on or before cut-off; none after reporting |
| reporting | 598 | 5.7% | none before onset |
| test | 1,928 | 18.2% | all of these are suspected (by definition untested) |
| admission | 9,178 | 86.8% | sparse: only admitted cases have it |
| outcome | 5,240 | 49.6% | many outcomes still pending |

Onset is the primary x-axis because it is less than 20% missing. A companion curve by reporting date is included
because of strong right-truncation.

**Time unit:** daily. The outbreak spans 6 Mar to 28 Apr (about 8 weeks) and is growing fast.
The same counts can be aggregated to ISO weeks (Monday start) for summary use (`../case_counts/case_counts.csv`).

**Right-truncation:** onset-to-reporting delay in the untruncated cohort (onset on or before 31 Mar, delay at most 28 d, n=306):
median 5 d, IQR 3-8, p90 11, p95 13. The empirical cumulative distribution gives the expected completeness for each
number of days since onset (`onset_to_report_completeness.csv`). Onsets from **16 Apr** are expected to be less than 95% reported,
and onsets from **18 Apr** less than 90%. Both windows are shaded on the onset plots.
The fall in counts after about 24 Apr is a **reporting artefact, NOT a decline**. The RT-MLE lognormal fit
(`../delays/`) has a longer tail (p95 about 15 d), so the true incompleteness window may be wider. The shading is therefore a lower bound.

**Figures:**
- `epicurve_01_overall_onset_daily.png`: primary curve.
- `epicurve_02_overall_reporting_daily.png`: companion curve by reporting date. The last 3 days are shaded: entry backlog, and suspected cases awaiting test.
- `epicurve_03_by_health_zone_onset.png`: one panel per zone, fixed y-axis. Spread is staggered: Lifelo and Mita come first, Ostan, Renna and Renren later.
- `epicurve_04_by_outcome_onset.png`: free y-axis. Outcomes are right-censored.
- `epicurve_05_deaths_by_date_of_death.png`: 120 deaths in confirmed and suspected cases.

Ward-level curves were skipped: 30 panels with small counts add little to the zone panels, and ward rates are mapped in `../attack_rate/`.

**Limits and human review:** right-truncation; pending tests and outcomes; ascertainment varies by ward (see `../surveillance/`);
11 residual unmerged ruled-out records. Do not read the shaded window as a peak or as an effect of vaccination.
