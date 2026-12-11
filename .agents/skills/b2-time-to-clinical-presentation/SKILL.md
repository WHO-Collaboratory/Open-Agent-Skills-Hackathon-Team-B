---
name: b2-time-to-clinical-presentation
description: Estimate and characterize time from symptom onset to clinical presentation, hospital admission, surveillance reporting, and laboratory testing from outbreak line lists. Adjusts for right-truncation and interval censoring during active outbreaks via untruncated cohorts and right-truncated discrete MLE (Gamma, Log-normal, Weibull), evaluates care-pathway event ordering, quantifies spatial, demographic, clinical, and temporal heterogeneity, and exports parametric delay distributions for downstream nowcasting and transmission modelling.
---

# Time to Clinical Presentation Analysis

## Inputs
- **Required**:
  - **Case line list** (table/sheet in `.duckdb`, `.xlsx`, `.csv`, `.parquet`, `.sqlite`, or `.rds`): individual-level records containing at minimum:
    - **Symptom onset date** (e.g., `date_onset`, `onset_date`)
    - **At least one presentation/care-pathway date**: clinical consultation/visit date (`date_visit`, `date_presentation`), hospital admission date (`date_admission`, `date_hospitalization`), and/or surveillance notification/reporting date (`date_reporting`, `date_notification`).
    - **Extract or data-cutoff date** ($T_{\text{cutoff}}$): either stated by the user/metadata or inferred as the maximum reporting/admission/testing date in the dataset (explicitly logged).
- **Optional (auto-detected and used if present)**:
  - **Record identifier** (`id`, `case_id`) and **case classification** (`case_type`, distinguishing confirmed, probable/suspected, and ruled-out non-cases).
  - **Laboratory test date** (`date_test`, `date_sample`) to decompose pre-presentation delay vs. diagnostic turnaround delay.
  - **Stratification variables**: geography (e.g., `ward`, `district`, `health_zone`), demographics (`age` or `age_group`, `sex`), clinical severity (`hospitalized`, `hospital`, `icu`), `outcome` (`died`, `recovered`, pending), and `vaccination_status`.
  - **Spatial boundary file** (`.geojson`, `.gpkg`, `.shp`) for mapping spatial heterogeneity in presentation delays.
  - **User parameters**: candidate parametric families (default: `Gamma`, `Log-normal`, `Weibull`), timeliness thresholds (default: $\le 2$ days, $\le 5$ days, $> 7$ days), untruncated observation buffer $d_{\max}$ (default: $\ge 14$–$21$ days or empirical P95–P99 of early cohorts), and minimum stratum sample size (default: $n \ge 20$).

## Tools and resources
- **Python** (e.g., via `uv run --with duckdb --with pandas --with scipy --with matplotlib --with openpyxl`):
  - `duckdb` / `pandas` / `openpyxl` for data ingestion and auditable deduplication
  - `scipy.optimize`, `scipy.special` (`gammainc`, `ndtr`), and `scipy.stats` for fast right-truncated interval-censored MLE, AIC comparison, multinomial bootstrap 95% CIs, and non-parametric group tests (Kruskal-Wallis, Mann-Whitney U)
  - `matplotlib` (and `geopandas` or `matplotlib.patches` for GeoJSON) for distribution, temporal, spatial, and clinical figures
- **R** (alternative): `DBI`, `duckdb`, `dplyr`, `lubridate`, `epidist`, `primarycensored`, `fitdistrplus`, `survival`, `sf`, `ggplot2`
- **Performance tip**: Aggregate identical `(delay, max_obs_window)` pairs with integer frequency counts before numerical optimization and use multinomial resampling on the aggregated counts for bootstrap CIs—mathematically identical to row-level MLE/bootstrap and orders of magnitude faster on large line lists.

## Instructions

1. **Discover schema, map care-pathway dates, and validate timeline integrity**
   - Inspect all available tables/sheets and any data dictionary. Map columns to canonical roles (`record_id`, `case_status`, `onset_date`, `visit_date`, `admission_date`, `reporting_date`, `test_date`, geography, demographics, severity/outcome).
   - Clarify **which presentation endpoint(s)** the data actually measure:
     - *Outpatient clinical consultation* (`visit_date − onset_date`), if recorded
     - *Hospital admission / severe presentation* (`admission_date − onset_date`)
     - *Surveillance presentation / notification* (`reporting_date − onset_date`)
     - *First clinical or surveillance contact* ($\min(\text{visit}, \text{admission}, \text{reporting}) - \text{onset\_date}$)
     - *Diagnostic turnaround* (`test_date − reporting_date` and `test_date − onset_date`)
   - **Never conflate surveillance reporting with outpatient clinical care-seeking** if no outpatient visit date exists; state explicitly what each date represents.

2. **Deduplicate, classify cases, and audit anomalies**
   - Deduplicate the line list in auditable stages (exact duplicates, duplicate non-null IDs retaining the most complete row, and null-ID near-duplicates matching on person/location/date keys). Log counts at every stage.
   - Separate **Confirmed** cases (primary analysis), **Confirmed + Probable/Suspected** cases (sensitivity analysis), and ruled-out **Non-cases** (excluded from primary disease parameters, though useful as a comparator for non-specific care-seeking behavior).
   - Audit missing dates (`%` missing onset, reporting, admission, test) and **negative delays** (`presentation_date < onset_date`):
     - Do not silently drop negative delays—count and inspect them (they may indicate pre-symptomatic screening/contact tracing or data-entry errors). Exclude implausible negative values from positive-support parametric fits while documenting their count and cause.
   - **Check care-pathway event ordering**: When both `admission_date` and `reporting_date` exist, compute `admission_date − reporting_date` and report the percentage of hospitalized cases admitted *before*, *on*, or *after* surveillance notification.

3. **Stop and inform the user when prerequisites fail**
   - Stop and ask the user how to proceed if:
     - Fewer than `30` eligible cases have both symptom onset and a presentation date.
     - `> 5%` of delays are negative without an obvious pre-symptomatic screening explanation (indicating swapped or corrupt date columns).
     - The extract cutoff date $T_{\text{cutoff}}$ cannot be determined or the entire outbreak spans fewer days than the typical presentation delay (preventing reliable right-truncation adjustment).
     - Input data appears to be an uncleaned raw export with mixed/ambiguous date formats.

4. **Quantify delays with explicit adjustment for right-truncation and interval censoring**
   - **Why naive estimates fail**: During active (especially exponentially growing) outbreaks, cases with recent symptom onset are only observed if their presentation delay is shorter than $T_i = T_{\text{cutoff}} - t_{\text{onset}, i}$. Pooling all observed delays without adjustment introduces severe downward **right-truncation bias** and creates a false appearance of improving timeliness near the extract date (Kalbfleisch & Lawless, 1989; Linton et al., 2020; Charniga et al., 2024).
   - Report **three complementary estimators** for each primary delay:
     1. **Naive empirical summary** (all observed cases): reported solely to quantify the magnitude of right-truncation bias.
     2. **Untruncated empirical cohort summary**: restrict to cases with $t_{\text{onset}} \le T_{\text{cutoff}} - d_{\max}$ where $d_{\max}$ covers $\ge 95$–$99\%$ of delays (e.g., $\ge 14$–$21$ days for surveillance reporting; $\ge 7$–$10$ days for acute hospital admission). Report $n$, mean, SD, median, IQR (`Q25–Q75`), `P90`, `P95`, `min–max`, and timeliness proportions (`% <= 2d`, `% <= 5d`, `% > 7d`).
     3. **Right-truncated interval-censored discrete MLE (RT-MLE)** using all eligible cases (Linton et al., 2020; Charniga et al., 2024): Because surveillance dates are daily (interval-censored), fit candidate continuous distributions $F(\cdot; \theta)$ (**Gamma**, **Log-normal**, **Weibull**) via the discrete conditional likelihood:
        $$P(D = d \mid D \le T_i;\, \theta) = \frac{F(d + 1;\, \theta) - F(d;\, \theta)}{F(T_i + 1;\, \theta)}, \quad d \in \{0, 1, \dots, T_i\}$$
        - Select the best-fitting family by **AIC** (noting $\Delta\text{AIC}$ to runner-up families and checking empirical fit in the right tail).
        - Report both continuous parameters (`shape/scale` or `meanlog/sdlog`) and exact discrete-day moments (mean, SD, median, IQR, P90, P95), plus **bootstrap 95% CIs** (Efron & Tibshirani, 1993) on the best-fitting family.

5. **Evaluate temporal trends without falling for truncation artifacts**
   - Stratify delays by **week (or epidemic phase) of symptom onset**, plotting both:
     - Raw weekly mean, median, and IQR alongside weekly case volume (to visualize how exponential growth amplifies right-truncation).
     - Weekly RT-MLE adjusted mean (for weeks with sufficient follow-up, e.g., $n \ge 15$ and max observation window $\ge 5$ days) and/or a fixed-horizon timeliness metric (e.g., `% reported within 5 days` among onsets $\le T_{\text{cutoff}} - 5$ days).
   - Explicitly shade the right-truncation window near $T_{\text{cutoff}}$ and distinguish genuine operational changes from truncation artifacts (Gostic et al., 2020; Charniga et al., 2024).

6. **Stratify by geography, demographics, and clinical severity (truncation-controlled)**
   - **Never stratify using naive right-truncated delays** when areas or groups peaked at different times—use **untruncated cohorts** and/or **stratum-specific RT-MLE fits** (Seaman et al., 2022).
   - Compute stratified summaries and statistical tests for all available dimensions:
     - **Geography**: parent region/health zone and fine administrative unit/ward (ranking slowest to fastest; choropleth map if boundaries exist; Kruskal-Wallis test across regions, Kruskal & Wallis, 1952).
     - **Demographics**: age groups and sex (Kruskal-Wallis / Mann-Whitney U tests, Mann & Whitney, 1947).
     - **Clinical severity & outcome**: hospitalized vs. non-hospitalized, fatal (`died`) vs. `recovered` vs. pending, case classification (`Confirmed` vs. `Suspected` vs. `Not a case`), and `vaccination_status` (if present).
   - Flag any stratum with $n < 20$ as low-precision.

7. **Save outputs and verify**
   - Export all summary CSVs, parametric fit tables (ready for downstream nowcasting / $R_t$ models), high-resolution figures, reproducible analysis script, and Markdown report, then run every check in **Success criteria**.

## Outputs
Save all deliverables in an output folder (default: `outputs/time_to_clinical_presentation/`):
- **Tabular outputs (CSV)**:
  - `presentation_delays_summary.csv`: naive vs. untruncated empirical summaries (`n`, `mean`, `sd`, `median`, `q25`, `q75`, `p90`, `p95`, `min`, `max`, `% <= 2d`, `% <= 5d`, `% > 7d`) across all available care-pathway intervals and case-definition cohorts.
  - `parametric_delay_fits.csv`: Gamma, Log-normal, and Weibull RT-MLE fits (parameters, `n`, log-likelihood, `AIC`, `best_by_aic`, discrete & continuous mean with bootstrap 95% CI, SD, median, IQR, P90, P95).
  - `presentation_delays_by_stratum.csv`: truncation-controlled summaries (untruncated empirical and/or RT-MLE) by geography, age group, sex, hospitalization, outcome, vaccination status, and onset week.
- **Visualisations (PNG, 300 dpi)**:
  - `fig_delay_distributions.png`: untruncated empirical vs. naive histograms overlaid with RT-MLE Gamma/Log-normal/Weibull fits for primary presentation intervals.
  - `fig_temporal_truncation.png`: two-panel diagnostic showing weekly raw vs. RT-MLE onset-to-presentation delay (with shaded right-truncation zone) above weekly case volume.
  - `fig_spatial_delays.png` *(if geographic units exist)*: ranked area delay chart (colored by parent region) paired with a choropleth map when spatial boundaries are available.
  - `fig_demographic_clinical_delays.png`: stratified delays by age group, severity/outcome, and (if both admission and reporting dates exist) histogram of `admission_date − reporting_date`.
- **Reproducible script** (e.g., `analyze_presentation_delays.py` or `.R`) and **Summary report (`time_to_clinical_presentation_report.md`)** that must report:
  - Input files, extract cutoff date, deduplication audit, missing-date shares, and negative-delay counts.
  - Clear distinction between clinical presentation, hospital admission, surveillance reporting, and laboratory testing.
  - Comparison of naive vs. untruncated vs. RT-MLE estimates, plus recommended parametric distributions for downstream nowcasting/$R_t$ modelling.
  - Geographic, temporal, demographic, and clinical findings with statistical test results and actionable operational recommendations.

## Success criteria
- **Timeline integrity verified**: Negative and missing delays are explicitly counted and handled; zero implausible negative delays enter positive-support parametric fits.
- **Right-truncation rigorously addressed**: Every primary delay reports naive, untruncated-cohort, and RT-MLE parametric estimates side by side, and stratified comparisons never rely solely on unadjusted right-truncated cohorts.
- **Model adequacy & uncertainty documented**: At least three parametric families (Gamma, Log-normal, Weibull) are compared by AIC, empirical vs. fitted distributions are visually inspected, and bootstrap 95% CIs are reported for the selected distribution.
- **Care-pathway sequence explicitly checked**: Where both hospital admission and surveillance reporting exist, their relative order (`admission − reporting`) is quantified rather than assuming reporting precedes hospitalization.
- **Cross-output reproducibility**: Headline numbers match identically across CSV tables, figure annotations, and `time_to_clinical_presentation_report.md`, and no personal identifiers appear in any output.

## Limitations and human review
- **Known limits and assumptions**:
  - **Proxy for outpatient care-seeking**: If the line list lacks an explicit clinic-visit date, `date_reporting − date_onset` combines patient care-seeking delay and surveillance investigation/entry lag and must not be interpreted as pure patient behavior.
  - **Stationarity & dynamical bias**: Standard right-truncated MLE conditions on observed onset times assuming a stationary delay distribution; during rapid exponential growth or sudden changes in surveillance capacity, time-varying delay models (e.g., nowcasting / generative dynamical models) may be needed (Charniga et al., 2024).
  - **Differential missingness**: Cases missing `date_onset` or `date_reporting` are excluded from delay calculation; if recall failure or missingness is higher among late presenters, delays may be slightly underestimated.
  - **Double interval censoring**: Both symptom onset and presentation are reported to the nearest day; approximating the difference as singly interval-censored on $[d, d+1)$ can slightly bias very short delays (0–1 days) compared with full doubly interval-censored likelihoods (Charniga et al., 2024).
- **Human review required before use**:
  - Verify whether `date_reporting` represents initial clinical presentation, alert receipt, or post-investigation entry in local surveillance workflows.
  - Inspect any wards or regions with extreme delays alongside surveillance alert investigation completeness before attributing slow delays to patient care-seeking vs. health-system bottlenecks.
  - Confirm that the selected parametric distribution (e.g., Log-normal vs. Gamma) captures the empirical upper tail adequately before plugging it into downstream nowcasting or $R_t$ models.

## References

### Right-Truncation, Censoring & Epidemiological Delay Distributions
- **Charniga, K., Park, S. W., Akhmetzhanov, A. R., Cori, A., Dushoff, J., Funk, S., Gostic, K. M., Linton, N. M., Lison, A., Overton, C. E., Pulliam, J. R. C., Ward, T., Cauchemez, S., & Abbott, S.** (2024). Best practices for estimating and reporting epidemiological delay distributions of infectious diseases. *PLOS Computational Biology*, 20(10), e1012520. *(Authoritative guidance on interval censoring, right truncation, dynamical bias, and transparent reporting of outbreak delay distributions.)*
- **Linton, N. M., Kobayashi, T., Yang, Y., Hayashi, K., Akhmetzhanov, A. R., Jung, S.-m., Yuan, B., Kinoshita, R., & Nishiura, H.** (2020). Incubation period and other epidemiological characteristics of 2019 novel coronavirus infections with right truncation: A statistical analysis of publicly available case data. *Journal of Clinical Medicine*, 9(2), 538. *(Parametric right-truncated discrete MLE across Gamma, Log-normal, and Weibull families for onset-to-hospitalization and onset-to-reporting delays.)*
- **Kalbfleisch, J. D., & Lawless, J. F.** (1989). Inference based on retrospective ascertainment: An analysis of the data on transfusion-related AIDS. *Journal of the American Statistical Association*, 84(406), 360–372. *(Foundational conditional-likelihood framework for right-truncated retrospective outbreak ascertainment.)*

### Downstream Impact on Nowcasting, Spatial Heterogeneity & $R_t$
- **Gostic, K. M., McGough, L., Baskerville, E. B., Abbott, S., Joshi, K., Tedijanto, C., Kahn, R., Niehus, R., Hay, J. A., De Salazar, P. M., Hellewell, J., Meakin, S., Munday, J. D., Bosse, N. I., Sherrat, K., Thompson, R. N., White, L. F., Huisman, J. S., Scire, J., Bonhoeffer, S., Stadler, T., Wallinga, J., Funk, S., Lipsitch, M., & Cobey, S.** (2020). Practical considerations for measuring the effective reproductive number, $R_t$. *PLOS Computational Biology*, 16(12), e1008409. *(Explains how right-truncation and mis-specified onset-to-reporting delays distort real-time epidemic trajectory and $R_t$ estimation.)*
- **Seaman, S. R., Samartsidis, P., Kall, M., & De Angelis, D.** (2022). Nowcasting COVID-19 deaths in England by age and region. *Journal of the Royal Statistical Society Series C*, 71(5), 1266–1281. *(Demonstrates why spatially and demographically heterogeneous reporting delays require stratified delay estimation.)*

### Statistical Inference & Resampling
- **Efron, B., & Tibshirani, R. J.** (1993). *An Introduction to the Bootstrap*. Chapman & Hall/CRC. *(Non-parametric bootstrap confidence intervals for MLE delay parameters.)*
- **Kruskal, W. H., & Wallis, W. A.** (1952). Use of ranks in one-criterion variance analysis. *Journal of the American Statistical Association*, 47(260), 583–621. *(Non-parametric multi-group test for skewed delay distributions across geographic or age strata.)*
- **Mann, H. B., & Whitney, D. R.** (1947). On a test of whether one of two random variables is stochastically larger than the other. *The Annals of Mathematical Statistics*, 18(1), 50–60. *(Non-parametric two-group comparison for skewed clinical delays.)*


## Assumptions Checklist
Record all clinical-delay assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) alongside `parametric_delay_fits.csv` and verify:
- [ ] **Composite reporting delay (`origin: Data-dictated`)**: `date_reporting` combines care-seeking and administrative reporting lag rather than pure outpatient presentation (`handling: Limitation`).
- [ ] **Stationarity & dynamical growth bias (`origin: Analyst choice`)**: Right-truncated MLE conditions on observed onsets without backward growth-rate tilt; use `delay-distribution` when double interval censoring or rapid-growth tilt is critical (`handling: Sensitivity`).
- [ ] **Single-day interval censoring (`origin: Analyst choice`)**: `[d, d+1)` single-day censoring approximates double interval censoring and can bias 0–1 day delays (`handling: Sensitivity`).
- [ ] **Untruncated buffer & MCAR missingness (`origin: Analyst choice`)**: Buffer $d_{\max}$ (14–21d) covers 95–99% of delays; missing onset/report dates assumed MCAR; negative delays classified as pre-symptomatic screening vs data errors (`handling: Sensitivity`).
