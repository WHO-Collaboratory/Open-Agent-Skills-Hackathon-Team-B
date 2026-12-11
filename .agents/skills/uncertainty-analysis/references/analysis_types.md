# Uncertainty by type of analysis

Find the analysis type, then use its row to fill the uncertainty register.
Several types often combine; take the union.

## Descriptive statistics, counts and proportions
(case counts, attack rates, prevalence, positivity, epidemic curves,
proportions by group)
- Sampling: binomial/Poisson intervals (Wilson or exact for proportions,
  not Wald when p is near 0 or 1 or n is small).
- Clustering (households, wards, facilities): design effect; cluster
  bootstrap.
- Survey weights: design-based intervals; effective sample size.
- Denominators: population estimates, who was tested; changes over time.
- Classification: case definition, test sensitivity/specificity
  (Rogan-Gladen correction for prevalence; probabilistic 2x2 misclassification
  bias analysis in `references/algorithms-and-schemas.md` §4.2).
- Missing data and duplicates: how many, how handled, effect of
  alternatives.
- Reporting delay: recent counts incomplete (nowcast or exclude).
- Small numbers: suppress or aggregate; say intervals are wide.
- Typical sensitivity: alternative case definition, with and without
  suspected cases, alternative denominators, excluding imputed values.

## Regression, risk factors and associations
(odds/risk/hazard ratios, vaccine effectiveness, test-negative designs)
- Fitting: standard errors from the model; robust or cluster-robust when
  observations are dependent; bootstrap for derived quantities (VE = 1 −
  OR, predicted probabilities, attributable fractions).
- Model form: covariate set, functional form (linear vs spline age),
  interactions, link function. Analytic choices multiply: report the main
  specification chosen before seeing results, and alternatives.
- Confounding: measured (adjustment, stratification); unmeasured (E-value,
  negative control outcomes or exposures).
- Selection bias: who enters the data (test-seeking, hospital-based
  sampling).
- Misclassification of exposure or outcome (vaccination records, test
  accuracy): probabilistic bias analysis.
- Missing covariates: multiple imputation (Rubin's rules) vs complete case.
- Sparse data: separation, small cells; penalised (Firth) or exact methods.
- Multiple comparisons when many factors are tested.
- Typical sensitivity: alternative covariate sets, complete case vs
  imputed, alternative exposure windows (e.g. ≥ 7 vs ≥ 14 days after
  vaccination), excluding early or late periods, by stratum (effect
  modification).

## Survival, severity and delays
(CFR, IFR, hospitalisation risk, time to event, delay distributions)
- Right censoring and truncation: outcomes pending; use methods that
  account for them (Kaplan-Meier, delay-adjusted CFR, truncation-adjusted
  delays).
- Ascertainment of the denominator (mild cases missed) and numerator
  (deaths not attributed).
- Distribution family for delays (AIC; report alternatives); primary-event
  censoring (daily data).
- Competing risks (death vs recovery).
- Proportional hazards and other model assumptions.
- Typical sensitivity: different follow-up cut-offs, delay families,
  restricting to cases with complete follow-up, alternative case
  definitions.

## Transmission
(R0, Rt, growth rate, doubling time, offspring distribution)
- See the method skill (for example `rt-estimation`, which already
  propagates GI, reporting delay, nowcast and weights). Add here: GI source
  and family, window length, method choice, ascertainment changes, spatial
  heterogeneity, importations.

## Forecasts and projections
(cases, admissions, beds over coming weeks)
- Parameter uncertainty (fitted and external) and process noise
  (stochastic transmission, overdispersion) and observation noise: forecasts
  need prediction intervals.
- Structural: constant R vs trend vs mechanistic model; susceptible
  depletion; behaviour; seasonality; interventions. Use several models and
  ensembles; show where they diverge.
- Horizon: uncertainty grows with horizon; state the horizon beyond which
  projections are scenarios rather than forecasts.
- Data revisions and reporting delays in the latest data.
- Calibration: score past forecasts (coverage, weighted interval score).

## Intervention effects and counterfactuals
(did the intervention work; before-after, interrupted time series,
difference-in-differences, model-based counterfactuals)
- The counterfactual is an assumption: what would have happened without
  the intervention (continued trend, comparison area). Treat alternatives as
  scenarios.
- Timing: delay from implementation to effect on the data (incubation,
  reporting).
- Co-interventions and behaviour changes at the same time.
- Regression to the mean; depletion of susceptibles; changes in testing.
- Typical sensitivity: alternative effect start dates and lags, comparison
  groups, pre-period lengths, placebo dates.

## Decision and economic models
(cost-effectiveness, budget impact, vaccine allocation, stockpiles)
- Probabilistic sensitivity analysis (PSA) over all parameters per
  `references/algorithms-and-schemas.md` §2; cost-effectiveness acceptability curves.
- Structural: model type, time horizon, discount rates, perspective.
- Value of information: which parameter is worth more research.
- Thresholds: willingness to pay; report the parameter values that change
  the decision.

## Data processing and cleaning
(deduplication, imputation, recoding, linkage)
- Each rule is an analytic choice: report how many records it changed and
  rerun key results with the alternative rule (no deduplication, stricter
  matching).
- Imputation: propagate (multiple imputation or per-draw imputation), never
  treat imputed values as observed.
- Linkage errors: false matches and missed matches; sensitivity with
  stricter and looser linkage.
