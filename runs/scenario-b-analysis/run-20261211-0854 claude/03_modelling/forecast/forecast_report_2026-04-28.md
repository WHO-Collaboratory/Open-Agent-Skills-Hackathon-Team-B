# 4-Week Outbreak Forecast: pandemic influenza A(H5N12), Kirmi City

- **Data cut-off**: End of **2026-04-28** (source: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`)
- **Forecast horizon**: **2026-04-29 - 2026-05-26** (28 days)
- **Primary model**: Spatial-age metapopulation SEIRV model (30 wards x 4 age groups), Bayesian posterior (MAP -> MCMC), calibrated to un-truncated daily validated alerts, age-stratified confirmed cases, mobility, daily ward vaccinations, empirical VE and serosurvey context. Rt cross-check: Cori et al. 2013 (EpiEstim) only.
- **Data governance**: Aggregates only; no personal identifiers appear in any output.
- Method notes and limitations: [forecast_method_notes.md](forecast_method_notes.md). Per-scenario 2/4-week table: [scenario_table_2wk_4wk.csv](scenario_table_2wk_4wk.csv).

## 1. Executive Summary

- **Current trajectory (2026-04-28)**: Rt 1.36 (95% CrI 1.34-1.37; Cori 7-day 1.36); ~1,919 excess validated alerts/day and rising. The recent decline in raw onset counts is caused by reporting/testing delays (95th percentile onset->test 13 days), **not** a real decline.
- **Expected epidemic peak**: **2026-05-14** at **4,653 confirmed cases/day by onset** (95% PI 3,426-5,714).
- **Projected 4-week totals (2026-04-29 - 2026-05-26)**:
  - Confirmed cases (by onset date): **103,680** (95% PI 79,933-127,284)
  - Confirmed cases (by reporting date): **92,542** (75,787-108,134)
  - True latent infections: **256,046** (227,894-286,674)
  - Hospital admissions: **15,490** (12,232-18,996)
  - Deaths (delay- & blanking-adjusted): **2,054** (1,639-2,580)
- **Hospital surge warning**: Peak outbreak bed demand **5,796** (95% PI 4,505-7,347) vs **840** designated outbreak beds (referral Ilvelko peak 1,591 vs 242). Modelled occupancy at cut-off 1,350 already exceeds the line-list lower bound of 812 because onset->admission (2.2 d) is faster than onset->reporting (5.5 d); verify against live hospital bed returns.
- **Vaccination impact**: TND VE (>= 18 d) 48.5% (36.7-58.1); posterior VE 33.8% (21.2-45.4); 154,440 doses to date. Versus no vaccination, the campaign averts ~22,800 confirmed cases over 4 weeks (127,438 vs 104,618). Doubling supply from 2026-04-29 changes nothing in weeks 1-2 (14-day immunity lag) and ~1% by week 4.

## 2. Weekly & Cumulative City-Wide Forecast

Source: [weekly_city_forecast.csv](outputs/weekly_city_forecast.csv)

| Forecast Period | Confirmed Cases (Onset) [95% PI] | Confirmed Cases (Reporting) [95% PI] | True Infections [95% PI] | Hospital Admissions [95% PI] | Peak Outbreak Beds (Referral) | Deaths [95% PI] | End-of-Period Rt [95% CrI] |
|---|---:|---:|---:|---:|---:|---:|---:|
| Week 1 (Apr 29 - May 05) | 19,410 [18,198-20,633] | 12,294 [11,646-12,849] | 47,966 [36,991-66,155] | 2,501 [2,305-2,709] | 2,649 (741) | 192 [148-238] | 1.24 [1.20-1.27] |
| Week 2 (May 06 - May 12) | 29,214 [24,842-33,086] | 21,624 [19,649-23,453] | 72,284 [59,503-88,728] | 4,060 [3,516-4,575] | 4,412 (1,219) | 381 [309-470] | 1.08 [1.00-1.13] |
| Week 3 (May 13 - May 19) | 31,487 [22,107-40,039] | 29,476 [23,700-34,518] | 77,280 [70,105-84,070] | 4,873 [3,655-6,067] | 5,671 (1,562) | 643 [506-806] | 0.91 [0.82-0.97] |
| Week 4 (May 20 - May 26) | 23,468 [13,826-34,402] | 29,154 [19,850-37,772] | 57,984 [48,428-66,145] | 4,074 [2,549-5,758] | 5,796 (1,590) | 842 [627-1,100] | 0.79 [0.73-0.84] |
| Total | 103,680 [79,933-127,284] | 92,542 [75,787-108,134] | 256,046 [227,894-286,674] | 15,490 [12,232-18,996] | 5,796 (1,591) | 2,054 [1,639-2,580] | 0.79 [0.73-0.84] |

![City Confirmed Cases and Rt Forecast](figures/fig1_city_forecast_cases_rt.png)

![Clinical Burden: Admissions, Outbreak Beds, and Deaths](figures/fig2_clinical_burden_beds_deaths.png)

## 3. Geographic & Age-Group Outlook

- **By Health Zone** ([health_zone_forecast.csv](outputs/health_zone_forecast.csv)): 4-week cases Mita 23,302 (17,945-28,463), Ostan 22,688 (17,517-27,790), Renren 20,673 (16,248-24,988), Lifelo 20,062 (14,801-25,453), Renna 17,061 (13,191-20,695); peaks 12-15 May. Investigation rates 89-99%.
- **By Ward** ([ward_forecast.csv](outputs/ward_forecast.csv)): largest volumes in Ilvelko and Kopolko; small wards (< 10,000 residents, e.g. Renlo, Feka, Nosmi) flagged and should be read cautiously.
- **By Age Group** ([age_group_forecast.csv](outputs/age_group_forecast.csv)): 0-4: 16,781 cases, 4,163 admissions, 674 deaths; 5-14: 34,285 / 3,634 / 626; 15-64: 47,348 / 6,022 / 572; 65+: 5,374 / 1,675 / 172 (CHR 25.2/10.8/13.2/32.4%; CFR 5.7/2.7/1.9/5.2%).

![Health Zones and Top Wards Forecast](figures/fig3_health_zones_and_wards.png)

## 4. Data-Derived Parameters & Data Quality

Source: [parameter_estimates.csv](outputs/parameter_estimates.csv)

- **Deduplication**: 52,957 raw rows -> 1,285 merged -> 51,672 records (8,640 confirmed, 1,928 suspected awaiting test, 41,104 ruled out; 120 deaths among non-ruled-out, 116 confirmed).
- **Natural history & delays**: serial interval 2.90 d (2.65-3.15; 184 pairs); incubation 2.83 d (2.68-2.99); onset->reporting 5.5 d; onset->admission 2.2 d; onset->death 13.1 d; LOS 8.3 d (recovered) / 12.6 d (fatal).
- **Severity & VE**: CFR 3.19% (2.62-3.76) vs naive 1.34% / 2.38%; CHR 15.48%; TND VE (>= 18 d) 48.5%; contacts-cohort VE 61.2% (includes incomplete follow-up; see VE stage); serosurvey RG prevalence 29.8%; R0 1.50; alpha_mob 0.56; rho 40.6% (28.3-54.3); posterior VE 33.8%.

## 5. Validation, Secondary Benchmark & Policy Scenarios

Source: [sensitivity_and_scenarios.csv](outputs/sensitivity_and_scenarios.csv), [forecast_benchmarks.csv](outputs/forecast_benchmarks.csv)

- **Retrospective hindcasts**: 14-day: MAE 35.2/day, MAPE 4.2%, bias +0.0%, 50% PI 71%, 95% PI 100%. 7-day: MAE 115.7/day, MAPE 7.4%, bias -7.9%, 50% PI 14%, 95% PI 86%. Relative WIS vs naive persistence 0.05. Both origins are pre-peak; see method notes.
- **Secondary Renewal Benchmark**: peak 2026-05-11 at 3,768/day, 4-week 81,588 cases - near the lower end of the SEIRV 95% PI (79,933-127,284), indicating structural uncertainty about peak height.
- **Scenarios (4-week confirmed cases; peak beds)**: baseline 103,680 (79,933-127,284), 5,796 beds; 2x supply 103,576 (79,769-126,960), 5,815; halt 105,720 (81,053-129,939), 5,869; no vaccination 127,438 (94,486-164,152), 7,224. Rho 20-55%: 59,484-127,117. Tg 2.4/3.4 d: 97,809/106,225.

![Diagnostics: Hindcast, Causal VE Profile, and Scenarios](figures/fig4_diagnostics_backtest_sensitivity.png)

## 6. Limitations, Caveats & Human Review Checklist

1. **Ascertainment (rho) uncertainty**: largest driver of peak height and total cases (Beta(7,13) prior is uncited); a random population serosurvey is recommended.
2. **Behavioral/NPI stability**: assumes no new NPIs or contact changes.
3. **Hospital bed occupancy**: derived from clinical date_outcome (not discharge), includes steady-state non-case beds, compared with designated outbreak beds only; verify daily against live bed returns.
4. **Vaccination supply & schedule**: recent daily supply allocated by ward population, 1 dose, 14-day lag.
5. **Surveillance & lab saturation**: assumes alert investigation and lab throughput do not degrade at peak.
6. **Hindcast/back-test and right truncation**: see [forecast_method_notes.md](forecast_method_notes.md) - only 2 pre-peak origins, partially shared parameters, too-narrow 7-day intervals, latent/infectious periods hard-coded (checked against the data-derived serial interval).
