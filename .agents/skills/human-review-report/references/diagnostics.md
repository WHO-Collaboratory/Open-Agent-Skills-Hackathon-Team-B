# Diagnostics: which apply and what they mean

Include only the diagnostics that apply to the method used, and say why
others do not apply (for example "closed-form posterior, no MCMC").

## Convergence

| Fitting approach | Check | Threshold | If it fails |
|---|---|---|---|
| MCMC (Stan, JAGS, NIMBLE, custom) | Rank-normalised split R-hat | < 1.01 | Run longer, reparameterise, stronger priors |
| | Bulk and tail ESS | > 400 for reported quantities | Run longer; thin is not a fix |
| | Divergent transitions (HMC) | 0 | Increase adapt_delta, reparameterise (non-centred) |
| | Trace plots | Chains mix and overlap | Multimodality: report it, do not average it away |
| Maximum likelihood / optimisation | Convergence code | 0 / success | Different optimiser, rescale parameters |
| | Multiple starting values | Same optimum | Report the best and the spread; local optima |
| | Hessian positive definite | All variances > 0 | Parameter not identified; fix or reparameterise |
| | Estimates at bounds | Not at bound | Bound is binding: widen or justify |
| Simulation-based (Monte Carlo, bootstrap) | Monte Carlo SE of reported quantiles | Small vs interval width | More draws |
| | Failed or non-finite draws | None, or reported | Investigate the parameter region |
| Closed-form / conjugate | none for convergence | - | Check the prior is not dominating where data are sparse |
| ABC / particle filters | Acceptance rate, effective particles, tolerance sensitivity | Stable when tolerance decreases | Reduce tolerance; more particles |

## Correlation and identifiability

- Correlation matrix of posterior or bootstrap draws, or from the
  covariance matrix of an MLE fit.
- |r| ≥ 0.8 between two parameters: the data inform their combination
  better than each one. Usual in outbreak models: R0 and GI, R0 and
  ascertainment, intercept and slope, delay mean and SD, transmission rate
  and initial infected.
- Condition number of the correlation matrix > 1000: some combination is
  barely identified.
- Consequence: report quantities the data identify (e.g. growth rate, or R
  given the GI), show the joint distribution, or fix one parameter from
  external evidence with a sensitivity analysis. Never report the marginal
  interval of a poorly identified parameter as if it were data-driven.
- Prior-posterior comparison: if a posterior equals its prior, the data say
  nothing about that parameter: say so.

## Fit to data

- Quantitative summaries: mean error (bias; sign shows over- or
  under-prediction), mean absolute error (size of misfit, in data units),
  log-likelihood (for comparing fits to the same data).
- Qualitative: plot fitted against observed; does the model reproduce the
  data it was calibrated to, including peaks and turning points?
- Posterior or bootstrap predictive check: share of observations inside the
  95% predictive interval (about 95%), longest run outside on one side (runs
  of ≥ 5 mean systematic misfit), misfit mostly on one side (bias), misfit
  concentrated in recent data (nowcast or reporting problem).
- Residuals: Pearson residuals over time; autocorrelation; weekday pattern;
  overdispersion (sum of squared Pearson residuals / df ≫ 1 means a
  Poisson model understates uncertainty).
- Compare fits of alternative distributions or models by AIC/LOO where they
  are nested or comparable; differences < 2 (AIC) mean no preference.

## Regression and statistical models

| Check | How | Concern if |
|---|---|---|
| Residuals vs fitted and vs each covariate | plots; deviance or quantile residuals for GLMs | pattern → wrong functional form or link |
| Overdispersion (Poisson/binomial) | Pearson χ² / df | ≫ 1 → quasi-likelihood, negative binomial, or robust SE |
| Influential observations | Cook's distance, dfbeta; refit without the top few | conclusion changes when 1-2 records removed |
| Collinearity | variance inflation factor | VIF > 5-10 → unstable coefficients; report combined effects |
| Separation / sparse cells | huge coefficients or SE, zero cells | use penalised (Firth) or exact methods |
| Proportional hazards (Cox) | Schoenfeld residuals, log-log plots | time-varying effect |
| Clustering | intra-cluster correlation; compare model-based and robust SE | robust SE much larger → dependence ignored |
| Events per variable | outcome events / parameters | < 10 → overfitting |
| Missing data pattern | share missing per variable; compare complete vs incomplete | missingness related to outcome |

## Prediction and classification models
- Calibration: observed vs predicted by decile, calibration slope
  (≈ 1) and intercept (≈ 0).
- Discrimination: C-statistic / AUC with interval.
- Validation: cross-validation or a held-out period; optimism-corrected
  performance; never report only apparent (training) performance.

## Forecasts
- Past performance: coverage of 50% and 95% intervals (close to nominal),
  weighted interval score against a naive baseline (persistence, constant
  growth); bias (mostly over or under).
- Sharpness vs calibration: narrow intervals that miss are worse than wide
  ones that cover.

## Descriptive outputs
- Reconciliation: totals across tables agree; numbers in text match tables.
- Denominators stated and plausible; small cells flagged or suppressed.
- No convergence diagnostics apply; say so.

## Validation

No single checklist fits every model; choose what matters for this one and
say why others were not done (WHO 2025, Annex 4; see
`evaluation_questions.md`).

| Type | What it is | Typical check | Concern if |
|---|---|---|---|
| Face validity | Experts judge structure, inputs, assumptions and results | Review by a subject-matter expert not involved in the analysis | key mechanism missing or implausible |
| Internal validity (verification) | Code and calculations do what is intended | Recount totals by hand; rerun with another seed or tool; test cases with known answers; simulation recovery (coverage of the 95% interval and bias on simulated data with known truth) | results change with seed beyond Monte Carlo error; coverage < 85% |
| Cross-validation | Performance on data not used for fitting | Hold out a period, area or subset; refit with different subsets or parameter sets | out-of-sample fit much worse than in-sample (over-fitting) |
| External validity | Agreement with real-world observations or other studies | Compare with independent data (another surveillance stream, serosurvey, published estimates) | unexplained large gaps |
| Predictive validity | Later observed outcomes fall in the predicted range | Retrospective: estimates made with earlier data vs what was later observed; prospective: state what to compare and when | observations repeatedly outside the interval |
| Multi-model comparison | Different models answer the same question | Compare structure, inputs and outputs; explain differences | models agree only because they share inputs |

For projections and scenario models also check:
- the model reproduces historical data before it is used to project;
- which inputs or assumptions influence the output most (tornado or
  variance-based sensitivity; `uncertainty-analysis`): these are the data
  worth collecting.

A good fit to historical data is necessary, not sufficient: an
over-parameterised model can fit the past closely and project poorly.

## Computing diagnostics
Use the diagnostics built into the fitting software (for example the
posterior summary of Stan or similar, optimiser convergence codes, the
covariance matrix of an MLE fit). Write the values and thresholds into the
review; no bundled code is needed.
