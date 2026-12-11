# Implementation Blueprint: Real-Time Nowcasting (`nowcasting`)

Language-agnostic mathematical specification, numerical safeguards, and cross-language implementation guide for operational reporting-triangle nowcasting. Pair with [data-ingestion-spec.md](data-ingestion-spec.md) and [verification-gates.md](verification-gates.md).

---

## 1. Triangle Construction & Two-Stage Lab-Pending Truncation

1. **Strict temporal censoring**: For any evaluation cutoff $T_{\text{asof}}$ (both real-time $T_{\text{cutoff}}$ and retrospective cutoffs $T_{\text{cutoff}} - 14$, $T_{\text{cutoff}} - 10$), restrict strictly to `date_reporting <= T_asof` (zero temporal leakage).
2. **Negative delays & auto $D_{\max}$**:
   - Count and log `n_neg_delay = sum(date_reporting < date_onset)` before filtering to `delay >= 0`.
   - Default `D_max = clamp(ceil(quantile(delay, 0.99)), 10, 21)` days.
   - Audit mature cohorts (`date_onset <= T_cutoff - D_max`) to compute `pct_beyond_dmax = 100 * mean(delay > D_max)`.
3. **Finalized reporting date $T_{\text{final}}$**:
   - Compute daily pending-suspected share `susp_share(s) = n_susp(s) / max(1, n_conf(s) + n_susp(s))`.
   - Set $T_{\text{final}}$ = latest reporting date with `susp_share <= 0.05` and `n_conf >= 1` (fallback $T_{\text{asof}}$).
   - Compute recent finalized test positivity `p_pos_rec` over `[T_final - 4, T_final]`: `sum(n_conf) / sum(n_conf + n_not)` if `sum(n_conf + n_not) >= 20`, else fallback `0.50`.
4. **Active fitting window**:
   - `T_fit_start = max(min(date_onset), T_asof - 45)` (at most 46 onset days).
   - Build complete zero-filled grid `(date_onset, delay = 0..D_max)` with `t_num = date_onset - T_fit_start + 1`, `d_num = delay`, `dow = weekday(date_onset + delay)` (**report-date** weekday), `is_finalized = (date_reporting <= T_final)`, and `is_observed = (date_reporting <= T_asof)`.

---

## 2. Two Independent Nowcasting Frameworks (`B = 400` Draws)

### 2.1 Primary: Penalized Negative Binomial GAM (or Bayesian Spline/Hazard Equivalent)
- Fit on `is_finalized == TRUE`:
  $$\log \mu_{t,d} = \beta_0 + s_1(t_{\text{num}}; k_t) + s_2(d_{\text{num}}; k_d) + \gamma_{\text{dow}(t+d)}, \qquad n_{t,d} \sim \operatorname{NB2}(\mu_{t,d}, \theta)$$
  - Smooth basis dimensions: $k_t = \min(12, \max(4, n_{\text{unique}}(t_{\text{num}}) - 2))$, $k_d = \min(8, \max(4, D_{\max} - 1))$.
  - Include report-date `dow` factor iff all 7 weekdays appear in finalized training cells and $n_{\text{days}} \ge 21$.
  - Estimate smoothing parameters via REML (or hierarchical priors in full Bayesian mode).
- **Dispersion & covariance safeguards**:
  - Floor dispersion $\hat\theta = \max(2.0, \theta_{\text{fit}})$.
  - Symmetrize coefficient covariance $V \leftarrow \frac{1}{2}(V + V^\top)$ and clamp eigenvalues at $\ge 10^{-10}$ before drawing $B = 400$ joint vectors $\beta^{(b)} \sim \mathcal{N}(\hat\beta, V)$.
  - Cap linear predictor at `max_log_mu = log(max(10, max(train_counts))) + 2.5` to prevent spline extrapolation blow-ups.
- **Observed-to-date conditioning & blanking propagation**:
  - For unfinalized cells, simulate `sim_c = max(already_confirmed_cell, NB2(mu = max(1e-6, exp(min(max_log_mu, X_p beta^(b)))), size = theta_hat))`.
  - Daily triangle total: `tot_b[t] = max(raw_obs[t], obs_finalized[t] + sum_unfinalized_b[t])`.
  - Propagate binomial uncertainty on date-blanking completeness:
    $$p_{\text{both}}^{(b)} = \max\!\left(0.5,\; \frac{\operatorname{Binomial}(\max(50, n_{\text{conf}}), \operatorname{clamp}(p_{\text{both}}, 0.5, 0.999))}{\max(50, n_{\text{conf}})}\right), \qquad f_{\text{blank}}^{(b)} = \frac{1}{p_{\text{both}}^{(b)}}$$
  - Export blanking-adjusted joint draws `gam_adj[b, t] = tot_b[t] * f_blank^(b)` to `outputs/nowcast_draws.csv` and 9 quantiles (`q01..q99`) to `outputs/daily_nowcast.csv`.
- **GAM implied delay PMF**: evaluate predicted rate at `t_num = max(train$t_num)`, `d_num = 0..D_max`, reference weekday, normalized to sum to 1.

### 2.2 Independent Cross-Check: Empirical Mack Chain-Ladder
- Build cumulative finalized triangle `cum_tri[t, d]`. For each delay $d = 1 \dots D_{\max}$, on finalized rows (`date_onset + d <= T_final`):
  $$\text{dev}_f[d] = \begin{cases} \max(1.0, \sum n_{\le d} / \sum n_{\le d-1}) & \text{if } \sum n_{\le d-1} > 5 \\ 1.0 & \text{otherwise} \end{cases}$$
- Back-calculate cumulative completeness $F_{\text{CL}}[D_{\max}] = 1.0$, $F_{\text{CL}}[d-1] = F_{\text{CL}}[d] / \text{dev}_f[d]$, and empirical delay PMF `pmf_cl = normalize(max(0, diff([0, F_cl])))`.
- **Delay drift audit**: Recompute `dev_f` restricted to the most recent 21 onset days (fallback overall if denominator $\le 5$) to obtain `recent_21d_pmf` and `drift_recent_minus_all`.
- **Posterior draws (`cl_tri_mat`)**:
  - Mature days (`age_fin >= D_max`): fixed at `raw_obs[t]`.
  - Partially finalized days (`0 <= age_fin < D_max`): `f_cov = max(0.08, F_cl[min(D_max, age_asof)])`; `eff_obs_b = raw_obs[t] + Binomial(susp[t], clamp(p_pos_rec, 0.01, 0.99))`; `add_mu = max(0, max(raw_obs[t], eff_obs_b / f_cov) - raw_obs[t])`; add `NB2(mu = max(add_mu, 1e-6), size = max(5, 0.7 * theta_hat))` when `add_mu > 0`.
  - Unfinalized recent days (`age_fin < 0`): `max(raw_obs[t], NB2(mu = max(mu_cl, 1e-6), size = max(4, 0.5 * theta_hat)))`.
  - Multiply by `f_blank^(b)` for blanking-adjusted Chain-Ladder draws.
- **Cross-framework & alerts checks**:
  - Check 7-day total relative difference `cross_framework_diff_pct <= 25%`.
  - When `alerts` is present, sum first available column in `{validated, cases, alerts}`, subtract 14-day pre-outbreak baseline floored at 0 (`alerts_ex_val`), and compute Spearman correlation with `nb_gam_med` when `>= 10` overlapping days exist (target `>= 0.70`).

---

## 3. Zero-Leakage Retrospective Validation, Naive Baselines & Scoring

Evaluate at two strict cutoffs (`T_cutoff - 14` and `T_cutoff - 10`) over each 10-day incomplete window `[eval_cutoff - 9, eval_cutoff]` (`B = 400`) against eventual matured triangle ground truth (`delay <= D_max`, scored on triangle scale):

### Three Naive Baselines (at `T_asof`)
1. **Naive Raw Onset**: `Poisson(max(0.1, raw_obs[t]))`.
2. **Naive Flat Persistence**: `last_comp = max(1, n_days - D_max)`, `m_pers = mean(raw_obs[max(1, last_comp-4) : last_comp])`, `sd_pers = sd(diff(raw_obs[1:last_comp]))` (fallback `max(1, 0.1 * m_pers)`). Complete days fixed; incomplete day at horizon $h = t - \text{last\_comp}$ drawn from `max(0, Normal(m_pers, sd_pers * sqrt(h)))`.
3. **Naive Shifted Reporting Date**: shift daily reporting counts left by `d_med = round(sum(d * pmf_cl[d]))`, fill final `d_med` days with mean of last `min(3, n_days)` reporting days, draw `Poisson(max(0.1, shifted))`.

### Exact Proper Scoring Rules
- **Weighted Interval Score (WIS)** across central 50%, 80%, 95% PIs ($\alpha \in \{0.50, 0.20, 0.05\}$, $K=3$, divisor $K + 0.5 = 3.5$):
  $$\text{WIS}_h = \frac{1}{3.5}\left(\frac{1}{2}|y_h - m_h| + \sum_{\alpha} \frac{\alpha}{2}\left[(u_{\alpha,h} - l_{\alpha,h}) + \frac{2}{\alpha}(l_{\alpha,h} - y_h)_+ + \frac{2}{\alpha}(y_h - u_{\alpha,h})_+\right]\right)$$
- **Exact $O(B \log B)$ CRPS** on sorted draws $x_{(1)} \le \dots \le x_{(B)}$:
  $$\text{CRPS}_h = \frac{1}{B}\sum_{i=1}^{B} |x_{(i)} - y_h| - \frac{1}{B^2}\sum_{i=1}^{B} (2i - B - 1)\,x_{(i)}$$
- Also compute MAE, RMSE, MAPE (`100*mean(|m-y|/max(1,y))`), sMAPE, RMSLE, `bias_pct`, 50%/80%/95% PI coverage, `sharpness_rel95 = mean((hi95 - lo95) / max(1, med))`, `rel_wis_vs_raw_onset`, and `mae_skill_vs_raw_onset`.

---

## 4. Regional Disaggregation & Sensitivity Grid

- **Regional disaggregation (`n_regions > 1`)**: For each region, compute `raw_7d_onset` (`[T_cutoff-6, T_cutoff]`), `prev_7d_onset_adj = round(prev_7 * f_blank)`, `nowcast_7d_est = sum_{da=0..6} ((c_t + s_t * p_pos_rec) / max(0.08, emp_cdf[min(D_max, da)])) * f_blank`, `median_delay_days` (if `n >= 10`), and `growth_7d_pct`.
- **Sensitivity grid (`sensitivity_and_scenarios.csv`)**:
  1. Primary NB-GAM 7d total (with 95% PI).
  2. Independent Mack Chain-Ladder 7d total.
  3. Max-delay sensitivity (`B = 200`): NB-GAM at `max(7, D_max - 3)` and `min(28, D_max + 4)`.
  4. Pending-test positivity sensitivity (`B = 200`, when suspected cases exist): Chain-Ladder at `clamp(p_pos_rec ± 0.10, 0.05, 0.95)`.

---

## 5. Cross-Language Implementation & Package Ecosystem Map

| Language | `from_scratch` (minimal deps) | `existing_packages` / `hybrid` |
|---|---|---|
| **Python** | `numpy` + `scipy.optimize` (B-spline/P-spline NB IRLS + Chain-Ladder + `scipy.stats.nbinom`) | `statsmodels` (`GLMGam` / `NegativeBinomial`), `pygam`, `pymc` / `numpyro` (full Bayesian triangle) |
| **R** | Base R spline basis (`splines::ns`) + NB profile likelihood + Chain-Ladder | `mgcv::gam(..., family = nb(), method = "REML")`, `baselinenowcast`, `epinowcast` |
| **Julia** | `Optim.jl` / `LinearAlgebra` + `Distributions.jl` spline NB + Chain-Ladder | `Turing.jl` + `epiaware-packages` (`CensoredDistributions.jl`, `ComposableTuringIDModels.jl`) |

**Zero embedded $R_t$ rule**: Never estimate $R_t$ inside `nowcasting`. Export `outputs/nowcast_draws.csv` for `rt-estimation` and `outputs/daily_nowcast.csv` for `forecasting`.
