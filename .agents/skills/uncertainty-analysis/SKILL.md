---
name: uncertainty-analysis
description: General, method-independent handling of uncertainty for any
  quantitative analysis - descriptive statistics and proportions,
  regression and association (risk factors, vaccine effectiveness), survival
  and severity, transmission (Rt, growth), forecasts and projections,
  intervention and scenario models, decision and cost-effectiveness models,
  surveys. Builds an uncertainty register; propagates parameter-input,
  statistical-fitting and missing-data uncertainty jointly into every output
  (Monte Carlo, Latin hypercube, posterior or bootstrap draws, Rubin's rules,
  correlations kept); and examines what the intervals do not contain -
  structural uncertainty from model choice, assumptions, confounding and
  misclassification - with sensitivity, scenario, multi-model and
  quantitative bias analyses. Use with or after any analysis skill, when a
  result needs an uncertainty interval, when inputs come from the literature
  or a previous fit, or when asked for sensitivity analysis, scenarios,
  model comparison, bias analysis or "how sure are we".
---

# Uncertainty analysis

A result is only useful with an honest statement of how wrong it could be.
This skill applies to any analysis; it sits above method skills (for example
`rt-estimation`) and is used after or alongside them. Two rules:

1. **Propagate** every uncertainty that can be quantified - parameter inputs,
   statistical fitting, missing data - jointly through to the outputs. Never
   plug in point estimates where a distribution is known.
2. **Explore** what cannot be put in one interval - model choice, analytic
   choices, untestable assumptions, confounding, misclassification - with
   sensitivity, scenario, multi-model and bias analyses, and report whether
   the conclusion depends on them.

Method rules are in `references/` as formulas and pseudocode. **R is the
default**; the bundled tools exchange plain CSV files, so a model or analysis
written in any language can use them.

## Inputs
- Required: the analysis (code, or a description of the estimator or model)
  and the results that will be reported (estimates, projections,
  comparisons, decisions).
- Required: every input the analysis uses, with its value and source:
  - estimated from the data: the fit (posterior or bootstrap draws, or
    estimates with a covariance matrix)
  - from the literature or experts: estimate, interval, interval level,
    mean or median
  - fixed by design or definition (population size, dates, case definition)
- Optional: decision thresholds (R = 1, VE = 50%, capacity, willingness to
  pay), alternative models or definitions, the assumptions the user worries
  about.

## Tools and resources
- `references/analysis_types.md`: for each type of analysis (descriptive,
  regression/association, survival/severity, transmission, forecasts,
  intervention effects, decision models, surveys, data processing), the main
  sources of uncertainty, how to propagate them, and the usual sensitivity
  analyses. **Start here.**
- `references/sources.md`: taxonomy of uncertainty, a general checklist of
  assumptions, and the uncertainty register template.
- `references/propagation.md`: inputs as distributions, correlations, joint
  propagation of fitted and external parameters, two-stage analyses,
  bootstrap, missing data and Rubin's rules, clustering and survey weights,
  nested (parameter and stochastic) uncertainty, prediction vs confidence
  intervals, number of draws.
- `references/sensitivity.md`: one-way/tornado, threshold, scenario,
  multi-way and global methods; structural uncertainty with alternative
  models and ensembles; quantitative bias analysis (E-values,
  misclassification); typical sensitivity analyses by analysis type.
- `references/reporting.md`: what to report, wording, plots, calibration.
- `scripts/` (base R only):
  - `params_from_ci.R`: reported estimates and intervals → distributions
    (normal, lognormal, gamma, Weibull, beta, uniform, fixed), checked
    against the reported values
  - `sensitivity.R design | analyse | run`: parameter sets (LHS or Monte
    Carlo, rank correlations, joint draws) plus one-way rows → after the
    model runs: output intervals, P(output > threshold), partial rank
    correlations, variance shares, tornado, threshold flags
  - `combine_models.R`: compares and mixes draws from alternative models;
    flags disagreement in intervals or conclusions
  - `bias_analysis.R evalue | misclass`: E-value for unmeasured confounding;
    probabilistic bias analysis of a 2x2 table for exposure or outcome
    misclassification
  - `pool_imputations.R`: Rubin's rules for multiply imputed analyses, with
    fraction of missing information
  - `examples/projection_model.R`, `tests/run_tests.R`

## Instructions
1. **Language.** R unless the user or project uses another language. For an
   analysis in another language use the CSV route (`sensitivity.R design`
   → run the analysis on each row → `outputs.csv` → `sensitivity.R
   analyse`) or implement the pseudocode in `references/`.
2. **Identify the analysis type(s)** and read its section in
   `references/analysis_types.md`. Several may apply (for example a
   regression feeding a projection).
3. **Build the uncertainty register** (`references/sources.md`): one row per
   source - each input, the fitting, missing data, measurement and
   classification, selection, confounding, model form, analytic choices,
   key assumptions - with type, likely size and handling: *propagate*,
   *sensitivity*, *scenario*, *bias analysis* or *limitation*. Nothing is
   silently ignored. Save it as `uncertainty_register.md`.
4. **Represent inputs as distributions** (`references/propagation.md`):
   fitted parameters jointly (draws or multivariate normal on the fitting
   scale); literature parameters with `params_from_ci.R` (family respecting
   the support; mismatch ≤ 5%; record the source); known correlations with
   `--corr`. An input with no information is a scenario or a wide range,
   never an invented narrow distribution.
5. **Propagate fitting, input and missing-data uncertainty together.** Each
   draw uses one parameter set and carries it through every downstream step;
   refit downstream steps per draw where they depend on upstream estimates.
   Missing data: multiple imputation pooled with `pool_imputations.R`, or
   impute within each draw. Clustered or weighted data: cluster bootstrap,
   robust or design-based standard errors. Projections: add process and
   observation noise (prediction interval) and say which interval is shown.
   Use ≥ 1000 draws for reported 95% intervals and check the Monte Carlo
   error.
6. **Find which inputs matter** (`sensitivity.R`): report the few inputs
   that drive each result; say where better data would help most.
7. **Structural, analytic and assumption uncertainty**
   (`references/sensitivity.md`): for each register row marked
   *sensitivity*, *scenario* or *bias analysis*, rerun with the alternative
   (model structure, covariate set, definition, exclusion, distribution,
   window, prior) or apply the bias analysis (`bias_analysis.R`). Compare
   (`combine_models.R` for draws, a table otherwise). If all variants agree,
   say the conclusion is robust to them; if they disagree, report them side
   by side with the conditions under which each holds, and pool only
   plausible alternatives of similar credibility, never to hide the
   dependence. For decision thresholds, report how far an assumption must
   move to change the conclusion.
8. **Check calibration** where possible (simulation recovery, predictive
   checks, past forecasts) (`references/reporting.md`).
9. **Stop and tell the user** instead of reporting a single interval when an
   input that drives the result has no defensible source, plausible models
   reach different conclusions, the result is dominated by an assumption
   rather than data (present scenarios, not a probability), or the analysis
   fails for part of the plausible input range.
10. **Hand over** the register (`uncertainty_register.md`, aligned with the unified 12-column `outputs/modeling_assumptions.csv` schema used by `nowcasting`, `rt-estimation`, `severity-estimation`, `intervention-effectiveness`, `forecasting`, and `modeling-audit`) and sensitivity results to the `human-review-report` skill if a review file is produced.

## Assumptions Checklist
Every uncertainty analysis MUST populate `uncertainty_register.md` (and sync driving assumptions into `outputs/modeling_assumptions.csv` when paired with Domain 3 modelling skills) and verify:
- [ ] **Zero silent omissions (`origin: Analyst choice`)**: Every identified uncertainty source is explicitly assigned `Propagate | Sensitivity | Scenario | Bias-Analysis | Limitation` (`handling: Sensitivity`).
- [ ] **Joint correlated propagation (`origin: Data-dictated`)**: Parameters from the same fit (e.g., delay MLEs, `nowcast_draws.csv`, `rt_draws.csv`) are resampled jointly, never independently (`handling: Propagate`).
- [ ] **Literature distribution fidelity (`origin: Literature/External`)**: Fitted distributions reproduce reported literature intervals within $\le 5\%$ mismatch (`params_from_ci.R`) and transferability to the current outbreak is assessed (`handling: Propagate`).
- [ ] **Structural & bias exploration (`origin: Analyst choice`)**: At least one structural/model alternative tested (`combine_models.R`) and unmeasured confounding / misclassification evaluated via `bias_analysis.R` for observational estimates (`handling: Bias-Analysis`).
- [ ] **Interval labelling & MCSE (`origin: Analyst choice`)**: Every interval explicitly labelled (`credible | confidence | prediction | uncertainty`), states what it excludes, and has small Monte Carlo error ($\ge 1,000$ draws for 95% intervals) (`handling: Sensitivity`).
- [ ] **Honest stop rules (`origin: Analyst choice`)**: Refuses to report a single misleading interval when assumptions dominate data or plausible models flip the decision conclusion (`handling: Scenario`).

## Outputs
Save in the user's output folder (never in the skill folder):
- `uncertainty_register.md`: every source, type, size, handling and result.
- `params_fitted.csv`, `design.csv`, `outputs.csv`, `output_summary.csv`,
  `sensitivity_indices.csv`, `tornado.csv`, `sensitivity_<output>.png` when
  inputs are propagated by simulation.
- `model_summaries.csv`, `model_disagreement.csv`, bias-analysis and pooled
  results where used.
- A short text: the result with its interval; what the interval includes
  and does not; the main drivers; which assumptions the conclusion is and is
  not robust to.

## Success criteria
- Every register row is propagated, analysed for sensitivity or bias, run
  as a scenario, or listed as a limitation.
- No reported result that depends on an uncertain fitted, literature or
  imputed input is computed from point estimates only.
- Parameters from the same fit are drawn jointly; literature distributions
  reproduce the reported intervals or the deviation is explained.
- At least one structural or analytic alternative and, for observational
  associations, unmeasured confounding are examined, and the report says
  whether the conclusion changes.
- Each interval is labelled (credible, confidence, prediction, uncertainty)
  and its Monte Carlo error is small compared with its width.

## Limitations and human review
- Literature distributions assume the reported interval is calibrated and
  transferable to this setting; that is itself an assumption.
- PRCC assumes monotone relationships; binned variance shares are
  approximate; E-values and simple bias models are bounds and scenarios,
  not corrections.
- Model weights in a mixture are a judgement; equal weights are not neutral.
- Unknown unknowns cannot be quantified. A person must judge whether the
  alternatives considered are wide enough and whether the limitations are
  acceptable for the decision.
