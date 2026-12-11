---
name: b2-time-to-clinical-presentation
description: >-
  Single canonical Domain 2 skill for care-pathway delays and outbreak
  timeliness: time from symptom onset to clinical presentation, hospital
  admission, surveillance reporting, and laboratory testing, plus lab turnaround
  (sampling/reporting to test) and care-pathway event ordering. Controls for
  right-truncation during active outbreaks via untruncated cohorts and
  right-truncated discrete MLE (Gamma, Log-normal, Weibull), and quantifies
  spatial, demographic, clinical, and temporal heterogeneity. Use when asked
  for time to clinical presentation, reporting delay, timeliness, onset to
  admission, or lab turnaround. For production double-interval-censored /
  growth-adjusted delay handoffs to nowcasting or Rt, delegate to Domain 3
  delay-distribution; for onset to death/recovery, use B2_epi_onset-to-outcome.
---

# Time to Clinical Presentation & Care-Pathway Delays

Single canonical Domain 2 skill for **headline outbreak timeliness** and **pre-outcome care-pathway delays** (`onset → visit`, `onset → admission`, `onset → reporting`, `onset → test`, lab turnaround `sample/reporting → test`, and `admission − reporting` ordering).

**Clean boundaries:**
- **Onset to death / recovery (illness duration)** → `B2_epi_onset-to-outcome` (and formal CFR/IFR/LOS → Domain 3 `severity-estimation`).
- **Production delay distributions for downstream `nowcasting` / `rt-estimation`** (where double interval censoring and backward growth-rate tilt matter per Charniga et al., 2024) → Domain 3 `delay-distribution` (`delay-handoff.json`).

## Inputs
- **Required**:
  - **Case line list** (`.duckdb`, `.xlsx`, `.csv`, `.tsv`, `.parquet`, `.sqlite`, or `.rds`) containing at minimum:
    - **Symptom onset date** (`onset_date`)
    - **At least one presentation/care-pathway date**: clinical consultation/visit (`visit_date`), hospital admission (`admission_date`), and/or surveillance notification/reporting (`report_date`).
    - **Extract or data-cutoff date** ($T_{\text{cutoff}}$): from metadata/user prompt or inferred as the maximum event date (explicitly logged).
- **Optional (auto-detected and used if present)**:
  - **Upstream orchestrator handoffs:** `schema_mapping.json` and already-deduplicated case input from `B2_epi_descriptive-epi` or Domain 1 `outputs/12_export/` (avoiding repeated deduplication).
  - **Record identifier** (`record_id`) and **case classification** (`case_status`: confirmed, probable/suspected, excluded/non-case).
  - **Sampling and laboratory test dates** (`sample_date`, `test_date`) to quantify lab turnaround (`test_date − sample_date` or `test_date − report_date`) and total `test_date − onset_date`.
  - **Stratification variables**: geography (`geo_parent`, `geo_unit`), demographics (`age`/`age_band`, `sex`), clinical severity (`hospitalized`, `hospital`, `icu`), `outcome` (`died`, `recovered`, pending), and `vaccination_status`.
  - **Spatial boundary file** (`.geojson`, `.gpkg`, `.shp`) for mapping spatial delay heterogeneity.
  - **User parameters**: `--output-dir` / pipeline `write_to`, candidate parametric families (default: `Gamma`, `Log-normal`, `Weibull`), timeliness thresholds ($\le 2$ days, $\le 5$ days, $> 7$ days), untruncated buffer $d_{\max}$ ($\ge 14$–$21$ days or empirical P95–P99 of early cohorts), and minimum stratum size (flag `< 20`; suppress quantiles `< 10`).

## Tools and resources
- **Python** (e.g., via `uv run --with duckdb --with pandas --with scipy --with matplotlib --with openpyxl`):
  - `duckdb` / `pandas` / `openpyxl` for ingestion
  - `scipy.optimize`, `scipy.special` (`gammainc`, `ndtr`), and `scipy.stats` for right-truncated interval-censored MLE, AIC comparison, multinomial bootstrap 95% CIs, and non-parametric tests (Kruskal-Wallis, Mann-Whitney U)
  - `matplotlib` (and `geopandas` or `matplotlib.patches`) for figures
- **R** (alternative): `DBI`, `duckdb`, `dplyr`, `lubridate`, `epidist`, `primarycensored`, `fitdistrplus`, `survival`, `sf`, `ggplot2`
- **Performance tip**: Aggregate identical `(delay, max_obs_window)` pairs with integer frequency counts before numerical optimization and use multinomial resampling on aggregated counts for bootstrap CIs—mathematically identical to row-level MLE/bootstrap and orders of magnitude faster.

## Instructions

1. **Resolve schema, map care-pathway dates, and clarify measured endpoints**
   - **Orchestrated / pipeline mode:** Load `schema_mapping.json` and the already-deduplicated case source (`outputs/12_export/` or orchestrator working table). **Do not re-deduplicate**—log the upstream source and record counts verbatim.
   - **Standalone mode:** Inspect tables/sheets and data dictionary, map columns to canonical roles (`record_id`, `case_status`, `onset_date`, `visit_date`, `admission_date`, `report_date`, `sample_date`, `test_date`, geography, demographics, severity/outcome), and run one auditable 3-stage deduplication in memory (exact rows → duplicate non-null IDs keeping most complete → null-ID near-duplicates), logging counts at every stage.
   - Clarify **which endpoints** the data actually measure:
     - *Outpatient clinical consultation* (`visit_date − onset_date`), if recorded
     - *Hospital admission / severe presentation* (`admission_date − onset_date`)
     - *Surveillance presentation / notification* (`report_date − onset_date`) — **headline timeliness metric**
     - *First clinical or surveillance contact* ($\min(\text{visit}, \text{admission}, \text{report}) - \text{onset\_date}$)
     - *Laboratory turnaround* (`test_date − sample_date` if `sample_date` exists, otherwise `test_date − report_date` explicitly labelled as reporting-to-test turnaround) and *total onset-to-test* (`test_date − onset_date`).
   - **Never conflate surveillance reporting with outpatient care-seeking** if `visit_date` is absent; state explicitly what each date measures.

2. **Classify cases and audit timeline anomalies**
   - Separate **Confirmed** cases (primary), **Confirmed + Probable/Suspected** cases (sensitivity), and ruled-out **Non-cases** (excluded from primary disease parameters; optional comparator for non-specific care-seeking).
   - Audit missing dates (`%` missing per care-pathway date) and **negative delays** (`event_date < onset_date` or `test_date < report_date`): count and inspect them (pre-symptomatic screening/contact tracing vs. data-entry errors); exclude implausible negative values from positive-support fits while logging their count and cause.
   - **Check care-pathway event ordering**: When both `admission_date` and `report_date` exist, compute `admission_date − report_date` and report the `%` of hospitalized cases admitted *before*, *on*, or *after* surveillance notification.

3. **Stop and inform the user when prerequisites fail**
   - Stop and ask how to proceed if:
     - Fewer than `30` eligible cases have both symptom onset and a presentation date.
     - `> 5%` of delays are negative without a pre-symptomatic screening explanation (suggesting swapped/corrupt columns).
     - $T_{\text{cutoff}}$ cannot be determined or the outbreak span is shorter than the typical presentation delay.
     - Input appears to be an uncleaned raw export with mixed/ambiguous date formats.

4. **Quantify delays with explicit adjustment for right-truncation**
   - **Why naive estimates fail**: During active outbreaks, recent onsets are observed only if $D_i \le T_i = T_{\text{cutoff}} - t_{\text{onset}, i}$, causing downward right-truncation bias and a false impression of improving timeliness near $T_{\text{cutoff}}$ (Kalbfleisch & Lawless, 1989; Linton et al., 2020; Charniga et al., 2024).
   - Report **three complementary estimators** for each primary delay:
     1. **Naive empirical summary** (all observed cases): reported solely to quantify truncation bias (never as the headline timeliness figure).
     2. **Untruncated empirical cohort summary**: restrict to $t_{\text{onset}} \le T_{\text{cutoff}} - d_{\max}$ where $d_{\max}$ covers $\ge 95$–$99\%$ of delays (e.g., $\ge 14$–$21$ days for reporting; $\ge 7$–$10$ days for acute admission). Report $n$, mean, SD, median, IQR (`Q25–Q75`), `P90`, `P95`, `min–max`, and timeliness proportions (`% <= 2d`, `% <= 5d`, `% > 7d`, with Wilson 95% CIs).
     3. **Descriptive right-truncated interval-censored discrete MLE (RT-MLE)** using all eligible cases (Linton et al., 2020; Charniga et al., 2024): fit **Gamma**, **Log-normal**, and **Weibull** via:
        $$P(D = d \mid D \le T_i;\, \theta) = \frac{F(d + 1;\, \theta) - F(d;\, \theta)}{F(T_i + 1;\, \theta)}, \quad d \in \{0, 1, \dots, T_i\}$$
        Select best family by **AIC** (noting $\Delta\text{AIC}$ and checking upper-tail fit), report continuous parameters + discrete-day moments (mean, SD, median, IQR, P90, P95) and **bootstrap 95% CIs** (Efron & Tibshirani, 1993).
        *Note:* Because this uses single-day `[d, d+1)` censoring without backward growth-rate tilt, flag that production delay PMFs for downstream `nowcasting` or `rt-estimation` should be fitted via Domain 3 **`delay-distribution`**.

5. **Evaluate temporal trends without truncation artifacts**
   - Stratify delays by **ISO week (or phase) of symptom onset**, plotting:
     - Raw weekly mean/median/IQR alongside weekly case volume.
     - Weekly RT-MLE adjusted mean (for weeks with $n \ge 15$ and max observation window $\ge 5$ days) and/or a fixed-horizon timeliness metric (`% reported <= 5d` among onsets $\le T_{\text{cutoff}} - 5$ days).
   - Visually shade the right-truncation window near $T_{\text{cutoff}}$ and separate operational changes from truncation artifacts (Gostic et al., 2020; Charniga et al., 2024).

6. **Stratify by geography, demographics, and clinical severity (truncation-controlled)**
   - **Never compare strata using naive right-truncated delays** when areas/groups peaked at different times—use **untruncated cohorts** and/or **stratum-specific RT-MLE fits** (Seaman et al., 2022).
   - Stratify across all available dimensions:
     - **Geography** (`geo_parent`, `geo_unit`; choropleth map if boundaries exist; Kruskal-Wallis test, Kruskal & Wallis, 1952)
     - **Demographics** (`age_band`, `sex`; Kruskal-Wallis / Mann-Whitney U tests, Mann & Whitney, 1947)
     - **Clinical severity & status** (hospitalized vs. non-hospitalized, `died` vs. `recovered` vs. pending, `Confirmed` vs. `Suspected` vs. `Not a case`, `vaccination_status`)
   - Flag strata with `n < 20` as low-precision and suppress quantiles when `n < 10` (aligned with Domain 2 small-cell standards).

7. **Save outputs and verify**
   - Save aggregate CSVs, 300 dpi figures, reproducible script, and Markdown report (zero PII or row-level IDs), then check all **Success criteria**.

## Outputs
Honor any caller-supplied `--output-dir` / pipeline `write_to` path. Default standalone output folder: `outputs/20_descriptive/b2-time-to-clinical-presentation/`.
- **Tabular outputs (CSV, aggregates only)**:
  - `presentation_delays_summary.csv`: naive vs. untruncated empirical summaries (`n`, `mean`, `sd`, `median`, `q25`, `q75`, `p90`, `p95`, `min`, `max`, `% <= 2d`, `% <= 5d`, `% > 7d`) across all available care-pathway and lab-turnaround intervals and case-definition cohorts.
  - `parametric_delay_fits.csv`: Gamma, Log-normal, and Weibull RT-MLE fits (parameters, `n`, log-likelihood, `AIC`, `best_by_aic`, discrete & continuous mean with bootstrap 95% CI, SD, median, IQR, P90, P95).
  - `presentation_delays_by_stratum.csv`: truncation-controlled summaries by geography, age group, sex, hospitalization, outcome, vaccination status, and onset week (with `small_cell_flag` / `low_precision_flag`).
- **Visualisations (PNG, 300 dpi)**:
  - `fig_delay_distributions.png`: untruncated empirical vs. naive histograms overlaid with RT-MLE fits.
  - `fig_temporal_truncation.png`: weekly raw vs. RT-MLE delay (with shaded truncation zone) above weekly case volume.
  - `fig_spatial_delays.png` *(if geographic units exist)*: ranked area delay chart paired with choropleth map when boundaries exist.
  - `fig_demographic_clinical_delays.png`: stratified delays by age/severity/outcome and `admission_date − report_date` ordering histogram (when both exist).
- **Reproducible script** (`analyze_presentation_delays.py` or `.R`) and **Summary report (`time_to_clinical_presentation_report.md`)** covering input provenance, deduplication source, missing/negative delay audits, clear endpoint distinctions, naive vs. untruncated vs. RT-MLE comparison, stratified findings, and Domain 3 `delay-distribution` handoff caveat.

## Success criteria
- **Timeline integrity verified**: Negative and missing delays counted and documented; zero implausible negative delays enter positive-support fits.
- **Right-truncation rigorously addressed**: Every primary delay reports naive, untruncated-cohort, and RT-MLE estimates side by side; stratified comparisons never rely solely on unadjusted right-truncated delays.
- **Model adequacy & uncertainty documented**: Gamma, Log-normal, and Weibull compared by AIC with bootstrap 95% CIs on the selected family and visual empirical-vs-fitted inspection.
- **Care-pathway sequence explicitly checked**: `admission − reporting` ordering quantified whenever both dates exist.
- **Cross-output reproducibility & zero PII**: Headline numbers match across CSVs, figures, and report; zero personal names or raw record IDs appear in any output.

## Limitations and human review
- **Known limits and assumptions**:
  - **Proxy for outpatient care-seeking**: Without `visit_date`, `report_date − onset_date` combines care-seeking and administrative reporting lag.
  - **Single-day censoring & dynamical bias**: Single-day `[d, d+1)` censoring without backward growth-rate tilt can slightly bias 0–1d delays or rapidly growing waves; delegate production modelling delay PMFs to **`delay-distribution`** (Charniga et al., 2024).
  - **Differential missingness**: Missing onset/reporting dates may not be MCAR if recall degrades among late presenters.
- **Human review required before use**:
  - Verify what `report_date` represents operationally (clinical visit, alert receipt, or post-investigation entry).
  - Interpret slow-delay areas alongside surveillance investigation completeness from `B2_epi_case-counts`.
  - Confirm low-precision (`n < 20`) and small-cell (`n < 5`) strata are appropriately flagged before sharing.

## References
- **Charniga, K., et al.** (2024). Best practices for estimating and reporting epidemiological delay distributions of infectious diseases. *PLOS Computational Biology*, 20(10), e1012520.
- **Linton, N. M., et al.** (2020). Incubation period and other epidemiological characteristics of 2019 novel coronavirus infections with right truncation. *Journal of Clinical Medicine*, 9(2), 538.
- **Kalbfleisch, J. D., & Lawless, J. F.** (1989). Inference based on retrospective ascertainment. *JASA*, 84(406), 360–372.
- **Gostic, K. M., et al.** (2020). Practical considerations for measuring the effective reproductive number, $R_t$. *PLOS Computational Biology*, 16(12), e1008409.
- **Seaman, S. R., et al.** (2022). Nowcasting COVID-19 deaths in England by age and region. *JRSS-C*, 71(5), 1266–1281.
- **Efron, B., & Tibshirani, R. J.** (1993). *An Introduction to the Bootstrap*. Chapman & Hall/CRC.
- **Kruskal, W. H., & Wallis, W. A.** (1952). Use of ranks in one-criterion variance analysis. *JASA*, 47(260), 583–621.
- **Mann, H. B., & Whitney, D. R.** (1947). On a test of whether one of two random variables is stochastically larger than the other. *Annals of Mathematical Statistics*, 18(1), 50–60.

## Assumptions Checklist
Record all clinical-delay assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `time_to_clinical_presentation_report.md` and verify:
- [ ] **Composite reporting delay (`origin: Data-dictated`)**: `report_date` combines care-seeking and administrative reporting lag unless an explicit `visit_date` exists (`handling: Limitation`).
- [ ] **Stationarity & dynamical growth bias (`origin: Analyst choice`)**: Single-censored RT-MLE conditions on observed onsets without backward growth-rate tilt; delegate production delay PMFs for `nowcasting`/`rt-estimation` to `delay-distribution` (`handling: Sensitivity`).
- [ ] **Single-day interval censoring (`origin: Analyst choice`)**: `[d, d+1)` censoring approximates double interval censoring and can bias 0–1 day delays (`handling: Sensitivity`).
- [ ] **Untruncated buffer & MCAR missingness (`origin: Analyst choice`)**: Buffer $d_{\max}$ (14–21d) covers 95–99% of delays; missing onset/report dates assumed MCAR; negative delays classified as pre-symptomatic screening vs. data errors (`handling: Sensitivity`).
