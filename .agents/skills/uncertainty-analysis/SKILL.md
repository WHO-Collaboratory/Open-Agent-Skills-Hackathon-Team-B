---
name: uncertainty-analysis
description: >-
  Language-agnostic, spec-driven handling of uncertainty for any quantitative analysis -
  descriptive statistics and proportions, regression and association (risk factors, vaccine
  effectiveness), survival and severity, transmission (Rt, growth), forecasts and
  projections, intervention and scenario models, decision and cost-effectiveness models,
  surveys. Builds an uncertainty register; propagates parameter-input, statistical-fitting
  and missing-data uncertainty jointly into every output (Monte Carlo, Latin hypercube,
  Iman-Conover correlations, posterior or bootstrap draws, Rubin/Barnard-Rubin pooling);
  and examines structural uncertainty with sensitivity, scenario, multi-model and
  quantitative bias analyses, implemented in the user's chosen language. Use with or after
  any analysis skill, when a result needs an uncertainty interval, when inputs come from
  the literature or a previous fit, or when asked for sensitivity analysis, scenarios,
  model comparison, bias analysis or "how sure are we".
license: MIT
---

# Uncertainty Analysis (`uncertainty-analysis`)

A result is only useful with an honest statement of how wrong it could be. This skill applies to any quantitative analysis; it sits above method skills (such as `rt-estimation` or `forecasting`) and is used after or alongside them. **This skill ships zero language-locked scripts** — all formulas, tolerances, and CSV schemas live in `references/` and are implemented in the user's chosen language.

Two core rules:
1. **Propagate** every uncertainty that can be quantified — parameter inputs, statistical fitting, missing data — jointly through to the outputs. Never plug in point estimates where a distribution is known.
2. **Explore** what cannot be put in one interval — model choice, analytic choices, untestable assumptions, confounding, misclassification — with sensitivity, scenario, multi-model, and bias analyses, and report whether the conclusion depends on them.

## Session Setup & Workflow Selection (First-Invocation Intake)

Before writing or running any uncertainty code:
1. **Check for an active session profile**: Inspect conversation context and `outputs/00_modeling_session.json`. If active (`"persist_for_session": true`), display a 1-line summary (language, compute, time budget, implementation style), allow per-skill overrides, and skip re-asking. Pre-fill any answers already stated in the prompt.
2. **If unset, ask these 5 questions in one concise exchange** (check locally installed runtimes read-only if helpful; never install anything without consent):
   - **Language**: Which programming language should scripts be written in? (e.g., Python, R, Julia, or other — never force a default.)
   - **Compute available**: `laptop` (<=4 cores / <=16 GB RAM), `workstation` (8–32 cores), `hpc` (cluster), or `gpu`?
   - **Time budget**: `rapid` (<15 min), `standard` (15–60 min), or `deep` (>1 hr / publication-grade)?
   - **Implementation style**: `from_scratch` (minimal/standard libraries), `existing_packages` (established packages in your language), or `hybrid`?
   - **Session persistence**: Save these choices to `outputs/00_modeling_session.json` for this session/project so all subsequent modelling skills inherit them automatically?
3. **Recommend an uncertainty workflow & confirm**:
   - `rapid` / `laptop`: LHS (`N = 500`–`1,000`) + Iman–Conover correlations + one-way tornado + PRCC + E-value / 2×2 misclassification.
   - `standard` / `deep`: `N >= 1,000`–`4,000` joint draws, multi-model comparison/mixture (`4,000` draws), Rubin/Barnard–Rubin pooling, and full Sobol/global sensitivity (`existing_packages`: R `lhs`/`sensitivity`/`EValue`/`mice`; Python `scipy.stats.qmc`/`SALib`/`statsmodels`; Julia `QuasiMonteCarlo.jl`/`GlobalSensitivity.jl`).
4. **Persist & implement**: Write `outputs/00_modeling_session.json` (`schema_version`, `language`, `compute`, `cpu_cores`, `time_budget`, `implementation_style`, `preferred_packages`, `persist_for_session`, `confirmed_on`, `overrides`) if opted in. Generate relative-path, seeded scripts under `scripts/uncertainty_analysis/` (never inside `.agents/skills/`).

## Inputs
- Required: the analysis (code or description of the estimator/model) and the results to be reported.
- Required: every input the analysis uses, with its value and source (fitted draws or estimate + covariance; literature estimate + interval + level; or fixed by design).
- Optional: decision thresholds (`R = 1`, `VE = 50%`, capacity), alternative models/definitions, and priority assumptions.

## Reference Specifications
- [references/analysis_types.md](references/analysis_types.md): main uncertainty sources, propagation methods, and typical sensitivity analyses by analysis type. **Start here.**
- [references/sources.md](references/sources.md): taxonomy of uncertainty, general assumptions checklist, and uncertainty register template.
- [references/propagation.md](references/propagation.md): representing inputs, correlations, joint propagation, two-stage analyses, bootstrap, missing data and Rubin's rules, clustering/weights, prediction vs confidence intervals, draw counts.
- [references/sensitivity.md](references/sensitivity.md): one-way/tornado, threshold, scenario, LHS+PRCC, Sobol variance shares, structural alternatives/ensembles, and quantitative bias analysis.
- [references/reporting.md](references/reporting.md): reporting standards, wording, plots, and calibration.
- [references/algorithms-and-schemas.md](references/algorithms-and-schemas.md): exact formulas, tolerances, CSV schemas, and cross-language package map for distribution fitting from CIs, LHS + Iman–Conover, PRCC/binned $S_1$/tornado, multi-model mixtures, E-values, probabilistic 2×2 misclassification, and Barnard–Rubin imputation pooling.

## Instructions
1. **Complete Session Setup** (check `outputs/00_modeling_session.json` or ask the 5 intake questions) and confirm the workflow before writing code.
2. **Identify the analysis type(s)** and read its section in [references/analysis_types.md](references/analysis_types.md).
3. **Build the uncertainty register** ([references/sources.md](references/sources.md)): one row per source assigned to `propagate | sensitivity | scenario | bias analysis | limitation`. Save as `uncertainty_register.md`.
4. **Represent inputs as distributions** ([references/propagation.md](references/propagation.md), [references/algorithms-and-schemas.md](references/algorithms-and-schemas.md) §1): fitted parameters jointly; literature intervals fitted with `mismatch <= 5%`; known correlations via Iman–Conover. Never invent a narrow distribution when no information exists.
5. **Propagate fitting, input, and missing-data uncertainty jointly** (`>= 1,000` draws for 95% intervals; check `mc_se_q975`; pool multiple imputations via Barnard–Rubin rules; include process + observation noise for prediction intervals).
6. **Quantify key drivers** (LHS + PRCC, binned first-order variance share $\hat S_1$, one-way tornado, and threshold crossings per [references/algorithms-and-schemas.md](references/algorithms-and-schemas.md) §2).
7. **Explore structural, analytic, and bias uncertainty** ([references/sensitivity.md](references/sensitivity.md), [references/algorithms-and-schemas.md](references/algorithms-and-schemas.md) §3–4): compare alternative models (`model_summaries.csv`, `model_disagreement.csv`), compute E-values and probabilistic misclassification bounds where applicable, and report whether conclusions change.
8. **Check calibration** where possible (simulation recovery, predictive checks, past forecasts).
9. **Honest stop rules**: Stop and tell the user instead of reporting a single misleading interval when a driving input has no defensible source, plausible models flip the decision conclusion, or assumptions dominate data.
10. **Hand over** `uncertainty_register.md` (aligned with the unified 12-column `outputs/modeling_assumptions.csv` schema) and sensitivity results to **`human-review-report`**.

## Assumptions Checklist
Every uncertainty analysis MUST populate `uncertainty_register.md` (and sync driving assumptions into `outputs/modeling_assumptions.csv` when paired with Domain 3 modelling skills) and verify:
- [ ] **Zero silent omissions (`origin: Analyst choice`)**: Every identified uncertainty source is explicitly assigned `Propagate | Sensitivity | Scenario | Bias-Analysis | Limitation` (`handling: Sensitivity`).
- [ ] **Joint correlated propagation (`origin: Data-dictated`)**: Parameters from the same fit (e.g., delay MLEs, `nowcast_draws.csv`, `rt_draws.csv`) are resampled jointly, never independently (`handling: Propagate`).
- [ ] **Literature distribution fidelity (`origin: Literature/External`)**: Fitted distributions reproduce reported literature intervals within $\le 5\%$ mismatch and transferability to the current outbreak is assessed (`handling: Propagate`).
- [ ] **Structural & bias exploration (`origin: Analyst choice`)**: At least one structural/model alternative tested and unmeasured confounding / misclassification evaluated for observational estimates (`handling: Bias-Analysis`).
- [ ] **Interval labelling & MCSE (`origin: Analyst choice`)**: Every interval explicitly labelled (`credible | confidence | prediction | uncertainty`), states what it excludes, and has small Monte Carlo error ($\ge 1,000$ draws for 95% intervals) (`handling: Sensitivity`).
- [ ] **Honest stop rules (`origin: Analyst choice`)**: Refuses to report a single misleading interval when assumptions dominate data or plausible models flip the decision conclusion (`handling: Scenario`).

## Outputs
Save in the user's output folder (never inside `.agents/skills/`):
- `uncertainty_register.md`
- `params_fitted.csv`, `design.csv`, `outputs.csv`, `output_summary.csv`, `sensitivity_indices.csv`, `tornado.csv`, `sensitivity_<output>.png` (when propagating by simulation)
- `model_summaries.csv`, `model_disagreement.csv`, bias-analysis and pooled-imputation CSVs where used
- Concise written summary stating the estimate with interval, what is included/excluded, key drivers, and robustness to assumptions.

## Success Criteria
- Every register row is propagated, analysed for sensitivity or bias, run as a scenario, or listed as a limitation.
- No reported result depending on an uncertain fitted, literature, or imputed input is computed from point estimates only.
- Parameters from the same fit are drawn jointly; literature distributions reproduce reported intervals (`<= 5%` mismatch) or explain deviations.
- At least one structural/analytic alternative and, for observational associations, unmeasured confounding are examined.
- Every interval is labelled and its Monte Carlo SE is small relative to its width.

## Limitations and Human Review
- Literature distributions assume the reported interval is calibrated and transferable to this setting.
- PRCC assumes monotone relationships; binned variance shares are approximate; E-values and simple bias models are bounds and scenarios, not corrections.
- Model weights in a mixture are a judgement; equal weights are not neutral.
- Unknown unknowns cannot be quantified; a person must judge whether the alternatives considered are wide enough for the decision.
