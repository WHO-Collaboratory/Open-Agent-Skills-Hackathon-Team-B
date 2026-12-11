# Technical report: Pandemic influenza A(H5N12), Kirmi City (Scenario B)

**Data cut-off:** 28 April 2026 (extract 29 April 2026) · **Run:** `run-20261211-0854` · **Status:** analytical draft, independently QA-reviewed (verdict *partly justified*)
**Companion documents:** [decision brief](decision_maker_brief.md) · [SitRep + dashboard (HTML)](sitrep/sitrep_2026-04-28.html) · [human review](../04_qa_review/HUMAN_REVIEW.md) · [uncertainty register](../04_qa_review/uncertainty/uncertainty_register.md) · [modelling audit](../04_qa_review/modeling_audit/MODELING_AUDIT.md)

All intervals are 95%: confidence intervals (CI) for descriptive and regression estimates, credible intervals (CrI) for Bayesian estimates, and uncertainty intervals (UI) for projections and propagated quantities. No personal identifiers appear in this report or its linked tables.

---

## 0. Summary

| Domain | Key finding |
|---|---|
| Data | 52,957 raw rows → 51,672–51,684 unique records, depending on the dedup rule (briefing 51,673); confirmed 8,640–8,642 (briefing 8,642). All 5 Z3-verified data-management checks PASS. |
| Time | Growth sustained since early March. Doubling time 5.8 d (5.5–6.2). Recent onsets right-truncated from ~16 Apr: **not a decline**. |
| Place | All 30 wards affected. Lifelo zone has a rate 2.47× (2.30–2.65) Ostan's. Highest ward rates: Feka (small population) and Dabel 29.7/1,000. |
| Person | Attack rate highest in 0–4 (17.5/1,000; RR vs 15–64 2.78, 2.62–2.95) and 5–14. U-shaped severity. |
| Surveillance | 93% of alerts investigated, 58% validated, 78% of validated tested. 14 wards below 90% investigation. Positivity rising to 38–57%, so testing is saturating. |
| Transmission | Rt 1.34 (CrI 1.29–1.40) on 19 Apr; all 5 zones >1 (1.24–1.51). |
| Severity | Adjusted CFR 3.19% (2.44–4.15); CHR 15.5% (14.7–16.3); HFR 16.8% (13.7–20.0); IFR ≤1.6%. |
| Forecast | 104k (80k–128k) confirmed cases and 15.5k admissions in 4 weeks. Peak beds 5,830 (4,490–7,560) vs 840. Doubled vaccine supply makes no material difference within 4 weeks. |
| Vaccination | 154,440 doses (18% crude coverage), flat 4,290/day. TND VE ≥14 d 27.6% (−1.1 to 48.2), provisional. |
| QA | Crude checks agree with Rt, CFR and VE. The forecast leaves the naive envelope for explained reasons. Modelling audit: 29 PASS, 5 FAIL (all layout or EpiNow2-absence), 2 N/A. |

**Recommended decision (see brief):** activate hospital surge capacity now, to at least 2,700 outbreak beds within 7 days and about 4,500 by 12 May, steered by daily bed returns.

---

## 1. Data management (Domain 1; raw workbook only)

**Aims.** The briefing was formalised into 12 PICOT aims with 25 requirements, including validation targets (record, class and death counts) and the file-use constraint. Z3 check: PASS, 442 rules ([`formalized_aim.md`](../01_data_management/01_aims/formalized_aim.md), [`aims.json`](../01_data_management/01_aims/aims.json)).

**Pipeline and verification** (`dq-dimensions` → `dq-date-flags` → `dq-date-clean` → `dq-data-clean`; each step passed its Z3 check):

| Step | Z3 | Rules | Output |
|---|---|---|---|
| DQ profile (12 dimensions) | PASS (run 3) | 2,551 | [`dq_profile.md`](../01_data_management/02_quality/dq_profile.md), [`dq_findings.csv`](../01_data_management/02_quality/dq_findings.csv) |
| Date flags | PASS (run 3) | 636 | [`date_audit_report.md`](../01_data_management/03_dates/date_audit_report.md) |
| Date cleaning | PASS | 129 | [`date_cleaning_report.md`](../01_data_management/04_clean_dates/date_cleaning_report.md) |
| Data cleaning + dedup | PASS (run 2) | 248 | [`data_cleaning_report.md`](../01_data_management/05_clean_data/data_cleaning_report.md) |

Earlier failed runs were fixed in the analyst's own check code, never by weakening checks. Details are in [`STAGE1_SUMMARY.md`](../01_data_management/STAGE1_SUMMARY.md).

**Top raw-data problems:**
1. Sex coded 20 ways: 71.4% of rows.
2. Duplicates: +1,284 rows (2.5%).
3. Ages with unit words: 2.9%.
4. Case-type variants: 2.7%.
5. A batch-entry spike in reporting dates on 2026-04-16: 2.0% of rows violate date order.

**Cleaning actions:**
- 604 heap reporting dates cleared.
- 460 inverted date pairs swapped; no imputation.
- 39,935 category recodes, 562 ward fixes and 1,507 ages parsed.
- 1,276 duplicate copies merged.
- Names and ids replaced by tokens.

The full changelog has 46,707 rows ([`cleaning_changelog.csv`](../01_data_management/cleaning_changelog.csv)).

**Reconciliation with the briefing:**

| | Cleaned (Stage 1) | Briefing | Processed workbook after dedup (Stage 2) |
|---|---:|---:|---:|
| Records | 51,681 | 51,673 | 51,684 |
| Confirmed | 8,642 | 8,642 | 8,642 |
| Not a case | 41,109 | 41,103 | 41,114 |
| Suspected | 1,930 | 1,928 | 1,928 |
| Deaths among alerts not ruled out | 120 | 122 | 120 |

The briefing's 122 deaths include two duplicated death records. Modelling skills use their own staged dedup, which gives 51,672 records and 8,640 confirmed. The sensitivity of rates to the dedup rule is under 0.1%.

**Unresolved issues** ([`unresolved_issues.md`](../01_data_management/unresolved_issues.md)):
- 17 shared ids that probably belong to different people.
- 8 residual records above the briefing total.
- About 9% of contacts and serosurvey rows cannot be linked to a naming case by name.
- Agent decisions on synonyms ("alive"→recovered, "discarded"→not a case) and ward typo fixes need human confirmation.

**Handoff** ([`handoff_check.md`](../01_data_management/handoff_check.md), [`handoff_column_map.csv`](../01_data_management/handoff_column_map.csv)):
- Cleaned CSVs use `<col>__clean` date columns and drop ids and names.
- They agree with the processed workbook on 100% of non-line-list sheets, and on line-list case type, ward, zone and hospital. Other line-list fields agree on ≥99.6%, except reporting date at 98.8%.
- The processed workbook is **not deduplicated** (52,957 rows).

**Fallback logged:** Stages 2–3 used the processed workbook, as the briefing directs Domains 2–4. Reasons: canonical names, cross-sheet linkage (contacts → cases), and the skills' expected schema. Each stage deduplicated it before counting ([`DATA_SOURCE_LOG.md`](../02_descriptive/DATA_SOURCE_LOG.md)).

## 2. Descriptive epidemiology (Domain 2)

### 2.1 Counts and positivity
Confirmed 8,642, suspected 1,928, ruled out 41,114. Positivity among tested is 17.4% (17.0–17.7) cumulatively, ranging by zone from 11.2% (Ostan) to 23.7% (Lifelo). It rose from 2.9% in early April to 38% in the last complete week and 57% in the part-week ([`case_counts/`](../02_descriptive/case_counts/), [`rt/ascertainment/`](../03_modelling/rt/ascertainment/)).

### 2.2 Time
![Onset epi curve](../02_descriptive/epi_curve/epicurve_01_overall_onset_daily.png)

*Figure 1. Daily confirmed and suspected cases by onset date. The shaded area marks right truncation (<95% reported from 16 Apr, <90% from 18 Apr). The fall at the right edge is incomplete reporting, not a decline.*

Weekly confirmed onsets: 503 (week of 30 Mar), 1,387 (6 Apr), 2,944 (13 Apr), and 3,082 for the week of 20 Apr observed so far, already incomplete. The nowcast for that week is 8,780 (8,155–9,442). Onset-to-report delay median is 4.85 d (4.75–4.95), mean 6.1 d and 95th percentile 15 d. The delay lengthened in the last 14 days, from 5.56 d to 6.26 d mean ([`epi_curve/`](../02_descriptive/epi_curve/), [`decision_log.md`](../02_descriptive/epi_curve/decision_log.md); see also the [reporting-date curve](../02_descriptive/epi_curve/epicurve_02_overall_reporting_daily.png) and the [curve by health zone](../02_descriptive/epi_curve/epicurve_03_by_health_zone_onset.png)).

### 2.3 Place
- **Overall attack rate (confirmed):** 10.07 per 1,000 (9.86–10.29). Including suspected cases it is 12.32 per 1,000; age-standardised it is 9.54.
- **Health zones:** Lifelo is highest, at 2.47× Ostan (2.30–2.65).
- **Wards:** Feka 33.1 per 1,000 (24.6–44.3; population 1,300) and Dabel 29.7 (28.3–31.1, where the index case lived), then Nosmi and Ilvelko at 16.8.

Ward and zone rates are in [`attack_rates_geo.csv`](../02_descriptive/attack_rate/attack_rates_geo.csv).

![Attack-rate map](../02_descriptive/attack_rate/fig_attack_rate_choropleth.png)

*Figure 2. Confirmed-case attack rate per 1,000 by ward.*

### 2.4 Person
| Age | Attack rate /1,000 | RR vs 15–64 | CHR (adjusted) | CFR (adjusted) |
|---|---|---|---|---|
| 0–4 | 17.5 | 2.78 (2.62–2.95) | 25.2% (23.0–27.5) | 5.67% (3.90–7.44) |
| 5–14 | 15.7 | 2.49 | 10.8% (9.7–12.0) | 2.72% (1.82–3.62) |
| 15–64 | 6.3 | ref. | 13.2% (12.0–14.4) | 1.94% (1.21–2.67) |
| 65+ | 6.7 | 1.07 | 32.4% (27.5–37.3) | 5.22% (1.81–8.64) |

Median age of confirmed cases is 13 (IQR 6–30). Age is missing for 456 confirmed cases and sex for 494. No sex-specific rates are given because the population has no sex breakdown. **No records under 1 year** exist in raw or processed data; the infant-handling audit is in [`infant_and_outcome_handling_audit.csv`](../03_modelling/severity/infant_and_outcome_handling_audit.csv).

**Secondary attack rate** among traced contacts is 10.5% (9.7–11.3), excluding contacts lost or of unknown status; the lower bound over all contacts is 9.2%. It is 20.8% for contacts aged 0–4. The serosurvey of contacts gives an adjusted infection proportion of 29.8% (25.5–34.0), about 3× the notified SAR. Of antibody-positive contacts, 61% were never notified ([`secondary_attack_rates.csv`](../02_descriptive/attack_rate/secondary_attack_rates.csv)).

### 2.5 Delays (right-truncation adjusted)
| Interval | Median (95% CI) | Notes |
|---|---|---|
| Onset → reporting | 4.85 d (4.75–4.95) | gamma mean 5.84 d (5.71–5.97) in `rt-estimation` |
| Onset → admission | 2.55 d (2.49–2.62) | 68% of admitted cases are admitted *before* they are reported |
| Onset → test | 6.26 d (6.16–6.35) | |
| Onset → death | 12 d (11–13) | competing-risks; fitted gamma mean 13.1 d (11.0–15.7) |
| Onset → recovery | 9 d (9–9) | |
| Serial interval | mean 2.76 d (2.62–2.92) | 408 linked case pairs |
| Incubation | mean 2.86 d (2.70–3.03) | 754 cases with exposure windows |

Sources: [`delays/`](../02_descriptive/delays/), [`onset_to_outcome.md`](../02_descriptive/onset_to_outcome/onset_to_outcome.md) (bundled `onset_to_outcome.R`), [`rt/delays/`](../03_modelling/rt/delays/).

### 2.6 Surveillance cascade
City-wide:
- Alerts → investigated: 93.4%.
- Investigated → validated: 58.0%.
- Validated → in line list: 80.5%.
- Validated → tested: 77.5%.
- Tested → confirmed: 17.4%.

Weak spots:
- **Investigation:** lowest in Dateri (82%), Velbelfe (83%), Feka (83%) and Feumlo (84%). 14 of 30 wards fall below 90%.
- **Testing of validated alerts:** lowest in Lilo (69%), Nosmi (70%) and Koli (71%).
- **Reporting:** slowest in Lifelo and Ostan (about 6.2 d mean).

Ostan combines the lowest positivity, low investigation and the lowest attack rate, which is consistent with under-detection ([`surveillance_cascade.csv`](../02_descriptive/surveillance/surveillance_cascade.csv)).

![Surveillance cascade](../02_descriptive/surveillance/fig_surveillance_cascade.png)

*Figure 3. Surveillance cascade by ward and health zone.*

### 2.7 Vaccination coverage
- **Doses:** 154,440 since 24 Mar, a flat 4,290/day (supply-limited), equal to 18.0% of the population assuming one dose per person.
- **Coverage:** Ostan zone is lowest (14.9%). By ward, coverage ranges from Nosmi 10.4%, which has a high attack rate, to Dabel 23%.
- **Line list:** 13.9% of confirmed cases are recorded as vaccinated, but only 320 more than 14 days before onset. Most recorded vaccinations are recent or after onset.

Sources: [`vaccination/`](../02_descriptive/vaccination/), [figure](../02_descriptive/vaccination/fig_vaccination_coverage.png), [coverage vs attack rate](../02_descriptive/vaccination/fig_coverage_vs_attack_rate.png).

### 2.8 Hospital burden
- **Admissions:** 1,392 (descriptive dedup); 14.4% (13.6–15.1) of confirmed cases were admitted.
- **Beds:** 840 outbreak beds in 30 facilities, of which 242 are at the referral hospital Ilvelko.
- **Line-list occupancy at cut-off:** 773–812 patients (92–97%), a lower bound because admissions are reported late.
- **Hot spots:** Ilvelko is at about 98–111%, and half its patients come from other wards. Nosmi is at 125%; Renlo and Veil are at ≥100%.

Sources: [`hospital/`](../02_descriptive/hospital/), [figure](../02_descriptive/hospital/fig_hospital_admissions_occupancy.png).

## 3. Modelling (Domain 3)

### 3.1 Nowcast (`outbreak-nowcast`, `--rt-methods cori`)
- **Method:** NB-GAM reporting-triangle nowcast, with an independent chain-ladder benchmark and 5 zone-level nowcasts. Delay maximum 13 d; GAM converged (θ = 106.6).
- **Result:** onsets 22–28 Apr total **8,983 (7,566–10,607)** against 1,908 observed. The chain-ladder estimate is 6,865 (5,671–8,332), a structural disagreement of about 25%. Days after 25 Apr are under 40% reported and mostly trend extrapolation.
- **Retrospective validation:** as of 14 Apr, 95% PI coverage 90% and relative WIS 0.11 against raw onsets.
- **Verification gate:** 11/12 checks pass; the failure is N9, because EpiNow2 was not installed.

Sources: [`nowcast_report_2026-04-28.md`](../03_modelling/nowcast/nowcast_report_2026-04-28.md), [`daily_nowcast.csv`](../03_modelling/nowcast/outputs/daily_nowcast.csv).

![Nowcast](../03_modelling/nowcast/figures/fig1_nowcast_epi_curve_and_rt.png)

*Figure 4. Nowcast-corrected epidemic curve and Cori Rt.*

### 3.2 Reproduction number (`rt-estimation`: `fit_delay.R`, `estimate_rt.R`, `check_ascertainment.R`)
- **Inputs:**
  - Onset→report delay: gamma, chosen by ΔAIC 73.6 over lognormal.
  - Generation interval: approximated by the data-derived serial interval (2.76 d, SD 1.44). No pair had an interval ≤0 d.
  - Recent suspected cases weighted by local positivity (median weight 0.57).
- **Headline:** Cori Rt for the 7-day window ending 19 Apr (the last day ≥80% complete) is **1.34 (CrI 1.29–1.40)**, P(R>1) = 1.00. Growth rate r = 0.119/d (0.112–0.127); doubling time 5.8 d (5.5–6.2).
- **Alternative methods:** Wallinga–Teunis 1.35 (1.30–1.41); infection-date Rt 1.34 (1.24–1.47); report-date growth 1.37 (1.34–1.41).
- **Sensitivity:** across 8 variants Rt ranges 1.28 (confirmed only) to 1.47 (literature SI: Cowling BJ et al., *Epidemiology* 2009;20:344–347). The 2026-04-28 value of 1.44 rests on 1% completeness and is not used.
- **By health zone:** Lifelo 1.24 to Renna 1.51, all >1.
- **Before/after vaccination:** Rt was 1.56 at the campaign start and fell to 1.40 by mid-April. This fall cannot be attributed to vaccination: the testing ceiling and depletion produce the same signal.
- **Ascertainment flag:** positivity rose about 13× while tests rose 1.28×. Rt is probably biased toward 1, so true transmission is likely at least as high as estimated.
- **Agreement with the nowcast skill:** its Cori estimates differ by ≤0.07 and the intervals overlap ([`rt_comparison.csv`](../03_modelling/rt/rt_comparison.csv)).

Sources: [`STAGE3A_SUMMARY.md`](../03_modelling/STAGE3A_SUMMARY.md), [`rt_estimates.csv`](../03_modelling/rt/main/rt_estimates.csv), [`rt_sensitivity_summary.csv`](../03_modelling/rt/rt_sensitivity_summary.csv), [`rt_by_health_zone.csv`](../03_modelling/rt/rt_by_health_zone.csv).

![Rt](../03_modelling/rt/main/rt_plot.png)

*Figure 5. Rt by onset date (Cori), nowcast-adjusted; the most recent days are unreliable.*

### 3.3 Clinical severity (`outbreak-severity`)
| Measure | Estimate (95% CI) | Method / note |
|---|---|---|
| CFR, naive | 1.34% (1.10–1.59) | biased low: 44% of outcomes pending |
| CFR, resolved cases | 2.38% | biased low: recoveries resolve faster than deaths |
| **CFR, delay- and blanking-adjusted** | **3.19% (2.44–4.15)** | primary; Aalen–Johansen IPW cross-check 2.94% (Δ 0.25 pp) |
| CHR | 15.48% (14.69–16.24) | delay-adjusted |
| HFR | 16.84% (13.73–19.95) | CFR among never-admitted 0.73% |
| IFR | 1.58% (1.13–2.19) → 1.29% (0.84–1.94) | serosurvey-anchored, an upper bound because the serosurvey covers contacts; lower value uses the forecast's ascertainment ρ |
| IHR | 7.68% (6.19–9.30) → 6.27% | as IFR |

- **Skill's own IFR not used:** the skill reported 1.09%, but that rests on a 35% ascertainment prior with no source.
- **Age:** severity is U-shaped (table in §2.4). A GAM beats a linear-age GLM (ΔAIC −174 for CHR, −10.6 for CFR).
- **Code checks:** `outcome` is already lower-case. A patched copy that keeps age 0 and forces lower-case gave identical numbers.

Sources: [`severity_pyramid_summary.csv`](../03_modelling/severity/outputs/severity_pyramid_summary.csv), [`severity_by_age.csv`](../03_modelling/severity/outputs/severity_by_age.csv), [`ifr_ihr_data_anchored.csv`](../03_modelling/severity/ifr_ihr_data_anchored.csv), [figures](../03_modelling/severity/figures/fig2_age_severity_curves.png).

### 3.4 Forecast and scenarios (`outbreak-forecast`, `--rt-methods cori`)
- **Model:** spatial-age SEIRV (30 wards × 4 age groups), fitted by RW-MH-MCMC (MAP converged; ESS 165).
- **Fitted parameters:** ascertainment ρ 40.6% (28.3–54.3), Tg 2.84 d, model VE 33.8%. LOS 8.27 d (recovered) and 12.6 d (fatal).
- **Bed capacity:** 840.

| Horizon | Confirmed cases (onset) | Admissions | Peak outbreak beds |
|---|---|---|---|
| Week 1 (29 Apr–5 May) | 19,410 (18,198–20,633) | 2,501 (2,305–2,709) | 2,649 (2,464–2,849) |
| Weeks 1–2 | 48,835 (43,925–53,965) | 6,599 (6,050–7,160) | 4,434 (4,032–4,838) |
| Weeks 1–4 | 104,618 (80,404–128,429) | 15,682 (12,430–18,877) | 5,840 (4,628–7,287) |
| Weeks 1–4, CHR and LOS uncertainty added (QA) | — | 15,443 (12,426–19,154) | **5,827 (4,487–7,560)** |
| Deaths, weeks 1–4 | 2,054 (1,639–2,580) | | |

Scenarios, 4-week totals:

| Scenario | Confirmed cases | Peak beds |
|---|---|---|
| Baseline, 4,290 doses/day | 104.6k | 5,840 |
| **Expanded: 2× supply, 8,580/day** | 103.6k (79.8k–127.0k) | 5,815 (4,624–7,210) |
| Halt vaccination | 105.7k | 5,869 |
| Counterfactual: no campaign at all | 127.4k (94.5k–164.2k) | 7,224 |

Expanded supply cannot act within the 14-day immunity lag plus the short horizon. The campaign to date is credited with about 23k fewer cases (model-based, depends on the model's VE). The forecast peak is around 14 May; Ostan and Renren are projected to catch up.

**Hindcast and truncation limitations, disclosed:**
- Only two back-test origins, both before any peak.
- Parameters were fit on all data rather than re-fit per origin, so the back-test is optimistic.
- The 7-day 50% PI covered 14% of observations.
- Scenario UIs omit observation noise. The QA step added CHR and LOS uncertainty (§4).
- Recent onsets enter the fit through the truncation model.
- Modelled occupancy at cut-off is 1,350 (1,259–1,441), against 812 on the line list. The gap is consistent with late reporting of admissions but cannot be verified without bed returns.

Sources: [`forecast_method_notes.md`](../03_modelling/forecast/forecast_method_notes.md), [`forecast_report_2026-04-28.md`](../03_modelling/forecast/forecast_report_2026-04-28.md), [`scenario_table_2wk_4wk.csv`](../03_modelling/forecast/scenario_table_2wk_4wk.csv), [`sensitivity_and_scenarios.csv`](../03_modelling/forecast/outputs/sensitivity_and_scenarios.csv).

![Forecast beds](../03_modelling/forecast/figures/fig2_clinical_burden_beds_deaths.png)

*Figure 6. Projected admissions, outbreak bed demand against 840 designated beds, and deaths (50% and 95% UIs).*

### 3.5 Vaccine effectiveness (`vaccine-effectiveness`)
**Design:** test-negative (confirmed vs ruled-out among tested). Exposure is "protected", meaning vaccinated ≥14 d before onset. The 14-day lag follows influenza antibody kinetics (CDC, *Epidemiology and Prevention of Vaccine-Preventable Diseases*, Influenza chapter). Recently vaccinated (0–13 d) people are analysed separately. The model adjusts for ward × ISO-week fixed effects, age group and sex. Design reference: Jackson ML, Nelson JC, *Vaccine* 2013;31:2165–2168.

| Comparison | VE % (95% CI) |
|---|---|
| **Protected ≥14 d vs unvaccinated (main)** | **27.6 (−1.1 to 48.2)** |
| 0–6 d / 7–13 d after vaccination | −28.4 / −9.0 (bias signal from vaccinating hot-spot wards first) |
| 14–20 d / ≥21 d | 25.6 / 47.4 (−66 to 83) |
| ≥18 d lag (sensitivity) | 51.2 (10.6–73.4) |
| Screening method | 37.4 (18.5–51.8) |
| Cross-check: severity skill, hospitalised TND (≥18 d) | 55.0 (30–70) |
| Cross-check: forecast skill TND / SEIRV posterior | 48.5 (36.7–58.1) / 33.8 |
| Crude, unadjusted | −132.9 (confounded by reactive targeting) |

- **What is consistent:** the estimates point to moderate protection, and VE rises with time since vaccination.
- **What is not yet settled:** whether protection against detected illness is significant depends on the lag definition. The VE estimate is therefore provisional.
- **Other designs not possible:** contacts (5 protected) and the serosurvey (none vaccinated before exposure) cannot estimate VE.
- **Ecological signal:** none is detectable yet; protected coverage was 4.5% on 15 Apr.

Sources: [`ve_estimates.csv`](../03_modelling/ve/ve_estimates.csv), [`ve_crosscheck.csv`](../03_modelling/ve/ve_crosscheck.csv), [`ve_by_time_since_vaccination.csv`](../03_modelling/ve/ve_by_time_since_vaccination.csv), [`questions_for_review.md`](../03_modelling/ve/questions_for_review.md), [forest plot](../03_modelling/ve/figures/ve_forest.png).

### 3.6 External parameters and non-estimable quantities
- **External values:**
  - Literature serial interval (Cowling et al. 2009): sensitivity only.
  - 14-day immunity lag (CDC Pink Book): analytic choice, tested at 18 d.
- **Estimated from the data:** every delay, the serial interval, the incubation period, CHR, CFR and LOS.
- **Not reliably estimable from the data:**
  - City-wide infection ascertainment: weakly identified, because the serosurvey covers contacts only. Handled by scenarios ρ = 20–55%.
  - Discharge-based LOS: there is no discharge date, so outcome dates are used.
  - VE against transmission: insufficient protected contacts.
  - Behaviour change: not observed.
  - True bed occupancy: there are no bed returns.

## 4. Uncertainty and independent QA (`uncertainty-analysis`, `human-review-report`, `modeling-audit`)

**Uncertainty register:** 15 sources, each propagated, tested by sensitivity or scenario, bias-analysed, or listed as a limitation ([`uncertainty_register.md`](../04_qa_review/uncertainty/uncertainty_register.md)).
- **Joint propagation** of transmission, CHR and LOS (2,000 LHS draws, `sensitivity.R`): peak beds 5,827 (4,487–7,560), P(>840) = 1.00.
- **Variance drivers:** transmission/ascertainment 71%, LOS 23%, CHR 4% ([`sens/`](../04_qa_review/uncertainty/sens/)).
- **VE E-value:** 1.63 for the point estimate and 1.00 for the CI limit, so modest unmeasured confounding could explain the effect.
- **Robust to every alternative:** R > 1, and bed demand > capacity.
- **Not robust:** the significance of VE.

**Human review** ([`HUMAN_REVIEW.md`](../04_qa_review/HUMAN_REVIEW.md); `check_review.R` PASS). Crude checks used an independently prepared, simply deduplicated extract ([`review/crude/`](../04_qa_review/review/crude/)):
- **Rt:** crude brackets from weekly ratios are 1.36–1.55 and 1.27–1.38, consistent with the model; the last week is slightly low because of truncation.
- **CFR:** the model's 3.19% lies within the bounds [1.1%, 46%] and overlaps the mature-cohort CFR of 2.61% (1.58–4.05).
- **VE:** the Mantel–Haenszel OR stratified by zone × week is 0.748 (0.643–0.869), against the model's 0.724.
- **Projection:** above the naive envelope in weeks 1–2, explained by truncated crude counts (the nowcast matches the model). Within the envelope in weeks 3–4, where the model decelerates through depletion.
- **Diagnostics:** the forecast fit puts 86% of nowcast-adjusted observations inside the 95% PI (72% on raw onsets). ESS is 165, below the review threshold of 400.
- **Verdict: PARTLY JUSTIFIED.** Growth, severity magnitude and the bed shortfall are justified. Exact 4-week numbers and VE are not.

**Modelling audit** ([`MODELING_AUDIT.md`](../04_qa_review/modeling_audit/MODELING_AUDIT.md)):

| Model | PASS | FAIL | N/A |
|---|---|---|---|
| Forecast | 10 | 2 | 0 |
| Nowcast | 10 | 2 | 0 |
| Severity | 9 | 1 | 2 |

The failures:
- **M2 (all three):** the assumptions markdown sits one folder above where the audit looks. With the file placed in `outputs/`, M2 passes for all three.
- **M6 (forecast, nowcast):** EpiNow2 is not installed, so no dual-Rt check. The substitute cross-check with `rt-estimation` agrees within 0.07.

No PII was found in any exported CSV. A perturbation test was not run.

**SitRep checks:** 12/12 PASS. The dashboard initially embedded per-ward arrays of individual ages and a build-date "extract" stamp. Both were sanitised by a run-local post-processor ([`scripts/sanitize_dashboard.py`](scripts/sanitize_dashboard.py)), with the skill unchanged. Each ward's ages became quantile summaries, about one value per 10 cases.

## 5. Limitations
1. **Testing saturation** (positivity up to 57%) means confirmed counts increasingly undercount infections. Growth and Rt are likely underestimated, and projections are of *confirmed* cases.
2. **Recent data are incomplete**, both onsets (from about 16 Apr) and admissions. All recent-day estimates depend on the delay model.
3. **Bed numbers are model and line-list estimates, not bed returns.** The occupancy proxy uses outcome dates, not discharge.
4. **The forecast back-test is weak and its intervals are likely too narrow.** Use 2-week figures for planning and re-run weekly.
5. **VE is observational, with reactive targeting.** Residual confounding and lag-definition dependence remain.
6. **IFR and IHR rest on a contacts-only serosurvey** and are upper bounds.
7. **Deduplication rules differ slightly between skills** (51,672–51,716 records). The effect is under 0.1%.
8. **Several data-management synonym and merge decisions** were made by the agent and await human confirmation.

## 6. Reproducibility
- **Code:** all scripts are in the run folder (`01_data_management/scripts/`, `02_descriptive/scripts/run_all.sh`, `03_modelling/scripts*/`, `04_qa_review/scripts/`, `05_reporting/scripts/`). Skill scripts were run unmodified. Patched copies are kept separately, and their results are compared in `03_modelling/logs_3b/`.
- **Environment:** R 4.5.2, Python 3 (Anaconda), Node 22; fixed seeds.
- **Inputs:** read-only. `data-scenario-B/` and `.agents/skills/` were not modified.
