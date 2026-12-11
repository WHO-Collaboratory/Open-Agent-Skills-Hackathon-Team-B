# Propagating parameter and fitting uncertainty

## 1. Represent each input

| Information available | Representation |
|---|---|
| Posterior or bootstrap draws from a fit | Resample rows jointly (from draws CSV). Never resample columns separately. |
| Estimate + covariance matrix (MLE) | Multivariate normal on the fitting scale (e.g. log mean, log SD); transform each draw back |
| Estimate + 95% interval (literature) | Fit a distribution to the three numbers (`references/algorithms-and-schemas.md` §1) |
| Only a range from experts | Uniform or triangular/PERT over the range; say it is a judgement |
| Several studies disagree | Mixture over studies, or a meta-analytic random-effects distribution; or treat as scenarios |
| Nothing | Do not invent a narrow distribution: wide range + sensitivity, or a scenario |

Family by support: unbounded → normal; positive → lognormal or gamma (or
Weibull); proportion → beta; count → treat as fixed or Poisson/negative
binomial. A symmetric reported interval around a skewed quantity (common
for Wald intervals) cannot be matched exactly by a skewed family: the
mismatch tells you; decide which of the three numbers to trust.

Correlations: parameters estimated together are correlated (delay mean and
SD; intercept and slope; R and GI when both are fitted to growth). Ignoring
a positive correlation between parameters whose effects cancel makes
intervals too wide; ignoring one whose effects add makes them too narrow.
Keep joint draws when available; otherwise specify rank correlations.

## 2. Propagate

Monte Carlo (language neutral):
```
for k in 1..N:
    θ_ext[k] ← draw external parameters (jointly where correlated)
    θ_fit[k] ← one draw from the fit's posterior/bootstrap; if the fit
               depends on θ_ext, refit with θ_ext[k] (or use a joint model)
    y[k]     ← model(θ_ext[k], θ_fit[k])       # one draw, including process
                                              # noise if a prediction is wanted
summary: quantiles 2.5, 25, 50, 75, 97.5 % of y; P(y > threshold)
```

Latin hypercube sampling gives the same distribution with fewer draws for
smooth models; use it for expensive models.

### Two-stage analyses
Many analyses fit stage 1 (delays, GI) and plug it into stage 2 (Rt,
projection). Options, best first:
1. joint model (both stages in one likelihood/posterior)
2. draw stage-1 parameters, run stage 2 with each draw, pool stage-2 draws
   (what `rt-estimation` does) - the "cut" approach, which does not let
   stage 2 data update stage 1
3. plug in stage-1 point estimates - only acceptable if a sensitivity check
   shows stage-1 uncertainty changes the result negligibly

### Nested uncertainty (parameters and chance)
For stochastic models, the spread of outputs has two parts: across
parameter sets (epistemic) and across runs with the same parameters
(aleatory). Draw one parameter set and one stochastic run per iteration for
the total; use an outer loop (parameters) × inner loop (runs) only when you
need to separate them, for example to say "most of the uncertainty comes
from chance and would not shrink with more data".

### Confidence vs prediction intervals
- Interval for a parameter or the expected trajectory: parameter + fitting
  uncertainty only.
- Interval for future observed counts: add process noise and observation
  noise (e.g. negative binomial around the expected counts). Projections
  shown with only parameter uncertainty look misleadingly precise.

### Bootstrap (any estimator)
Resample the units of independent observation (individuals, or clusters
such as households or facilities if observations within them are
dependent), rerun the whole analysis including data-dependent choices, and
take percentiles. Use ≥ 1000 resamples; bias-corrected (BCa) intervals for
skewed estimators. Do not bootstrap individuals from clustered data.

### Missing data
- Complete-case analysis is unbiased only if missingness does not depend on
  the outcome given covariates; state the assumption.
- Multiple imputation: m imputed datasets (m ≥ 100 × fraction of missing
  information is a good rule), analyse each, pool with Rubin's rules
  (`references/algorithms-and-schemas.md` §5): Q̄ = mean estimate, T = W + (1 + 1/m)·B where W is
  the mean within-imputation variance and B the between-imputation variance.
- In simulation-based analyses, impute within each draw instead.
- Sensitivity: missing-not-at-random scenarios (delta adjustment: shift
  imputed values by a plausible amount and see if the conclusion changes).

### Clustering and survey weights
- Cluster-robust (sandwich) standard errors or random effects for
  dependence; design-based variance (linearisation or replicate weights) for
  complex surveys; Kish effective sample size n_eff = (Σw)² / Σw² for
  quick checks.

### Delta method
For a smooth function g of estimates θ with covariance Σ: Var(g) ≈ ∇g' Σ ∇g.
Adequate for large samples; use simulation for ratios with uncertain
denominators, thresholds, or strongly skewed quantities.

## 3. How many draws

Monte Carlo standard error of a quantile q_p ≈ √(p(1−p)/N) / f(q_p).
Report it for the 97.5% quantile (`mc_se_q975`, `references/algorithms-and-schemas.md` §2).
Rule of thumb: ≥ 1000 draws for reporting 95% intervals, ≥ 4000 if tail
probabilities near 0.025 or 0.975 matter for a decision; 100-200 while
exploring.

For MCMC: report R-hat < 1.01 and effective sample size > 400 for the
reported quantities; check divergences; run several chains from dispersed
starts. For optimisation: several starting values; check the Hessian is
positive definite before using it for a covariance.

## 4. Common mistakes
- Point estimates of fitted parameters fed into a projection.
- Parameters of one fit sampled independently.
- A literature CI used for a population different from this one, without
  widening or a sensitivity analysis.
- Reporting the posterior of the mean trajectory as if it were a forecast of
  counts.
- Too few draws, then over-interpreting the second decimal of a 97.5%
  quantile.
- Double counting: the same uncertainty added twice (e.g. overdispersion in
  the likelihood and again as extra noise on the output).
