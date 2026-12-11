# Methods for estimating the reproduction number

Definitions:
- **R0**: secondary cases per case in a fully susceptible population, without
  interventions. A property of pathogen and population.
- **Instantaneous Rt** (Rt by infection date): secondary cases that would arise
  per case if conditions stayed as they are at time t. What renewal methods
  estimate. Responds immediately to an intervention.
- **Case (cohort) reproduction number** Rc(t): secondary cases actually caused
  by cases infected (or with onset) at t. What Wallinga-Teunis estimates.
  Smoother, and needs data after t.
- **Effective R**: R0 times the susceptible fraction (and times the effect of
  interventions). Not a separate method.

Notation: I_t cases on day t; w_s discretised generation interval (GI) with
w_0 = 0 and sum 1; Λ_t = Σ_{s≥1} I_{t-s} w_s total infectiousness;
r exponential growth rate per day; T extract date.

## Decision table

| Situation | Primary | Cross-check | Do not use |
|---|---|---|---|
| Ongoing outbreak, daily counts, ≥ 12 cases per week | Renewal (Cori) with nowcast | Growth rate → R | SIR fit for Rt |
| Long or variable reporting delays, data by report date, forecast also wanted | Renewal with latent infections (EpiNow2) | Cori on nowcast onsets | Cori on report dates without stating the lag |
| Retrospective: did the intervention reduce transmission? | Wallinga-Teunis by cohort; Cori with windows split at the intervention | Growth rate before and after | Growth rate across the change point |
| Early outbreak, clean exponential growth, little data | Growth rate → R | Branching process from clusters | Cori with windows under 12 cases |
| Complete contact tracing, transmission pairs | Offspring distribution (mean R and dispersion k) | Cori | Offspring mean when tracing is incomplete (biased down) |
| Only cluster sizes or chains | Branching process on cluster sizes | — | Methods needing dates |
| Outbreak over, attack rate or serology known | Final size (R0) | SIR fit | Final-size when interventions changed contact |
| Population immunity, age structure and contact matrix | Next-generation matrix | Renewal | Single-population formulas |
| Weekly data only | Cori with 7-day steps or EpiNow2 weekly | Growth rate on weekly counts | Daily methods on disaggregated weeks |

Rules:
- Use at least two methods with different assumptions when both are valid;
  report agreement. Disagreement is a finding: explain it (for example, the
  growth method assumes R constant over its window).
- Never use a method outside its valid situation to "add a method".
- All methods using a GI must use the **same** GI so differences come from the
  methods.

## 1. Renewal equation, Cori et al. 2013 (EpiEstim)

Model: I_t ~ Poisson(R_t Λ_t). With R constant over a window of τ days ending
at t and a Gamma(a, b) prior (shape a = 1, scale b = 5):

    R_t | data ~ Gamma(shape = a + Σ_{k=t-τ+1..t} I_k,
                       scale = 1 / (1/b + Σ_{k=t-τ+1..t} Λ_k))

Imported cases: count them in Λ (they infect) but not in the numerator.

- Data: daily incidence by onset (or infection) date; GI.
- Assumptions: GI known and constant; constant ascertainment within the
  window; reporting complete (so nowcast recent days first); Poisson
  transmission.
- Use: default for real-time Rt.
- Do not use: under 12 cases per window (prior dominates; widen the window);
  on report dates without stating the lag; right after a change in testing.
- Uncertainty: posterior above, plus draws of GI parameters ("uncertain SI"),
  plus nowcast draws. The posterior alone is far too narrow at high counts.
- **Overdispersion.** Daily counts vary more than Poisson (clustering,
  reporting batches, weekday effects). Estimate φ_t = mean Pearson residual²
  of I_k around R̂_k Λ_k over the last 3 windows (floor 1) and use the
  quasi-likelihood posterior Gamma(a + ΣI/φ, rate 1/b + ΣΛ/φ). In simulation
  recovery this raised 95% coverage from 0.56 to 0.86 (enable by default;
  disable only for sensitivity comparison).
- Packages / implementations: R `EpiEstim::estimate_R` (method "uncertain_si"
  or "si_from_sample"); Python `epyestim` or numpy/scipy; Julia `epiaware-packages`;
  or from-scratch per `references/porting.md` (`rt_cori`).
- Window: 7 days is usual; Rt by onset date refers to infections about one
  mean incubation period earlier.

## 2. Renewal with latent infections and delays (EpiNow2, epinowcast, EpiNow2-like Stan models)

Infections are latent; reported cases are infections convolved with
incubation and reporting delays; Rt follows a Gaussian process or random walk;
observation is negative binomial; truncation is modelled jointly.

- Data: cases by report (or onset) date; GI, incubation, reporting delay
  (each with uncertainty).
- Use: when delays are long relative to the GI, when data are by report date,
  when a forecast is also wanted, or when day-of-week effects are strong.
- Do not use: when there is no time to run MCMC (minutes to hours), or when
  the delays are unknown (it will happily give confident wrong answers).
- Uncertainty: full posterior, including delays and overdispersion.
- Packages: R `EpiNow2::epinow`, `epinowcast`; Python `epidemia`-like models in
  `numpyro`/`pymc` (no maintained equivalent of EpiNow2).

## 2b. Renewal on back-calculated infections (Rt by infection date)

Onsets are infections convolved with the incubation period. Recover
infections x by Richardson-Lucy deconvolution (iterate
x ← x / q · Pᵀ(o / Px), where P is the incubation convolution matrix and q the
probability that an infection's onset falls by T; stop when the mean χ² of
fitted onsets is < 1), then apply Cori to x with the GI.

- Use: to report Rt for the dates when infections happened, which is what
  readers assume; when the incubation period is long relative to the GI.
- Do not use: for the last incubation period (most infections have no onset
  yet; flagged by completeness < 0.9); with an incubation period that is
  only guessed.
- Uncertainty: incubation parameter draws, nowcast draws, Cori posterior
  with overdispersion. In validation 95% coverage was 0.93.
- Packages / implementations: R `EpiNow2` (does this properly inside a model),
  `incidental`; or from-scratch Richardson-Lucy per `references/porting.md`
  (`deconvolve_rl`). Gostic et al. 2020 warn against simply shifting onsets
  back by the mean incubation period.

## 3. Wallinga and Teunis 2004 (case reproduction number)

Probability that case j infected case i: p_ij = w(t_i − t_j) / Σ_k w(t_i − t_k).
R_j = Σ_i p_ij. For daily counts, allocate the I_u cases on day u to infector
days u − s with probability ∝ I_{u−s} w_s (multinomial draw), then
Rc(t) = assigned(t) / I(t).

Right censoring: offspring of recent cases are not observed yet. Divide by
completeness c_t = P(GI ≤ T − t) (Cauchemez et al. 2006) and do not report
when c_t < 0.8 (or < 0.9 for decisions).

- Use: looking back at cohorts; evaluating an intervention (Rc drops for
  cohorts infected after it).
- Do not use: for the most recent GI period; when imported cases are not
  separated (they inflate Rc of earlier cases).
- Uncertainty: multinomial allocation per draw, offspring noise
  Gamma(mean R, variance φR/n), plus GI and nowcast draws. Its estimate for
  day t depends on cases up to t + max GI: it is reliable only when those
  later cases are mostly reported (reliability flag uses
  Σ_s w_s · completeness(t + s) >= 0.80). In validation 95% coverage was 0.89.
- Packages / implementations: R `EpiEstim::wallinga_teunis`, `R0::est.R0.TD`;
  or from-scratch per `references/porting.md` (`rt_wallinga_teunis`).

## 4. Exponential growth rate (Wallinga and Lipsitch 2007)

Fit log-linear regression log E[I_t] = α + r t (quasi-Poisson or negative
binomial) over a window, then

    R = 1 / M(−r),   M(−r) = Σ_s w_s e^{−r s}      (discrete GI)
    gamma GI (mean μ, SD σ):  R = (1 + r σ²/μ)^(μ²/σ²)
    exponential GI:           R = 1 + r μ
    fixed GI:                 R = e^{r μ}

Doubling time = ln 2 / r.

- Data: incidence over a period of steady exponential growth or decline.
- Strength: r is the same in onset, report or death series when delays and
  ascertainment are constant, so no deconvolution is needed; robust to
  constant under-ascertainment.
- Assumptions: R constant across the window; GI shape matters a lot (the
  formula depends on the whole GI, not just the mean).
- Do not use: near a peak or after an intervention within the window (check
  log-linearity: curvature, residual pattern, dispersion); with very sparse
  counts; when ascertainment changes in the window. Flag windows with a
  significant quadratic term (p < 0.05) and windows where the Cori Rt varies by
  more than 15%; even so, coverage in validation was only about 0.77, so use
  it as a cross-check, not as the primary method.
- **By report date** (`growth_report`): fit the growth rate to cases
  by report date with day-of-week effects. With a constant reporting delay,
  r is the same as for onsets, so this cross-check needs no nowcast. Dates
  are shifted back by the mean reporting delay. A gap between it and the
  latest nowcast-based Cori Rt points to a nowcast problem or a change in
  reporting.
- Uncertainty: sampling distribution of r (with overdispersion), times GI
  parameter draws, times nowcast draws.
- Packages / implementations: R `R0::est.R0.EG`, `incidence2` + `i2extras::fit_curve`;
  Python `statsmodels` GLM; or from-scratch per `references/porting.md` (`rt_growth`).

## 5. Branching process / offspring distribution

From contact tracing: secondary cases per index case Z_i. Fit
Z ~ NegBin(mean R, dispersion k). From cluster sizes only: use the cluster
size distribution of a NegBin branching process (Blumberg and Lloyd-Smith
2013), valid only when R < 1 (subcritical) or with chains observed to
extinction.

- Use: early outbreaks, sporadic spillover, superspreading (k).
- Do not use: when tracing misses secondary cases (R biased low); when R > 1
  and chains are still growing (cluster-size method).
- Uncertainty: likelihood profile or bootstrap of index cases.
- Packages: R `fitdistrplus` (NegBin), `epichains`, `superspreading`.
  Python `scipy.stats.nbinom`.

## 6. Compartmental model fitting (SIR, SEIR)

Fit a transmission model to incidence; R0 = β/γ (SIR) and
Rt = R0 · S(t)/N · (intervention effect).

- Use: when the population immunity and depletion of susceptibles matter, or
  for scenarios; with good knowledge of the natural history.
- Do not use: as the only real-time Rt estimate (structure assumptions drive
  results); with an exponential infectious period when the real one is not.
- Uncertainty: posterior or profile likelihood; structural uncertainty is
  usually larger and must be stated.
- Packages: R `odin`/`odin2` + `mcstate`/`monty`, `pomp`; Python `pymc`,
  `scipy.integrate` + `emcee`.

## 7. Bettencourt and Ribeiro 2008 (Bayesian filter)

R_t enters through I_{t+1} ~ Poisson(I_t e^{γ(R_t−1)}), sequential Bayesian
update. Equivalent to growth-rate conversion with an exponential infectious
period.

- Use: quick dashboards (rt.live style) when the GI is short and roughly
  exponential.
- Do not use: when the GI is not exponential (biased); prefer Cori.

## 8. Final size and serology (R0 after the outbreak)

Final size equation: z = 1 − exp(−R0 z), z attack rate among susceptibles.
So R0 = −ln(1 − z) / z. With serology, correct the seroprevalence p for test
sensitivity Se and specificity Sp: z = (p + Sp − 1)/(Se + Sp − 1).

- Use: end of an outbreak without intervention, homogeneous mixing.
- Do not use: during an outbreak, with interventions, or strong heterogeneity
  (underestimates R0).
- Uncertainty: binomial interval of z, propagated with Se and Sp intervals.

## 9. Next-generation matrix

R0 = dominant eigenvalue of K, K_ij = expected cases in group i caused by one
case in group j (contact matrix × susceptibility × infectiousness × duration).

- Use: age- or area-structured R0; vaccination targeting (effective R with
  K_ij scaled by susceptible fraction).
- Needs: contact or mobility matrix, group sizes, relative susceptibility.
- Packages: R `socialmixr`, base `eigen()`.

## Reference Simulation-Recovery Benchmarks

Simulating overdispersed outbreaks with known who-infected-whom trees,
truncating data at an extract date, and running the specification in
`references/porting.md` (serial interval from forward contact tracing,
SI-to-GI conversion when intervals are negative, nowcasting) across six
scenarios (3 replicates each) yields the following 95% coverage benchmarks
for estimates flagged reliable against the realised Rt:

| Scenario | Renewal (onset) | Renewal (infection) | Wallinga-Teunis | Growth rate | Expected warning fired |
|---|---|---|---|---|---|
| Baseline (R 1.8 → 0.8 → 1.25) | 0.93 | 0.96 | 0.94 | 0.92–0.95 | — |
| Baseline (cross-language check) | 0.92 | — | 0.92 | 0.90 | — |
| Reporting delay rises 4 → 9 days | 0.88 | 0.90 | 0.92 | 0.86–1.00 | yes, 3/3 |
| Detection halves mid-outbreak | 0.79 | 0.86 | 0.76 | 0.78–0.85 | yes, 3/3 |
| Many imported cases (R 0.9) | 0.92 | 0.96 | 1.00 | switched off | — |
| Small outbreak (~300–800 cases) | 0.99 | 0.96 | 1.00 | too few | — |
| Long incubation (9 days) | 0.90 | 0.92 | 0.96 | 0.72–0.82 | — |

When detection drops, Rt is underestimated around the change (as expected:
fewer cases look like less transmission); the ascertainment check flags it.

Against the Rt used to generate the epidemic (which also contains daily
chance variation no method can see), renewal coverage is 0.5–0.9 and bias
−0.04 to +0.09. Without the overdispersion adjustment, baseline coverage fell
to 0.48–0.65. Delay means were recovered (true mean inside the interval in
33 of 36 fits). Implement the edge-case invariants and simulation-recovery
checks in `references/porting.md` whenever building or modifying an
implementation.

## Further reading
- Cori A, et al. Am J Epidemiol 2013;178:1505–12.
- Wallinga J, Teunis P. Am J Epidemiol 2004;160:509–16.
- Cauchemez S, et al. Am J Epidemiol 2006;164:591–7.
- Wallinga J, Lipsitch M. Proc R Soc B 2007;274:599–604.
- Gostic KM, et al. PLoS Comput Biol 2020;16:e1008409 (practical
  considerations for Rt).
- Abbott S, et al. Wellcome Open Res 2020;5:112 (EpiNow2).
- Charniga K, et al. PLoS Comput Biol 2024 (best practices for delay
  distributions).
- Lloyd-Smith JO, et al. Nature 2005;438:355–9 (superspreading).
