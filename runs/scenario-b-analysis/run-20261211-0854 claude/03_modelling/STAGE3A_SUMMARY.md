# Stage 3a: Nowcasting and reproduction number (Scenario B, Kirmi City)

Pandemic influenza A(H5N12). Population 858,000. Extract 2026-04-29, data cut-off **2026-04-28**. Reactive vaccination started 2026-03-24.
Input: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx` (read-only). Skills: `outbreak-nowcast` and `rt-estimation`. Both skills were run unmodified.

## Headline estimates

| Quantity | Estimate (95% interval) | Source |
|---|---|---|
| **Rt, latest reliable window** (Cori, 7-day window ending 2026-04-19, by onset date; >=80% reported) | **1.34 (1.29–1.40)**, P(R>1) = 1.00 | `rt/main/rt_estimates.csv` |
| Rt by infection date (back-calculated, latest reliable 2026-04-14) | 1.34 (1.24–1.47) | same |
| Wallinga–Teunis case Rt (2026-04-16) | 1.35 (1.30–1.41) | same |
| Rt from report-date growth (no nowcast; dated 2026-04-22) | 1.37 (1.34–1.41) | same |
| Rt most recent (2026-04-28, nowcast-dependent, 1% complete, **not reliable**) | 1.44 (1.30–1.62) | same |
| Nowcast-skill Cori on the nowcast curve (2026-04-28) | 1.38 (1.35–1.41); CrI too narrow (see notes) | `nowcast/outputs/rt_comparison.csv` |
| Growth rate r, cases by report date 2026-04-15..28 (primary) | **0.119/day (0.112–0.127)** | `rt/growth_rate.csv` |
| Doubling time (same) | **5.8 days (5.5–6.2)** | same |
| r, nowcast onsets 2026-04-06..19 | 0.119/day (0.110–0.127); Td 5.9 d (5.5–6.3) | same |
| **Nowcast, onsets 2026-04-22..28 (7 d)** | **8,983 (7,566–10,607)** NB-GAM; Chain-Ladder 6,865 (5,671–8,332); raw 1,908 | `nowcast/outputs/sensitivity_and_scenarios.csv` |
| Nowcast, onsets 2026-04-15..21 (80–100% reported) | 3,887 (NB-GAM) vs 3,143 raw | `nowcast/outputs/daily_nowcast.csv` |
| Daily nowcast 2026-04-22 / 24 / 26 / 28 | 886 (825–951) / 1,085 (966–1,216) / 1,411 (1,170–1,670) / 1,779 (1,353–2,300) | same |

The epidemic was still growing at the cut-off. Cases are doubling about every 6 days and Rt is about 1.3–1.4. Weekly mean Rt fell from about 1.6 in late March to 1.40 in the week of 04-13, with a daily value of 1.34 on 04-19. It has not dropped below 1 in any method or any health zone.

## Delay distributions (fitted from data, with censoring and right truncation)

| Delay | n | Best family | Mean (95% CI) | SD (95% CI) | Median | 95th pct |
|---|---|---|---|---|---|---|
| Serial interval, linked confirmed pairs | 408 | lognormal | 2.76 (2.62–2.92) | 1.44 (1.27–1.64) | 2.45 (2.32–2.58) | 5.49 (5.07–5.97) |
| Incubation period, exposure windows from contact dates | 754 | lognormal | 2.86 (2.70–3.03) | 0.94 (0.81–1.10) | 2.71 (2.55–2.89) | 4.59 (4.28–4.96) |
| Onset to report, all case-series records | 9,442 | gamma | 5.84 (5.71–5.97) | 3.83 (3.71–3.95) | 5.03 (4.92–5.13) | 13.2 (12.9–13.6) |
| Onset to report, nowcast skill (empirical, D_max 13, not truncation-adjusted) | — | empirical | — | — | 4 | 10 |

- **Reporting delay trend:** the delay is lengthening. Truncation-adjusted means by onset week are 5.53 (W15), 6.08 (W16) and 6.56 (W17, uncertain). `estimate_rt.R` warned that the last-14-day mean is 6.26 (5.99–6.54) against 5.56 (5.39–5.73) before. Zones differ: Mita 4.5 d, Ostan 7.2 d (with its own change warning). A `--rep-days 14` rerun gives the same reliable Rt, 1.36 (1.30–1.41).
- **Serial interval:** derived from the contacts sheet. 582 contacts became cases. 408 were linked to a confirmed infector and infectee with onset dates; linkage used a unique name match, or name plus ward, age and sex for infectees, and was done in memory only. No pair had an SI ≤ 0. The SI was used directly as the GI, as the skill specifies when there are no negative SIs. Deriving the GI from the SI (`--gi-from-si`) failed the variance floor in 35% of draws because mean SI ≤ mean incubation, so the independence assumption is doubtful. Rt barely changed: 1.35 (1.29–1.41).
- **Literature sensitivity:** an SI of gamma mean 3.6 d, SD 1.6 d (Cowling BJ et al., *Epidemiology* 2009;20:344–7, seasonal influenza household study) gives Rt 1.47 (1.41–1.53). The empirical SI gives the lower and more defensible value.

## Right truncation: how it was handled
- **rt-estimation:** the most recent days were *nowcast-adjusted*. The truncation-adjusted gamma reporting delay was fitted over the last 28 days, and its parameter uncertainty was propagated over 500 simulations. Days below 80% completeness (2026-04-20 to 04-28) are *excluded from the "reliable" headline*. The headline is therefore the window ending 2026-04-19.
- **outbreak-nowcast:** used an NB-GAM reporting triangle with a pending-test adjustment (46.4% positivity), a blanking factor of 1.057 and D_max = 13. In retrospective validation it was 7–11% too high, with 95% PI coverage of 90–100%. Chain-Ladder was 7–12% too low. Nowcasts for 2026-04-25 to 28 are less than 40% observed and rely on extrapolation.

## Comparison of the two Cori estimates (`rt/rt_comparison.csv`)
The two skills agree closely. On every date from 2026-03-24 to 04-22 the medians differ by 0.03 or less. From 04-23 to 04-28 they differ by 0.03–0.07, and the 95% CrIs overlap on all dates. On 2026-04-19, nowcast-skill Cori is 1.34 (1.29–1.39) and rt-estimation Cori is 1.34 (1.29–1.40). After 04-22 the rt-estimation value is higher, 1.44 against 1.38 on 04-28, because its truncation-adjusted delay is longer and its nowcast larger (11,413 vs 8,983 for 04-22..28). Its CrI is also wider (1.30–1.62), because it propagates nowcast and GI uncertainty. The nowcast skill's Cori uses the median nowcast curve and a fixed empirical SI, so its CrIs are too narrow. The report-date growth check, which does not depend on any nowcast, gives 1.37 (1.34–1.41) and agrees with both. Naive Cori on raw onsets falls to 0.63 at the cut-off, which illustrates the reporting-delay artefact.

## Rt by health zone (`rt/rt_by_health_zone.csv`; latest reliable Cori)
Lifelo 1.24 (1.14–1.34, 04-19) · Mita 1.30 (1.21–1.41, 04-21) · Renren 1.38 (1.27–1.53, 04-19) · Ostan 1.42 (1.26–1.60, 04-17) · Renna 1.51 (1.37–1.64, 04-19). All zones have P(R>1) = 1.

## Before and after the start of vaccination (`rt/rt_vaccination_periods.csv`)
- Before 2026-03-24, Rt was 1.56 (1.17–1.98) on 03-23; daily medians from 03-12 to 03-23 averaged 1.54, from small and noisy counts.
- From 03-24 to 04-19, weekly means were 1.61 (week of 03-23), 1.59 (03-30), 1.46 (04-06) and 1.40 (04-13); the daily value on 04-19 was 1.34. The week of 03-16 had a lower mean of 1.36.
- From 04-20 to 04-28 the estimates rely on the nowcast and range from 1.35 to 1.46.

The fall in Rt is consistent with an effect of vaccination but cannot be attributed to it. Rising test positivity with near-flat testing (see below) also pulls Rt towards 1, and the lagged effect of vaccine-induced immunity is not modelled.

## Ascertainment flags (`rt/ascertainment/`)
1. **Test positivity rose steeply** while the number tested rose only 1.28-fold: 2.9% (week of 03-23) to 8.6%, 20.5%, 38.1% (week of 04-13) and 56.6% (incomplete week of 04-20). Above 20%, cases are probably being missed. If testing cannot expand, case counts understate growth and Rt is biased towards 1. Alerts rose 1.7-fold and the share investigated stayed at 93%, so the data support real growth against a testing ceiling.
2. **25% of recent suspected cases are untested** (1,825 in the last 2 weeks). Recent counts depend on the positivity assumed for them. These cases were weighted by local test positivity: by onset date ±3 d and health zone, or city-wide if fewer than 30 tests. The median weight was 0.57 (range 0.08–0.71), giving 1,070 expected cases. The confirmed-only analysis gives Rt 1.28 (1.23–1.33), and its most recent value falls to 1.02 because pending tests deplete recent confirmed counts.

## Method notes, assumptions and sources
- **Data:** 52,957 rows were reduced to 51,716 after staged union-find deduplication (1,241 merged, the same rule as `run_nowcast.R`): 8,648 confirmed, 1,928 suspected and 41,140 not a case. The briefing figure is 51,673 (8,642 confirmed). The 43-record difference is attributed to the deduplication rule. 30 records had no date and were dropped; 536 missing onset dates were imputed from the report date and the fitted delay.
- **Case series:** confirmed cases (weight 1) plus suspected cases weighted by positivity. "Not a case" records are excluded. No imported cases are recorded, so all cases are treated as local.
- **Methods:** Cori renewal (7-day window; overdispersion estimated, φ ≈ 1.2), Wallinga–Teunis, renewal on back-calculated infections, growth of nowcast onsets, and growth by report date. The growth methods show curvature (p < 0.05) in most April windows, so their R values are cross-checks only. Growth rate r was computed with a quasi-Poisson log-linear fit plus day-of-week effects, the same model as `rt_lib.R::rt_growth`, in `scripts/02_compare_growth_summaries.R`. Doubling time is ln2/r.
- **Not used:** EpiNow2 (not installed), so nowcast-skill gate N9 fails by design under `--rt-methods cori`. Also not used: compartmental, final-size and serology methods (outside the Stage 3a scope).

## Limitations
- Rt describes detected cases. A testing ceiling (positivity above 50%) and a lengthening reporting delay can both distort recent Rt.
- The serial-interval pairs depend on name-based linkage of contact-tracing records and assume that the person named as the source was the infector. The infectee-side SI is right-truncated near the cut-off; the fit adjusts for this, but the W17 mean of 2.33 is uncertain.
- The nowcast assumes the fitted delay holds. If the delay keeps lengthening, recent nowcasts and Rt are biased low. If the system is overwhelmed, the opposite can happen.
- Spatial stratification is by health zone only; wards were not analysed.
- `validate.R` (simulation validation) was not rerun because no skill script was changed. The edge-case tests passed (see below).

## Script issues and patches
- No skill script was patched.
- `rt-estimation/scripts/tests/run_tests.R` fails when run in place. The harness passes unquoted paths to `system2`, and the repository path contains a space. The tests were run from an unmodified copy at a path without spaces and all passed (`logs/06_rt_skill_tests.log`).
- The first sensitivity batch lost its options because zsh does not word-split `$BASE`. It was rerun with an array; logs 04 contain the corrected run.
- `check_nowcast.R`: 11 of 12 gates passed. N9 failed only because EpiNow2 was not run.

## File index (`runs/scenario-b-analysis/run-20261211-0854/03_modelling/`)
- `scripts/01_extract_rt_inputs.R`: PII-stripped extraction, deduplication, suspected-case weights, SI pairs, exposures.
- `scripts/02_compare_growth_summaries.R`: comparison, growth rate, zone, vaccination-period and sensitivity tables.
- `nowcast/`: `nowcast_report_2026-04-28.md`, `modeling_assumptions.md`, `verification_summary.csv`, `outputs/` (daily_nowcast, reporting_delay_distribution, nowcast_benchmarks, rt_comparison, sensitivity_and_scenarios, regional_nowcast, data_capabilities, modeling_choices, modeling_assumptions, run_metadata) and `figures/` (fig1–fig3).
- `rt/input/`: cases.csv, cases_confirmed_only.csv, tests.csv, pending.csv, alerts.csv, si_pairs.csv, exposures.csv, extraction_audit.csv (no names or ids).
- `rt/delays/`: si_fit(+_by_week).csv, incubation_fit.csv, reporting_delay_fit(+_by_week, _last28d).csv.
- `rt/main/`: rt_estimates.csv, incidence.csv, reporting_delay_fit.csv, rt_plot.png, summary.txt.
- `rt/sensitivity/<run>/`: rep_days14, gi_gamma_empirical, gi_literature_cowling2009, gi_from_si, confirmed_only, window14, rep_dist_lognormal, and zone_{Lifelo,Mita,Ostan,Renna,Renren}.
- `rt/ascertainment/`: ascertainment_weekly.csv, ascertainment_summary.txt, ascertainment.png.
- `rt/rt_comparison.csv`, `rt/growth_rate.csv`, `rt/rt_by_health_zone.csv`, `rt/rt_vaccination_periods.csv`, `rt/rt_sensitivity_summary.csv`.
- `logs/`: nowcast_run.log, nowcast_check.log, 01_extract.log, 02_fit_delay.log, 03_estimate_rt_main.log, 04_estimate_rt_sensitivity.log, 05_check_ascertainment.log, 06_rt_skill_tests.log, 07_compare_growth.log.
