---
name: forecasting
description: >-
  Single source of truth for calibrated multi-week outbreak forecasting and conditional
  scenario projections from processed surveillance data in any tabular or container format
  (CSV, TSV, Parquet, Feather, JSON, Excel, SQLite, DuckDB, RDS, Stata/SPSS, ZIP, or
  mixed-format folders). Adapts model tier to data capabilities and task scope (Tier 0
  Renewal -> Tier 1A Spatial -> Tier 1B Dynamic-Age -> Tier 2 Modular WxA SEIRV), separates
  1-14d operational forecasts from 15-28d conditional scenarios, validates historical bed
  occupancy, and consumes optional upstream handoffs from nowcasting, rt-estimation,
  severity-estimation, and intervention-effectiveness without duplicating them. Use when
  asked to forecast an outbreak, project future cases, hospitalisations, bed demand or
  deaths, or evaluate surge capacity. Do not use for standalone Rt (use rt-estimation),
  nowcasting (use nowcasting), severity (use severity-estimation), or causal VE (use
  intervention-effectiveness).
---

# Outbreak Forecasting & Scenario Projection (`forecasting`)

**Single Source of Truth:** Generates calibrated, parsimony-adaptive outbreak forecasts and conditional multi-week scenario projections in **any tabular or container format**, while strictly respecting single-source boundaries across Domain 3:
- **Horizon discipline:** Days **1–14** are primary **operational forecasts**; Days **15–28+** are strictly framed as **conditional scenario projections** (`forecast_regime` column in `outputs/daily_city_forecast.csv`), never unconditional point extrapolations.
- **Zero duplication of upstream skills:** Consumes optional handoffs from **`nowcasting`** (`--nowcast-file`), **`rt-estimation`** (`--rt-file`), **`severity-estimation`** (`--severity-file`), and **`intervention-effectiveness`** (`--ve-file`). Never embeds inline Cori/EpiNow2 Rt estimators or causal TND VE; internal mechanistic NGM / renewal $R_t$ is kept strictly as a model diagnostic.
- **Policy-ready communication:** Reports open with a **`<2-minute Executive Decision Brief`** cleanly separating *"what the data show"* from *"actions to consider"*, and validate modeled historical hospital admissions/beds before projecting surge capacity.

## Inputs & Upstream Handoff CLI Flags
- **Format-agnostic surveillance data** (`--input <file_or_dir>`, or per-table flags `--linelist`, `--alerts`, `--vaccinations`, `--contacts`, `--serosurvey`, `--facilities`, `--population`, `--mobility`).
- **Parsimony & horizon controls**:
  - `--scope auto|aggregate|spatial|clinical|policy` and `--model-tier auto|tier0|tier1a|tier1b|tier2` (selects the simplest justified tier: `Tier 0` Single-Region Renewal → `Tier 1A` Spatial-Only SEIR → `Tier 1B` Dynamic-Age SEIR → `Tier 2` Modular $W \times A$ SEIR(V)).
  - `--horizon <days>` (default `28`; Days 1–14 operational, Days 15+ conditional).
- **Optional upstream handoffs & assay parameters**:
  - `--rt-file <path>`: `rt_posterior.csv` or `rt_estimates.csv` from **`rt-estimation`** for visual cross-check in `fig1` and `rt_comparison.csv`.
  - `--nowcast-file <path>`: `daily_nowcast.csv` from **`nowcasting`**.
  - `--severity-file <path>`: `severity_by_age.csv` or `severity_handoff.json` from **`severity-estimation`**.
  - `--ve-file <path>`: `intervention_handoff.json` or `ve_estimates.csv` from **`intervention-effectiveness`** (or `--ve-prior-mean`, `--ve-prior-se`, `--ve-lag-days` for standalone sensitivity).
  - `--sero-se <0..1>` and `--sero-sp <0..1>`: Explicit assay accuracy for serosurvey Rogan–Gladen context (zero invented defaults!).

## Execution & Verification
See [references/implementation_blueprint.md](references/implementation_blueprint.md) and [assets/report_template.md](assets/report_template.md).

```bash
Rscript .agents/skills/forecasting/scripts/run_forecast.R \
  --input <file_or_dir> \
  --scope auto \
  [--rt-file outputs/rt/rt_posterior.csv] \
  [--nowcast-file outputs/nowcast/outputs/daily_nowcast.csv] \
  [--severity-file outputs/severity/outputs/severity_by_age.csv] \
  [--ve-file outputs/intervention_effectiveness/outputs/intervention_handoff.json] \
  --output-dir outputs/forecast

Rscript .agents/skills/forecasting/scripts/check_forecast.R \
  --input <file_or_dir> \
  --output-dir outputs/forecast \
  --report outputs/forecast/forecast_report_<cutoff>.md

# Optional meta-audit, full multivariate evaluation & human review
node .agents/skills/modeling-audit/scripts/audit_modeling.mjs \
  --task forecast \
  --output-dir outputs/forecast \
  --scripts .agents/skills/forecasting/scripts/run_forecast.R \
  --report outputs/forecast/forecast_report_<cutoff>.md
```
For full multi-vintage visual criticism and multivariate trajectory scoring (Energy Score, Variogram Score, `log1p` CRPS, Czado PIT), hand off hindcasts to **`forecast-evaluation`**.

## Outputs
- `outputs/daily_city_forecast.csv` (with `forecast_regime` separating 1–14d operational vs 15+d conditional), `outputs/weekly_city_forecast.csv`, `outputs/parameter_estimates.csv`, `outputs/sensitivity_and_scenarios.csv`, `outputs/forecast_benchmarks.csv`, `outputs/rt_comparison.csv`, `outputs/data_capabilities.csv`, `outputs/modeling_choices.csv`, `outputs/modeling_assumptions.csv`, `outputs/run_metadata.csv` (plus `health_zone_forecast.csv`, `ward_forecast.csv`, `age_group_forecast.csv` when tier/data support them).
- `figures/` (300 DPI PNG): `fig1_city_forecast_cases_rt.png`, `fig4_diagnostics_backtest_sensitivity.png` (plus `fig2_clinical_burden_beds_deaths.png`, `fig3_health_zones_and_wards.png` in Tier 2).
- `forecast_report_<cutoff>.md`, `modeling_assumptions.md`, `verification_summary.csv`.

## Success Criteria (12 Capability- & Tier-Adaptive Gates)
Verified by `scripts/check_forecast.R`: (1) Data integrity & deduplication; (2) Empirical parameter estimation / upstream handoffs; (3) No reporting-delay decline fallacy & cut-off upfront; (4) Posterior convergence (`MAP_conv == 0`, `ESS >= 150` in Tier 2) & historical calibration; (5) Internal $R_t$ trajectory + `forecast_regime` separation + optional upstream `rt-estimation` overlay; (6) Zero-leakage 14d & 7d hindcast with finite WIS/CRPS/RMSLE & `95% PI >= 70%`; (7) Benchmark & sensitivity completeness ($\rho$, $T_g$, policy scenarios); (8) Clinical burden & required caveats; (9) Valid PNG figures; (10) Zero PII leakage; (11) Primary forecast strictly beats all naive baselines on 14d WIS & MAE; (12) Spatial skill beats naive population-uniform allocation when spatial tier runs.

## Assumptions Checklist
Every run MUST emit `outputs/modeling_assumptions.csv` and `modeling_assumptions.md` using the unified 12-column register (`assumption_id, domain, origin, assumption, value_or_spec, basis, alternatives_considered, handling, sensitivity_or_check, impact_if_violated, reviewer_check, status`) and verify every item below:
- [ ] **Parsimony & capability honesty (`origin: Data-dictated`)**: Model tier (`Tier 0 / 1A / 1B / 2`) matches observed dimensions and `--scope`; zero fabricated regions, age groups, mobility, or vaccination (`handling: Sensitivity`).
- [ ] **Horizon framing (`origin: Analyst choice`)**: Days 1–14 clearly separated as operational forecasts and Days 15+ as conditional scenarios assuming no new NPIs (`handling: Scenario`).
- [ ] **Zero-leakage hindcasts (`origin: Analyst choice`)**: Hindcasts start from neutral `par_init` (never warm-started from full-data MAP), slice covariates/vaccination strictly `<= cutoff_date`, and use neutral VE priors (`handling: Sensitivity`).
- [ ] **Upstream handoffs & zero duplication (`origin: Literature/External`)**: Standalone $R_t$, nowcast, clinical severity, and causal VE consumed via `--rt-file`, `--nowcast-file`, `--severity-file`, `--ve-file` (or explicitly tagged `Fallback` / `Prior` when omitted) (`handling: Propagate`).
- [ ] **Ascertainment $\rho$ dominance (`origin: Literature/External`)**: Peak height & total infection sensitivity swept across $\rho \in [20\%, 55\%]$; zero invented serosurvey assay Se/Sp (`handling: Scenario`).
- [ ] **Generation time & numerical discretization (`origin: Data-dictated`)**: `dt = 0.25d` Erlang-2 discretization verified against empirical SI/GT; short/long $T_g$ sensitivity run (`handling: Sensitivity`).
- [ ] **Hospital bed validation & discharge proxy (`origin: Analyst choice`)**: Historical admissions/bed convolution validated (`hist_bed_obs_vs_mod_ratio`); `date_outcome` discharge proxy flagged `Requires-Human-Review` (`handling: Limitation`).
- [ ] **Naive baseline & spatial skill (`origin: Data-dictated`)**: Primary model strictly beats Persistence, Log-Linear, Raw-Onset Delay Trap, and population-uniform ward baselines (`handling: Sensitivity`).

## Limitations and Human Review
- City-wide infection ascertainment ($\rho$) dominates peak-height uncertainty; projections assume no new NPIs or abrupt behavioral shifts beyond cut-off.
- Modeled bed occupancy uses clinical `date_outcome` as a discharge proxy and must be checked against live facility bed returns before surge directives.
- A person must review `modeling_assumptions.md`, the Executive Decision Brief, small-population wards (`< 10,000`), and backtest bias before policy release.
