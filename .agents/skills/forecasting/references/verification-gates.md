# Verification Gates (`F1–F12`), Output Schemas & Plot Specifications (`forecasting`)

Implement a standalone verification script in the user's chosen language that validates all outputs against the 12 capability- and tier-adaptive gates below, writes `<output_dir>/verification_summary.csv` (`id,criterion,status,detail`), and exits `0` iff `0 FAIL` (`SKIP` is non-failing). Read capability flags and `model_tier_selected` from `outputs/data_capabilities.csv`.

---

## 1. Exact 12 Capability- & Tier-Adaptive Gates (`F1–F12`)

| Gate | Criterion | Exact PASS Condition | SKIP Condition |
|---|---|---|---|
| **F1** | Data integrity & deduplication | All required CSVs exist (Tier 0: 10; Tier 1A: +`ward_forecast.csv`; Tier 1B: +`age_group_forecast.csv`; Tier 2: +`health_zone_forecast.csv`, `ward_forecast.csv`, `age_group_forecast.csv`); `modeling_assumptions.md` exists & `> 200 B`; `>= 7` Forecast rows in `daily_city_forecast.csv`; all `_(med\|lo50\|hi50\|lo95\|hi95)$\|^renewal` cols on Forecast rows finite & `>= 0`; all numeric cols in `weekly_city_forecast.csv` finite & `>= 0`; `dedup_rows` finite & `<= raw_rows`. | None |
| **F2** | Empirical parameter estimation | `parameter_estimates.csv` `parameter` col matches (ci): `Serial interval` (all), `Basic reproduction number` (all), `VE\|Vaccine effectiveness` (Tier 2 & `has_vacc`), `adjusted CFR` (Tier 2 & `has_outcome`), `Serosurvey` (Tier 2 & `has_serosurvey`). | None |
| **F3** | No reporting-delay decline fallacy | First 25 lines of report contain `cutoff_date` (`YYYY-MM-DD` or `DD Month YYYY`); full report matches `reporting.{0,20}delay\|incomplete.{0,20}onset\|right[- ]truncat` AND `validated alert` (ci). | No report found |
| **F4** | Posterior convergence & historical calibration | `err_c = \|cutoff_pred_cases - cutoff_obs_cases\| / max(1, cutoff_obs_cases)`. **Tier 0/1A/1B**: `map_converged == 0` & `err_c <= 0.25`. **Tier 2**: `map_converged == 0` & `ess >= 150` & `err_c <= 0.15` & `\|cum_pred_deaths - cum_adj_obs_deaths\| / max(1, cum_adj_obs_deaths) <= 0.35`. | None |
| **F5** | Internal $R_t$ & horizon regime separation | On all `Forecast` rows of `daily_city_forecast.csv`: `0 < rt_lo95 <= rt_med <= rt_hi95` (finite); `forecast_regime` contains `"Operational Forecast"`; `rt_comparison.csv` exists with `nrow >= nrow(Forecast)`. | None |
| **F6** | Out-of-sample hindcast & proper scoring | In `forecast_benchmarks.csv`, `horizon_days == 14 & model_type == "Primary"` exists with finite `wis, crps, rmse, smape_pct, rmsle`; in `run_metadata.csv`, `hc14_mape <= 25` & `hc14_cov95 >= 70`. | None |
| **F7** | Benchmark & sensitivity completeness | In `sensitivity_and_scenarios.csv`: `>= 3` finite `cases_4wk` rows with `group == "Ascertainment sensitivity"` (all tiers); `>= 1` row with `group == "Benchmark" & cases_4wk > 0` (Tier 2); `>= 3` finite rows with `group == "Vaccination policy"` (Tier 2 & `has_vacc`). | None |
| **F8** | Clinical burden, uncertainty & report caveats | Report matches all 5: `95% PI\|95% CrI`, `bed returns\|designated` (ci), `ascertainment\|rho` (ci), `delay.{0,20}adjusted\|blanking` (ci), `deduplicat\|duplicate` (ci). | No report found |
| **F9** | Visual artifacts valid | **Tier 0/1A/1B**: `fig1` & `fig4` each `> 20,000 B`. **Tier 2**: all 4 PNGs (`fig1–fig4`) each `> 50,000 B`. | None |
| **F10** | Zero personal data (privacy scan) | Sample up to 300 raw rows -> up to 200 unique names (`len >= 5` from `case_name`, `contacts$from`, `contacts$to`) & up to 100 unique IDs (`len >= 4` from `id`). Scan all `outputs/*.csv`, `modeling_assumptions.md`, and report -> `0` literal name hits and `0` `\b<id>\b` hits (auto-PASS if `!has_linelist`). | None |
| **F11** | Beats naive baselines | On `horizon_days == 14` in `forecast_benchmarks.csv`: Primary + `>= 3` Naive rows (Tier 2 & `has_linelist`, else `>= 2`). Require: `all(prim$mae < naives$mae)` & `all(prim$wis / naives$wis < 1.0)` & `prim$wis / persistence$wis < 0.70` & (if Raw-Onset present) `prim$wis / raw_onset$wis < 0.70`. | None |
| **F12** | Spatial skill beats uniform allocation | `hc14_spatial_mae_skill > 0` (finite), and if `n_regions >= 10 && has_mobility`, `hc14_spatial_spearman >= 0.75` (finite). | `n_regions <= 1` or Tier 0 or Tier 1B |

---

## 2. Exact Output Schemas (`<output_dir>/outputs/`)

1. **`data_capabilities.csv`** (16 cols): `task_scope, n_regions, n_age_groups, has_age, has_mobility, has_vacc, has_alerts, has_linelist, has_contacts, has_serosurvey, has_facilities, has_hospital, has_outcome, has_population, model_tier_selected, parsimony_rationale`.
2. **`daily_city_forecast.csv`**:
   - Base (19 cols, all tiers): `date, period, forecast_regime, cases_onset_{med,lo50,hi50,lo95,hi95}, infections_{med,lo50,hi50,lo95,hi95}, rt_{med,lo50,hi50,lo95,hi95}, obs_alerts_ex_val`.
   - Tier 2 adds (50 cols total): `cases_reporting_{med,lo50,hi50,lo95,hi95}, admissions_{med,lo50,hi50,lo95,hi95}, beds_city_{med,lo50,hi50,lo95,hi95}, beds_referral_{med,lo50,hi50,lo95,hi95}, deaths_{med,lo50,hi50,lo95,hi95}, renewal_benchmark_onset, obs_conf_onset, obs_susp_onset, obs_conf_reporting, obs_admissions, obs_deaths`.
3. **`weekly_city_forecast.csv`** (`Week 1..ceil(H/7)` + `Total`):
   - Base (12 cols): `forecast_week, start_date, end_date, cases_onset_{med,lo95,hi95}, infections_{med,lo95,hi95}, rt_end_{med,lo95,hi95}`.
   - Tier 2 adds (25 cols): `cases_rep_{med,lo95,hi95}, admissions_{med,lo95,hi95}, peak_beds_city_{med,lo95,hi95}, peak_beds_referral_med, deaths_{med,lo95,hi95}`.
4. **`health_zone_forecast.csv`** (Tier 2, 16 cols): `health_zone, population, investigation_rate_pct, obs_confirmed_cum, peak_date_med, peak_daily_cases_med, cases_4wk_{med,lo95,hi95}, cases_4wk_per_100k, admissions_4wk_{med,lo95,hi95}, deaths_4wk_{med,lo95,hi95}`.
5. **`ward_forecast.csv`**: Tier 1A (`ward, population, cases_4wk_{med,lo95,hi95}, cases_4wk_per_100k`); Tier 2 adds `health_zone, small_pop_flag (<10000), investigation_rate_pct, peak_daily_cases_med, obs_confirmed_cum, vacc_cov_pct`.
6. **`age_group_forecast.csv`**: Tier 1B (`age_group, population, cases_4wk_{med,lo95,hi95}, cases_4wk_per_100k`); Tier 2 adds `obs_confirmed_cum, chr_adj_pct, cfr_adj_pct, admissions_4wk_{med,lo95,hi95}, deaths_4wk_{med,lo95,hi95}`.
7. **`parameter_estimates.csv`** (7 cols): `category, parameter, estimate, lower_95, upper_95, unit, notes`.
8. **`sensitivity_and_scenarios.csv`**: Base (8 cols): `group, scenario, peak_date, peak_daily_cases, cases_4wk, cases_4wk_lo95, cases_4wk_hi95, notes`; Tier 2 adds `admissions_4wk, peak_beds, deaths_4wk` before `notes`.
9. **`forecast_benchmarks.csv`** (20 cols): `horizon_days, cutoff_date, model, model_type, wis, rel_wis_vs_persistence, crps, mae, mae_skill_vs_persistence, rmse, mape_pct, smape_pct, rmsle, bias_pct, cov50_pct, cov80_pct, cov95_pct, sharpness_rel95, obs_total, pred_total`.
10. **`rt_comparison.csv`** (9 cols): `date, period, primary_rt_{med,lo95,hi95}, upstream_rt_{med,lo95,hi95}, upstream_rt_source`.
11. **`modeling_choices.csv`** (7 cols): `choice_id, category, decision, rationale, alternatives_considered, evidence_type, sensitivity_tested`.
12. **`modeling_assumptions.csv`** (12-col unified schema) + `<output_dir>/modeling_assumptions.md`.
13. **`run_metadata.csv`**: Base 32 cols (`input_file, cutoff_date, horizon_days, model_tier, raw_rows, merged_rows, dedup_rows, map_converged, sampler, ess, upstream_rt_source, rt_cutoff_primary, cutoff_pred_cases, cutoff_obs_cases, cum_pred_deaths, cum_adj_obs_deaths, hc14_mape, hc14_cov95, hc14_wis, hc14_crps, hc14_rel_wis_persistence, hc14_rel_wis_loglin, hc14_rel_wis_rawonset, hc14_spatial_spearman, hc14_seirv_ward_mae, hc14_naive_ward_mae, hc14_spatial_mae_skill, hc7_mape, hc7_cov95, hc7_wis, hc7_crps, runtime_sec`); Tier 2 adds `confirmed, suspected, not_a_case, deaths_not_ruled_out, ve_prior_source, severity_handoff_used, hist_bed_obs_vs_mod_ratio`.
14. **`<output_dir>/verification_summary.csv`**: `id, criterion, status, detail`.

---

## 3. Figure Specifications (`<output_dir>/figures/`, 300 DPI PNG)

- **All tiers**:
  - `fig1_city_forecast_cases_rt.png`: Panel A = daily cases + 50%/95% PIs + vertical cut-off (+ Tier 2: 9-day shaded incomplete onset window, raw onset bars, reporting curve, renewal benchmark); Panel B = internal $R_t$ + `y = 1` line + optional upstream `rt-estimation` overlay.
  - `fig4_diagnostics_backtest_sensitivity.png`: Tiers 0/1A/1B = 14d WIS bar chart; Tier 2 = 2×2 grid (A. 14d hindcast trajectory, B. 14d WIS bar chart, C. full-width sensitivity & policy bar chart with text labels placed at `max(est, hi95)` so labels never cross error bars).
- **Tier 2 only**:
  - `fig2_clinical_burden_beds_deaths.png`: 3-panel (A. daily admissions, B. total + referral beds vs designated capacity lines with non-case bed caveat, C. daily deaths).
  - `fig3_health_zones_and_wards.png`: 2-panel (A. faceted daily cases by health zone, B. top `min(12, W)` wards bar chart with 95% PI error bars and investigation-rate labels).
