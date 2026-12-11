# Implementation Blueprint: Clinical Severity Estimation (`severity-estimation`)

Language-agnostic mathematical specification, numerical safeguards, and cross-language implementation guide for estimating the full clinical severity pyramid. Pair with [data-ingestion-spec.md](data-ingestion-spec.md) and [verification-gates.md](verification-gates.md).

---

## 1. Blanking Audit (MCAR Check) & Hospitalization Definition

Two independent missingness mechanisms operate on `outcome` and `date_outcome`:
1. **Pending outcomes (right-truncation)**: recent cases whose outcome has not yet occurred by $T_{\text{end}}$ (both `outcome` and `date_outcome` are missing).
2. **Random field blanking**: resolved cases where `date_outcome` is recorded yet `outcome` is randomly blanked, or vice versa.

Estimate empirical blanking rates directly from confirmed cases:
$$p_{\text{blank,out}} = \frac{\#\{\text{confirmed}: \text{date\_outcome} \neq \text{NA} \land \text{outcome} = \text{NA}\}}{\#\{\text{confirmed}: \text{date\_outcome} \neq \text{NA}\}}$$
$$p_{\text{blank,dt}} = \frac{\#\{\text{confirmed}: \text{outcome} \neq \text{NA} \land \text{date\_outcome} = \text{NA}\}}{\#\{\text{confirmed}: \text{outcome} \neq \text{NA}\}}$$

- **Hospitalization rule**: `date_admission` often has 10–25% random blanking whereas `hospital` has ~0% blanking. **Always define hospitalization via `!is_na(hospital)`** for CHR and HFR, and reserve `date_admission` solely for clinical delay intervals.

---

## 2. Right-Truncated Interval-Censored Clinical Delays (Safe MLE)

For each of the 5 clinical intervals (`Onset -> Admission`, `Onset -> Recovery`, `Onset -> Death`, `Admission -> Recovery`, `Admission -> Death`; or the 2 onset-to-outcome intervals when `date_admission` is absent), filter to $d_i = t_{\text{event},i} - t_{\text{start},i} \ge 0$ and maximum observable delay $u_i = T_{\text{end}} - t_{\text{start},i} \ge d_i$ (minimum `n >= 10`).

Use the **interval-censored discrete right-truncated log-likelihood**:
$$\ell(\theta) = \sum_{i=1}^{n} \left[\log \max\!\big(F(d_i + 0.5; \theta) - F(\max(0, d_i - 0.5); \theta),\; 10^{-12}\big) - \log \max\!\big(F(u_i + 0.5; \theta),\; 10^{-12}\big)\right]$$

Fit all 3 families (`AIC = 2 * nll + 4`, penalty `1e12` outside bounds):
- **Gamma**: unconstrained $(\log\text{shape}, \log\text{scale})$; bounds $\text{shape} \in [0.05, 200]$, $\text{scale} \in [0.01, 200]$; init $(\log 3, \log(\bar d / 3 + 0.5))$. (Export `rate = 1 / scale` in `severity_handoff.json`.)
- **Weibull**: unconstrained $(\log\text{shape}, \log\text{scale})$; bounds $\text{shape} \in [0.1, 50]$, $\text{scale} \in [0.1, 200]$; init $(\log 3, \log(\bar d / 3 + 0.5))$.
- **Lognormal**: unconstrained $(\text{meanlog}, \log\text{sdlog})$; bounds $|\text{meanlog}| \le 6$, $\text{sdlog} \in [0.05, 5]$; init $(\log(\bar d + 0.5), \log 0.5)$.

**Optimization & Hessian safeguard**: Warm-start with Nelder–Mead (`maxit = 1000`), polish with BFGS (`maxit = 400`), compute Hessian via high-accuracy numerical differentiation / autodiff, invert iff all symmetric eigenvalues $> 10^{-6}$, and draw 500 MVN parameter samples for mean 95% CIs (fallback $\hat\mu \pm 1.96\,\hat\sigma/\sqrt{n}$).

---

## 3. Delay + Blanking-Adjusted Primary Estimators & Joint Bootstrap

For confirmed cases with recorded onset date $t_i \le T_{\text{end}}$:
$$\widehat{\text{CHR}} = \frac{H_{\text{obs}}}{\sum_i F_{\text{OA}}(T_{\text{end}} - t_i + 0.5)}, \qquad \widehat{\text{CFR}} = \frac{D_{\text{obs}} / (1 - \hat p_{\text{blank,out}})}{\sum_i F_{\text{OD}}(T_{\text{end}} - t_i + 0.5)}$$

Apply the identical delay + blanking formula separately to admitted (`!is_na(hospital)`) and non-admitted (`is_na(hospital)`) confirmed cases for **HFR** and **Non-Hospitalized CFR** (cross-checking HFR with Weibull `Admission -> Death`, and CFR with Weibull, Lognormal, and complete cohorts $\ge 20\text{ d}$ and $\ge 16\text{ d}$).

### 1,000-Draw Joint Parametric Bootstrap
- **Primary CFR (`B = 1000`)**:
  1. Draw $\theta_{\text{OD}}^{(b)} \sim \mathcal{N}(\hat\theta_{\text{OD}}, \widehat\Sigma_{\text{OD}})$ and compute $N_{\text{eff}}^{(b)} = \sum_i F_{\text{OD}}(T_{\text{end}} - t_i + 0.5; \theta_{\text{OD}}^{(b)})$.
  2. Draw blanking rate from Jeffreys Beta: $p_{\text{blank}}^{(b)} \sim \operatorname{Beta}(n_{\text{blank,out}} + 0.5,\; \max(1, n_{\text{with\_dt\_out}} - n_{\text{blank,out}}) + 0.5)$.
  3. Draw $D^{(b)} \sim \operatorname{Poisson}(D_{\text{obs}})$ and set $\text{CFR}^{(b)} = \frac{D^{(b)} / (1 - p_{\text{blank}}^{(b)})}{N_{\text{eff}}^{(b)}}$.
- **Primary CHR (`B = 1000`)**: Jeffreys Beta draws $\operatorname{Beta}(H_{\text{obs}} + 0.5,\; \max(1, N_{\text{eff,OA}} - H_{\text{obs}}) + 0.5)$.
- Take 2.5th and 97.5th percentiles for 95% CIs.

---

## 4. Non-Parametric Cross-Validation: IPW Aalen–Johansen Competing Risks

Code confirmed cases with onset dates as `0 = truly pending (censored)`, `1 = recovered`, `2 = died`, `-1 = resolved with blank outcome (date_outcome present, outcome missing)`.
1. **Exclude** both `status == -1` AND resolved cases missing `date_outcome` (`status >= 0 && (status == 0 || !is_na(date_outcome))`).
2. Set follow-up time `t_ev = max(0.5, T_end - date_onset)` if censored, else `max(0.5, date_outcome - date_onset)`.
3. Assign double-blanking inverse probability weights:
   - Known resolved (`status in {1, 2}`): $w_i = \frac{1}{(1 - \hat p_{\text{blank,out}})(1 - \hat p_{\text{blank,dt}})}$.
   - Truly pending (`status == 0`): $w_i = 1.0$.
4. Compute weighted Aalen–Johansen cumulative incidence functions for death and recovery with robust/Greenwood 95% CIs. Tail death CIF must agree with primary parametric CFR within `<= 1.0 pp`.

---

## 5. IFR / IHR Propagation, Serosurvey Bound & 2D Sensitivity Grid

- **Serosurvey ascertainment ceiling**: Link `serosurvey` to `contacts` on `(contact_name == to, named_by == from)`. Apply Rogan–Gladen $p_{\text{RG}} = (p_{\text{pos}} + \text{Sp} - 1) / (\text{Se} + \text{Sp} - 1)$ and $\rho_{\text{sero,contacts}} = \text{mean}(\text{was\_case}) / p_{\text{RG}}$ **only** when explicit `sero_se` and `sero_sp` in $(0, 1]$ with $\text{Se} + \text{Sp} > 1$ are supplied (zero invented defaults). Because contacts are actively traced, $\rho_{\text{sero,contacts}}$ is an **upper bound** on community-wide ascertainment $\rho$.
- **Ascertainment prior**: Use upstream `forecasting` `parameter_estimates.csv` (`ascertainment (rho)` row) if provided; otherwise default logit-normal prior centered at `rho_med = 0.35`, `[0.20, 0.50]` (`Serosurvey-anchored prior`).
- **2,000-draw MC propagation**: Draw $\rho^{(b)} = \operatorname{logit}^{-1}\!\big(\mathcal{N}(\operatorname{logit}(\rho_{\text{med}}),\; [(\operatorname{logit}(\rho_{\text{hi}}) - \operatorname{logit}(\rho_{\text{lo}}))/(2\cdot 1.96)]^2)\big)$, multiply by resampled $\text{CFR}^{(b)}$ and $\text{CHR}^{(b)}$ for IFR and IHR 95% CrIs.
- **2D sensitivity grid (10 rows)**: Cross 5 ascertainment levels `{0.20, 0.25, 0.30, rho_med, rho_sero_contacts_or_0.50}` × 2 death-capture rates `{1.0, city_inv_rate}`, scaling by $\rho / c_{\text{fatal}}$.

---

## 6. Continuous Age-Severity Splines, Risk Factors & Death Reconciliation

- **Continuous U-shaped age curves** (penalized thin-plate / B-spline GAM, `k = 8`, REML):
  - **CHR**: `hospitalized ~ s(age, k = 8)` (binomial logit) on confirmed cases with `date_onset <= T_end - 4` (complete onset-to-admission follow-up).
  - **CFR**: `died ~ s(age, k = 8) + offset(log(max(1e-4, f_od * (1 - p_blank_out))))` (Poisson log) on all confirmed cases with onset date.
  - Benchmark both against linear-age GLMs (`hosp ~ age` binomial; `died ~ age + offset(...)` Poisson) and record `delta_aic_chr` (`< -10`) and `delta_aic_cfr` (`< -2`).
- **Multivariable risk factors**: Adjust for `age_group` (ref `"15-64"`), `sex` (ref `"f"`), `health_zone` (ref first zone), and continuous `week_num = (date_onset - min(date_onset)) / 7` — binomial GLM (OR) for CHR, Poisson GLM with `offset(log(max(1e-4, f_od)))` (RR) for CFR. When a referral hospital is detected, run Poisson GLM on hospitalized cases comparing `"Other local hospital"` (ref), `"<ref_ward> (local)"`, and `"<ref_ward> (referred)"`.
- **Clean domain boundary**: Never embed TND VE or crude VE inside `severity-estimation` — delegate all causal VE to `intervention-effectiveness`.
- **Death reconciliation invariant**: Separate `"All deduplicated deaths by case_type"`, `"Confirmed deaths by hospitalization status"` (exact 2 rows when `has_hospital`, summing to `deaths_confirmed`), and `"Confirmed deaths by health zone"` so `"Not a case"` background deaths are never mixed into outbreak CFR.

---

## 7. Cross-Language Implementation & Package Ecosystem Map

| Language | `from_scratch` (minimal deps) | `existing_packages` / `hybrid` |
|---|---|---|
| **Python** | `numpy` + `scipy` (interval-censored MLE, bootstrap, weighted Aalen–Johansen, penalized B-spline IRLS) | `scipy.optimize`, `statsmodels` (GLM/GLMGam), `pygam`, `lifelines` (Aalen–Johansen) |
| **R** | Base R (`optim`, `glm`, custom AJ competing-risks accumulator) | `mgcv::gam`, `survival::survfit`, `numDeriv`, `data.table` |
| **Julia** | `Distributions.jl` + `Optim.jl` + `LinearAlgebra` | `Survival.jl`, `GLM.jl`, `Optim.jl`, `ForwardDiff.jl` |
