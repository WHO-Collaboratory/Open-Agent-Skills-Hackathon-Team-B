# Stage 3b summary - severity, forecast, vaccine effectiveness (Scenario B)

Pandemic influenza A(H5N12), Kirmi City (pop 857,900 in `population`; briefing 858,000), extract 2026-04-29, cut-off 2026-04-28. Input: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx` (read-only). Aggregates only; no names or ids in any output (scan of 181 files: 0 hits; skill checkers S2 / criterion 10 pass).

**Data reconciliation:** 52,957 linelist rows -> 51,672 after union-find de-duplication (1,285 partial duplicates merged; briefing 51,673, 0.002% off). 8,640 confirmed / 41,104 ruled out / 1,928 suspected (briefing 8,642 / 41,103 / 1,928). Deaths among non-ruled-out: 120 (116 confirmed + 4 suspected) vs briefing 122 - the 2-death gap is within merging/blanking noise of de-duplication; 46 further deaths are in test-negatives and are excluded from outbreak CFR.

## 1. Severity (`severity/`; outbreak-severity skill, checker 12/12 PASS)

| Measure | Estimate (95% UI) | Method |
|---|---|---|
| CFR, crude (deaths / all confirmed) | 1.34% (1.10-1.59) | biased low (pending outcomes, blanking) |
| CFR, crude (deaths / resolved) | 2.38% (1.95-2.81) | biased low (recovery faster than death) |
| **CFR, adjusted** | **3.19% (2.44-4.15)** | right-truncation (gamma onset->death, mean 13.1 d) + 5.96% outcome-blanking adjusted; 1,000-draw joint bootstrap |
| CFR cross-checks | AJ-IPW 2.94% (2.34-3.68); Weibull 3.09%; lognormal 3.58%; >=16 d complete cohort 2.92% | competing risks / alternative families |
| **CHR** | **15.48% (14.69-16.24)** | delay-adjusted, hospital field (not blanked) |
| **HFR** | **16.84% (13.73-19.95)** | delay+blanking-adjusted among admitted; Weibull adm->death 17.19% |
| Non-hospitalised CFR | 0.73% (0.43-1.02) | 19.8% of confirmed deaths had no recorded admission |
| **IFR** (serosurvey-anchored) | **1.58% (1.13-2.19)** - upper-bound | CFR x rho_sero; rho_sero = notified / Rogan-Gladen infected among 542 serosurvey contacts = 49.5% (40.4-59.9); Se 87.3% / Sp 98.9% (data dictionary) |
| IFR (transmission-model rho) | 1.29% (0.84-1.94) | CFR x SEIRV posterior rho 40.5% (28.4-54.2) |
| **IHR** (serosurvey-anchored) | **7.68% (6.19-9.30)** - upper-bound; SEIRV rho: 6.27% (4.39-8.42) | CHR x rho |

The skill's own "primary" IFR 1.09% (0.63-1.74) / IHR 5.34% uses an **uncited default prior rho = 35% [20-50%]** and is not used as headline (`severity/ifr_ihr_data_anchored.csv`). Contacts are watched more closely than the general public, so rho_sero is likely an upper bound on city-wide ascertainment and the serosurvey IFR/IHR are upper bounds.

**Age pattern (U-shaped; GAM beats linear age, dAIC -174 CHR / -10.6 CFR):** CHR 0-4 25.2%, 5-14 10.8%, 15-64 13.2%, 65+ 32.4%; CFR 0-4 5.67% (3.90-7.44), 5-14 2.72%, 15-64 1.94% (1.21-2.67), 65+ 5.22% (1.81-8.64); fine bands: 1-2 y CFR 7.1%, CHR 30.0%; 75+ CFR 7.6%, CHR 33.3%. Adjusted OR for admission vs 15-64: 0-4 2.23 (1.90-2.63), 65+ 2.97 (2.30-3.83). No sex or health-zone effect.

**Delays (RT-adjusted, best AIC):** onset->admission 2.19 d; onset->death 13.08 d (10.97-15.71); onset->recovery 9.83 d; admission->death 10.83 d; LOS (recovered) 7.59 d.

**Infant / outcome handling check:** the processed (and raw) line list contains **no age-0 or <1-year records** (min age 1; 2,912 missing; no month-coded ages in raw strings). The skill's `age_group` cut includes 0, but `age_fine` uses breaks starting at 0 (right-closed), which would silently drop age-0 infants from fine bands, and the GAM grid starts at 1 - a latent bug. `outcome` is matched with exact `== "died"` without normalisation; processed outcomes are already lower-case/trimmed (raw had Dead/Deceased/Discharged/RECOVERED variants that the processing stage harmonised). A patched copy (`scripts_3b/run_severity_patched.R`: age breaks from -1, grid from 0, outcome and vaccination_status lower-cased/trimmed and synonym-mapped) produced **byte-identical estimates** (difference 0 for all primary CSVs; `logs_3b/severity_patched_check/`). Skill outputs are therefore reported unchanged. Audit: `severity/infant_and_outcome_handling_audit.csv`.

## 2. Forecast (`forecast/`; outbreak-forecast skill, Tier 2 30-ward x 4-age SEIRV, `--rt-methods cori`; checker 11/12 PASS, criterion 5 fails only because EpiNow2 was not run/installed)

Rt at cut-off 1.36 (1.34-1.37; Cori 7-day 1.36). Projected peak 2026-05-14, 4,653 confirmed onsets/day (3,426-5,714). Bed capacity 840 outbreak beds (referral Ilvelko 242).

| Scenario | Confirmed cases, wk 1-2 | Confirmed cases, wk 1-4 | Peak beds wk 1-2 | Peak beds wk 1-4 | P(beds > 840) |
|---|---|---|---|---|---|
| Baseline (4,290 doses/day) | 48,835 (43,925-53,965) | 104,618 (80,404-128,429) | 4,434 (4,032-4,838) | 5,840 (4,628-7,287) | 1.00 |
| Expanded: skill's 2x supply (8,580/day from 29 Apr) | 48,835 (43,925-53,965) | 103,576 (79,769-126,960) | 4,434 (4,032-4,838) | 5,815 (4,624-7,210) | 1.00 |
| Halt vaccination | 48,835 (43,925-53,965) | 105,720 (81,053-129,939) | 4,434 (4,032-4,838) | 5,869 (4,632-7,371) | 1.00 |
| No vaccination ever (counterfactual) | 61,038 (52,350-69,931) | 127,438 (94,486-164,152) | 5,500 (4,774-6,224) | 7,224 (5,481-9,412) | 1.00 |

(Scenario quantiles over 250 posterior draws, `forecast/outputs/scenario_horizon_summary.csv`; the primary weekly table gives the same baseline, 4-wk 103,680 (79,933-127,284), peak beds 5,796 (4,505-7,347), deaths 2,054 (1,639-2,580).) Expanded supply makes **no difference in weeks 1-2** (14-day immunity lag) and ~1% by week 4; the campaign to date averts ~22,800 cases over 4 weeks vs no vaccination. Beds already at/over capacity: line-list occupancy at cut-off >= 812 of 840; modelled 1,350 (1,259-1,441).

**Key limitations (full list `forecast/forecast_method_notes.md`):** ascertainment rho (Beta(7,13) prior, uncited) dominates - rho 20-55% gives 59k-127k 4-week cases; latent/infectious periods hard-coded (1.65/1.75 d) but consistent with the data-derived serial interval 2.90 d; only 2 hindcast origins, both pre-peak, sharing delay/severity/VE parameters estimated on all data (not leakage-free); 7-day 50% PI coverage 14%; scenario UIs exclude CHR/LOS and observation uncertainty; fit to excess validated alerts assumes stable background illness; onsets in the last ~13 days are right-truncated and were not used as a trend signal.

## 3. Vaccine effectiveness (`ve/`; own R implementation of the vaccine-effectiveness skill, `scripts_3b/01_ve_analysis.R`)

Design: test-negative (confirmed vs ruled-out), onsets 2026-03-24 to 2026-04-15 (completeness cut-off = 95th pct onset->test 13 d), vaccination status at onset (65.9% of "vaccinated" tested records were vaccinated **after** onset -> unvaccinated at onset), protected = vaccinated >= 14 d before onset, 0-13 d analysed separately, ward x ISO-week fixed effects + age group + sex. 14-day lag: skill `references/parameters.md` (I-MOVE / US Flu VE Network protocol convention; ~2-week antibody response, Cox RJ et al., Scand J Immunol 2004;59:1-15).

| Estimate | VE % (95% CI) |
|---|---|
| **Main M1 TND, protected >= 14 d** (203 protected) | **27.6 (-1.1 to 48.2)** |
| Time since vaccination 0-6 d (bias check) | -28.4 (-60.5 to -2.8) |
| 7-13 d | -9.0 (-37.5 to 13.6) |
| 14-20 d | 25.6 (-5.4 to 47.4) |
| >= 21 d | 47.4 (-65.8 to 83.3) |
| Fine: 14-17 d / 18-24 d | 12.9 (-29.6 to 41.4) / 51.4 (11.0 to 73.5) |
| Lag 18 d sensitivity (~14 d before infection) | 51.2 (10.6 to 73.4) |
| Other sensitivities | ward x 3-day 31.6; ward + day separate 35.4; HZ x week 6.2; lag 10 d 7.6; unknown->unvaccinated 27.4; no completeness cut 30.1 (18.1-40.4); crude -132.9 |
| M3 screening (Farrington) | 37.4 (18.5 to 51.8) |
| Hospitalised TND (>= 14 d) | 43.9 (-19.9 to 73.8) |
| M5 admission given illness (exploratory, 8 events) | 5.4 (-103.8 to 56.1) |
| By age (protected, M1) | 0-4 40.3 (-53 to 77); 5-14 48.3 (3.7-72.3); 15-64 -7.1 (-72 to 33); 65+ 69.4 (-71 to 95) |

**Contacts SAR (M2, exploratory - only 5 protected contacts with complete follow-up):** protected 0/5; recently vaccinated 16.3% (9.2-25.8); unvaccinated 19.2% (16.7-21.9); vaccinated after exposure 8.4%. **Serosurvey (M4 not run, 0 protected before exposure).** **Ward ecological (M6 not eligible: 0 complete ward-weeks with lagged coverage > 10%)**; exploratory growth ratio per +10 pp coverage 0.44 (0.12-1.59). City Rt 1.43 (1.36-1.49) on 15 Apr with protected coverage 4.5%: **no detectable transmission effect yet**. Direct cases averted ~122 (-3 to 298).

**Cross-check (`ve/ve_crosscheck.csv`):** severity skill hospitalised TND >= 18 d 55.0% (30.0-70.0); forecast skill TND >= 18 d 48.5% (36.7-58.1), contacts cohort 61.2% (27.7-79.2; includes contacts with incomplete follow-up), SEIRV posterior 33.8% (21.2-45.4). The skills' 49-55% agree with our lag-18 estimate (51.2%); our lag-14 main (27.6%) is lower because the 14-17 d window contains people infected before protection (lag defined from infection vs onset). Disagreement > 25 points -> `ve/questions_for_review.md` Q1-Q2; results provisional.

## Patches (skill scripts untouched)
1. `scripts_3b/run_severity_patched.R` - age-0 inclusion, outcome/vaccination normalisation; zero numeric difference; skill outputs kept.
2. `scripts_3b/run_forecast_patched.R` - output-only block writing per-scenario 2/4-week quantiles; all other outputs byte-identical to the unpatched run (`logs_3b/forecast_unpatched_reference/`); the patched run's outputs are those in `forecast/`.

## What cannot be estimated (and why)
VE against infection from serology (no one vaccinated >= 14 d before exposure); VE against death (0 deaths among protected cases); indirect/transmission effect of vaccination (coverage < 10% in all complete ward-weeks; would need a transmission model and more time); city-wide ascertainment independent of priors (only a contact-based serosurvey; needs a random population serosurvey); infant (< 1 y) severity (no < 1 y records); age-specific IFR beyond rescaling by a common rho.

## Literature cited
Cori A et al. Am J Epidemiol 2013;178:1505-1512 (Rt). Cowling BJ et al. Epidemiology 2009;20:344-347 (influenza SI comparator, not used). Cox RJ, Brokstad KA, Ogra P. Scand J Immunol 2004;59:1-15 (influenza antibody response ~2 weeks). I-MOVE / US Flu VE Network protocols (14-day protection convention, via skill `references/parameters.md`). Farrington CP. Int J Epidemiol 1993;22:742-746 (screening method). Rogan WJ, Gladen B. Am J Epidemiol 1978;107:71-76 (prevalence correction). Bracher J et al. PLoS Comput Biol 2021;17:e1008618 (WIS, via forecast skill).

## File index
- `severity/outputs/*.csv` (11 skill CSVs), `severity/figures/fig1-3*.png`, `severity/modeling_assumptions.md`, `severity/ifr_ihr_data_anchored.csv`, `severity/infant_and_outcome_handling_audit.csv`
- `forecast/outputs/*.csv` (13 skill CSVs + `scenario_horizon_summary.csv`), `forecast/figures/fig1-4*.png`, `forecast/forecast_report_2026-04-28.md`, `forecast/forecast_method_notes.md`, `forecast/scenario_table_2wk_4wk.csv`, `forecast/linelist_bed_occupancy_at_cutoff.csv`, `forecast/verification_summary.csv`, `forecast/modeling_assumptions.md`
- `ve/ve_estimates.csv`, `ve_by_time_since_vaccination.csv`, `ve_by_age.csv`, `ve_sensitivity.csv`, `ve_crosscheck.csv`, `method_eligibility.csv`, `contacts_sar_by_vaccination.csv`, `serosurvey_by_vaccination.csv`, `serial_interval.csv`, `rt_city.csv`, `rt_by_area_group.csv`, `coverage_by_area.csv`, `ward_ecological_impact.csv`, `cases_averted.csv`, `decision_log_raw.csv`, `figures/` (4 PNG), `method_selection.md`, `decision_log.md`, `uncertainty.md`, `questions_for_review.md`, `summary_for_decision_makers.md`
- `scripts_3b/`: `01_ve_analysis.R`, `02_severity_ifr_serosurvey.R`, `03_forecast_scenario_table.R`, `run_severity_patched.R`, `run_forecast_patched.R`, copied `load_surveillance_data.R`, `estimate_rt_methods.R`
- `logs_3b/`: run, check and patch-comparison logs (`severity_check.log` 12/12, `forecast_check.log` 11/12), `ve_scalars.rds`, `severity_patched_check/`, `forecast_unpatched_reference/`
