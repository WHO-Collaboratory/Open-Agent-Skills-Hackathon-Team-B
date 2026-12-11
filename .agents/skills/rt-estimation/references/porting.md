# Language-Neutral Algorithms, Schemas & Verification Specification (`rt-estimation`)

Complete mathematical, schema, and verification contract for implementing `rt-estimation` in any language (Python, R, Julia, Stan/CmdStan) with zero bundled scripts. Days are integers from the first observed date; $T$ is the extract/cutoff day.

---

## 1. Delay Distribution Fitting & Discretisation

### 1.1 Unconstrained Parameterisations
| Family | Unconstrained params $\theta$ | CDF $F(x)$ | `from_moments(m, s)` |
|---|---|---|---|
| `lognormal` | $(\mu, \log \sigma)$ | $\Phi((\ln x - \mu)/\sigma)$ | $\sigma^2 = \ln(1 + s^2/m^2),\; \mu = \ln m - \sigma^2/2$ |
| `gamma` | $(\log k, \log \text{rate})$ | regularised lower incomplete gamma $P(k, \text{rate}\cdot x)$ | $k = m^2/s^2,\; \text{rate} = m/s^2$ |
| `weibull` | $(\log k, \log \lambda)$ | $1 - \exp(-(x/\lambda)^k)$ | root-find $k \in [0.1, 50]$ solving $\sqrt{\Gamma(1+2/k)/\Gamma(1+1/k)^2 - 1} = s/m$, then $\lambda = m/\Gamma(1+1/k)$ |
| `normal` (signed SI only) | $(\mu, \log \sigma)$ | $\Phi((x - \mu)/\sigma)$ | $(\mu = m,\; \log s)$ |

For positive families (`lognormal`, `gamma`, `weibull`), $F(x \le 0) = 0$. The `normal` family is used only when negative serial intervals are allowed (and must be converted via `gi_from_si` before renewal estimation).

### 1.2 Primary-Event Censored PMF / CDF (`pc_pmf` / `pc_cdf`)
```text
U = [(i - 0.5) / 20 for i in 1..20]
pc_pmf(d)    = mean_u [ F(d + 1 - u) - F(d - u) ]
pc_cdf(dmax) = mean_u [ F(dmax + 1 - u) ]
```

### 1.3 Right-Truncated Delay MLE (`fit_delay`)
- Minimum sample size: `MIN_N = 10` records. Aggregate identical `(d, dmax)` tuples for speed.
- Single-date likelihood:
  $$\text{nll}(\theta) = -\sum_i \left[\log \max(\text{pc\_pmf}(d_i; \theta), 10^{-300}) - \log \text{pc\_cdf}(T - \text{primary}_i; \theta)\right]$$
  Skip the truncation denominator when `dmax >= 1e6`; return `1e10` for non-finite objective values.
- Exposure-window likelihood (`[L_i, U_i]` with $U_i = \min(\text{last\_contact}, \text{onset})$): replace `pc_pmf` by mean over a 40-point grid $e \in [L_i, U_i + 1)$ of $F(o_i + 1 - e) - F(o_i - e)$; truncation term $\text{mean}_e F(T + 1 - e)$.
- Initialisers: single-date $m_0 = \max(\text{mean}(d) + 0.5,\; 0.5\text{ if positive})$, $s_0 = \max(\text{sd}(d), 0.5)$; exposure-window $m_0 = \max(\text{mean}(o - (L+U)/2), 1)$, $s_0 = \max(\text{sd}(o - L), 1)$ (fallback $(0, 0)$).
- Optimise via BFGS (`AIC = 2*nll + 4`); invert Hessian $V = H^{-1}$ (fallback `diag(1e-4, 2)` if singular or non-positive diagonal; Cholesky jitter `1e-12`).
- Compute 95% CIs via 2,000 MVN draws for `mean`/`sd` and 500 draws for `median`/`q95` (quantile root-find on $[10^{-10}, 1000]$, or $[-1000, 1000]$ for `normal`).
- **Literature moments to covariance (`delay_from_moments`)**: Draw 4,000 samples $m \sim \mathcal{N}(\text{mean}, \text{mean\_se}), s \sim \mathcal{N}(\text{sd}, \text{sd\_se})$, discard $m \le 0$ or $s \le 0$, transform via `from_moments`, and take sample covariance (or `diag(1e-12, 2)` when SEs are 0).
- **Weekly delay trend check**: Fit best family per ISO week (`%G-W%V`) of primary event for weeks with `n >= 30`; emit `<out>_by_week.csv` (`week, n, mean, lo95, hi95, min_follow_up`).
- **Main delay fit CSV (23 cols)**: `dist, n, AIC, converged, mean, mean_lo, mean_hi, sd, sd_lo, sd_hi, median, median_lo, median_hi, q95, q95_lo, q95_hi, p1, p2, v11, v12, v22, dAIC, best`.

### 1.4 Discretised GI & SI-to-GI Conversion
```text
# Lag-1-first GI (w_0 = 0 strictly):
w_s = pc_pmf(s; theta_GI) for s = 1..30, then w = w / sum(w)
Lambda_t = sum_{s=1}^{min(t-1, 30)} I_{t-s} * w_s

# SI -> GI per draw of (SI, incubation):
mean_GI = mean_SI
var_GI  = max(var_SI - 2 * var_inc, (0.15 * mean_GI)^2)   # warn if floor binds!
GI ~ Gamma(mean = mean_GI, var = var_GI)
```

---

## 2. Core $R_t$ Estimators

### 2.1 Fallback Standalone Nowcast Draw (Only When Upstream `nowcast_draws.csv` Absent)
```text
F_t = max(pc_cdf(T - t; theta_rep), 1e-6)
N_t = O_t + NegBin(size = max(O_t, 1e-9), p = F_t)   (0 if O_t = 0)
```
For missing onset dates, sample lag from `0..40` using `pc_pmf(0..40; theta_rep)` per draw $k$.

### 2.2 Overdispersion $\phi_t$
```text
for t >= tau:
    mu_t = (sum_window I / sum_window Lambda) * Lambda_t
    pearson_t = (I_t - mu_t)^2 / mu_t      # only where mu_t >= 1
    phi_t = max(1, mean(pearson over the 3*tau days ending at t) * n / (n - 1))
            # 1 if fewer than tau valid values
```

### 2.3 Cori Instantaneous $R_t$ (`rt_cori`)
```text
for t >= tau:
    shape = 1 + sum_window I_local / phi_t
    rate  = 1/5 + sum_window Lambda(I_total) / phi_t
    R_t ~ Gamma(shape, rate)
```

### 2.4 Wallinga–Teunis Case $R_c$ (`rt_wallinga_teunis`)
```text
assigned = zeros
for each day u with I_local[u] > 0:
    p_s proportional to I_total[u - s] * w_s   (s = 1..min(u-1, 30))
    counts ~ Multinomial(I_local[u], p)
    assigned[u - s] += counts
c_t = sum_{s <= T - t} w_s                     (0 if t = T)
n_t = sum_window (I_total * c);  Ra = sum_window assigned / n_t
R_t ~ Gamma(shape = Ra * n_t / phi_t, rate = n_t / phi_t)
reliable if min(F_t, sum_s w_s * F_{t+s}) >= 0.80
```

### 2.5 Exponential Growth Rate (`rt_growth` & `growth_report`)
```text
for each window of GWINDOW=14 days ending at t:
    skip if sum(round(y)) < 12 OR sum(round(y) > 0) < GWINDOW / 2
    fit quasi-Poisson GLM: log E[y] = a + r*x [+ weekday dummies if report-date & GWINDOW >= 14]
    phi = max(1, Pearson_chi2 / df);  se(r) = sqrt(phi) * model_se
    r* ~ Normal(r_hat, se(r))
    R_t = 1 / sum_s w_s * exp(-r* * s)
```
Reliability additionally requires: (a) `r_stable`: $\ge \text{GWINDOW}/2$ non-NA Cori medians in window with $(\max - \min)/\text{mean} \le 0.15$; (b) `imported_share <= 0.10` (rolling `GWINDOW`-day mean imported / `max(rolling mean nowcast, 1)`); (c) for onset growth, quadratic curvature $F$-test `curvature_p >= 0.05`. For `growth_report`, shift dates back by `round(mean_rep_delay)` and check `imported_share` at `date + round(mean_rep_delay)`.

### 2.6 Richardson–Lucy Infection Deconvolution (`deconvolve_rl` + `cori_infection`)
```text
p_d = pc_pmf(d; theta_inc), d = 0..K (K = 99.9th percentile), normalised
P[t, j] = p_{t + K - j} for infection days j - K = 1-K..n, onset days t = 1..n
q_j = sum_t P[t, j]                      # guard q_j > 1e-8
x = onsets shifted back by mean incubation (+0.1 everywhere)
repeat <= 50 times:
    E = P x                              # guard E > 0
    x <- (x / q) * (P^T (o / E))
    stop if mean((E - o)^2 / max(E, 1)) < 1
completeness_j = sum_d p_d * F_{j + d};  reliable if >= 0.90
```
Deconvolve local (`locN`) and imported (`impN`) series **separately** (`xl`, `xi`, `xt = xl + xi`), estimate $\phi$ from `(xl, Lambda(xt))`, run `rt_cori(xl, w, WINDOW, xt, phi)`, and drop pre-`T_start` dates from `rt_estimates.csv`.

---

## 3. Generative Delayed-Observation GP-Renewal (`gp_renewal`)

### 3.1 Full HMC/MCMC Package Backend (e.g., `EpiNow2`, `PyMC`, `NumPyro`, `ComposableTuringIDModels.jl`)
- Pass integer counts `round(max(0, y_tot - base_lvl))`, lag-1-first generation interval (`g_0 = 0`), lag-0-first observation delay PMF, LogNormal prior on $R_0$ (default mean `1.5`, SD `0.5`), Negative Binomial observation likelihood, and $\ge 2$–$4$ HMC chains.
- **Anti-mislabelling invariant**: Always extract raw posterior draws (`R`, `infections`, `reported_cases`) and compute all 9 quantiles (`q01..q99`) and `prob_rt_gt_1` directly from the draws — **never** relabel 90% summary intervals as 95% CrIs.

### 3.2 Offline Matérn-3/2 Karhunen–Loève GP-Renewal Laplace Approximation
Fast, language-neutral alternative for `rapid`/`laptop` or `from_scratch` workflows:
1. **Matérn-3/2 KL basis**: Distance $d_{ij} = |i - j|$ ($i,j = 1 \dots T_n$), $u_{ij} = \sqrt{3}\,d_{ij}/\ell$ (default $\ell = 14\text{ d}$, $\sigma_{\text{gp}} = 0.35$), $K_{ij} = \sigma_{\text{gp}}^2 (1 + u_{ij}) e^{-u_{ij}}$. Symmetric eigendecomposition $K = V\Lambda V^\top$; keep $M = \min(10, \max(2, \#\{\lambda_m > 10^{-4}\lambda_1\}))$ modes; basis $\Phi = V_{:,1:M}\operatorname{diag}(\sqrt{\lambda_{1:M}})$.
2. **Parameter vector**: $\theta = (\mu_R,\; \log I_0,\; z_1 \dots z_M,\; \log \phi) \in \mathbb{R}^{M+3}$.
3. **Forward generative dynamics**:
   - Observed $\log R_t = \operatorname{clamp}(\mu_R + (\Phi z)_t,\; \log 0.1,\; \log 6.0)$, $R_t = e^{\log R_t}$.
   - Optional forecast extension ($H > 0$): random walk from mean of last $\min(3, T_n)$ values of $\log R_t$ with innovation SD `rw_fc_sd = 0.015` (0 during MAP).
   - Padding & seeding: $n_{\text{pad}} = \max(S_{\text{gt}}, D_{\text{len}}) + 2$, $\bar g = \sum_s s\,w_{\text{gt},s}$, $r_0 = \operatorname{clamp}((R_{\text{fit\_start}} - 1)/\max(1, \bar g),\; -0.25,\; 0.45)$, $I_{\text{pad}}[k] = I_0 e^{r_0(k-1)}$.
   - Renewal recursion: $\lambda_t = \sum_{s=1}^{S_{\text{gt}}} w_{\text{gt},s} I[\text{idx}-s]$, $I[\text{idx}] = \min(\text{cap}, \max(10^{-8}, R_t \lambda_t))$ with $\text{cap} = 20 \cdot \max(10^5, \sum_t \max(0, y_t))$.
   - Lag-0 observation convolution: $\mu^{\text{ex}}_t = \sum_{d=0}^{D_{\text{len}}-1} w_{\text{delay},d} I[\text{idx}-d]$, $\mu^{\text{tot}}_t = \text{base\_lvl} + \mu^{\text{ex}}_t$.
   - Default observation delay when no incubation fit is supplied: `Gamma(shape = (3.5/1.5)^2, rate = 3.5/1.5^2)` over `0..12` with lag-0 set to `0.02`, normalised to sum 1.
4. **Fit window, likelihood & priors**:
   - `fit_start_idx`: first $t$ where median incidence $\ge \max(2, 0.01 \max(y_{\text{med}}))$ (fallback `1` if absent or $> T_n - 10$), clamped to $[1, \max(1, T_n - 5)]$. `init_seed = max(1.0, mean(max(0, y_tot - base_lvl)[fit_start_idx : min(Tn, fit_start_idx + 4)]))`.
   - Box barrier (`1e12` outside): $\mu_R \in [\log 0.15, \log 5.0]$, $\log I_0 \in [-8, 14]$, $\phi \in [2, 3000]$.
   - Likelihood ($t = \text{fit\_start\_idx}\dots T_n$): $y_t \sim \operatorname{NB2}(\max(\mu^{\text{tot}}_t, 10^{-6}), \phi)$.
   - Priors: $z_m \sim \mathcal{N}(0, 1)$, $\mu_R \sim \mathcal{N}(\log 1.5, 0.5^2)$, $\log I_0 \sim \mathcal{N}(\log(\text{init\_seed}), 2.5^2)$, $\log \phi \sim \mathcal{N}(\log 40, 1.5^2)$.
5. **MAP & Laplace sampling**:
   - Start `p_init = (log(1.3), log(init_seed), 0..0, log(40))`. Optimise via BFGS (`maxit=250`); if non-convergent/non-finite, fallback Nelder-Mead (`1200`) then BFGS (`300`).
   - Hessian $H$ via central finite differences ($\varepsilon = 10^{-4}$) or autodiff (fallback `10*I`); symmetrise and eigendecompose $H = Q D Q^\top$; floor eigenvalues at `1e-2` to obtain $\Sigma = Q\operatorname{diag}(1/\max(D_j, 10^{-2}))Q^\top$.
   - Draw $B$ samples $\theta^{(b)} \sim \mathcal{N}(\hat\theta_{\text{MAP}}, \Sigma)$; clamp $\mu_R \in [\log 0.2, \log 4.8]$, $\log I_0 \in [-7.5, 13.5]$, $\phi \in [3.0, 2500]$; mask `rt[, 1:(fit_start_idx - 1)] = NA`.
6. **Correlated nowcast draw pooling**: Given $K \ge 2$ nowcast trajectories (`nowcast_draws.csv`), select $S_{\text{nc}} = \min(15, K)$ evenly spaced trajectories, draw $B_{\text{each}} = \max(10, \lceil B / S_{\text{nc}} \rceil)$ per trajectory ($B = \max(200, \min(N_{\text{sim}}, 400))$), row-bind draws, and record `gp_converged = max(convs)`.

---

## 4. Ascertainment Stability Audit

Compute Monday-start weekly summaries over tests, positives, alerts, and pending suspects (`cutoff = T_end - 7`, week is `complete` iff `week_start + 6 <= cutoff`; trend window = last `NW = 4` complete weeks, requiring `>= 2`):
1. **Volume shift**: `r_t = last_tested / mean(prev_tested_in_window)` — flag if `r_t < 0.67` or `r_t > 1.5`.
2. **Week-on-week jump**: across all complete weeks, flag if `|log(tested[w] / tested[w - 1])| > log(1.5)`.
3. **Positivity ceiling**: flag if last complete week `positivity > 0.20`. (Diagnostic note if `r_t <= 1.1` and `r_p > 1.5`: positives rising with flat testing.)
4. **Alert investigation/validation shift**: flag if `|last_complete - first_complete_in_window| > 0.10` for `share_investigated = investigated / alerts` or `share_validated = validated / alerts`.
5. **Pending suspects**: over the **last 2 weeks (including incomplete weeks)**, flag if `sum(pending) / sum(pending + tested) > 0.20`.
- **Output (`ascertainment_weekly.csv`, 3 dp)**: `week, tested, positive, positivity [, alerts, investigated, validated, share_investigated, share_validated] [, pending], complete`, plus `ascertainment_summary.txt` and 3-panel `ascertainment.png`.

---

## 5. Input Guards, Reliability Rules & Exact Output Schemas

### Input Validation Guards
- Strict ISO `YYYY-MM-DD` (strip trailing timestamp).
- **Upstream `nowcast_draws.csv`**: require columns `draw_id`, `reference_date` (or `date`), `count`, and **`>= 10` distinct `draw_id`s** (refuse point-only nowcasts unless explicitly overridden with warning and assumption `R03` set to `Requires-Human-Review`). Fail if mean total `< 12` or `< 7` positive days.
- **Line list**: weights in `[0, 1]` (missing -> `1`); truthy imported flag (`1, true, t, yes, y`); drop rows missing both event & report dates; fail if all imported (`sum(wt[!imp]) < 1`), total `< 12`, or `< 7` distinct event days.
- **Reporting-delay stability**: split recent window `(T - 28, T]` into two 14-day halves; if `>= 30` cases per half and 95% CIs of mean delay do not overlap, emit a stability warning and run a 14-day recent-delay sensitivity.
- **Completeness fallback (nowcast-draws mode without `daily_nowcast.csv`)**: `cv_nc = sd(N_sims) / max(1, mean(N_sims))`; `comp_rep = 0.70 if cv_nc > 0.25 else 1.0`.
- **Summarisation**: set day to `NA` unless `> 50%` of draws are non-NA; mask `median/lo50/hi50/lo95/hi95/p_above_1` to `NA` where rolling `WINDOW`-day observed sum `< 12`.
- **Primary handoff precedence**: `gp_renewal > cori_infection > cori > first_method`.

### Exact Output CSV & Plot Schemas
1. **`rt_estimates.csv`** (3 dp): `date, method, median, lo50, hi50, lo95, hi95, p_above_1, completeness, enough_cases, reliable, curvature_p, date_type, r_stable, imported_share`.
2. **`incidence.csv`** (2 dp): `date, observed, nowcast_median, nowcast_lo95, nowcast_hi95, completeness, overdispersion, imported`.
3. **`rt_posterior.csv`** & **`outputs/rt_posterior.csv`** (18 cols; `rt_q*` & `prob_rt_gt_1` to 4 dp, `infections_q*` to 2 dp): `day_or_date, rt_q01, rt_q025, rt_q05, rt_q25, rt_q50, rt_q75, rt_q95, rt_q975, rt_q99, prob_rt_gt_1, infections_q50, infections_q025, infections_q975, method, date_type, is_right_edge, reliable`.
4. **`rt_draws.csv`** & **`outputs/rt_draws.csv`** (up to 200 evenly spaced correlated draws, 4 dp): `draw_id, date, method, rt`.
5. **`outputs/data_capabilities.csv`**: `n_regions, has_age, has_nowcast_draws, has_incubation, has_reporting_delay, task_scope, model_tier_selected`.
6. **`outputs/modeling_choices.csv`** (`MC01–MC05`): `choice_id, category, decision, rationale, alternatives_considered, evidence_type, sensitivity_tested`.
7. **`outputs/modeling_assumptions.csv`** (12-col unified schema, `R01–R08`) + `modeling_assumptions.md`.
8. **`outputs/run_metadata.csv`**: `cutoff_date, primary_method, methods_run, n_methods, date_type, nowcast_draws_used, overdispersion_enabled, median_phi_recent, gp_converged, latest_rt_med, latest_rt_lo95, latest_rt_hi95`.
9. **`rt_plot.png`**: 2-panel figure (top: observed bars, nowcast median + 95% ribbon, dashed reliable deconvolved infections; bottom: $R_t$ trajectories + 95% ribbons, solid = reliable, dotted = unreliable, shaded right edge where `comp_rep < 0.80`, y-max capped at `5`, dashed `R = 1`).

---

## 6. Simulation-Recovery Validation & Edge-Case Verification Suite

When writing or modifying an `rt-estimation` implementation, verify these core invariants in the user's chosen language:
- **Edge-case unit invariants**: strict ISO date validation; monotonic 9-quantile grid (`diff >= -1e-6`); `prob_rt_gt_1 in [0, 1]`; point-only nowcast rejected by default; all-imported series rejected; all-zero delay handled gracefully; 12-col `modeling_assumptions.csv` valid; zero PII leakage.
- **Simulation-recovery suite (6 scenarios, `days=115, T=90, seeds=20` on days 1–3, NB `size=20`, GI Gamma(5,2), Inc LogNormal(4,1.8), Rep Gamma(mean=4, CV=0.625), 3% MCAR blanked onsets)**:
  1. `baseline`: $R(t)=1.8$ ($t<35$), ramp to $0.8$ ($35\le t<50$), $0.8$ ($50\le t<65$), $1.25$ ($t\ge 65$).
  2. `delay_change`: mean reporting delay jumps $4 \to 9\text{ d}$ at day 75 (stability warning must fire).
  3. `ascertainment_drop`: detection halves $1 \to 0.5$ at day 55 (ascertainment warning must fire).
  4. `imports`: $R(t)=0.9$ with 25 Poisson imports/day ($t>3$; growth switched off).
  5. `small`: `days=90, T=65, seeds=3, size=5`, $R(t)=1.4 \to 0.8$.
  6. `long_incubation`: GI Gamma(6,2), Inc LogNormal(9,3.5) (signed SI + `gi_from_si`).
  - Target: reliable renewal 95% coverage against realised windowed truth $\ge 0.85$.

---

## 7. Cross-Language Implementation & Package Ecosystem Map

| Language | `from_scratch` (minimal deps) | `existing_packages` / `hybrid` |
|---|---|---|
| **Python** | Stdlib or `numpy` + `scipy` (`scipy.stats`, `scipy.optimize.minimize`, `default_rng`) for Cori/WT/Growth/RL/KL GP-Renewal | `statsmodels` (quasi-Poisson GLM), `pymc` / `numpyro` (HMC latent-infection renewal), `epyestim` |
| **R** | Base R (`stats::optim`, `glm`, `rgamma`, `rnbinom`, `rmultinom`) | `EpiEstim`, `EpiNow2::epinow`, `epinowcast`, `primarycensored`, `R0`, `incidental` |
| **Julia** | `Distributions.jl` + `Optim.jl` + `LinearAlgebra` | `epiaware-packages` (`ComposableRecurrences.jl`, `ComposableTuringIDModels.jl`, `CensoredDistributions.jl`) |
