# Verification Gates (`I1–I10`), Output Schemas & Language Ecosystem (`intervention-effectiveness`)

Implement a standalone verification script in the user's chosen language that validates all outputs against the 10 objective gates below, writes `<output_dir>/verification_summary.csv` (`id,criterion,status,detail`), and exits `0` iff `0 FAIL` (`SKIP` is non-failing for inactive tracks).

Auto-detect active track (`vaccine | npi | both`): `both` if both `ve_estimates.csv` and `npi_effects.csv` exist, `npi` if only `npi_effects.csv` exists, else `vaccine`.

---

## 1. Exact 10 Pass/Fail Gates (`I1–I10`)

| Gate | Criterion | Exact PASS Condition | SKIP Condition |
|---|---|---|---|
| **I1** | Governance & handoff artifacts present | All 10 files exist & `size > 10 B`: `method_selection.md`, `decision_log.md`, `uncertainty.md`, `questions_for_review.md`, `summary_for_decision_makers.md`, `modeling_assumptions.md`, `outputs/modeling_assumptions.csv`, `outputs/data_capabilities.csv`, `outputs/modeling_choices.csv`, `outputs/intervention_handoff.json`. | None |
| **I2** | Zero PII leakage | Zero CSV header hits in `{case_name, contact_name, named_by, from, to, id, patient_name, full_name}` across all `.csv` files in `<output_dir>` and `<output_dir>/outputs/`; zero matches of `\b(case_name|contact_name|named_by|patient_name)\b` in any `.md` file. | None |
| **I3** | 12-column assumptions register | `outputs/modeling_assumptions.csv` has `>= 6` rows and all 12 required columns (`assumption_id, domain, origin, assumption, value_or_spec, basis, alternatives_considered, handling, sensitivity_or_check, impact_if_violated, reviewer_check, status`). | None |
| **I4** | Track A VE & days 0–6 negative control | `ve_estimates.csv` exists with `>= 1` row and CI columns (`{ve, lo95, hi95}` or `{ve_pct, lo95_pct, hi95_pct}`); governance MDs (`method_selection.md`, `uncertainty.md`, `decision_log.md`) document the days 0–6 negative-control check (`0.?6|negative[- ]control|days 0`). | Track B (`npi`) only |
| **I5** | Track A `M1b` vs `M5` & Mantel–Haenszel check | Governance MDs document exact Mantel–Haenszel cross-check (`Mantel[- ]Haenszel|\bMH\b`) and/or the strict separation between overall Hospitalized TND (`M1b`) and conditional severity *given illness* (`M5`). | Track B (`npi`) only |
| **I6** | Track B NPI confounding & `rt_draws.csv` | `npi_effects.csv` exists AND governance MDs document pre-trend/concurrent co-intervention/ascertainment checks AND `rt_draws`/`rt-estimation` posterior draw propagation. | Track A (`vaccine`) only |
| **I7** | Single-source `rt-estimation` delegation | `decision_log.md` / `method_selection.md` explicitly reference upstream `rt-estimation` (`rt_posterior`/`rt_draws`) or document non-eligibility (zero inline Cori/EpiNow2 recomputation). | None |
| **I8** | Valid `intervention_handoff.json` | `outputs/intervention_handoff.json` (`size > 30 B`) is valid JSON containing `"skill": "intervention-effectiveness"` and `"primary_estimate"`. | None |
| **I9** | Clean decision-maker summary | `summary_for_decision_makers.md` has `> 200` chars, zero `{{...}}`/`TODO`/`TBD` placeholders, and explicitly separates individual protection from `"transmission"` impact. | None |
| **I10** | Zero invented serosurvey Se/Sp defaults | Governance MDs contain zero unverified invented assay Se/Sp defaults (e.g., no `"assumed Se = 0.873"` or `"invented Se"`). | None |

---

## 2. Exact Output Schemas

- **`outputs/intervention_handoff.json`** (consumed by `forecasting`):
  ```json
  {
    "skill": "intervention-effectiveness",
    "track": "vaccine | npi | both",
    "primary_estimate": {
      "method": "M1_TND",
      "endpoint": "symptomatic_illness",
      "effect_pct": 0.0,
      "lo95_pct": 0.0,
      "hi95_pct": 0.0,
      "log_or": 0.0,
      "log_or_se": 0.0,
      "lag_days": 14,
      "provisional": false
    },
    "bias_flags": []
  }
  ```
- **Track A CSVs**:
  - `ve_estimates.csv`: `method, endpoint, n_protected, n_unvaccinated, ve_pct, lo95_pct, hi95_pct, log_or, log_or_se, adjustment, status_flag, notes`
  - `ve_by_time_since_vaccination.csv`: `window_days, n_cases, n_controls, ve_pct, lo95_pct, hi95_pct, role` (marking `0-6` as `negative_control`)
  - `ve_by_age.csv`: `age_group, n_cases, n_controls, ve_pct, lo95_pct, hi95_pct`
  - `cases_averted.csv`: `method, obs_protected_cases, ve_pct, direct_cases_averted, lo95, hi95, indirect_note`
  - `coverage_by_area.csv`: `area, population, doses_or_vaccinated, coverage_pct, tn_control_vacc_pct`
- **Track B CSV**:
  - `npi_effects.csv`: `method, intervention_or_bundle, start_date, lag_days, rel_rt_reduction_pct, lo95_pct, hi95_pct, pretrend_p, evalue_est, evalue_ci, provisional, notes`
- **Governance & audit CSVs**: `outputs/data_capabilities.csv`, `outputs/modeling_choices.csv`, `outputs/modeling_assumptions.csv` (12-col), `outputs/run_metadata.csv`, `verification_summary.csv`.

---

## 3. Cross-Language Implementation & Package Ecosystem Map

| Language | `from_scratch` (minimal deps) | `existing_packages` / `hybrid` |
|---|---|---|
| **Python** | `numpy` + `scipy.optimize` (IRLS logistic/Poisson GLM, exact Mantel–Haenszel, Newey–West ITS across `rt_draws.csv`, E-value) | `statsmodels` (GLM, HAC/Newey–West, `StratifiedTable` MH), `scipy`, `linearmodels` (TWFE/DiD) |
| **R** | Base R (`glm`, `mantelhaen.test` / exact MH, ITS on `rt_draws.csv`) | `stats`, `sandwich`, `lmtest`, `fixest` (high-dim FE), `did` (Callaway–Sant'Anna) |
| **Julia** | `Optim.jl` + `LinearAlgebra` + `Distributions.jl` | `GLM.jl`, `FixedEffectModels.jl`, `CovarianceMatrices.jl` |

*Numerical trap*: For stratified TND with large matched strata (`area × week`), use unconditional logistic GLM with fixed effects + exact Mantel–Haenszel cross-check rather than exact conditional logistic regression (`clogit(method="exact")`), which hangs on large strata.
