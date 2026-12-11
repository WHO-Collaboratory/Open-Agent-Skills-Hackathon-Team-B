# Real-Time Outbreak Nowcast Report (Cut-Off: 2026-04-28)

Scenario B, pandemic influenza A(H5N12), Kirmi City. Input: canonical processed workbook `outbreak_data_processed_2026-04-29.xlsx` (sheets linelist, alerts, contacts). Run with `--rt-methods cori`; seed 20260429. All numbers below are copied from `outputs/*.csv`.

## 1. Executive Summary
- **Data cut-off**: `2026-04-28` (latest finalized test-reporting day: `2026-04-26`; maximum modeled delay `D_max = 13` days, the 99th percentile of observed delays).
- **Line list**: 52,957 raw rows; staged 7-key union-find deduplication merged 1,241 rows, leaving 51,716 records (8,648 confirmed, 1,928 suspected/pending, 41,140 not a case). The briefing count is 51,673 (8,642 confirmed); the 43-record gap comes from the deduplication rule and is too small to matter.
- **Reporting-delay trap resolved**: Raw confirmed onset counts over the last 7 days (`1,908`) severely understate true incidence. The causes are the onset-to-reporting delay (median `4` d, 95th percentile `10` d), pending lab tests (1,928 suspected; recent positivity 46.4%), and MCAR date blanking (`f_blank = 1.057`; 5.4% of confirmed cases have no onset date, 5.7% no report date).
- **Real-time 7-day nowcast (onsets 2026-04-22 to 2026-04-28)**: **8,983** [95% PI 7,566–10,607] via Penalized Negative Binomial GAM. Cross-checks: Empirical Mack Chain-Ladder gives **6,865** [5,671–8,332] (difference `23.6`%, within the 25% gate), and un-truncated validated alerts track the trend (`Spearman = 0.981`). The previous 7 days (2026-04-15 to 2026-04-21; 80–100% reported) total 3,887 nowcast onsets against 3,143 raw.
- **Daily nowcast for the most recent days** (median [95% PI]): 22 Apr 886 [825–951]; 23 Apr 988 [907–1,082]; 24 Apr 1,085 [966–1,216]; 25 Apr 1,251 [1,076–1,446]; 26 Apr 1,411 [1,170–1,670]; 27 Apr 1,584 [1,269–1,943]; 28 Apr 1,779 [1,353–2,300]. Days from 25 April onward are less than 40% reported. Those values come mostly from the GAM trend, not from observed counts.
- **Real-time effective Rt**: **EpiNow2 GP-Renewal = not run** (the `--rt-methods cori` setting was used and EpiNow2 is not installed), **Cori 7d (nowcast) = 1.38** [95% CrI 1.35–1.41] on 2026-04-28. By contrast, **Naive Cori (raw onset) = 0.63** is falsely biased downward by the reporting delay. The serial interval is empirical: 183 linked contact pairs, mean 2.83 d, SD 1.43 d.

![Real-Time Nowcast and Effective Rt](figures/fig1_nowcast_epi_curve_and_rt.png)

## 2. Reporting Delay Distribution & Completeness
The onset-to-report delay PMF (empirical, censored at D_max = 13 d) has median 4 d and 95th percentile 10 d. The last 21 days differ from the full period by at most 0.3 percentage points per delay day, so the triangle shows no material drift. Completeness of the most recent onset days: 79.7% (21 Apr), 50.8% (24 Apr), 22.1% (26 Apr), 1.1% (28 Apr). Right truncation is therefore severe for the last 5–7 days.
Full table: [reporting_delay_distribution.csv](outputs/reporting_delay_distribution.csv)

![Reporting Delay Distribution and Triangle](figures/fig2_reporting_delay_triangle_and_drift.png)

## 3. Zero-Leakage Retrospective Validation vs Naive Baselines
At the 2026-04-14 evaluation cut-off (10-day window), NB-GAM scored WIS 13.3 against 117.2 for the naive raw-onset baseline (relative WIS 0.113), with bias +11.4% and 95% PI coverage 90%. At the 2026-04-18 cut-off it scored WIS 11.3 (relative WIS 0.067), bias +7.1% and coverage 100%. The primary model therefore tends to over-predict slightly, by 7–11%. Chain-Ladder under-predicted by 7–12%, so the true 7-day total most plausibly lies between the two frameworks.
Full scorecard: [nowcast_benchmarks.csv](outputs/nowcast_benchmarks.csv)

![Retrospective Validation and Regional Trends](figures/fig3_retrospective_validation_and_zones.png)

## 4. Key Limitations & Persistent Assumptions Register
- Complete run-specific assumptions are logged in `modeling_assumptions.md` and `outputs/modeling_assumptions.csv`. These include `Requires-Human-Review` flags for pending-test positivity and MCAR date blanking.
- The last 3–4 days (completeness < 40%) are mostly trend extrapolation, and the 7-day total is sensitive to them. In the sensitivity grid, D_max 10 vs 17 days gives 8,520–9,153, and pending positivity ±10 pp gives 6,384–7,346 under Chain-Ladder.
- The Cori Rt from this skill is computed on the nowcast median curve. Its CrI does not include nowcast or serial-interval uncertainty, so it is too narrow. The rt-estimation skill (`../rt/`) propagates both.
- The serial interval derived from contact pairs excludes pairs whose infector onset falls within 16 days of the cut-off, and pairs with SI < 1 d or > 14 d.
