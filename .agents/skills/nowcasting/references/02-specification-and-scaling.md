# Stage 2: Specification and Algorithmic Scaling

## Entry Gate

Verify that `nowcast-analysis-log.md` contains a completed Stage 1 audit and that the Session Setup intake in `SKILL.md` (`outputs/00_modeling_session.json` or the 5 intake questions) has confirmed the user's language, compute, time budget, and scratch-vs-packages choice before writing model code.
If the user chooses Julia + EpiAware packages to implement this model, load the `epiaware-packages` skill (or see [epiaware-packages](https://github.com/EpiAware/skills/tree/main/skills/epiaware-packages)).

## Steps

1. **Choose a method-neutral nowcasting formulation**.
   Keep the latent incidence process, reporting-delay process, and observation noise distinct.
   Empirical chain-ladder methods estimate right-truncated conditional delay ratios $\hat{\theta}_d = \sum_{t \le T-d} n_{t,d} / \sum_{t \le T-d} n_{t,\le d-1}$ over a chosen training window.
   Never use unconditioned raw column sums or naive row proportions.
   Calibrate empirical prediction uncertainty from retrospective vintage errors.
   Generative triangle models (Bayesian hierarchical, hazard, spline/GAM, or renewal) pair a smooth or mechanistic model for expected final counts $\lambda_t$ with a delay distribution $w_{t,d}$ over $d = 0..D$.
   Use an overdispersed cell or total count observation model (typically Negative Binomial rather than Poisson).
2. **Place calendar and time-varying effects on the right axis**.
   Model weekend and holiday reporting dips on **report date** $s = t + d$ (diagonals of the triangle).
   Model reporting backlogs or speedups on **reference date** $t$ (cohort indexing, so each cohort's delay weights sum to one across $d = 0..D$).
   Place reference-date weekday effects (such as fewer tests taken at weekends) in the incidence or ascertainment component, not the reporting-delay component.
3. **Enforce observed-to-date conditioning and zero handling**.
   Construct final nowcasts as $N_t = N_t^{\text{obs}} + N_t^{\text{miss}}$, predicting only unobserved cells ($d > T - t$) so predictive quantiles never fall below $N_t^{\text{obs}}$.
   Handle small completeness $\hat{F}_t \to 0$ and zero-count recent rows explicitly (via Bayesian shrinkage, generative incidence priors, or an explicit zero-count adjustment).
   Report expected latent incidence $\lambda_t$ separately from completed-count nowcasts $N_t$ if both are needed.
4. **Check algorithmic and statistical scaling (no raw wall-clock tests)**.
   Record how parameter count, memory, and likelihood evaluations scale across reference days `T`, maximum delay `D`, and strata `S`.
   Confirm triangle operations scale as $O(S T D)$ by capping `D` rather than $O(S T^2)$.
   Cache unique delay PMFs across shared covariate patterns (such as weekday or stratum) rather than recomputing $S \times T$ identical PMFs.
   Assess partial pooling and dimensionality when `S` includes sparse strata with zero recent reports.
5. **Lock Stage 3 fixture applicability and generic priors**.
   Select applicable canonical fixtures deterministically from the Stage 1 audit.
   Include `N1_stationary_overdispersed` as the mandatory baseline for all models.
   Add `N2_report_day_of_week` when modelling report-date calendar effects, and add `N3_time_varying_delay` when modelling time-varying delays.
   If fitting a Bayesian model, declare one generic weakly informative prior specification before viewing any fixture references.

## Exit Gate

Append the Stage 2 specification, scaling summary, generic priors, and locked fixture list to `nowcast-analysis-log.md`.
Proceed to [03-verify-canonical.md](03-verify-canonical.md).
