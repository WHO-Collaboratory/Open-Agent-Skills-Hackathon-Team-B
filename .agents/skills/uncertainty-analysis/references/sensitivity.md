# Sensitivity, scenario and structural analyses

Propagation answers "how uncertain is the result given the model and the
input distributions". Sensitivity analysis answers "which inputs and
assumptions does the result depend on, and does the conclusion survive if
they are wrong".

## Methods

| Method | Question | Cost | Notes |
|---|---|---|---|
| One-way / tornado | How much does the output move when one input goes from its 2.5% to 97.5% quantile? | 2k + 1 runs | Ignores interactions; easy to read. Append one-way rows to `design.csv` by default (`references/algorithms-and-schemas.md` §2) |
| Threshold | How far must an input move for the conclusion to change (e.g. R crosses 1)? | root finding | Best for decisions: compare the threshold with the plausible range |
| Scenario | What happens under each of a few coherent sets of assumptions? | few runs | For assumptions with no probability (future behaviour, policy) |
| Multi-way / grid | Joint effect of 2-3 inputs | grid | Heat map; shows interactions |
| LHS + PRCC | Which inputs drive the output, over their whole joint range? | N ≈ 500-2000 | Monotone relationships (`references/algorithms-and-schemas.md` §2) |
| Variance shares (first-order Sobol) | What fraction of output variance does each input explain? | same sample (binned, approximate) or Saltelli N(k+2) | Interactions = 1 − Σ first-order shares |
| Morris screening | Which of many inputs can be fixed? | r(k+1) runs | For models with > 20 inputs |

PRCC pseudocode:
```
rank-transform each input column X_j and the output y
for each j:
    e_x ← residuals of rank(X_j) regressed on ranks of all other inputs
    e_y ← residuals of rank(y) regressed on ranks of all other inputs
    PRCC_j ← cor(e_x, e_y)
```

## Structural uncertainty

Structural choices cannot usually be given a distribution. Handle them by
running alternatives:

1. List the plausible alternatives for each structural choice in the
   register (e.g. SEIR vs SEIR with age structure; GI lognormal vs gamma;
   constant vs time-varying ascertainment; Cori vs Wallinga-Teunis).
2. Run each alternative on the same data, producing draws of the same
   outputs on the same dates.
3. Compare (`references/algorithms-and-schemas.md` §3): medians, interval overlap, conclusion
   relative to a threshold.
4. Report:
   - all agree → main model, plus one sentence that alternatives X, Y give
     the same conclusion
   - they differ but are of similar credibility → present each, explain
     why they differ, and if a single answer is needed give a mixture with
     stated weights alongside the separate results
   - one is clearly better (fit to held-out data, posterior predictive
     checks, mechanism) → use it, report the others as sensitivity analyses
5. Weights: equal by default and say so; stacking or score-based weights
   from out-of-sample performance if a history of forecasts exists. Avoid
   Bayesian model averaging by marginal likelihood for structurally
   different models: it usually puts all weight on one model and is
   sensitive to priors.

Ensembles of models are generally better calibrated than any single model,
but a mixture interval is wider and multimodal when models disagree. Show
the components.

## Quantitative bias analysis

Random-error intervals assume no systematic error. For observational
associations add:
- **Unmeasured confounding**: E-value (`references/algorithms-and-schemas.md` §4.1): the
  minimum strength of association, on the risk-ratio scale, that an
  unmeasured confounder would need with both exposure and outcome to
  explain the estimate away. Compare it with the strongest measured
  confounders. Negative control outcomes (an outcome the exposure cannot
  affect) detect residual confounding empirically.
- **Misclassification** of exposure or outcome (`references/algorithms-and-schemas.md`
  §4.2): draw sensitivity and specificity from distributions informed
  by validation data, correct the 2x2 table, add random error, and report
  the bias-adjusted interval next to the conventional one. Differential
  misclassification (different accuracy in cases and non-cases) can bias
  away from the null.
- **Selection bias**: scenario analysis with assumed selection
  probabilities by exposure and outcome; bias factor = (S_a S_d)/(S_b S_c).
- Prevalence with an imperfect test (Rogan-Gladen):
  p_true = (p_obs + Sp − 1) / (Se + Sp − 1), with Se and Sp drawn from their
  distributions.

## Typical sensitivity analyses by analysis type
See also `analysis_types.md`.
- Descriptive: case definition; with and without suspected cases;
  denominators; deduplication rule.
- Regression: covariate sets; complete case vs imputed; functional form;
  exposure windows; excluding influential observations; by stratum.
- Severity: follow-up cut-offs; delay families; restricting to complete
  follow-up.
- Forecasts: model structures; horizon; with and without depletion and
  interventions.
- Interventions: effect start dates; comparison groups; placebo dates.
- Decision models: PSA; discounting; horizon; perspective.

## Typical sensitivity analyses in outbreak work
- Generation interval: alternative family; literature value instead of
  fitted; mean ± 1 day.
- Reporting: recent delay instead of whole-period; ascertainment falling or
  rising over time; excluding suspected cases.
- Rt windows: 7 vs 14 days; by area or age group.
- Projections: R constant vs continuing trend vs intervention scenario;
  with and without susceptible depletion; horizon length.
- Severity: with and without right-censoring correction; different
  onset-to-outcome delays.
- Intervention effect: different effect-start dates; different
  counterfactual trends.
- Priors: twice as wide; different family.

## Reporting a sensitivity analysis
For each: what was changed, why, the result next to the main result, and
whether the conclusion changed. A table is usually clearest (numbers are
illustrative):

| Analysis | Output (median, 95% interval) | P(R > 1) | Conclusion changes? |
|---|---|---|---|
| Main | 1.35 (1.29-1.40) | > 0.99 | - |
| GI gamma | 1.36 (1.30-1.41) | > 0.99 | no |
| 14-day window | 1.33 (1.29-1.37) | > 0.99 | no |
