# Language-Neutral Algorithms, Schemas & Verification Specification (`human-review-report`)

Complete mathematical, schema, and completeness-gate specification for implementing all `human-review-report` checks in the user's chosen language (Python, R, Julia, or hand arithmetic) with zero bundled scripts.

---

## 1. Six Independent Crude Cross-Checks (`review/crude_*.csv`)

### Shared Primitives
- **Daily counts**: Strict ISO `YYYY-MM-DD`, sum optional non-negative weight/count column (default 1/row), zero-fill all missing calendar days in `[min_date, max_date]`.
- **Conditional-binomial ratio CI (`ratio_ci(a, b)`)**: Exact Clopper–Pearson 95% CI $[p_{\text{lo}}, p_{\text{hi}}]$ for $a$ out of $a+b$, transformed via $p / (1 - p)$ ($\infty$ if $p_{\text{hi}}=1$ or $b=0$).
- **Wilson 95% CI (`wilson(k, n)`)**: $z=1.96$, $\text{ctr} = \frac{p + z^2/(2n)}{1+z^2/n}$, $h = \frac{z\sqrt{p(1-p)/n + z^2/(4n^2)}}{1+z^2/n}$, clamped to $[0, 1]$.
- **R bracket (`r_bracket(r, Tg)`)**: $[\max(0,\; 1 + r T_g),\; e^{r T_g}]$.

### 1.1 `proportion` (`review/crude_proportion.csv`)
- Weighted proportion $p_w = \sum w_i y_i / \sum w_i$ with Kish effective sample size $n_{\text{eff}} = (\sum w_i)^2 / \sum w_i^2$; 95% Wilson CI at $(p_w n_{\text{eff}}, n_{\text{eff}})$.
- Stratum check: across strata with `n >= 10`, adjusted/standardised model estimate must lie in `[min(st$lo), max(st$hi)]` (warn if outside).
- Schema: `stratum, n, positive, proportion, lo, hi, effective_n`.

### 1.2 `association` (`review/crude_association.csv`)
- Fail if all exposed or all unexposed; apply Haldane `+0.5` to all 4 cells if any cell is 0 for crude/stratum estimates.
- Crude log-scale SEs: OR $\sqrt{1/a+1/b+1/c+1/d}$; RR $\sqrt{1/a - 1/(a+c) + 1/b - 1/(b+d)}$; Wald 95% CI $\exp(\log e \pm 1.96\,\text{SE})$.
- **Exact Mantel–Haenszel** (strata with $n_i = a_i+b_i+c_i+d_i > 1$):
  - **OR (Robins–Breslow–Greenland)**: $R_i = a_i d_i/n_i$, $S_i = b_i c_i/n_i$, $P_i = (a_i+d_i)/n_i$, $Q_i = (b_i+c_i)/n_i$, $\widehat{\text{OR}}_{\text{MH}} = \sum R_i / \sum S_i$,
    $$v = \frac{\sum P_i R_i}{2(\sum R_i)^2} + \frac{\sum (P_i S_i + Q_i R_i)}{2(\sum R_i)(\sum S_i)} + \frac{\sum Q_i S_i}{2(\sum S_i)^2}$$
  - **RR (Greenland–Robins)**: $N_{1i}=a_i+c_i$, $N_{0i}=b_i+d_i$, $\widehat{\text{RR}}_{\text{MH}} = \frac{\sum a_i N_{0i}/n_i}{\sum b_i N_{1i}/n_i}$,
    $$v = \frac{\sum (N_{1i} N_{0i}(a_i+b_i) - a_i b_i n_i)/n_i^2}{(\sum a_i N_{0i}/n_i)(\sum b_i N_{1i}/n_i)}$$
- Confounding matters if $|\log\text{MH} - \log\text{CRUDE}| > \log(1.1)$ (>10% shift). Compare model against MH (if stratified) else crude; `same_dir` uses near-null tolerance `|log(ref)| < 0.05`; warn on opposite direction.
- Schema: `stratum, a, b, c, d, est, lo, hi`.

### 1.3 `cfr` (`review/crude_cfr.csv`)
- Exact Clopper–Pearson 95% CIs for `naive` ($D/n$), `upper bound` ($(D+U)/n$), optional `resolved` ($D/(D+R_v)$), and optional `mature cohort` (`date <= end - min_followup`).
- Agreement bounds: `[naive_lo95, upper_bound_hi95]` (warn if model estimate lies outside).
- Schema: `measure, deaths, denominator, cfr, lo, hi, note, unresolved_share`.

### 1.4 `rt` (`review/crude_rt.csv`)
- Complete 7-day blocks tiled backward from `last = end_date - exclude_last` (default `exclude_last = 7`, `weeks = 8`, `gi_mean >= 0.1`, requires `>= 2` weeks).
- Per week pair: `rc = ratio_ci(cases[i], cases[i-1])`, $r = \ln(\text{rc})/7$, `doubling_days = log(2)/r[1]` (when $r_1 > 0$).
- 4-bound R bracket: point `[R_crude_point_lo, R_crude_point_hi] = r_bracket(r[1], Tg)`; uncertainty-widened `R_crude_lo = r_bracket(r[2], Tg)[1]`, `R_crude_hi = r_bracket(r[3], Tg)[2]`.
- `direction`: `"growing"` (`R_crude_lo > 1`), `"declining"` (`R_crude_hi < 1`), else `"unclear"`.
- Model comparison: filter `reliable == TRUE` if present; take 14-day mean over `[week_start - 7, week_end]` (`>= 7` finite days); label `"within crude range"`, `"same direction, outside range"`, `"DISAGREE"` (warn), or `"no model estimate"`.
- Schema: `week_start, week_end, cases, cases_prev_week, ratio, ratio_lo, ratio_hi, growth_rate, doubling_days, R_crude_lo, R_crude_point_lo, R_crude_point_hi, R_crude_hi, direction [, model_mean, model_direction, agreement]`.

### 1.5 `projection` (`review/crude_projection.csv`)
- `last = end_date - exclude_last` (default 7), `w2` = sum in `(last-7, last]`, `w1` = sum in `(last-14, last-7]` (fail if `w1 + w2 == 0`).
- Horizon $h = 1\dots H$: `flat = w2`, `growth = w2 * ratio[1]^h`, `growth_lo = w2 * ratio[2]^h`, `growth_hi = w2 * ratio[3]^h`.
- Model comparison: sum 7 daily predictions over `(week_ending - 7, week_ending]` (require all 7 finite); compare against `[min(flat, growth_lo), max(flat, growth_hi)]` (`"within naive envelope"`, `"ABOVE: model projects acceleration"`, `"BELOW: model projects slowing beyond flat"`).
- Schema: `week_ending, flat, growth, growth_lo, growth_hi [, model, agreement]`.

### 1.6 `before-after` (`review/crude_before_after.csv`)
- `cut = intervention_date + lag` (default `lag=0`, `window=14`, `exclude_last=7`); pre `[cut - win, cut)`, post `[cut, min(cut + win - 1, last)]` (`>= 5` days each).
- Fit separate quasi-Poisson GLMs `log E[y] = a + r*t`; $\Delta r = r_{\text{post}} - r_{\text{pre}}$, $\text{SE}_\Delta = \sqrt{\text{SE}_{\text{pre}}^2 + \text{SE}_{\text{post}}^2}$, Wald 95% CIs.
- Verdict: `"slowed"` (`hi < 0`), `"accelerated"` (`lo > 0`), else `"no clear change"`.
- Schema: `period (before|after|after - before), from, to, cases, growth_rate, lo, hi [, R_bracket]`.

---

## 2. Convergence, Identifiability & Predictive Diagnostics (`review/diagnostics/`)

1. **Vehtari et al. (2021) rank-normalised split $\hat R$** (requires `>= 2` chains; single chain emits flag `"only one chain: R-hat cannot be computed; run >= 4 chains from dispersed starts for MCMC"`):
   - Split each chain into first & second halves (`floor(n/2) >= 2`), trim to equal length $m$.
   - Blom rank-normalisation across entire matrix $M$ ($N = \text{length}(M)$): $z_{ij} = \Phi^{-1}((r_{ij} - 3/8)/(N + 1/4))$ (average ties).
   - $\hat R_{\text{basic}}(M) = \sqrt{(((n-1)/n)W + B/n)/W}$; $\hat R = \max(\hat R_{\text{basic}}(\text{rank\_norm}(M)),\; \hat R_{\text{basic}}(\text{rank\_norm}(|M - \text{median}(M)|)))$.
2. **Bulk ESS (FFT + Geyer's initial positive sequence)**:
   - On rank-normalised split matrix $M$ ($n \times m, n \ge 4$), compute biased autocovariance per split chain via length-$2n$ zero-padded FFT divided by $2n^2$; $\widehat{\operatorname{var}}^+ = \frac{n-1}{n}W + \mathbb{I}(m>1)\operatorname{var}(\bar M_{\cdot j})$; $\hat\rho_t = 1 - (W - \bar\gamma_t)/\widehat{\operatorname{var}}^+$ ($\hat\rho_0 = 1$); sum consecutive pairs $P_k = \hat\rho_{2k}+\hat\rho_{2k+1}$ while $P_k \ge 0$; $\hat\tau = -1 + 2\sum P_k$; $\text{ESS} = mn / \max(\hat\tau, 1/\log_{10}(mn))$.
   - Auto-exclude chain/iteration/draw metadata columns; flag priority: `R-hat > 1.01`, else `ESS < 400`, else `non-finite draws`.
3. **Covariance / identifiability**: Flag `"Hessian failed"` if any diagonal variance is non-finite or `<= 0`; on positive-variance submatrix convert to correlation matrix $C$, compute condition number $\kappa = \lambda_{\max}(C)/\lambda_{\min}(C)$ (flag if `> 1000`), and flag all parameter pairs with `|C[i,j]| >= 0.8`.
4. **Predictive check (exact 3 flags)**: `side = -1 (y < lo) | +1 (y > hi) | 0 (inside)`, `inside = mean(side == 0)`, `longest_run_outside = max consecutive run of same non-zero side`. Flag if:
   - `inside < level - 0.10` (e.g., `< 85%` for 95% PI),
   - `longest_run_outside >= 5`,
   - `|below - above| > 0.5 * max(1, below + above)` AND `(below + above) >= 5`.
5. **Schemas**: `convergence.csv` (`parameter, mean, sd, q025, median, q975, rhat, ess_bulk, non_finite, flag`), `correlation_draws.csv`, `correlation_vcov.csv`, `predictive_check.csv` (`points, share_inside, nominal, below, above, longest_run_outside`), `diagnostic_flags.txt`, `correlation_draws.png`, `trace.png`.

---

## 3. Automated `HUMAN_REVIEW.md` Completeness Gate

Verify every finished `HUMAN_REVIEW.md` against all 4 machine-checkable rules:
1. **All 9 required `## ` H2 headings present** (case-insensitive): `question|headline`, `data`, `crude|back-of|sanity`, `assumption`, `diagnostic|convergence`, `uncertainty|sensitivity`, `red flag|open question|concern`, `checklist`, `verdict`.
2. **Non-empty bodies**: each of the 9 sections contains `>= 20` non-whitespace characters.
3. **Zero unfilled placeholders**: scan full document for `<[a-z][a-z _/-]*>|TODO|TBD|\?\?\?|XXX` (excluding HTML tags `<br>`, `<details>`, `<summary>`).
4. **Section-specific checks**:
   - *Crude cross-check*: contains at least one digit `[0-9]` AND an agreement word (`agree|consistent|disagree|inconsistent`, ci).
   - *Assumptions*: contains a Markdown table (`\|.*\|`).
   - *Reviewer checklist*: contains at least one checkbox (`- \[[ xX]\]`).
   - *Verdict*: contains exact uppercase token `NOT JUSTIFIED|PARTLY JUSTIFIED|JUSTIFIED`.

---

## 4. Cross-Language Package Map

- **Python**: `from_scratch` (`numpy`, `scipy.stats`, `scipy.fft`) | `existing_packages` (`statsmodels`, `arviz`).
- **R**: `from_scratch` (base `stats`) | `existing_packages` (`posterior`, `coda`).
- **Julia**: `from_scratch` (`Statistics`, `Distributions.jl`, `FFTW.jl`) | `existing_packages` (`MCMCDiagnosticTools.jl`).
