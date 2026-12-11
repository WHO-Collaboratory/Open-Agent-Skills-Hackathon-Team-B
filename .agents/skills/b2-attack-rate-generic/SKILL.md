---
name: b2-attack-rate-generic
description: Schema-agnostic calculation of overall, stratified (geographic, demographic, or exposure-cohort), age-standardized, and secondary attack rates with 95% confidence intervals and sensitivity analyses from any outbreak dataset. Automatically discovers tables, maps columns and case-status encodings, adapts to available denominators and age bins, and gracefully runs only applicable modules. Use when computing attack rates on datasets whose file format, table names, column names, or stratifications differ from a fixed schema.
---

# Generic Attack Rate Calculation (Schema-Agnostic)

## Inputs
- **Required (one of the following analytical setups)**:
  - **Population surveillance setup**:
    - **Case dataset** (line list *or* pre-aggregated case counts in `.csv`, `.tsv`, `.xlsx`, `.parquet`, `.duckdb`, `.sqlite`, `.json`, or `.rds`) containing at least a case classification/status column (if non-cases/alerts are present) and one or more stratification columns (e.g., geographic unit, age or age band, sex, risk group).
    - **Denominator dataset** (table, sheet, GeoJSON/Shapefile attribute table, or user-supplied population total) giving the population at risk for the matching geographic and/or demographic strata.
  - **Closed-cohort / exposure setup** *(e.g., point-source, institutional, or household outbreak)*:
    - **Cohort table** with one row per person at risk, a case/outcome indicator, and one or more exposure or subgroup columns (e.g., household, ward/unit, food item, vaccination status).
- **Optional (auto-detected and used if present)**:
  - **Contact-tracing dataset** (traced contacts with outcome/case flag, follow-up status, exposure dates, demographics, and/or vaccination dates) for **Secondary Attack Rates (SAR)**.
  - **Serosurvey / infection survey dataset** (antibody/infection test results, plus assay sensitivity $Se$ and specificity $Sp$ from metadata, data dictionary, or user input) for **Rogan-Gladen adjusted Infection SAR**.
  - **Surveillance performance / alerts dataset** (alerts, investigations, validations, or testing denominators by area/time) to contextualize ascertainment bias.
  - **Spatial boundary file** (`.geojson`, `.gpkg`, `.shp`) joinable to the geographic unit column for choropleth mapping.
  - **User parameters**: explicit column/value overrides, rate multiplier (`%`, `per 1,000`, `per 10,000`, or `per 100,000`), analysis date window, reference stratum for Attack Rate Ratios (ARR), external standard population for direct age standardization (default: internal study population age structure), immune-onset lag for pre-exposure vaccination (default: `14` days), and small-cell flagging threshold (default: `< 5` cases or denominator `< 30`).

## Tools and resources
- **Python** (e.g., via `uv run --with duckdb --with pandas --with scipy --with matplotlib --with openpyxl`):
  - `duckdb` / `sqlite3` for database files and SQL aggregations
  - `pandas` or `polars`, plus `openpyxl` (`.xlsx`) and `pyarrow` (`.parquet`), for tabular ingestion
  - `scipy` / `numpy` for Wilson score 95% CIs, log-scale ARR CIs, direct age standardization, and bootstrap Rogan-Gladen CIs
  - `matplotlib` (and `geopandas` or `json`+`matplotlib.patches` for spatial layers) for figures
- **R** (alternative): `DBI`, `duckdb`, `readr`, `readxl`, `arrow`, `dplyr`, `tidyr`, `binom`, `epitools`, `sf`, `ggplot2`
- **No fixed schema assumed**: Do not hardcode file paths, table/sheet names, column names, category labels, or age brackets. Always build and log a schema mapping table first.

## Instructions

1. **Discover files, tables, and schemas**
   - Inspect all available data files, database tables, workbook sheets, and any embedded data dictionary or README.
   - Check whether an **upstream de-duplicated, PII-stripped line list** already exists (e.g., `linelist_deduplicated.xlsx` or an equivalent table produced by an earlier pipeline step). If present and verified, prefer it for population case counts and log which source was used; note explicitly when name-based contact or serosurvey linkage still requires the original key-bearing table (never copying personal names into any output).
   - Classify each source into a **semantic role**: `cases` (line list or aggregated counts), `denominators` (population or cohort size), `contacts`, `serosurvey`, `surveillance_funnel`, `geography`, or `metadata`.
   - Infer the **extract / cutoff date** ($T_{\text{cutoff}}$) from metadata, data dictionary, or the maximum event date across tables (log how it was determined).
   - Produce and save an explicit **schema mapping & provenance file** (`schema_mapping.json` plus a Markdown table in the report) mapping source columns to canonical semantic roles:
     - Identifiers & privacy keys: `record_id`, `person_key` (flagged as PII—used only for deduplication/linkage and never exported)
     - Classification & outcomes: `case_status`, `outcome`
     - Geography & demographics: `geo_unit`, `geo_parent`, `age` (plus `age_unit` if ages may be in months/days) or `age_band`, `sex`, `exposure_group`
     - Timelines: `onset_date`, `report_date`, `admission_date`, `sample_date`, `test_date`, `outcome_date`, `first_exposure_date`, `last_exposure_date`, `vaccination_date`
     - Denominators & secondary cohorts: `pop_count`, `contact_outcome`, `followup_status`, `sero_result`
   - Explicitly record **absent semantic fields (`schema_gaps`)** (e.g., missing sex-specific population, missing contact residence, missing sampling/visit date, missing assay $Se$/$Sp$, missing geometry) so no downstream step silently substitutes an unlabelled proxy.
   - If multiple candidate tables, columns, or date fields could plausibly serve the same role and the choice materially changes results, **pause and confirm the mapping with the user** before computing.

2. **Profile pre-cleaning data quality (`data_quality.csv`), standardize labels, and align keys**
   - **Pre-cleaning data-quality gate**: Before dropping or filtering any rows, write `data_quality.csv` (one row per check: total rows, counts of every raw `case_status` value, missing `record_id`, duplicate non-missing `record_id`, missing `onset_date`/`report_date`/`age`/`sex`/`geo_unit`, negative date intervals such as `report_date < onset_date`, impossible ages, and any stratum where raw cases exceed denominator).
   - Inspect all unique values of `case_status` (case-insensitive, trimmed) and map them into three buckets:
     - **Confirmed** (e.g., lab-confirmed, positive)
     - **Probable / Suspected** (pending test, clinically compatible, probable)
     - **Excluded / Non-case** (ruled out, tested negative, discarded, non-case)
     - If a dataset has only confirmed cases (no status column) or uses ambiguous labels, state the mapping explicitly or ask the user.
   - Harmonize join keys (whitespace, casing, accents, punctuation, geographic code vs. name) between `cases`, `denominators`, and `geography`; cross-check population totals across tables and spatial files and log any unmatched keys or discrepancies.
   - **Dynamic age-bin alignment**:
     - Parse the exact age-band boundaries from the `denominators` table (e.g., `0-4`, `5-14`, `15-64`, `65+`, or 5-/10-year bands, or `<1`, `1-4`, etc.).
     - If `cases` has numeric `age` (convert months/days to years if an `age_unit` column exists), bin cases dynamically into the denominator's exact age bands.
     - If `cases` only has pre-binned `age_band`, check whether case and denominator bands match or can be coarsened to a common partition; if incompatible, skip age-specific AR, record the gap in `schema_gaps`, and explain why.
   - **Denominator-driven stratification rule**: Only compute stratified attack rates for dimensions that have matching denominators (e.g., compute sex-specific AR *if and only if* sex-stratified denominators exist; otherwise report sex counts and proportions of cases and log the missing denominator in `schema_gaps` rather than assuming a 50/50 split).

3. **Clean, deduplicate, and handle missing values**
   - For individual-level line lists, check for and remove duplicates in auditable stages:
     1. Exact duplicate rows.
     2. Duplicate non-null `record_id` values (retaining the most complete record).
     3. Near-duplicates where `record_id` is null or inconsistent (matching on available person/location/date keys such as `(person_key, geo_unit, onset_date)` or full demographic + date signature).
     - Log exact row counts before and after each stage.
   - Exclude ruled-out / non-case records from all attack-rate numerators and log the count excluded.
   - Never silently drop eligible cases missing a stratification variable (`age`, `geo_unit`, `sex`, etc.): keep them in the overall numerator and report an explicit `Unknown` row in stratified tables.

4. **Stop and inform the user when prerequisites fail**
   - Stop and ask how to proceed if:
     - No usable denominator exists for the requested attack-rate type, or `> 10%` of eligible cases fail to match denominator strata after key normalization.
     - Case status cannot separate confirmed/suspected cases from ruled-out non-cases.
     - Total eligible cases are `< 10` for multi-stratum population analysis (report overall AR only unless the user requests small-cohort exact analysis).
     - The dataset appears to be an uncleaned raw export with conflicting encodings, corrupt dates, or impossible values (e.g., negative ages or cases exceeding population in a stratum, `AR > 100%`) that cannot be safely resolved without domain confirmation.

5. **Define numerators, rate formulas, and uncertainty**
   - **Primary numerator**: deduplicated **Confirmed** cases (or all cases if the dataset has no confirmation breakdown).
   - **Sensitivity numerator**: **Confirmed + Probable/Suspected** cases whenever probable or pending suspected cases exist, to bound laboratory backlog or case-definition sensitivity.
   - **Cumulative Attack Rate** (CDC, 2012; Rothman et al., 2008):
     $$\text{AR} = \frac{c}{N}$$
     Report as percentage ($100 \times c/N$) and an appropriate per-population scale (`per 1,000` when overall AR $\ge 0.1\%$, `per 10,000` or `per 100,000` when overall AR $< 0.1\%$).
   - **95% Confidence Intervals**: Use **Wilson score intervals** rather than Wald intervals, which can fall below 0 and have poor coverage for small counts or extreme proportions (Wilson, 1927; Newcombe, 1998; Brown et al., 2001):
     $$\text{CI}_{95\%} = \frac{\hat{p} + \frac{z^2}{2N} \pm z\sqrt{\frac{\hat{p}(1-\hat{p})}{N} + \frac{z^2}{4N^2}}}{1 + \frac{z^2}{N}}, \quad z = 1.959964$$
   - **Attack Rate Ratios (ARR)**: Compute relative to a clearly stated reference stratum (e.g., largest adult age band, lowest/median geographic stratum, or unexposed cohort) using log-scale 95% CIs (Katz et al., 1978).

6. **Run applicable Attack Rate modules (skip and document unavailable modules)**
   - **Module A — Overall & Stratified Population AR** *(if population denominators exist)*:
     - Compute overall AR and stratified AR for every dimension present in both `cases` and `denominators` (e.g., `geo_parent`, `geo_unit`, `age_band`, `sex`, or custom strata), sorted descending within geography and ordered naturally within age. Flag strata with `< 5` cases or denominator `< 30`.
   - **Module B — Direct Age-Standardized Geographic AR** *(if `denominators` is cross-stratified by `geo × age_band` and `cases` has age)*:
     - Weight each area's age-specific rates by the standard population age weights ($w_a = N_a / N_{\text{std}}$, defaulting to the total study population; Ahmad et al., 2001; Breslow & Day, 1987). Compute 95% CIs (preferring gamma-based intervals for small counts; Fay & Feuer, 1997) and note the share of cases excluded due to missing age.
   - **Module C — Exposure / Closed-Cohort AR** *(if a cohort table with exposure columns exists)*:
     - Compute exposed vs. unexposed attack rates, Attack Rate Difference (ARD), and Attack Rate Ratio (ARR) with 95% CIs for each exposure factor.
   - **Module D — Secondary Attack Rate (SAR)** *(if `contacts` and/or `serosurvey` exist)*:
     - **Notified clinical SAR (`contacts`)** (CDC, 2012; Halloran et al., 2010): Tabulate contact outcomes and report both (1) **excluding lost-to-followup/unknown** (noting right-censoring among contacts still under follow-up) and (2) **all-traced lower bound**. Stratify by available geography (where contacts `>= 20`), age band, sex, and—if vaccination and exposure dates exist—pre-exposure vaccination separated by an explicit immune-onset lag (e.g., `>= 14` days before first contact; WHO, 2017).
     - **Serological / Infection SAR (`serosurvey`)**: Report apparent positivity with Wilson 95% CI. If validated assay $Se$ and $Sp$ are supplied in metadata or by the user, compute the **Rogan-Gladen true infection SAR** (Rogan & Gladen, 1978):
       $$\hat{p}_{\text{true}} = \text{clip}\!\left(\frac{\hat{p}_{\text{app}} + Sp - 1}{Se + Sp - 1},\; 0,\; 1\right)$$
       with 95% CI via non-parametric bootstrap (e.g., 2,000 resamples; Efron & Tibshirani, 1993) or validation-adjusted limits when validation sample sizes are available (Láng & Reiczigel, 2014). Never invent $Se$/$Sp$; if unknown, report apparent seropositivity only.
   - **Module E — Surveillance Completeness Context** *(if `surveillance_funnel` / alerts or testing counts exist)*:
     - Compute area-level investigation, validation, lab-testing completeness, and test positivity alongside geographic ARs, and evaluate correlation with area ARs to distinguish transmission intensity from surveillance effort.

7. **Write outputs and verify**
   - Save all generated tables, figures, schema mapping, reproducible analysis script, and Markdown report to the output folder, then verify every check in **Success criteria**.

## Outputs
Save deliverables in an output folder (default: `outputs/attack_rates/`):
- **Schema & audit artifacts**:
  - `schema_mapping.json`: discovered tables/files, inferred cutoff date, column and case-status mappings, age-bin definitions, explicit `schema_gaps` (absent fields / unlabelled-proxy warnings), and per-module status (`done`, `skipped`, or `failed` with reason and CSV paths).
  - `data_quality.csv`: pre-cleaning data-quality audit (one row per check: raw row count, raw `case_status` counts, missing/duplicate IDs, missing key dates/stratifiers, negative date intervals, impossible values).
  - Reproducible analysis script (e.g., `calculate_attack_rates.py` or `.R`).
- **Tabular outputs (CSV, generated for each applicable module)**:
  - `attack_rates_geo.csv` *(Module A/B/E)*: overall and geographic strata with confirmed and sensitivity counts, denominators, crude AR (`%` and per-population scale), Wilson 95% CIs, ARRs, age-standardized AR (if Module B ran), surveillance metrics (if Module E ran), and small-cell flags.
  - `attack_rates_demographic.csv` *(Module A)*: age-group (plus `Unknown`), sex (if sex denominators exist), or other stratified ARs with Wilson 95% CIs and ARRs.
  - `attack_rates_cohort.csv` *(Module C, if applicable)*: exposed vs. unexposed ARs, ARDs, and ARRs with 95% CIs.
  - `secondary_attack_rates.csv` *(Module D, if applicable)*: clinical SAR bounds and/or serological infection SAR with 95% CIs.
- **Visualisations (PNG, 300 dpi, generated for applicable modules)**:
  - `fig_attack_rate_geo.png`: ranked geographic AR dot/errorbar plot (primary vs. sensitivity with 95% CIs), paired with a choropleth map if spatial boundaries are provided.
  - `fig_attack_rate_demographic.png`: age-specific (and/or other demographic) AR chart with 95% CIs and ARR labels.
  - `fig_sar_comparison.png` *(if Module D ran)*: clinical SAR bounds vs. infection SAR and/or vaccination-timing SAR.
- **Summary report (`attack_rate_report.md`)** containing:
  - Input inventory, extract/cutoff date, and the explicit **schema & value mapping** used.
  - Pre-cleaning `data_quality.csv` summary and deduplication/exclusion audit table (initial rows → duplicates removed → non-cases excluded → missing-stratifier counts).
  - Active vs. skipped/failed modules and a dedicated **schema gaps & to-do list** detailing analyses that were not possible or relied on missing fields (e.g., missing sex-specific population, missing contact residence, unknown assay $Se$/$Sp$).
  - Statistical methods, key results, tables, embedded figures, verification status, and caveats.

## Success criteria
- **Explicit schema provenance & pre-cleaning audit**: `schema_mapping.json`, `data_quality.csv`, and `attack_rate_report.md` exist and fully document every mapped table, column, case-status label, age bin, missing-field gap, and module status (`done`/`skipped`/`failed`) without relying on undocumented proxies.
- **Accounting identity holds**: Stratified case counts (including explicit `Unknown` rows) sum identically to overall totals across every dimension, and summed geographic/demographic denominators match total population at risk.
- **Clean numerators verified**: Zero ruled-out/non-case records enter any attack-rate numerator, and deduplication counts are logged and reproducible.
- **Mathematically valid rates and CIs**: Every stratum satisfies $0 \le \text{CI}_{\text{low}} \le \text{AR} \le \text{CI}_{\text{high}} \le 100\%$ (no `AR > 100%` or negative CI bounds), and Confirmed-only AR $\le$ Confirmed + Suspected/Probable AR in every stratum.
- **Cross-output consistency & bias transparency**: Headline numbers agree across CSVs, figures, and `attack_rate_report.md`, and pending cases, missing stratifiers, surveillance-completeness variation, and follow-up censoring are explicitly quantified.

## Limitations and human review
- **Known limits and assumptions**:
  - **Surveillance ascertainment bias**: Population attack rates reflect detected/notified cases rather than true cumulative infections; uneven investigation or lab capacity across areas can distort geographic comparisons.
  - **Right-censoring**: Pending test results, reporting delays, and contacts still under follow-up bias late-outbreak attack rates downward.
  - **Reactive vaccination & immortal time bias**: When vaccination rolls out during an outbreak, naive vaccinated vs. unvaccinated attack rates without person-time modeling suffer from immortal time bias and calendar-time confounding and must not be interpreted as vaccine effectiveness (Suissa, 2008; WHO, 2017).
  - **Closed-population assumption**: Static denominators assume no migration, inter-area mobility, births, or non-outbreak deaths during the risk period.
  - **Privacy & automated mapping risk**: Never output personal identifiers (`name`, `phone`, `address`) in tables or reports. Automated schema inference can misclassify ambiguous columns or status labels if metadata is sparse.
- **Human review required before use**:
  - Review `schema_mapping.json` to confirm that inferred column roles, case-status buckets, age bins, and deduplication keys match local surveillance definitions.
  - Inspect geographic hotspots alongside surveillance-completeness metrics (where available) to separate true transmission surges from testing or investigation artifacts.
  - Confirm whether small-cell counts (`< 5`) or rare strata require suppression prior to external sharing.

## References

### Outbreak Attack Rates, Risk Ratios & Case Definitions
- **Centers for Disease Control and Prevention (CDC).** (2012). *Principles of Epidemiology in Public Health Practice: An Introduction to Applied Epidemiology and Biostatistics* (3rd ed.). U.S. Department of Health and Human Services. *(Defines outbreak attack rate, secondary attack rate, cohort attack rates, and case-definition stratification.)*
- **Rothman, K. J., Greenland, S., & Lash, T. L.** (2008). *Modern Epidemiology* (3rd ed.). Lippincott Williams & Wilkins. *(Foundational framework for cumulative incidence proportions, risk ratios, and surveillance bias.)*
- **Katz, D., Baptista, J., Azen, S. P., & Pike, M. C.** (1978). Obtaining confidence intervals for the risk ratio in cohort studies. *Biometrics*, 34(3), 469–474. *(Log-scale confidence interval method for Attack Rate Ratios.)*

### Binomial Proportion Confidence Intervals
- **Wilson, E. B.** (1927). Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association*, 22(158), 209–212. *(Original derivation of the Wilson score interval.)*
- **Newcombe, R. G.** (1998). Two-sided confidence intervals for the single proportion: comparison of seven methods. *Statistics in Medicine*, 17(8), 857–872. *(Demonstrates superior coverage and boundary behavior of Wilson score intervals over Wald intervals.)*
- **Brown, L. D., Cai, T. T., & DasGupta, A.** (2001). Interval estimation for a binomial proportion. *Statistical Science*, 16(2), 101–133. *(Establishes erratic Wald coverage and recommends Wilson score intervals for small counts and proportions near 0 or 1.)*

### Direct Age Standardization
- **Ahmad, O. B., Boschi-Pinto, C., Lopez, A. D., Murray, C. J. L., Lozano, R., & Inoue, M.** (2001). *Age standardization of rates: a new WHO standard* (GPE Discussion Paper Series: No. 31). World Health Organization. *(Direct standardization methodology and selection of standard population weights.)*
- **Breslow, N. E., & Day, N. E.** (1987). *Statistical Methods in Cancer Research, Volume II: The Design and Analysis of Cohort Studies* (IARC Scientific Publications No. 82). International Agency for Research on Cancer. *(Variance estimation for directly standardized rates.)*
- **Fay, M. P., & Feuer, E. J.** (1997). Confidence intervals for directly standardized rates: a method based on the gamma distribution. *Statistics in Medicine*, 16(7), 791–801. *(Gamma-distribution confidence intervals for directly standardized rates with small stratum counts.)*

### Secondary Attack Rates & Vaccination Timing / Immortal Time Bias
- **Halloran, M. E., Longini, I. M., Jr., & Struchiner, C. J.** (2010). *Design and Analysis of Vaccine Studies*. Springer. *(Secondary attack rate estimation in contact/household studies and conditioning on exposure and vaccination timing.)*
- **Suissa, S.** (2008). Immortal time bias in pharmacoepidemiology. *American Journal of Epidemiology*, 167(4), 492–499. *(Formalizes immortal time bias when exposure occurs after follow-up onset, motivating warnings against naive vaccinated vs. unvaccinated attack rates.)*
- **World Health Organization (WHO).** (2017). *Evaluation of influenza vaccine effectiveness: a guide to the design and interpretation of observational studies*. World Health Organization. *(Laboratory-confirmed endpoints, immune-onset lag after vaccination, and confounding by calendar time and care-seeking.)*

### Serological Adjustment & Bootstrap Uncertainty
- **Rogan, W. J., & Gladen, B.** (1978). Estimating prevalence from the results of a screening test. *American Journal of Epidemiology*, 107(1), 71–76. *(Rogan-Gladen estimator adjusting apparent seropositivity for imperfect assay sensitivity and specificity.)*
- **Láng, Z., & Reiczigel, J.** (2014). Confidence limits for prevalence of disease adjusted for estimated sensitivity and specificity. *Preventive Veterinary Medicine*, 113(1), 13–22. *(Confidence limits accounting for diagnostic test validation uncertainty in Rogan-Gladen estimates.)*
- **Efron, B., & Tibshirani, R. J.** (1993). *An Introduction to the Bootstrap*. Chapman & Hall/CRC. *(Non-parametric bootstrap percentile confidence intervals for transformed prevalence estimators.)*


## Assumptions Checklist
Record all schema-agnostic attack-rate assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `schema_mapping.json` / report and verify:
- [ ] **Automated schema & case-status mapping (`origin: Data-dictated`)**: Auto-discovered tables, case-status encodings, and dynamic age bins verified by a reviewer (`handling: Sensitivity`).
- [ ] **Closed static denominators & no fabricated splits (`origin: Data-dictated`)**: Never assumes 50/50 sex splits when sex denominators are absent; closed-cohort vs open-population setup distinguished (`handling: Limitation`).
- [ ] **Uniform ascertainment & right-censoring (`origin: Data-dictated`)**: Area differences in alert investigation and pending follow-up flagged explicitly (`handling: Bias-Analysis`).
- [ ] **No crude VE & no invented Se/Sp (`origin: Literature/External`)**: Naive vaccinated vs unvaccinated ARs are never reported as VE (delegate to `intervention-effectiveness`), and Rogan–Gladen is run only with documented assay Se/Sp (`handling: Bias-Analysis`).
