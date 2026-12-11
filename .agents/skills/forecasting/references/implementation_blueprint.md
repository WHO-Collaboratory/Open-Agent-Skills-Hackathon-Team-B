# Implementation Blueprint & Bug-Prevention Guide: `forecasting`

Language-agnostic mathematical specification, numerical safeguards, and cross-language implementation guide for Tier 0–2 outbreak forecasting and conditional scenario projection. Pair with [data-ingestion-spec.md](data-ingestion-spec.md) and [verification-gates.md](verification-gates.md).

---

## 1. Model Tier Formulations (Tier 0 -> Tier 1A -> Tier 1B -> Tier 2)

### 1.1 Tier 0: Single-Region Renewal
- **Series & baseline**: Daily sum of `alerts` (`validated -> cases -> alerts`), fallback `linelist` by `date_reporting` (`date_onset`). Baseline `base_lvl = mean(y[1:min(14, Tn)])` when `alerts$validated` exists, else `0`; excess `y_ex = max(0, y - base_lvl)`. Population fallback `max(1e5, 20 * sum(y_ex))`.
- **SI & seeding**: Normalized `Gamma(shape = 2.8, rate = 2.8 / 3.0)` on lags `1..12` (mean 3.0 d, SD 1.8 d). `fit_start = max(1, first_idx(y_ex >= max(2, 0.01 * max(y_ex))) - 2)`. Seed exponentially over 3 days at `s0 = fit_start`: `I[s0 + k] = I0 * exp(k * r_a)` with `r_a = (R0 - 1) / sum(s * w_si[s])` (prevents `Nelder-Mead` collapse to $R_0 < 1$).
- **Dynamics**: $\lambda_t = \sum_{s=1}^{12} w_s I_{t-s}$, $R_t = R_0 \max(0.05, 1 - \text{cum\_I}/N_{\text{eff}})$, $I_t = R_t \lambda_t$, $\text{cases}_t = \rho_r I_t$ (default $\rho_r = 0.35$).
- **Parameters & priors**: $R_0 = 1.05 + e^{\theta_1} \le 5$, $I_0 = e^{\theta_2} \in [0.05, 500]$, $N_{\text{eff}} = e^{\theta_3} \in [0.05 N_{\text{tot}}, 1.5 N_{\text{tot}}]$, $\text{disp} = e^{\theta_4} \in [2, 5000]$. NB likelihood on `y_obs[fit_start..Tn]` (`mu = max(base_lvl + cases, 1e-6)`) + prior $\log(N_{\text{eff}}/N_{\text{tot}}) \sim \mathcal{N}(\log 0.65, 0.35^2)$. Optimise NM (`1000`) -> BFGS (`300`) -> Hessian (eigenvalue floor `1e-2`) -> Laplace MVN (`B = 300`). Sensitivity: fixed $\rho \in \{0.20, 0.35, 0.55\}$.

### 1.2 Tier 1A (`W x 1` Spatial-Only) & Tier 1B (`1 x A` Dynamic-Age) Erlang-2 SEIR
- **Discretization**: `L = 1.65 d`, `D = 1.75 d`, `dt = 0.25 d` (4 substeps/day), exact discrete Erlang-2 probabilities $p_E = 2\,dt / L$, $p_I = 2\,dt / D$, discrete mean generation time $T_g = L + \frac{3}{4} D - \frac{dt}{2} = 2.84\text{ d}$ (avoids the +32% residence-time drift of `dt = 0.5`).
- **Mixing & seeding**: Tier 1A uses $M_{\text{eff}} = (1 - \alpha_{\text{mob}})I + \alpha_{\text{mob}} M_{\text{raw}}$ (fallback population-proportional if `mobility` absent); Tier 1B uses `[[1]]`. Seed `I0 * age_share` into `E1[w_index, ]` at `seed_idx = max(1, fit_start - 2)` where `w_index` is the ward with highest early excess alerts.
- **Parameters**: $[\log\beta, \operatorname{logit}\rho, \log I_0, \log\text{disp}, (\operatorname{logit}\alpha_{\text{mob}} \text{ if } W>1), (\log s_{1..A-1} \text{ if } A>1)]$ anchoring the last age group $s_A = 1.0$. NB likelihood on ward alerts (+ Multinomial on daily confirmed age counts for Tier 1B), priors $\rho \sim \operatorname{Beta}(7, 13)$ (+ Jacobian), $\log\beta \sim \mathcal{N}(\log 0.6, 1^2)$, $\log I_0 \sim \mathcal{N}(\log 10, 1.5^2)$, $\log\text{disp} \sim \mathcal{N}(\log 80, 1.2^2)$, $\log s_a \sim \mathcal{N}(0, 1^2)$. Laplace MVN (`B = 200`); $\rho \in \{0.20, 0.35, 0.55\}$ sensitivity.

### 1.3 Tier 2: Modular Spatial-Age `W x A` SEIR(V)
- **Dynamic structure**: Infer `index_ward_name` (modal ward on `first_conf_date`), `seed_day_idx = max(1, (first_conf_date - T_start) - 1)`, `fit_start_idx = max(2, (first_conf_date - T_start) + 1)`, referral hospital (`tolower(type) == "referral"`, fallback `argmax(beds)`), and **dynamic age groups** directly from `population$age_group` (anchor the middle/reference adult group at `rel_s = 1.0`).
- **Vaccination compartment transfer**: Honor configurable `ve_lag_days` (default `14` — never hardcode `14`). Project future daily supply as `mean(last 7d city doses)` distributed proportionally to `N_w / N_tot`. Lagged effective doses `v_eff[t, w] = v_daily[t - ve_lag_days, w]` move `S_unv * min(1, v_eff / max(1, N_w - cum_v_eff))` daily from `S_unv` to `S_vac`.
- **Force of infection & daily NGM $R_t$**:
  $$\lambda_{w,a}(t) = \beta\, s_a \sum_{j=1}^{W} M_{\text{eff}}[w,j]\frac{I_{1,j,\bullet}(t) + I_{2,j,\bullet}(t)}{N_j}$$
  Unvaccinated susceptibles experience $\lambda_{w,a}$; effectively vaccinated susceptibles experience $(1 - \text{VE})\lambda_{w,a}$. Exact daily NGM:
  $$s_w^{\text{eff}}(t) = \frac{1}{N_w}\sum_{a=1}^{A} s_a\big(S_{\text{unv},w,a}(t) + (1 - \text{VE})S_{\text{vac},w,a}(t)\big), \qquad K_{w,j}(t) = \beta D s_w^{\text{eff}}(t) M_{\text{eff}}[w,j], \qquad R_t(t) = \rho_{\text{spec}}(K(t))$$
- **Joint log-posterior**:
  1. NB on ward × day `alerts$validated`: $\mu_{t,w} = \text{base}_w + \rho(p_{\text{inv},w}/\bar p_{\text{inv}})I^{\text{onset}}_{t,w}$.
  2. Multinomial on daily city-wide age-stratified confirmed cases (`fit_start_idx : max(fit_start_idx, Tn - 3)`).
  3. Priors: $\log(1 - \text{VE}) \sim \mathcal{N}(\hat\beta_{\text{VE}}, \hat\sigma_{\text{VE}}^2)$ + Jacobian $\log(\text{VE})$ (from upstream `intervention_handoff.json`, or neutral default `ve_prior_mean = 0.35, ve_prior_se = 0.50`), $\rho \sim \operatorname{Beta}(7, 13)$ + Jacobian $\log(\rho(1-\rho))$, plus weakly informative priors on $\log\beta$, $\operatorname{logit}\alpha_{\text{mob}}$, $\log I_0$, $\log s_a$, $\log\text{disp}$.
- **Posterior sampling (`B = 500`)**: NM (`1200`) -> BFGS (`500`) MAP -> Hessian PD check (`min(eigen) > 1e-6`) -> 5,000-draw Student-$t_7$ SNIS (`Sigma_prop = 1.05 * inv(H)`); if Kish $\text{ESS} \ge 250$, systematic resample 500 draws; else run 12,000-iteration RW-MH MCMC (`2,000` burn-in, thinned to `500`, proposal `(2.38^2 / d_p) * 0.7 * Sigma_reg`).
- **Clinical burden convolutions & historical bed validation**:
  - Estimate RT-adjusted Gamma delays (`onset -> admission` `0..15d`, `onset -> death` `0..40d`, recovered & fatal hospital LOS `0..45d` weighted by `p_die_given_hosp`) and empirical `onset -> reporting` PMFs by health zone (`0..25d`), plus steady-state non-case background beds (`nc_adm/day * nc_los_mean`) and non-local referral share.
  - When upstream `severity_handoff.json` / `severity_by_age.csv` supplies age-specific `CHR`/`CFR`, **synchronize the Beta draw parameters** (`alpha, beta`) to match the upstream point estimates and CIs rather than falling back to raw linelist counts.
  - Convolve age-specific cases with delay PMFs, add NB/Poisson observation noise and background beds, and compute `hist_bed_obs_vs_mod_ratio = sum(obs_admissions_observed) / sum(mod_admissions_observed)`. Explain the onset-to-admission vs onset-to-reporting lag gap and advise verifying against live hospital bed returns.

---

## 2. Upstream Handoffs (Zero Duplication of Rt, Nowcast, Severity, or Causal VE)

- **`rt_posterior.csv` (`rt-estimation`)**: Map date (`day_or_date|date`), median (`rt_q50|median`), lower/upper 95% (`rt_q025|lo95`, `rt_q975|hi95`), selecting method priority `gp_renewal -> cori_infection -> cori` for `rt_comparison.csv` and `fig1` overlay. Never embed inline Cori or EpiNow2.
- **`daily_nowcast.csv` (`nowcasting`)**: Replace `nowcast_conf` on matching dates with `nb_gam_med`.
- **`severity_handoff.json` / `severity_by_age.csv` (`severity-estimation`)**: Override age-specific `chr`/`cfr` and Gamma clinical delay parameters; tag standalone fallback as `Fallback` in `modeling_assumptions.csv`.
- **`intervention_handoff.json` / `ve_estimates.csv` (`intervention-effectiveness`)**: Extract `log_or` and `log_or_se` for the Tier 2 SEIRV VE prior; in standalone runs or hindcasts, use the neutral VE prior (`log(0.65), se = 0.50`) for zero leakage.
- **Serosurvey Rogan–Gladen (`sero_se`, `sero_sp`)**: Apply ONLY when explicitly supplied in `(0, 1]` with `Se + Sp > 1` (zero invented defaults).

---

## 3. Zero-Leakage Hindcasts, Naive Baselines, Scoring & Scenarios

- **Zero-leakage hindcasts (`T_cutoff - 14` and `T_cutoff - 7`)**:
  - Slice `vacc[date <= cutoff]`, `alerts[date <= cutoff]`, recompute `base_hc`, `inv_hc`, and future vaccine supply strictly from pre-`T_hc` data, truncate age multinomial to `<= T_hc - 2`, use neutral VE prior (`log(0.65), se = 0.50`), and start optimization from neutral `par_init` (never warm-start from full-data MAP).
  - Apply the **identical zero-leakage slicing** to the Tier 2 Renewal benchmark (slice `cum_v_city`, `base_hc`, `w_si`, and use neutral `rho = 0.35, ve = 0.35` inside hindcasts).
- **Four naive baselines**:
  1. **Flat Persistence**: `m0 = mean(y_ex[T_hc-6..T_hc])`, `sd_step = sd(diff(y_ex[fit_start..T_hc]))`, horizon `h`: `max(0, N(m0, sd_step * sqrt(h)))`.
  2. **Log-Linear Extrapolation**: OLS `log1p(y_ex) ~ t` over last 14d, predictive `expm1(N(fit, sqrt(se.fit^2 + sigma^2)))`.
  3. **Raw-Onset Trend (Delay Trap, Tier 2)**: OLS `log1p(obs_raw_onset) ~ t` over last 10d.
  4. **Spatial Uniform Allocation (Tier 1A & 2)**: `sum(ward_obs_hold) * (N_w / sum(N_w))` scored via `spatial_mae_skill` and `spatial_spearman`.
- **Proper scoring rules**: Exact WIS ($\alpha \in \{0.50, 0.20, 0.05\}$, divisor `3.5`), exact $O(B \log B)$ CRPS, MAE, RMSE, MAPE, sMAPE, RMSLE, Bias%, 50%/80%/95% PI coverage, `sharpness_rel95`, `rel_wis_vs_persistence`, and `mae_skill_vs_persistence`.
- **Sensitivity & policy scenarios (Tier 2)**: Primary SEIRV; Renewal benchmark; Ascertainment $\rho \in \{0.20, 0.25, 0.35, 0.45, 0.55\}$; Generation time Short ($2.4\text{ d}$) & Long ($3.4\text{ d}$); Vaccination policy (`Surge 2x supply`, `Halt vaccination`, `Counterfactual: No vaccination throughout` across 250 draws); 14d & 7d hindcast rows.

---

## 4. Cross-Language Implementation & Package Ecosystem Map

| Language | `from_scratch` (minimal deps) | `existing_packages` / `hybrid` |
|---|---|---|
| **Python** | `numpy` + `scipy.optimize` + `scipy.stats` (Erlang-2 SEIRV, MAP/SNIS/RW-MH, convolutions) | `jax`/`numpyro`, `pymc`, `scipy`, `statsmodels` |
| **R** | Base R (`optim`, `rnbinom`, `rpois`, matrix NGM `eigen`) | `numDeriv`, `odin2` + `monty`, `cmdstanr`, `data.table` |
| **Julia** | `LinearAlgebra` + `Distributions.jl` + `Optim.jl` | `DifferentialEquations.jl`, `Turing.jl`, `epiaware-packages` |
