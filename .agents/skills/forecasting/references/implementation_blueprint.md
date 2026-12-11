# Implementation Blueprint & Bug-Prevention Guide: `forecasting`

This technical reference captures the exact equations, empirical checks, and real numerical traps solved during development so any model can verify, adapt, or re-implement the forecasting workflow cleanly.

---

## 0. Format-Agnostic Data Discovery & Cross-Format Hygiene

Never assume inputs arrive as an `.xlsx` workbook or with fixed filenames. `scripts/load_surveillance_data.R` discovers tables across `.csv`, `.csv.gz`, `.tsv`, `.parquet`, `.feather`, `.json`, `.ndjson`, `.xlsx`/`.xls`, `.sqlite`/`.db`, `.duckdb`, `.rds`/`.rdata`, `.dta`/`.sav`/`.sas7bdat`, and `.zip` archives using filename synonyms and column-signature fallback:
- **Empty string `""` vs `NA` trap**: CSV/TSV/JSON/SQLite readers often return `""` where Excel returns `NA`. `normalize_table()` converts `""`/`"null"` to `NA_character_` before deduplication and `!is.na(hospital)` checks.
- **Boolean & date normalization**: SQLite stores booleans (`contacts$was_case`) as `0`/`1` integers; `parse_logical_safe()` and `parse_date_safe()` standardize booleans and dates across all formats.
- **Parquet/Feather fallback chain**: Tries R `arrow` → R/CLI `duckdb` → Python `pyarrow`/`polars`/`pandas`/`duckdb` bridge, failing loudly with an actionable install hint if none exist.

---

## 1. Exploratory Pre-Flight Checks (Run Before Modeling)

1. **Fast Staged 7-Key Deduplication**:
   - Random ~5–6% cell blanking turns duplicate rows into non-identical copies. Exact `duplicated()` misses >60% of them.
   - Use union-find across 7 blocking keys (`id`; `case_name+ward`; and five 6-column combinations of `ward, case_type, age, sex, date_*`), merging two rows iff they agree on every mutually non-blank column and share $\ge 6$ non-blank columns.
   - **Performance trap**: Never apply a custom `first_non_na` reducer across all 50,000+ groups—split `grp_n == 1` (keep untouched) and only collapse `grp_n > 1` (~1,300 groups), then `rbindlist`. Runs in <2 seconds instead of >30 seconds.
2. **Right-Truncation & Un-Truncated Trend Check**:
   - Raw onset counts drop sharply over the last 7–10 days because onset-to-reporting has median ~5 d (95th pct ~13 d) plus ~1 d to test.
   - Verify whether `alerts$validated` minus each ward's pre-outbreak daily mean (`base_w`, first 14 days) matches reporting-test-triangle nowcasted confirmed cases `conf / ((1 - miss_on) * cdf_onset_to_test(lag))`. When they align (~0.95–1.05 ratio), fit the mechanistic model directly to `alerts$validated` (zero right-truncation!).
3. **Empirical Mixing & Natural History Checks**:
   - **Serial interval**: Link `contacts[was_case == TRUE]` to `linelist` on **unique** non-NA names only (excluding shared names), restricted to `onset_from <= cutoff - 16d` to avoid right-truncation bias.
   - **Incubation period**: Interval-censored Gamma MLE on `L = max(0, onset - last_contact)`, `U = onset - first_contact` via `pgamma(U+0.5) - pgamma(max(0, L-0.5))`.
   - **Age mixing**: Cross-tabulate `from_age` vs `to_age` in linked `contacts`. If every row matches population age shares, proportionate mixing + separable age susceptibility `rel_s` is empirically validated.
   - **Mobility matrix**: Check whether `mobility` is *outside-household* contacts only. If so, raw `M_raw` leaks too much infection out of index areas and severely under-predicts them. Blending with within-ward household transmission $M_{\text{eff}} = (1 - \alpha_{\text{mob}}) I + \alpha_{\text{mob}} M_{\text{raw}}$ and estimating $\alpha_{\text{mob}}$ fixes this cleanly.
4. **Upstream Skill Handoffs (Zero Duplication of Rt, Nowcasting, Severity, or Causal VE)**:
   - **Standalone $R_t$**: Never embed Cori/EpiNow2 inside `forecasting`. Pass `--rt-file` (`rt_posterior.csv` from `rt-estimation`) for optional visual overlay alongside internal mechanistic NGM $R_t$.
   - **Nowcasting**: Pass `--nowcast-file` (`daily_nowcast.csv` from `nowcasting`) when available.
   - **Clinical severity**: Pass `--severity-file` (`severity_by_age.csv` / `severity_handoff.json` from `severity-estimation`); standalone fallback is explicitly tagged `Fallback` in `modeling_assumptions.csv`.
   - **Causal Vaccine Effectiveness**: Strictly delegated to `intervention-effectiveness`. Pass `--ve-file` (`intervention_handoff.json` or `ve_estimates.csv`) to set the Tier 2 SEIRV VE prior; in standalone runs or hindcasts, use a neutral weakly informative prior (`--ve-prior-mean`, `--ve-prior-se`) for zero leakage.
   - **Serosurvey assay accuracy**: Never invent `Se`/`Sp` defaults; pass `--sero-se` and `--sero-sp` explicitly when Rogan-Gladen context is needed.
   - **Horizon separation**: Days 1–14 are labeled `Operational Forecast (Days 1-14)`; Days 15+ are labeled `Conditional Scenario (Days 15+)`.

---

## 2. Exact SEIRV Formulation & Numerical Traps

- **Discretization drift trap**: Using `dt = 0.5` d with `p = 1 - exp(-r * dt)` when `r ~ 1.2/d` stretches discrete residence time from `1/r` to `dt / p` (+32% generation-time error!).
  - **Exact fix**: Use **4 substeps/day (`dt = 0.25`)** with exact discrete Erlang-2 probabilities $p_E = 2\cdot dt / L$ ($L = 1.65$ d) and $p_I = 2\cdot dt / D$ ($D = 1.75$ d). Exact discrete mean generation time is $T_g = L + \frac{3}{4} D - \frac{dt}{2} = 2.84$ d, matching empirical serial interval (~2.90 d).
- **Force of infection** (ward $w$, age $a$):
  $$\lambda_{w,a}(t) = \beta \cdot s_a \sum_{j=1}^{W} M_{\text{eff}}[w,j] \frac{I_{1,j,\bullet}(t) + I_{2,j,\bullet}(t)}{N_j}$$
  Unvaccinated susceptibles $S_{\text{unv}}$ experience $\lambda_{w,a}$; effectively vaccinated susceptibles $S_{\text{vac}}$ (14-day lag from vaccination) experience $(1 - \text{VE})\lambda_{w,a}$.
- **Joint 9-parameter log-posterior**:
  1. Negative Binomial on ward × day `alerts$validated`: $\mu_{t,w} = \text{base}_w + \rho (p_{\text{inv},w}/\bar{p}_{\text{inv}}) I^{\text{onset}}_{t,w}$.
  2. Multinomial on daily city-wide age-stratified confirmed cases (identifies $s_{0\text{-}4}, s_{5\text{-}14}, s_{65+}$ without double-counting volume).
  3. Empirical priors: $\log(1-\text{VE}) \sim \mathcal{N}(\hat\beta_{\text{TND}}, \hat\sigma^2_{\text{TND}})$ (with logit Jacobian $+\log(\text{VE})$), $\rho \sim \text{Beta}(7, 13)$ (with Jacobian $+\log(\rho(1-\rho))$), plus weakly informative regularization.
- **Posterior sampling**: `Nelder-Mead` → `BFGS` MAP → `numDeriv::hessian` → 5,000-draw Student-$t_7$ Self-Normalized Importance Sampling (SNIS); if Kish ESS < 250 or Hessian is non-PD, automatically run 12,000-iteration Random-Walk MH MCMC (2,000 burn-in, thinned to 500 draws).
- **Exact Next-Generation Matrix $R_0$ and daily $R_t$**:
  $$s^{\text{eff}}_w(t) = \frac{1}{N_w}\sum_{a=1}^4 s_a \left(S_{\text{unv},w,a}(t) + (1-\text{VE})S_{\text{vac},w,a}(t)\right), \qquad K_{w,j}(t) = \beta \cdot D \cdot s^{\text{eff}}_w(t) \cdot M_{\text{eff}}[w,j]$$
  $R_t(t) = \rho_{\text{spec}}(K(t))$ (dominant eigenvalue of $K(t)$), evaluated daily across all 500 draws.
- **Clinical burden convolutions & bed-lag insight**:
  - Convolve ward/age confirmed onset cases with: zone-specific `onset->reporting` PMF; RT-adjusted Gamma `onset->admission` PMF × Beta-sampled $\text{CHR}_a$; RT-adjusted Gamma `onset->death` PMF × Beta-sampled delay-+blanking-adjusted $\text{CFR}_a$; and weighted RT-adjusted hospital LOS survival $S_{\text{LOS}}(d)$ + steady-state non-case occupancy (`noncase_adm/day × noncase_LOS`) + referral-hospital routing.
  - Because `onset->admission` (~2.2 d) is faster than `onset->reporting` (~5.5 d), modeled current bed occupancy legitimately exceeds line-list-only counts—always explain this gap and advise verification against live hospital bed returns.
- **Renewal benchmark degeneracy trap**: Seeding on a single day with unconstrained $R_0 = e^\theta$ lets `Nelder-Mead` collapse into $R_0 < 1$ (fitting only background alerts). Fix: seed exponentially over 3 days and bound $R_0 = 1.05 + e^\theta$.
- **Plot polish**: Place bar annotations at `y = ifelse(is.na(hi95), est, hi95)` so text never crosses 95% error bars.

---

## 5. Proper Probabilistic Scoring & Naive Forecast Baselines

Every hindcast (`14d` and `7d`) scores the primary SEIRV model against 3 explicit naive baselines and the Renewal benchmark in `outputs/forecast_benchmarks.csv`:
- **Weighted Interval Score (WIS)**: exact Bracher et al. (2021) proper scoring rule across median + 50%/80%/95% central PIs ($\alpha \in \{0.50, 0.20, 0.05\}$). Relative WIS `< 1.0` proves probabilistic skill over the baseline.
- **Fast $O(B \log B)$ CRPS**: $\frac{1}{B}\sum_i |x_{(i)} - y| - \frac{1}{B^2}\sum_i (2i - B - 1) x_{(i)}$.
- **Naive baselines**: (1) **Flat Persistence** (CDC Forecast Hub random walk with SD $\sigma_{\Delta}\sqrt{h}$), (2) **Unconstrained Log-Linear Extrapolation** (14-day exponential fit), (3) **Raw-Onset Trend** (10-day unadjusted raw onset fit quantifying the reporting-delay cliff), plus (4) **Spatial Uniform Allocation** (population-proportional ward split vs spatial SEIRV ward MAE & Spearman correlation).
