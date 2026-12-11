# Implementation Blueprint: Clinical Severity Estimation (`severity-estimation`)

This document records the exact statistical equations, coding patterns, and numerical/methodological traps discovered and solved when building the severity pipeline.

---

## 0. Format-Agnostic Data Ingestion & Cross-Format Traps

Never assume inputs arrive as an `.xlsx` workbook or with fixed filenames. `scripts/load_surveillance_data.R` discovers tables across `.csv`, `.csv.gz`, `.tsv`, `.parquet`, `.feather`, `.json`, `.ndjson`, `.xlsx`/`.xls`, `.sqlite`/`.db`, `.duckdb`, `.rds`/`.rdata`, `.dta`/`.sav`/`.sas7bdat`, and `.zip` archives using filename synonyms and column-signature fallback.

### Cross-Format Traps Solved
1. **Empty string `""` vs `NA` in CSV/TSV/JSON/SQLite**: Excel readers return `NA` for blank cells, whereas CSV/SQLite/Stata readers often return `""`. Without converting `""`/`"null"` to `NA_character_`, `!is.na(hospital)` falsely marks every patient as hospitalized and union-find deduplication fails. `normalize_table()` converts blank strings to `NA_character_` before any analysis.
2. **SQLite `0/1` integer booleans**: SQLite stores logical columns like `contacts$was_case` as `0`/`1` integers (and CSV/JSON may store `"TRUE"`/`"FALSE"`). `parse_logical_safe()` standardizes all boolean variants to R logicals.
3. **Parquet/Feather fallback chain**: Tries R `arrow` → R/CLI `duckdb` → Python `pyarrow`/`polars`/`pandas`/`duckdb` bridge, failing loudly with an actionable install hint if none exist.

---

## 1. Fast Staged Deduplication & Blanking Audit

### Deduplication Performance Pattern
Line lists with partial duplicate records can have 50,000+ rows. Running `lapply(.SD, first_non_na)` across all groups in `data.table` is slow (~45–60s). Split singletons from multi-row clusters after union-find:

```r
ll_raw[, grp := vapply(seq_len(n_raw), find_root, integer(1))]
ll_raw[, grp_n := .N, by = grp]
co <- rbindlist(list(
  ll_raw[grp_n == 1L, ..keep_cols],
  ll_raw[grp_n > 1L, lapply(.SD, first_non_na), by = grp, .SDcols = keep_cols][, ..keep_cols]
))
```
This collapses only multi-row clusters (~1,000–2,000 groups) and runs in **< 2 seconds**.

### Blanking Audit (MCAR Check)
Two independent missingness mechanisms operate on `outcome` and `date_outcome`:
1. **Pending outcomes** (right-truncation): recent cases whose outcome has not yet occurred by $T_{\text{end}}$ (both `outcome` and `date_outcome` are `NA`).
2. **Random field blanking**: resolved cases where `date_outcome` is recorded, yet `outcome` is randomly blanked (`NA`), or vice versa.

Estimate the empirical outcome-blanking probability directly from resolved confirmed cases:
$$p_{\text{blank,out}} = \frac{\#\{\text{confirmed}: \text{date\_outcome} \neq \text{NA} \land \text{outcome} = \text{NA}\}}{\#\{\text{confirmed}: \text{date\_outcome} \neq \text{NA}\}}$$

Similarly check `hospital` vs `date_admission`: `date_admission` often has substantial random blanking (~10–25%), whereas `hospital` has ~0% blanking. **Always define hospitalization via `!is.na(hospital)`** for CHR and HFR, and reserve `date_admission` solely for delay intervals (`Onset → Admission`, `Admission → Death`, `Admission → Recovery`).

---

## 2. Right-Truncated Delay Distributions (Safe MLE Optimization)

For each clinical interval $d_i = t_{\text{event},i} - t_{\text{start},i} \ge 0$ observed before cut-off $T_{\text{end}}$, the maximum observable delay is $u_i = T_{\text{end}} - t_{\text{start},i} + 0.5$. The right-truncated log-likelihood for parametric family $f(\cdot; \theta)$ with CDF $F(\cdot; \theta)$ is:
$$\ell(\theta) = \sum_{i=1}^{n} \Big[ \log f(d_i + 0.5; \theta) - \log F(u_i; \theta) \Big]$$
(using the $+0.5$ day continuity correction for integer-day dates so $d_i = 0$ is valid for Gamma, Weibull, and Lognormal).

### Trap Solved: Singular Finite-Difference BFGS Hessian
Calling `optim(..., method = "BFGS", hessian = TRUE)` directly on truncated log-likelihoods frequently produces a singular or non-positive-definite Hessian, crashing covariance inversion (`solve(H)`).
**Fix**:
1. Warm-start on unconstrained log-parameters (`log(shape), log(rate)` for Gamma; `log(shape), log(scale)` for Weibull; `meanlog, log(sdlog)` for Lognormal) with **`Nelder-Mead`**.
2. Polish with **`BFGS`**.
3. Compute the Hessian at the optimum via **`numDeriv::hessian()`** and wrap `solve(H)` in a safe fallback (`MASS::ginv` or ridge jitter) so CIs and bootstrap draws never crash.

---

## 3. Delay + Blanking-Adjusted Primary Estimators & Joint Bootstrap

### Primary Estimators
For confirmed cases with recorded onset date $t_i \le T_{\text{end}}$:
- **Case Hospitalization Ratio (CHR)**:
  $$\widehat{\text{CHR}} = \frac{H_{\text{obs}}}{\sum_{i} F_{\text{OA}}(T_{\text{end}} - t_i + 0.5)}$$
  (No blanking divisor needed because `hospital` has 0% blanking.)
- **Case Fatality Ratio (CFR)**:
  $$\widehat{\text{CFR}} = \frac{D_{\text{obs}} / (1 - \hat{p}_{\text{blank,out}})}{\sum_{i} F_{\text{OD}}(T_{\text{end}} - t_i + 0.5)}$$
- **Hospital Fatality Ratio (HFR)** and **Non-Hospitalized CFR**:
  Apply the identical delay + blanking formula separately to the admitted subset (`!is.na(hospital)`) and the non-admitted subset (`is.na(hospital)`). Cross-check HFR using the `Admission → Death` Weibull CDF over admitted cases with known `date_admission`.

### Trap Solved: Under-Coverage from Ignoring Delay & Blanking Variance
A naive binomial Wald CI around $\widehat{\text{CFR}}$ ignores uncertainty in both $\hat{\theta}_{\text{OD}}$ (from the truncated delay MLE) and $\hat{p}_{\text{blank,out}}$.
**Fix**: Run a **1,000-draw joint parametric bootstrap**:
1. Draw $\theta^{(b)} \sim \mathcal{N}(\hat{\theta}, \widehat{\Sigma}_{\text{MLE}})$ via `MASS::mvrnorm` and recompute effective denominator $N_{\text{eff}}^{(b)} = \sum_i F_{\text{OD}}(T_{\text{end}} - t_i + 0.5; \theta^{(b)})$.
2. Draw $p_{\text{blank}}^{(b)} \sim \text{Binomial}(n_{\text{dt}}, \hat{p}_{\text{blank,out}}) / n_{\text{dt}}$.
3. Draw $D^{(b)} \sim \text{Binomial}\big(\text{round}(N_{\text{eff}}^{(b)}), \min(\widehat{\text{CFR}}(1 - p_{\text{blank}}^{(b)}), 0.99)\big)$ and compute $\text{CFR}^{(b)} = \frac{D^{(b)} / (1 - p_{\text{blank}}^{(b)})}{N_{\text{eff}}^{(b)}}$.
4. Take the 2.5th and 97.5th percentiles of $\{\text{CFR}^{(b)}\}$.

---

## 4. Non-Parametric Cross-Validation: IPW Aalen-Johansen Competing Risks

### Trap Solved: Including Blank-Outcome Resolved Cases as Censored
In `survival::survfit(Surv(time, status) ~ 1)` with competing risks (`0 = censored`, `1 = died`, `2 = recovered`), resolved cases whose `outcome` was randomly blanked (`!is.na(date_outcome) & is.na(outcome)`) are **not** censored—their outcome happened, it was just erased. Treating them as censored at $T_{\text{end}}$ artificially inflates the risk set and biases CFR downward.
**Fix**:
1. **Exclude** blank-outcome resolved cases from the competing-risks dataset.
2. Assign inverse probability weights:
   - Known resolved cases (`died` or `recovered`): $w_i = \frac{1}{1 - \hat{p}_{\text{blank,out}}}$
   - Truly pending cases (`is.na(date_outcome) & is.na(outcome)`), right-censored at $T_{\text{end}} - t_i + 0.5$: $w_i = 1.0$.
3. Extract `pstate[, "died"]` at the tail (e.g., max follow-up day) with Greenwood/robust 95% CIs. This should closely match the parametric delay+blanking-adjusted CFR (within $\le 1$ percentage point).

---

## 5. IFR / IHR Propagation & Sensitivity Grid

Given ascertainment $\rho = P(\text{confirmed case} \mid \text{infected})$ (from a companion SEIRV posterior or serosurvey-anchored prior):
$$\text{IFR} = \frac{\rho \cdot \text{CFR}}{c_{\text{fatal}}}, \qquad \text{IHR} = \rho \cdot \text{CHR}$$
where $c_{\text{fatal}} \in (0, 1]$ is the probability that an outbreak death is ascertained as a confirmed case (default $c_{\text{fatal}} = 1.0$, with sensitivity at $0.9$ and $0.8$).

### Trap Solved: Confusing Bound Direction on $\rho$
In `serosurvey` linked to `contacts`, contacts are actively traced—so the ascertainment rate among seropositive contacts $\rho_{\text{sero}} = \frac{P(\text{was\_case})}{p_{\text{RG}}}$ (where $p_{\text{RG}} = \frac{p_{\text{pos}} + Sp - 1}{Se + Sp - 1}$) is an **upper bound** on community-wide ascertainment $\rho$. Consequently, $\rho_{\text{sero}} \times \text{CFR}$ is an **upper bound** on IFR (assuming $c_{\text{fatal}} = 1$), while lower community ascertainment yields lower IFR. Always publish the full 2D grid across $\rho \in [0.15, \rho_{\text{sero}}]$ and $c_{\text{fatal}} \in \{1.0, 0.9, 0.8\}$.

---

## 6. Continuous Age-Severity Curves & Multivariable Risk Factors

- **Continuous U-shaped age curves**: Fit `mgcv::gam()` with thin-plate splines `s(age, k = 10)` and `method = "REML"`:
  - For CHR: `hospitalized ~ s(age, k = 10)` with `offset = log(pmax(f_oa, 0.01))` or subsetting to complete onset-to-admission follow-up / weighting.
  - For CFR: `died ~ s(age, k = 10)` using `weights = ifelse(died == 1, 1 / (1 - p_blank_out), 1)` and `offset = log(pmax(f_od, 0.01))` so right-truncation and blanking are respected across age.
- **Multivariable risk factors**: Fit logistic regressions for CHR and CFR (and Poisson/log-binomial or logistic for HFR across hospital tiers) adjusting for `age_group + sex + health_zone + onset_period`.
- **Clean Domain Boundary (No Embedded VE):** Causal vaccine effectiveness (including Hospitalized TND VE) is strictly delegated to `intervention-effectiveness`. Do NOT embed TND VE or crude VE inside `severity-estimation`.
- **No Invented Serosurvey Assay Se/Sp:** Apply Rogan-Gladen contact-prevalence adjustment ONLY when `--sero-se` and `--sero-sp` are explicitly supplied via CLI.
- **Machine-Readable Handoff:** Export `outputs/severity_handoff.json` (overall & age-stratified CHR/CFR + Gamma delay parameters) for `forecasting --severity-file`.

---

## 7. Trap Solved: `data.table` Grouping & Row Recycling in Death Reconciliation

When summarizing confirmed deaths by hospitalization status in `data.table`:
```r
# WRONG: !is.na(hospital) has length .N inside j, causing row recycling!
conf[outcome == "died", .(group = ifelse(!is.na(hospital), "Hospitalized", "Not hospitalized"), deaths = .N), by = .(h = !is.na(hospital))]

# RIGHT: use scalar .BY$h so exactly 2 rows are emitted
conf[outcome == "died", .(group = ifelse(.BY$h, "Hospitalized", "Not hospitalized"), deaths = .N), by = .(h = !is.na(hospital))]
```
Always assert that the `Confirmed deaths by hospitalization status` section has **exact row count = 2** and sums to total confirmed deaths.

---

## 8. Calibrated-vs-Naive Severity Benchmarks (`severity_benchmarks.csv`)

Every severity run exports `outputs/severity_benchmarks.csv` quantifying exact bias reduction against naive baselines:
1. **CFR vs Naive All-Confirmed & Naive Resolved-Only** (right-truncation + blanking + recovery-vs-death speed bias).
2. **CHR vs Naive `date_admission` CHR** (blanked admission dates + right-truncation).
3. **HFR vs Naive All-Admitted HFR** (pending hospital outcomes + blanking).
4. **RT-Adjusted Onset→Death vs Naive Sample Mean** (right-truncation compression bias).
5. **Staged 7-Key Dedup vs Naive Exact `unique()` Dedup** (partial-blanking duplicates).
6. **U-Shaped Age GAM vs Naive Linear-Age GLM** (`delta_AIC` for both CHR and CFR).
