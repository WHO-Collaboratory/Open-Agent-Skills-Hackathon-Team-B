---
name: forecasting
description: >-
  Language-agnostic, spec-driven single source of truth for calibrated multi-week outbreak
  forecasting and conditional scenario projections from processed surveillance data in any
  tabular or container format. Adapts model tier to data capabilities and task scope (Tier
  0 Renewal -> Tier 1A Spatial -> Tier 1B Dynamic-Age -> Tier 2 Modular WxA SEIRV),
  separates 1-14d operational forecasts from 15-28d conditional scenarios, validates
  historical bed occupancy, and consumes optional upstream handoffs from nowcasting,
  rt-estimation, severity-estimation, and intervention-effectiveness without duplicating
  them, implemented in the user's chosen language. Use when asked to forecast an outbreak,
  project future cases, hospitalisations, bed demand or deaths, or evaluate surge capacity.
  Do not use for standalone Rt (use rt-estimation), nowcasting (use nowcasting), severity
  (use severity-estimation), or causal VE (use intervention-effectiveness).
license: MIT
---

# Outbreak Forecasting & Scenario Projection (`forecasting`)

**Single Source of Truth:** Generates calibrated, parsimony-adaptive outbreak forecasts and conditional multi-week scenario projections in **any tabular or container format**, while strictly respecting single-source boundaries across Domain 3. **This skill ships zero language-locked scripts** — you generate, run, and verify the forecasting pipeline in the user's chosen language from the bundled specifications:
- **Horizon discipline:** Days **1–14** are primary **operational forecasts**; Days **15–28+** are strictly framed as **conditional scenario projections** (`forecast_regime` column in `outputs/daily_city_forecast.csv`), never unconditional point extrapolations.
- **Zero duplication of upstream skills:** Consumes optional handoffs from **`nowcasting`** (`daily_nowcast.csv`), **`rt-estimation`** (`rt_posterior.csv`), **`severity-estimation`** (`severity_handoff.json` / `severity_by_age.csv`), and **`intervention-effectiveness`** (`intervention_handoff.json` / `ve_estimates.csv`). Never embeds inline Cori/EpiNow2 Rt estimators or causal TND VE; internal mechanistic NGM / renewal $R_t$ is kept strictly as a model diagnostic.
- **Policy-ready communication:** Reports open with a **`<2-minute Executive Decision Brief`** cleanly separating *"what the data show"* from *"actions to consider"*, and validate modeled historical hospital admissions/beds before projecting surge capacity.

## Session Setup & Workflow Selection (First-Invocation Intake)

Before writing or running any forecasting code:
1. **Check for an active session profile**: Inspect conversation context and `outputs/00_modeling_session.json`. If active (`"persist_for_session": true`), display a 1-line summary (language, compute, time budget, implementation style), allow per-skill overrides, and skip re-asking. Pre-fill any answers already stated in the prompt.
2. **If unset, ask these 5 questions in one concise exchange** (check locally installed runtimes read-only if helpful; never install anything without consent):
   - **Language**: Which programming language should scripts be written in? (e.g., Python, R, Julia, Stan/CmdStan, or other — never force a default.)
   - **Compute available**: `laptop` (<=4 cores / <=16 GB RAM), `workstation` (8–32 cores), `hpc` (cluster), or `gpu`?
   - **Time budget**: `rapid` (<15 min), `standard` (15–60 min), or `deep` (>1 hr / publication-grade)?
   - **Implementation style**: `from_scratch` (minimal/standard libraries), `existing_packages` (established packages in your language), or `hybrid`?
   - **Session persistence**: Save these choices to `outputs/00_modeling_session.json` for this session/project so all subsequent modelling skills inherit them automatically?
3. **Recommend a tailored forecasting workflow & confirm**:
   - `rapid` / `laptop` or `from_scratch`: Capability-adaptive Tier 0/1A/1B Laplace or Tier 2 MAP + Student-$t_7$ SNIS (`B = 500`, RW-MH fallback if $\text{ESS} < 250$), zero-leakage 14d/7d hindcasts vs naive baselines, full sensitivity & policy grid.
   - `standard` / `deep` + `existing_packages`/`hybrid`: R (`odin2` + `monty`, `cmdstanr`), Python (`jax`/`numpyro`, `pymc`, `scipy`), Julia (`DifferentialEquations.jl`, `Turing.jl`, `epiaware-packages`) with multi-chain HMC/NUTS ($\hat{R} < 1.01$, $\text{ESS} \ge 400$).
4. **Persist & implement**: Write `outputs/00_modeling_session.json` (`schema_version`, `language`, `compute`, `cpu_cores`, `time_budget`, `implementation_style`, `preferred_packages`, `persist_for_session`, `confirmed_on`, `overrides`) if opted in. Generate relative-path, seeded analysis and `F1–F12` verification scripts under `scripts/forecasting/` (never inside `.agents/skills/`).

## Inputs & Upstream Handoffs
- **Format-agnostic surveillance data**: Any `.csv`, `.tsv`, `.parquet`, `.feather`, `.json`, `.xlsx`/`.xls`, `.sqlite`, `.duckdb`, `.rds`, `.dta`/`.sav`, `.zip`, or mixed-format directory containing `linelist` and/or `alerts` (+ optional `vaccinations`, `contacts`, `serosurvey`, `facilities`, `population`, `mobility`) per [references/data-ingestion-spec.md](references/data-ingestion-spec.md).
- **Parsimony & horizon controls**: `scope` (`auto|aggregate|spatial|clinical|policy`), `model_tier` (`auto|tier0|tier1a|tier1b|tier2`), `horizon` (default `28` days; Days 1–14 operational, Days 15+ conditional).
- **Optional upstream handoffs & assay parameters**:
  - `rt_posterior.csv` from **`rt-estimation`** (visual cross-check in `fig1` and `rt_comparison.csv`).
  - `daily_nowcast.csv` from **`nowcasting`**.
  - `severity_handoff.json` / `severity_by_age.csv` from **`severity-estimation`**.
  - `intervention_handoff.json` / `ve_estimates.csv` from **`intervention-effectiveness`** (or neutral standalone VE prior `ve_prior_mean = 0.35, ve_prior_se = 0.50, ve_lag_days = 14`).
  - Explicit `sero_se` and `sero_sp` in `(0, 1]` for serosurvey Rogan–Gladen context (zero invented defaults!).

## Spec-Driven Execution Workflow
1. Complete **Session Setup** and confirm the workflow and model tier.
2. Read [references/data-ingestion-spec.md](references/data-ingestion-spec.md), [references/implementation_blueprint.md](references/implementation_blueprint.md), [references/verification-gates.md](references/verification-gates.md), and [assets/report_template.md](assets/report_template.md).
3. Write modular, relative-path, seeded forecasting and `F1–F12` verification scripts in the user's chosen language into the project workspace.
4. Run the forecasting script to emit all tier-appropriate CSVs, 300-DPI PNGs, `modeling_assumptions.md`, and `forecast_report_<cutoff>.md`.
5. Run the `F1–F12` verification script (fixing script bugs until `0 FAIL`), and optionally run **`forecast-evaluation`** (for full multi-vintage Energy/Variogram/Czado PIT scoring), **`modeling-audit`** (`M1–M12`), and **`human-review-report`** (`HUMAN_REVIEW.md`).

## Outputs
- `outputs/daily_city_forecast.csv` (with `forecast_regime` separating 1–14d operational vs 15+d conditional), `outputs/weekly_city_forecast.csv`, `outputs/parameter_estimates.csv`, `outputs/sensitivity_and_scenarios.csv`, `outputs/forecast_benchmarks.csv`, `outputs/rt_comparison.csv`, `outputs/data_capabilities.csv`, `outputs/modeling_choices.csv`, `outputs/modeling_assumptions.csv`, `outputs/run_metadata.csv` (plus `health_zone_forecast.csv`, `ward_forecast.csv`, `age_group_forecast.csv` when tier/data support them).
- `figures/` (300 DPI PNG): `fig1_city_forecast_cases_rt.png`, `fig4_diagnostics_backtest_sensitivity.png` (plus `fig2_clinical_burden_beds_deaths.png`, `fig3_health_zones_and_wards.png` in Tier 2).
- `forecast_report_<cutoff>.md`, `modeling_assumptions.md`, `verification_summary.csv`.

## Success Criteria (12 Capability- & Tier-Adaptive Gates: `F1–F12`)
Full exact thresholds in [references/verification-gates.md](references/verification-gates.md): (F1) Data integrity & deduplication; (F2) Empirical parameter estimation / upstream handoffs; (F3) No reporting-delay decline fallacy & cut-off upfront; (F4) Posterior convergence (`map_converged == 0`, `ess >= 150` in Tier 2) & historical calibration; (F5) Internal $R_t$ trajectory + `forecast_regime` separation + optional upstream `rt-estimation` overlay; (F6) Zero-leakage 14d & 7d hindcast with finite WIS/CRPS/RMSLE & `95% PI >= 70%`; (F7) Benchmark & sensitivity completeness ($\rho$, $T_g$, policy scenarios); (F8) Clinical burden & required caveats; (F9) Valid PNG figures; (F10) Zero PII leakage; (F11) Primary forecast strictly beats all naive baselines on 14d WIS & MAE; (F12) Spatial skill beats naive population-uniform allocation when spatial tier runs.

## Assumptions Checklist
Every run MUST emit `outputs/modeling_assumptions.csv` and `modeling_assumptions.md` using the unified 12-column register (`assumption_id, domain, origin, assumption, value_or_spec, basis, alternatives_considered, handling, sensitivity_or_check, impact_if_violated, reviewer_check, status`) and verify every item below:
- [ ] **Parsimony & capability honesty (`origin: Data-dictated`)**: Model tier (`Tier 0 / 1A / 1B / 2`) matches observed dimensions and `scope`; zero fabricated regions, age groups, mobility, or vaccination (`handling: Sensitivity`).
- [ ] **Horizon framing (`origin: Analyst choice`)**: Days 1–14 clearly separated as operational forecasts and Days 15+ as conditional scenarios assuming no new NPIs (`handling: Scenario`).
- [ ] **Zero-leakage hindcasts (`origin: Analyst choice`)**: Hindcasts start from neutral `par_init` (never warm-started from full-data MAP), slice covariates/vaccination strictly `<= cutoff_date`, and use neutral VE priors (`handling: Sensitivity`).
- [ ] **Upstream handoffs & zero duplication (`origin: Literature/External`)**: Standalone $R_t$, nowcast, clinical severity, and causal VE consumed from upstream handoff files (or explicitly tagged `Fallback` / `Prior` when omitted) (`handling: Propagate`).
- [ ] **Ascertainment $\rho$ dominance (`origin: Literature/External`)**: Peak height & total infection sensitivity swept across $\rho \in [20\%, 55\%]$; zero invented serosurvey assay Se/Sp (`handling: Scenario`).
- [ ] **Generation time & numerical discretization (`origin: Data-dictated`)**: `dt = 0.25d` Erlang-2 discretization verified against empirical SI/GT; short/long $T_g$ sensitivity run (`handling: Sensitivity`).
- [ ] **Hospital bed validation & discharge proxy (`origin: Analyst choice`)**: Historical admissions/bed convolution validated (`hist_bed_obs_vs_mod_ratio`); `date_outcome` discharge proxy flagged `Requires-Human-Review` (`handling: Limitation`).
- [ ] **Naive baseline & spatial skill (`origin: Data-dictated`)**: Primary model strictly beats Persistence, Log-Linear, Raw-Onset Delay Trap, and population-uniform ward baselines (`handling: Sensitivity`).

## Limitations and Human Review
- City-wide infection ascertainment ($\rho$) dominates peak-height uncertainty; projections assume no new NPIs or abrupt behavioral shifts beyond cut-off.
- Modeled bed occupancy uses clinical `date_outcome` as a discharge proxy and must be checked against live facility bed returns before surge directives.
- A person must review `modeling_assumptions.md`, the Executive Decision Brief, small-population wards (`< 10,000`), and backtest bias before policy release.
