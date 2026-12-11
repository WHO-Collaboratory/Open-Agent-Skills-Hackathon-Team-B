# Multi-Language Automated 12-Gate Integrity Audit Specification (`modeling-audit`)

Implement this lightweight, zero-external-dependency 12-gate auditor in the user's chosen session language (Python stdlib `csv`/`re`/`pathlib`/`json`, base R, Julia stdlib, or Node.js). The auditor writes `<output_dir>/modeling_audit_summary.csv` (`gate,dimension,status,detail`) and exits `0` iff `0 FAIL` (`SKIP` is non-failing).

---

## 1. Task Auto-Detection (`task = auto | nowcast | rt | severity | intervention | forecast | generic`)

Inspect `<outputs_dir>` (`<output_dir>/outputs` if present, else `<output_dir>`) in exact priority order:
1. `nowcast_benchmarks.csv` or `daily_nowcast.csv` -> `nowcast`
2. `forecast_benchmarks.csv` or `daily_city_forecast.csv` -> `forecast`
3. `severity_benchmarks.csv` or `severity_pyramid_summary.csv` -> `severity`
4. `rt_posterior.csv` or `rt_estimates.csv` -> `rt`
5. `intervention_handoff.json`, `ve_estimates.csv`, or `method_selection.md` -> `intervention`
6. Otherwise -> `generic`

---

## 2. Exact 12 Integrity Gates (`M1–M12`)

### M1: Data Capability & Scope Honesty
- Require `outputs/data_capabilities.csv` with columns `{n_regions, has_age, model_tier_selected}`.
- FAIL if:
  - `n_regions <= 1` AND `model_tier_selected` matches `spatial|metapopulation` (case-insensitive) [fabricated spatial];
  - `has_age == FALSE` AND `model_tier_selected` matches `age[-_ ]structured|spatial-age` [fabricated age];
  - `task_scope == "aggregate"` AND `model_tier_selected` does not start with `Tier 0`.

### M2: Explicit Modeling Choices & Persistent Assumptions Register
- `outputs/modeling_choices.csv`: `>= 5` rows, columns `{choice_id, category, decision, rationale, alternatives_considered, evidence_type, sensitivity_tested}`, and at least one row matching `parsimon|tier|complexity|method` across `{category, decision, evidence_type}`.
- `outputs/modeling_assumptions.csv`: `>= 6` rows (`rt`, `intervention`) or `>= 8` rows (all other tasks), containing the 9 base columns (`assumption_id, domain, assumption, value_or_spec, basis, sensitivity_or_check, impact_if_violated, reviewer_check, status`) and reporting whether the 3 unified 12-column fields (`origin, alternatives_considered, handling`) are present.
- `<output_dir>/modeling_assumptions.md`: exists and `size > 200 B`.

### M3: Anti-Data-Leakage (Multi-Language Static Code Audit)
- `SKIP` if no analysis scripts supplied.
- Inspect hindcast/backtest/nowcast-asof function blocks across **R, Python, Julia, and Stan** scripts:
  - **Hindcast block** (e.g., `run_hindcast`, `hindcast`, `backtest`):
    - FAIL if warm-starting optimizer from full-data MAP/posterior (`optim(par_map`, `minimize(..., x0=par_map`, `optimize(..., par_map`, `init=par_map`).
    - FAIL if passing un-sliced full-horizon covariates/vaccinations (e.g., `v_eff_mat = v_eff_base` without `cutoff_date` / `T_hc` slicing).
    - FAIL if missing explicit `cutoff_date` / `T_hc` slicing inside the hindcast block.
  - **Nowcast backtest block** (e.g., `fit_nowcast_asof`, `nowcast_asof`):
    - FAIL if missing strict reporting-date censoring (`date_reporting <= T_asof`, `report_date <= cutoff`, or equivalent).
- `SKIP` if no hindcast/backtest block is present in the supplied scripts.

### M4: Anti-Cheating (Multi-Language Hardcoding & Path Audit)
- `SKIP` if no analysis scripts supplied.
- Scan every supplied script (case-insensitive) for:
  - Configurable forbidden scenario/location/pathogen terms (default outbreak test terms if none supplied).
  - Hardcoded absolute paths: `/Users/`, `/home/`, `[A-Z]:\\`.
  - Working-directory mutators across languages: `setwd(`, `os.chdir(`, `cd(`.
  - Hardcoded fixed cutoff dates embedded as magic constants.

### M5: Optimization & Estimation Integrity
- Require `outputs/run_metadata.csv`:
  - `forecast`: Tier 0/1A/1B -> `map_converged == 0`; Tier 2 -> `map_converged == 0` AND `ess >= 150` (note: MCMC runs enforce `ESS >= 400` and `R-hat < 1.01` in `human-review-report`).
  - `nowcast`: `gam_converged == TRUE` AND finite `gam_theta > 0`.
  - `severity`: finite `cfr_primary_pct` AND (`!has_age` OR (`gam_cfr_converged == TRUE` AND (`!has_hospital` OR `gam_chr_converged == TRUE`))).
  - `rt`: finite `latest_rt_med > 0` AND (`gp_converged` missing/NA OR `gp_converged == 0`).
  - `intervention`: `outputs/intervention_handoff.json` exists & `size > 30 B`.
  - `generic`: `run_metadata.csv` present.

### M6: Out-of-Sample Validation & Single-Source Handoff Integrity
- `forecast`: 14d Primary row in `forecast_benchmarks.csv` has finite `{wis, crps, rmsle, cov50_pct, cov80_pct, cov95_pct}`; `daily_city_forecast.csv` has `>= 7` Forecast rows with positive finite `rt_med` and `"Operational Forecast"` in `forecast_regime`.
- `nowcast`: Primary row in `nowcast_benchmarks.csv` has finite `{wis, crps, mae, cov95_pct}`; `outputs/nowcast_draws.csv` exists & `> 500 B`; `cross_framework_diff_pct <= 25`.
- `severity`: `|primary_CFR - AJ_IPW_CFR| <= 1.0` pp in `severity_pyramid_summary.csv` AND `outputs/severity_handoff.json` exists.
- `rt`: `rt_posterior.csv` has `>= 7` valid positive rows with monotonic 9-quantile grid `rt_q01 <= ... <= rt_q99` (`tol = 1e-6`).
- `intervention`: `method_selection.md` and `outputs/intervention_handoff.json` exist.
- `generic`: `SKIP`.

### M7: Calibration Honesty (Anti-Gaming)
- `forecast` (14d Primary) / `nowcast` (Primary): `cov95_pct >= 70`, `cov95_pct >= cov50_pct`, and `sharpness_rel95` in `(0.05, 2.5]`.
- `severity` (Primary CFR): `0.05 < (hi95_pct - lo95_pct) < 15.0` pp.
- Other tasks: `SKIP`.

### M8: Genuine Skill Over Naive Baselines
- `forecast` (14d): Primary + `>= 2` Naive baselines; Primary strictly beats all naive baselines on both `wis` and `mae`.
- `nowcast` (first `eval_cutoff`): Primary strictly beats both Naive Raw Onset and Naive Flat Persistence on `wis` and `mae`.
- `severity`: `severity_benchmarks.csv` shows `calibrated_est > naive_baseline` for `CFR vs Naive All`, `CFR vs Naive Resolved`, and `Onset->Death Delay vs Naive`.
- Other tasks: `SKIP`.

### M9: Parsimony & Complexity Honesty
- Require parsimony/tier choice logged in `modeling_choices.csv`.
- `forecast` Tier 2: Renewal benchmark evaluated; if Renewal beats Primary on WIS at any horizon, require `"renewal"` disclosed in `modeling_choices.csv` or report.
- `nowcast`: Chain-Ladder benchmark present in `nowcast_benchmarks.csv`.
- `severity`: Linear-Age GLM benchmark present when `has_age == TRUE`.

### M10: Sensitivity & Uncertainty Transparency
- Require `>= 3` rows in `sensitivity_and_scenarios.csv`, `ifr_ihr_sensitivity.csv`, or `sensitivity_analyses.csv`; OR (`intervention` and `uncertainty.md > 200 B`); OR (`rt` and `rt_draws.csv` exists).

### M11: Prose-to-Artifact Traceability
- `SKIP` if no report supplied.
- Require: zero `{{...}}`/`TODO`/`TBD` placeholders; matches `limitation|caveat|human review|uncertaint` (ci); at least 2 headline metrics from `run_metadata.csv` appear verbatim in the report (for `forecast`, `nowcast`, `severity`).

### M12: Multi-Language Reproducibility & Zero PII Leakage
- **Seed check** (when scripts supplied): at least one script contains a reproducible seed call matching `set\.seed\s*\(|random\.seed\s*\(|np\.random\.seed\s*\(|default_rng\s*\(|Random\.seed!\s*\(|MersenneTwister\s*\(|seed\s*=|--seed`.
- **PII header scan**: scan all `.csv` files in `<outputs_dir>` against forbidden PII columns `{case_name, contact_name, named_by, from, to, id, patient_name, full_name}` and scan `modeling_assumptions.md` for `\b(case_name|contact_name|named_by|patient_name)\b`. Require `0` hits.
