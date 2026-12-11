# Verification Gates (`N1–N12`), Output Schemas & Plot Specifications (`nowcasting`)

Implement a standalone verification script in the user's chosen language that validates all outputs against the 12 objective gates below, writes `<output_dir>/verification_summary.csv` (`id,criterion,status,detail`), and exits `0` iff `0 FAIL` (`SKIP` is non-failing).

---

## 1. Exact 12 Pass/Fail Gates (`N1–N12`)

Auto-discover the report matching `^nowcast_report.*\.md$` inside `<output_dir>` if not explicitly supplied.

| Gate | Criterion | Exact PASS Condition | SKIP Condition |
|---|---|---|---|
| **N1** | Required artifacts present | All 9 core CSVs (`data_capabilities.csv`, `reporting_delay_distribution.csv`, `daily_nowcast.csv`, `nowcast_draws.csv`, `nowcast_benchmarks.csv`, `sensitivity_and_scenarios.csv`, `modeling_choices.csv`, `modeling_assumptions.csv`, `run_metadata.csv`) exist & `size > 10 B` (+ `regional_nowcast.csv` when `n_regions > 1`); `modeling_assumptions.md` exists & `size > 200 B`; 3 PNGs exist & `size > 1000 B`. | None |
| **N2** | Zero PII leakage | Zero CSV header hits in `{case_name, from, to, contact_name, named_by, id}` across all required CSVs. When raw/processed input is available: sample up to 200 unique `case_name` values (`len >= 5`) from first 300 linelist rows -> zero literal substring hits across CSVs, `modeling_assumptions.md`, and report. | None |
| **N3** | Delay PMF/CDF & drift audit | `|sum(emp_pmf) - 1| <= 0.02`, `|sum(gam_pmf) - 1| <= 0.02`, `all(diff(emp_cdf) >= -1e-6)`, `emp_cdf[last] >= 0.99`, and all `drift_recent_minus_all` finite. | None |
| **N4** | Incomplete-window dominance & PI ordering | Over all rows of `daily_nowcast.csv`: `nb_gam_med` finite and `nb_gam_lo95 <= nb_gam_med <= nb_gam_hi95`. Over `is_incomplete_window == TRUE`: `sum(nb_gam_med) > sum(observed_raw_onset)` AND `all(nb_gam_med >= observed_raw_onset - 1e-6)`. | None |
| **N5** | Cross-framework & alerts agreement | From `run_metadata.csv`: `cross_framework_diff_pct` finite and `<= 25`, AND (`alerts_spearman` is NA/non-finite OR `alerts_spearman >= 0.70`). | None |
| **N6** | Zero-leakage retrospective validation | First `eval_cutoff` `Primary` row in `nowcast_benchmarks.csv`: `wis`, `crps`, `mae`, `cov95_pct` finite and `cov95_pct >= 70`. | None |
| **N7** | Calibration honesty (anti-gaming) | Same row: `cov95_pct >= 70`, `cov95_pct >= cov50_pct`, and `sharpness_rel95` finite in `(0.05, 2.5]`. | None |
| **N8** | Beats naive baselines | Same `eval_cutoff`: `Primary` satisfies `wis < raw$wis`, `wis / max(1e-6, raw$wis) < 0.50`, `mae < raw$mae`, `wis < pers$wis`, and `mae < pers$mae`. | None |
| **N9** | Joint draws & 9-quantile handoff integrity | `nowcast_draws.csv` has `{draw_id, reference_date, count}`, `>= 200` distinct `draw_id`s, all `count` finite & `>= 0`; `daily_nowcast.csv` has all 9 columns `nb_gam_q01..nb_gam_q99` monotonically non-decreasing per row (`diff >= -1e-6`). | None |
| **N10** | Sensitivity completeness | `sensitivity_and_scenarios.csv` has `>= 3` rows and all `nowcast_7d_med` finite. | None |
| **N11** | Visuals & report hygiene | All 3 PNGs `> 40,000 B`. If report exists: zero `{{...}}` placeholders, `len > 400`, and matches `reporting[- ]delay|right[- ]truncat` (case-insensitive). | None |
| **N12** | Regional disaggregation | `regional_nowcast.csv` exists with `>= 2` rows. | `n_regions <= 1` |

---

## 2. Exact Output Schemas (`<output_dir>/outputs/`)

1. **`data_capabilities.csv`** (1 row): `task_scope` (`"nowcast"`), `n_regions`, `region_col`, `has_age`, `has_suspected`, `has_blanking`, `has_alerts`, `has_linelist`, `max_delay_days`, `model_tier_selected`, `parsimony_rationale`.
2. **`reporting_delay_distribution.csv`** (`D_max + 1` rows): `delay_days` (`0..D_max`), `emp_pmf`, `emp_cdf`, `gam_pmf`, `gam_cdf`, `recent_21d_pmf`, `drift_recent_minus_all` (4 dp).
3. **`daily_nowcast.csv`**: `date`, `days_before_cutoff`, `is_incomplete_window` (`days_before_cutoff < D_max`), `completeness_cdf` (4 dp), `pct_reported_complete` (1 dp), `observed_raw_onset`, `pending_suspected_onset`, `nb_gam_med`, `nb_gam_lo50`, `nb_gam_hi50`, `nb_gam_lo95`, `nb_gam_hi95`, `nb_gam_q01`, `nb_gam_q025`, `nb_gam_q05`, `nb_gam_q25`, `nb_gam_q50`, `nb_gam_q75`, `nb_gam_q95`, `nb_gam_q975`, `nb_gam_q99`, `chain_ladder_med`, `chain_ladder_lo50`, `chain_ladder_hi50`, `chain_ladder_lo95`, `chain_ladder_hi95`, `nb_gam_triangle_med`, `alerts_ex_val` (`nb_gam_*` and `chain_ladder_*` are blanking-adjusted; `nb_gam_triangle_med` is triangle-scale).
4. **`nowcast_draws.csv`** (`B * n_days` rows, `B >= 200`, default `400`): `draw_id`, `reference_date` (`YYYY-MM-DD`), `count` (blanking-adjusted, `>= 0`, sorted by `draw_id, reference_date`).
5. **`nowcast_benchmarks.csv`** (2 cutoffs × 5 models): `eval_cutoff`, `window_days`, `model`, `model_type` (`Primary`, `Nowcast benchmark`, `Naive baseline`), `wis`, `rel_wis_vs_raw_onset`, `crps`, `mae`, `mae_skill_vs_raw_onset`, `rmse`, `mape_pct`, `smape_pct`, `rmsle`, `bias_pct`, `cov50_pct`, `cov80_pct`, `cov95_pct`, `sharpness_rel95`, `obs_total`, `pred_total`.
6. **`regional_nowcast.csv`** (when `n_regions > 1`, sorted desc by `nowcast_7d_est`): `region`, `median_delay_days`, `raw_7d_onset`, `nowcast_7d_est`, `prev_7d_onset_adj`, `growth_7d_pct`.
7. **`sensitivity_and_scenarios.csv`**: `group`, `scenario`, `nowcast_7d_med`, `nowcast_7d_lo95`, `nowcast_7d_hi95`, `notes`.
8. **`modeling_choices.csv`** (`>= 5` rows, including parsimony/tier rationale): `choice_id`, `category`, `decision`, `rationale`, `alternatives_considered`, `evidence_type`, `sensitivity_tested`.
9. **`modeling_assumptions.csv`** (unified 12-column register, `>= 8` rows; flag pending lab positivity and MCAR date blanking as `Requires-Human-Review`) + `<output_dir>/modeling_assumptions.md`: `assumption_id`, `domain`, `origin`, `assumption`, `value_or_spec`, `basis`, `alternatives_considered`, `handling`, `sensitivity_or_check`, `impact_if_violated`, `reviewer_check`, `status`.
10. **`run_metadata.csv`** (1 row): `input_file`, `cutoff_date`, `finalized_date`, `max_delay_days`, `model_tier`, `raw_rows`, `merged_rows`, `dedup_rows`, `confirmed`, `suspected`, `n_neg_delay`, `pct_beyond_dmax`, `p_blank_onset_pct`, `p_blank_rep_pct`, `f_blank`, `p_pos_recent_pct`, `median_delay_days`, `p95_delay_days`, `gam_converged`, `gam_theta`, `n_draws_exported`, `raw_7d_total`, `nb_gam_7d_total`, `chain_ladder_7d_total`, `cross_framework_diff_pct`, `alerts_spearman`, `retro_wis`, `retro_rel_wis_raw`, `retro_crps`, `retro_mae`, `retro_cov95`, `runtime_sec`.
11. **`<output_dir>/verification_summary.csv`**: `id`, `criterion`, `status` (`PASS`/`FAIL`/`SKIP`), `detail`.

---

## 3. Plot Specifications (`<output_dir>/figures/`, 300 DPI PNG, each `> 40 KB`)

1. **`fig1_nowcast_epi_curve_and_completeness.png`** (`10 × 8.2 in`, 2×1, heights 0.60 / 0.40):
   - Panel A: Shaded incomplete window `[T_cutoff - D_max + 1, T_cutoff]`, raw onset bars, NB-GAM 95% & 50% ribbons + median, dashed Chain-Ladder median, optional excess validated alerts points.
   - Panel B: Daily `pct_reported_complete` (`0..102%`) with 90% dotted threshold and shaded incomplete window.
2. **`fig2_reporting_delay_triangle_and_drift.png`** (`10 × 8.0 in`, 2×1, heights 0.45 / 0.55):
   - Panel A: Delay PMF curves (`emp_pmf`, `gam_pmf`, `recent_21d_pmf`).
   - Panel B: Reporting-triangle heatmap over last 25 onset days (`>= T_cutoff - 24`) × `delay = 0..D_max`, coloured by `log1p(count)` for observed cells and distinct light-pink shading for unobserved future cells.
3. **`fig3_retrospective_validation_and_zones.png`** (`10.5 × 8.4 in`):
   - Panel A: Retrospective validation as-of `T_cutoff - 14` (raw onset bars, NB-GAM 95% PI + median, dashed Chain-Ladder, eventual matured truth points).
   - Panel B: Horizontal WIS comparison bar chart across all 5 models at `T_cutoff - 14`.
   - Panel C (when `n_regions > 1`, bottom full-width row): Top 10 regions dodged horizontal bars comparing `raw_7d_onset` vs `nowcast_7d_est`.
