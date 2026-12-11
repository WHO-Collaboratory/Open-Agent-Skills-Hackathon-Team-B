# Uncertainty in Rt

## Sources and how to handle them

| Source | Handled by | Required handling |
|---|---|---|
| Poisson noise in cases | posterior (Cori), sampling distribution (growth), multinomial allocation (Wallinga-Teunis) | Propagate |
| Overdispersion (clustering, reporting batches, weekdays) | quasi-likelihood φ in Cori and Wallinga-Teunis, quasi-Poisson in growth, NB2 in GP-Renewal | Propagate (default; disable only for sensitivity) |
| GI or SI parameters | draw parameters from their fitted distribution (MVN on the fitting scale) or from literature mean and SD with standard errors | Propagate |
| Choice of GI distribution | rerun with the second-best family or a literature GI; report if Rt changes | Sensitivity |
| Reporting delay parameters | parameter draws | Propagate |
| Nowcast of unreported cases | correlated upstream `nowcast_draws.csv` (preferred) or standalone negative binomial draws | Propagate |
| Case status (suspected, positivity) | each row counted with probability = weight | Propagate |
| Missing onset dates | imputed per draw | Propagate |
| Imported cases | counted in infectiousness, not as offspring | Propagate |
| Changes in ascertainment, testing, case definition | not in the intervals: run the ascertainment stability audit (`references/porting.md`) and report its flags | Bias-Analysis (checked, not propagated) |
| Reporting delay changing over time | stability warning; rerun with recent 14-day delay; growth by report date as a nowcast-free check | Sensitivity |
| Incubation parameters (Rt by infection date) | parameter draws | Propagate |
| Method choice | run at least two independent methods | Sensitivity |
| Structural model assumptions (homogeneous mixing, constant R in window) | sensitivity analysis (window length, strata) | Sensitivity |

## Propagation recipe (language neutral)

```
for k in 1..N (N ≥ 500 for reporting, 100–200 while exploring):
    θ_GI  ← draw GI parameters
    θ_rep ← draw reporting-delay parameters
    cases ← impute missing dates, keep each row with probability = weight
    N_t   ← nowcast(cases, θ_rep)
    w     ← discretise(θ_GI)
    R[k,t] ← one draw from each method given (N_t, w)
report quantiles 2.5, 25, 50, 75, 97.5 % of R[,t] and P(R[,t] > 1)
```

Draw once per method per k (not the posterior mean) so the intervals combine
data and parameter uncertainty.

## Ascertainment checks (see `references/porting.md` Section 4)

Flags, per week of onset (or test) and over the last 4 complete weeks:
- number tested changes by more than ×1.5 week on week, or in the last week
  against the 3 before: testing changed, so counts can change without
  transmission changing
- positivity above 20%: testing is likely missing cases; if the number tested
  cannot grow, case counts understate growth and Rt is pulled towards 1
- share of alerts investigated or validated changes by more than 10
  percentage points: case finding changed
- more than 20% of recent suspected cases untested: recent counts depend on
  the positivity assumed for them

Interpretation: positivity rising while the number tested stays flat is what
real growth looks like when most people tested have other illnesses. It is
also what a testing ceiling looks like. Look at untested alerts and waiting
times to tell them apart.

## Checking the method itself

Implement the 6-scenario simulation-recovery suite and edge-case invariants in
`references/porting.md` (reference benchmarks in `references/methods.md`) when
verifying a custom implementation; reliable renewal 95% coverage should stay
≥ 0.85.

## What to report

- Median and 95% interval (credible interval for Bayesian methods, otherwise
  "uncertainty interval"); also 50% for plots.
- P(R > 1): more useful for decisions than an interval.
- Date convention and lag (infection, onset or report date).
- Completeness of each estimate and the reliability cut-off (default 80%).
- What the interval does not include (ascertainment changes, GI family).

Wording:
- "Rt for cases with onset around <date> (infections about one incubation
  period earlier) was <median> (95% interval <lo>–<hi>); the probability
  that it was above 1 is <P>."
- Avoid "Rt is now X" when the latest reliable estimate is a week old: say
  for which date it holds.
- Intervals that look very narrow with large case counts mainly show that
  random noise is small. Systematic errors (GI, reporting) dominate: say so.
