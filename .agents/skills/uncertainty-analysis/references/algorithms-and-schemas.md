# Language-Neutral Algorithms, Schemas & Verification Specification (`uncertainty-analysis`)

Complete mathematical and CSV schema contract for implementing every `uncertainty-analysis` routine in the user's chosen language (Python, R, Julia) with zero bundled scripts.

---

## 1. Distribution Fitting from Reported Intervals (`params_from_ci`)

### Supported Families & Unconstrained Parameterisations
| Family | Natural params `(p1, p2)` | Unconstrained transform `to_natural(theta)` | Support guard |
|---|---|---|---|
| `normal` | `(mean, sd)` | `(theta1, exp(theta2))` | `lo < estimate < hi` |
| `lognormal` | `(meanlog, sdlog)` | `(theta1, exp(theta2))` | `0 < lo < estimate < hi` |
| `gamma` | `(shape, rate)` | `(exp(theta1), exp(theta2))` | `0 < lo < estimate < hi` |
| `weibull` | `(shape, scale)` | `(exp(theta1), exp(theta2))` | `0 < lo < estimate < hi` |
| `beta` | `(shape1, shape2)` | `(exp(theta1), exp(theta2))` | `0 < lo < estimate < hi < 1` |
| `uniform` | `(min, max)` | Analytic: `w = (hi-lo)/level`, `mid = (lo+hi)/2`, `p1 = mid - w/2`, `p2 = mid + w/2` | `lo < hi` |
| `fixed` | `(value, NA)` | Constant | Finite `value` |

- Default `level = 0.95` (`(0, 1]`), `estimate_type = "median"` (`"median" | "mean"`). Unique `name` required.
- **Nonlinear least-squares objective** ($a = (1 - \text{level})/2$, $\text{scale} = \text{hi} - \text{lo}$, $e(\theta) = \text{mean}(\theta)$ or $Q_{0.5}(\theta)$):
  $$J(\theta) = \left(\frac{Q_a(\theta) - \text{lo}}{\text{scale}}\right)^2 + \left(\frac{e(\theta) - \text{estimate}}{\text{scale}}\right)^2 + \left(\frac{Q_{1-a}(\theta) - \text{hi}}{\text{scale}}\right)^2$$
- **Moment initialisers** ($z = \Phi^{-1}(1-a)$, $s_0 = (\text{hi}-\text{lo})/(2z)$, $m_0 = \text{estimate}$):
  - `normal`: $(m_0, \log s_0)$
  - `lognormal`: $(\log m_0, \log\max((\log\text{hi} - \log\text{lo})/(2z), 10^{-3}))$
  - `gamma`: $(\log(m_0^2/s_0^2), \log(m_0/s_0^2))$
  - `weibull`: $k = \max(1.2/(s_0/m_0), 0.2)$, $(\log k, \log(m_0/\Gamma(1+1/k)))$
  - `beta`: $v = \min(s_0^2, 0.9\,m_0(1-m_0))$, $f = m_0(1-m_0)/v - 1$, $(\log\max(m_0 f, 0.05), \log\max((1-m_0)f, 0.05))$
- **3-start Nelder–Mead**: run from `th0`, `th0 + (0.3, -0.3)`, `th0 - (0.3, -0.3)` (`maxit = 5000, reltol = 1e-12`); keep lowest $J$.
- **Mismatch check**: $\text{mismatch} = \max(|Q_a - \text{lo}|, |e - \text{estimate}|, |Q_{1-a} - \text{hi}|)/(\text{hi}-\text{lo})$. Warn if `> 0.05`; flag blank `source`.
- **Schemas**: Input `name, family [, estimate, lo, hi, level, estimate_type, p1, p2, source]`; Output `params_fitted.csv`: `name, family, p1, p2, mean, sd, q025, median, q975, reported_estimate, reported_lo, reported_hi, level, estimate_type, mismatch, source`.

---

## 2. Sampling Design, Iman–Conover Correlations & Sensitivity Analysis

1. **Latin Hypercube Sampling (LHS, `n >= 10`)**: For each column $j$, $U_{ij} = (\pi_j(i) - u_{ij}) / n$ ($\pi_j$ random permutation of $1\dots n$, $u_{ij} \sim U(0,1)$), $X_{ij} = Q_j(U_{ij})$.
2. **Iman–Conover rank-correlation imposition**:
   - Validate target correlation matrix $C$: square, symmetric (`<= 1e-8`), unit diagonal (`<= 1e-8`), entries in `[-1, 1]`, positive definite (`min(eigen(C)) > 0`).
   - Build $n \times k$ Van der Waerden normal scores $S$ where each column is a random permutation of $\Phi^{-1}(i/(n+1))$ ($i=1\dots n$).
   - Compute $E = \operatorname{cor}(S)$, upper Cholesky $Q = \operatorname{chol}(E)$ and $P = \operatorname{chol}(C)$, target scores $T = S Q^{-1} P$.
   - Reorder each column `X[, j] = sort(X[, j])[rank(T[, j], ties = "first")]` (preserves exact marginals while matching rank correlation $C$).
3. **Joint draw resampling**: Forbid name collisions with fitted params; warn if `< 100` rows; sample $n$ row indices uniformly (without replacement if `nrow >= n`, else with replacement) and bind columns.
4. **One-way tornado rows appended to `design.csv`**: `base` (50% quantile / sample median for every parameter), plus `low` (`0.025` quantile) and `high` (`0.975` quantile) for each non-`fixed` parameter.
5. **Sensitivity indices**:
   - **PRCC & $p$-value**: Drop constant/non-numeric columns; rank-transform $X, y$; regress $R_j$ and $r_y$ on $R_{-j}$; $r = \operatorname{cor}(e_x, e_y)$; $\text{df} = n - 2 - (p - 1)$; $t = r\sqrt{\text{df}/\max(1 - r^2, 10^{-12})}$; two-sided $p = 2\,P(T_{\text{df}} \le -|t|)$.
   - **Binned first-order variance share ($\hat S_1$)**: Rank-bin $x$ into $B = \max(5, \min(50, \lfloor\sqrt{n}\rfloor))$ equal-size bins; $V_{\text{raw}} = \frac{1}{n-1}\sum_b w_b(m_b - \bar y)^2$, noise bias $V_{\text{noise}} = V_y\frac{B-1}{n-1}$, $\hat S_1 = \max(0, (V_{\text{raw}} - V_{\text{noise}})/V_y)$.
   - **Monte Carlo SE (`mc_se_q975`)**: When `> 50` finite draws, evaluate KDE density $\hat f(q_{0.975})$ (`512` grid points), $\text{MCSE} = \sqrt{0.975\cdot 0.025 / n} / \max(\hat f(q_{0.975}), 10^{-12})$.
   - **Tornado crossing**: `swing = |at_high - at_low|`; `crosses_threshold = (min(at_low, at_high) < thr) != (max(at_low, at_high) < thr)`.
6. **CSV schemas & plot**:
   - `design.csv`: `run, type (sample|base|low|high), varied, <param cols...>`
   - `outputs.csv`: `run, <numeric output cols...>` (`>= 10` sampled rows)
   - `output_summary.csv`: `output, n, mean, sd, q025, q25, median, q75, q975 [, p_above], mc_se_q975, non_finite`
   - `sensitivity_indices.csv` (sorted by `output, -|prcc|`): `output, parameter, prcc, p_value, first_order_share`
   - `tornado.csv` (sorted by `output, -swing`): `output, parameter, base, at_low, at_high, swing, crosses_threshold`
   - `sensitivity_<output>.png`: 2-panel (left tornado low/high bars + dashed base + red threshold; right horizontal PRCC coloured dark if $p < 0.05$).

---

## 3. Multi-Model Comparison & Mixture (`combine_models`)

- Requires `>= 2` draw tables and non-negative weights summing $> 0$ (normalised to 1 per group).
- Draw **`4,000`** mixture samples per group by sampling model $k \sim \operatorname{Categorical}(w)$ and picking one draw uniformly from model $k$ (`model = "MIXTURE", weight = 1`).
- **Disagreement metrics**:
  - `intervals_disjoint = max(q025) > min(q975)`
  - `spread_vs_interval = (max(median) - min(median)) / mean(q975 - q025)`
  - `conclusion_differs` (when threshold given): classify each model `"above"` if `p_above > 0.9`, `"below"` if `p_above < 0.1`, else `"unclear"`; `TRUE` iff `> 1` distinct side.
- **Schemas**: `model_summaries.csv` (`group, model, weight, n, mean, sd, q025, q25, median, q75, q975 [, p_above]`) and `model_disagreement.csv` (`group, models, median_min, median_max, spread_vs_interval, intervals_disjoint, conclusion_differs`).

---

## 4. Quantitative Bias Analysis (`evalue` & `misclass`)

### 4.1 VanderWeele & Ding (2017) E-Value
- Scale conversion `to_rr(x, type, rare)`: `RR` or `rare == TRUE` -> $x$; common `OR` -> $\sqrt{x}$; common `HR` -> $\frac{1 - 0.5^{\sqrt{x}}}{1 - 0.5^{\sqrt{1/x}}}$.
- If $\text{RR} < 1$, invert $\text{RR} \leftarrow 1/\text{RR}$; $E(\text{RR}) = \text{RR} + \sqrt{\text{RR}(\text{RR}-1)}$.
- CI E-value: `1` if $\text{lo} \le 1 \le \text{hi}$; else $E(\text{lo})$ if $\text{RR} > 1$; else $E(\text{hi})$.
- Schema: `type, estimate, rr_scale, evalue_estimate, evalue_ci`. (Verification benchmark: RR 3.9 [1.8–8.7] -> $E_{\text{est}} = 7.26$, $E_{\text{CI}} = 3.00$.)

### 4.2 Probabilistic 2×2 Misclassification Bias Analysis
- Cells: $a$ (exposed cases), $b$ (unexposed cases), $c$ (exposed non-cases), $d$ (unexposed non-cases); default `n = 10,000` draws (`>= 100`).
- Bias parameter distributions on $[0, 1]$: scalar, `beta(a, b)`, `uniform(min, max)`, `triangular(min, mode, max)` (inverse CDF: $f = (\text{mode}-\text{min})/(\text{max}-\text{min})$; $\text{min} + \sqrt{u(\text{max}-\text{min})(\text{mode}-\text{min})}$ if $u < f$, else $\text{max} - \sqrt{(1-u)(\text{max}-\text{min})(\text{max}-\text{mode})}$).
- Conventional OR: Haldane `+0.5` if any cell is 0; $\text{SE}(\log\text{OR}) = \sqrt{\sum 1/\max(\text{cell}, 0.5)}$.
- Algebraic correction $\text{corr}(X, N, \text{Se}, \text{Sp}) = \frac{X - (1-\text{Sp})N}{\text{Se}+\text{Sp}-1}$:
  - `exposure`: $A = \text{corr}(a, a+b, \text{Se}_1, \text{Sp}_1), B = (a+b)-A$; $C = \text{corr}(c, c+d, \text{Se}_0, \text{Sp}_0), D = (c+d)-C$.
  - `outcome`: $A = \text{corr}(a, a+c, \text{Se}_1, \text{Sp}_1), C = (a+c)-A$; $B = \text{corr}(b, b+d, \text{Se}_0, \text{Sp}_0), D = (b+d)-B$.
- Validity mask: `A, B, C, D > 0` and `Se1 + Sp1 > 1` and `Se0 + Sp0 > 1` (warn if `< 50%` valid; error if 0 valid).
- $\text{OR}_{\text{sys}} = \frac{AD}{BC}$; $\text{OR}_{\text{tot}} = \exp(\log\text{OR}_{\text{sys}} + \mathcal{N}(0, 1/A + 1/B + 1/C + 1/D))$.
- Output schema (3 rows: `conventional (random error only)`, `bias-adjusted (systematic only)`, `bias-adjusted (systematic + random)`): `analysis, median, lo, hi`.

---

## 5. Multiple Imputation Pooling (`pool_imputations` — Rubin + Barnard–Rubin)

Requires `m >= 2` imputations per `term`, finite `estimate` and `se >= 0`:
$$\bar Q = \text{mean}(\hat Q_i),\quad W = \text{mean}(\text{SE}_i^2),\quad B = \operatorname{var}(\hat Q_i),\quad T = W + (1 + 1/m)B,\quad \lambda = \frac{(1+1/m)B}{T}$$
$$\nu_{\text{old}} = \frac{m - 1}{\lambda^2},\quad \nu_{\text{obs}} = \frac{\nu_{\text{com}} + 1}{\nu_{\text{com}} + 3}\nu_{\text{com}}(1 - \lambda),\quad \nu = \left(\frac{1}{\nu_{\text{old}}} + \frac{1}{\nu_{\text{obs}}}\right)^{-1}$$
95% CI: $\bar Q \pm t_{0.975, \nu}\sqrt{T}$ ($z_{0.975}$ when $\lambda = 0$). Warn if `frac_missing_info > 0.30` or `m < ceil(100 * frac_missing_info)`.
- Schema: `term, m, estimate, se, lo, hi, within_var, between_var, frac_missing_info, df, se_complete_case_like [, exp_estimate, exp_lo, exp_hi]`.

---

## 6. Verification Tolerances & Cross-Language Package Map

- **Conformance checks**: `params_from_ci` recovers true params `< 1%` relative error & `mismatch < 1e-3`; Iman–Conover achieves target Spearman within `±0.05`; binned $\hat S_1$ matches analytic shares within `±0.05`; E-value matches RR 3.9 [1.8–8.7] -> 7.26 / 3.00; Rubin's rules variance exact to `1e-9`.
- **Cross-language packages**:
  - **Python**: `from_scratch` (`numpy`, `scipy.stats`, `scipy.optimize`) | `existing_packages` (`scipy.stats.qmc`, `SALib`, `statsmodels`).
  - **R**: `from_scratch` (base `stats`) | `existing_packages` (`lhs`, `sensitivity`, `EValue`, `mice`).
  - **Julia**: `from_scratch` (`Distributions.jl`, `Optim.jl`, `LinearAlgebra`) | `existing_packages` (`QuasiMonteCarlo.jl`, `GlobalSensitivity.jl`).
