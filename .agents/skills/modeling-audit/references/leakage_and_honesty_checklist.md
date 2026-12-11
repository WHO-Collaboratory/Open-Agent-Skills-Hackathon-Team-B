# Modeling Integrity, Anti-Leakage & Honesty Checklist

Reference guide for auditing epidemiological and statistical modeling workflows against the 6 most common scientific integrity failures.

---

## 1. Temporal / Future-Data Leakage in Backtests & Hindcasts

| Leakage Pattern | Why It Cheats | Clean Zero-Leakage Pattern |
|---|---|---|
| Warm-starting hindcast optimizer from full-data MAP (e.g., R `optim(par_map, ...)`, Python `minimize(..., x0=par_map)`, Julia `optimize(..., par_map)`) | Gives the hindcast optimizer the future answer's basin of attraction | Start hindcast optimization from neutral `par_init` |
| Passing full-horizon future covariates/vaccinations (`v_eff_base` past `T_hc`) into hindcast | Peeks at actual future vaccine deliveries between `T_hc + 1` and `T_cutoff` | Slice `vacc[date <= cutoff_date]` and project future supply strictly from pre-`T_hc` average |
| Computing `inv_rate_w`, `base_w`, or `ve_prior` across all dates up to `T_cutoff` | Leaks future surveillance rates and future vaccine-effectiveness data into earlier hindcasts | Slice `alerts[date <= cutoff_date]`, baseline rows `<= min(14, T_hc)`, and `linelist[date_reporting <= cutoff_date]` inside the hindcast function |
| Including `age_idx` dates past `T_hc` | Trains age susceptibility on held-out observations | Enforce `age_idx <= T_hc` strictly |

---

## 2. Hardcoded / Magic-Number Cheating

- Scripts must **never** hardcode location names, pathogen names, cut-off dates, or known answers.
- Index region, referral facility, date range, age bands, and initial seeds must be inferred dynamically from the input data.
- **Perturbation test**: if scaling input cases by `0.5×` or truncating the final week does not change model outputs appropriately, the pipeline is hardcoded or disconnected from data.

---

## 3. Calibration Honesty & Anti-Gaming

- **Coverage gaming**: Achieving `95% PI coverage = 100%` by emitting intervals 10× wider than the median (`sharpness_rel95 > 2.5`) is uninformative. Always check **WIS**, **CRPS**, and **sharpness** alongside coverage.
- **Overconfidence**: Zero-width or unrealistically narrow CIs (ignoring delay-parameter or ascertainment uncertainty) fail calibration. Propagate joint parameter + observation uncertainty.

---

## 4. Parsimony & Complexity Honesty

- **Start simple**: Always evaluate a parsimonious baseline (e.g., single-region Renewal model + Cori $R_t$; linear-age GLM; naive persistence & log-linear baselines) before justifying a high-dimensional mechanistic or spline model.
- **Disclose trade-offs honestly**: If a simpler Renewal model matches or beats a complex spatial-age SEIRV on a short horizon (e.g., 7-day city-wide totals), **disclose that openly** in `modeling_choices.csv` and the report, explaining clearly why the complex model is still retained (e.g., 14-day calibration, 30-ward spatial skill, age-stratified admissions/deaths, and vaccination policy scenarios) — or switch to the simpler model if spatial/policy outputs are not needed!

---

## 5. Data-Availability Honesty

- Never fabricate age structure, spatial mobility, or vaccination schedules when those columns/tables do not exist in the input data.
- Always emit `outputs/data_capabilities.csv` declaring what was actually present (`n_regions`, `has_age`, `has_mobility`, `has_vacc`, `has_hospital`, etc.), and mark checks for genuinely absent dimensions as `SKIP [N/A]` rather than hiding failures or forcing fake inputs.

---

## 6. Prose-to-Artifact Traceability & Privacy

- Every headline figure quoted in a markdown report must trace directly to a generated CSV (zero hallucinated numbers or unresolved `{{...}}` / `TODO` placeholders).
- Zero personal identifiers (`case_name`, `contact_name`, `named_by`, `from`, `to`, `id`) may appear in any CSV, figure, log, or report.
