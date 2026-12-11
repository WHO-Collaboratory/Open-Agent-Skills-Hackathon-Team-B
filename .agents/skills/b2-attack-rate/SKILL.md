---
name: b2-attack-rate
description: Calculate overall, stratified (geographic and demographic), age-standardized, and secondary attack rates with 95% confidence intervals and sensitivity analyses from outbreak surveillance data. Use when asked to compute attack rates, cumulative incidence proportions, age-adjusted attack rates, or secondary attack rates (SAR) by area, age group, or contact cohort.
---

# Attack Rate Calculation

## Inputs
- **Required**:
  - **Case line list** (`linelist` table/sheet in `.duckdb`, `.xlsx`, `.csv`, or `.parquet`): one row per validated alert/case with record identifier (`id`), classification (`case_type`, distinguishing confirmed, suspected, and ruled-out/`Not a case`), geographic unit (`ward`, `health_zone`), and demographics (`age`, `sex`) when stratifying.
  - **Population denominators** (`population` table/sheet, or geographic layer attributes): population at risk by `ward` and, for age-specific and age-standardized rates, by `age_group` (e.g., `0-4`, `5-14`, `15-64`, `65+`).
- **Optional**:
  - **Contact-tracing table** (`contacts`: `from`, `to`, `ward`, `health_zone`, `contact_age`, `contact_sex`, `date_first_contact`, `date_last_contact`, `was_case`, `status`, `date_vaccination`) to compute **Secondary Attack Rates (SAR)**.
  - **Serosurvey table** (`serosurvey`: `participant_id`, `ward`, `health_zone`, `age`, `sex`, `result`, plus assay sensitivity and specificity from `data_dictionary` or metadata) to compute **Rogan-Gladen adjusted Infection SAR**.
  - **Surveillance alerts table** (`alerts`: `date`, `ward`, `health_zone`, `alerts`, `investigated`, `validated`) to contextualize geographic ascertainment differences.
  - **Geographic boundaries** (`areas.geojson`, `health_zones.geojson`) for choropleth mapping of attack rates.
  - **User parameters**: rate multiplier (default: `%` and `per 1,000` population; use `per 10,000` if overall AR `< 0.1%`), analysis date window, reference group for Attack Rate Ratios (ARR), standard population for direct age standardization (default: total study population age structure), and small-cell flagging threshold (default: `< 5` cases or denominator `< 30`).

## Tools and resources
- **Python** (e.g., via `uv run --with duckdb --with pandas --with scipy --with matplotlib --with openpyxl`):
  - `duckdb` for querying `.duckdb` databases and SQL aggregations
  - `openpyxl` / `pandas` (or `polars`) for reading `.xlsx`/`.csv`/`.parquet`
  - `scipy` or `numpy` for Wilson score 95% confidence intervals, direct age standardization, and bootstrap Rogan-Gladen intervals
  - `matplotlib` (and `geopandas` if mapping GeoJSON boundaries) for figures
- **R** (alternative): `duckdb`, `DBI`, `readxl`, `dplyr`, `tidyr`, `binom`, `epitools`, `sf`, `ggplot2`
- **Data sources**: Use the **processed** surveillance database/workbook (e.g., `data-scenario-B/processed/outbreak_data_processed_2026-04-29.duckdb` or `.xlsx`) rather than raw uncleaned exports, unless cleaning is explicitly part of the task and documented first.

## Instructions

1. **Inspect and validate inputs before computing any rates**
   - Read the schema, row counts, date ranges, and `data_dictionary` (if present).
   - Verify exact key alignment between `linelist` and `population` (`ward`, `health_zone`, `age_group`). Cross-check total population against `areas.geojson` if provided, and log any discrepancy.
   - Check whether sex-stratified denominators exist. If `population` is not stratified by `sex`, do **not** assume a 50/50 split; instead report case counts and proportions by sex and state that sex-specific attack rates require sex-stratified denominators.

2. **Deduplicate and filter the line list**
   - Identify and remove duplicate records before counting cases: first exact duplicate rows, then duplicate non-null `id` values (retaining the most complete record), and inspect rows with null `id` for duplicate `(case_name, ward, date_onset, sex, age)` combinations. Log the exact number of rows removed at each step.
   - Exclude ruled-out records (`case_type == 'Not a case'` or equivalent negative/discarded classifications) from all attack-rate numerators, logging the excluded count.
   - Never silently drop eligible cases with missing `age` or `ward`: keep them in the overall numerator and display an explicit `Unknown` row in stratified tables so stratum counts sum to the total.

3. **Stop and inform the user when prerequisites fail**
   - Stop and ask the user how to proceed if:
     - Population denominators are missing or unmatched for `> 10%` of cases.
     - Case classification (`case_type`) is missing or ambiguous such that ruled-out non-cases cannot be separated from cases.
     - Total eligible cases are `< 10` (too few for meaningful stratified attack rates).
     - The input file appears to be an uncleaned raw export with unresolved mixed encodings or malformed dates.

4. **Define numerators, rate formulas, and uncertainty**
   - **Primary numerator**: deduplicated `Confirmed case` records.
   - **Sensitivity numerator**: deduplicated `Confirmed case` + `Suspected case` records (mandatory whenever pending/untested suspected cases exist, as laboratory backlogs depress confirmed-only rates unevenly across wards).
   - **Cumulative Attack Rate** (CDC, 2012; Rothman et al., 2008):
     $$\text{AR} = \frac{c}{N}$$
     Report both percentage ($100 \times c/N$) and per 1,000 population ($1000 \times c/N$).
   - **95% Confidence Intervals**: Compute **Wilson score intervals** rather than Wald intervals, which can produce negative bounds and exhibit poor coverage for small counts or extreme proportions (Wilson, 1927; Newcombe, 1998; Brown et al., 2001):
     $$\text{CI}_{95\%} = \frac{\hat{p} + \frac{z^2}{2N} \pm z\sqrt{\frac{\hat{p}(1-\hat{p})}{N} + \frac{z^2}{4N^2}}}{1 + \frac{z^2}{N}}, \quad z = 1.959964$$
   - **Attack Rate Ratios (ARR)**: Compute relative to a clearly defined reference stratum (e.g., `15-64` for age; median or lowest-rate health zone for geography) with log-scale 95% CIs (Katz et al., 1978).

5. **Compute population Attack Rates**
   - **Overall**: city/catchment-wide AR (Confirmed; Confirmed + Suspected).
   - **Geographic**: AR by `health_zone` and by `ward`, sorted descending by primary AR. Flag strata with `< 5` cases or population `< 30`.
   - **Age-specific**: map numeric `age` into the exact `population.age_group` bins (e.g., `0-4`, `5-14`, `15-64`, `65+`), compute age-specific ARs and ARRs, and include an `Unknown age` count row.
   - **Age-standardized geographic AR** (when `population` has `ward × age_group`): compute directly age-standardized attack rates per `ward` and `health_zone` using the overall study population age weights ($w_a = N_a / N_{\text{total}}$) so spatial comparisons are not confounded by differing ward age structures (Ahmad et al., 2001; Breslow & Day, 1987); for small counts, prefer gamma-based confidence intervals (Fay & Feuer, 1997). Note the share of cases excluded due to missing age.

6. **Compute Secondary Attack Rates (SAR) if `contacts` and/or `serosurvey` are available**
   - **Notified clinical SAR (`contacts`)** (CDC, 2012; Halloran et al., 2010):
     - Tabulate contact outcomes (`status` vs. `was_case`: e.g., `case`, `under_followup`, `lost_to_followup`, `unknown`).
     - Report two bounds to make follow-up loss transparent:
       1. *Traced-with-known-or-active-followup SAR*: cases divided by contacts excluding `lost_to_followup` and `unknown` (noting right-censoring among contacts still `under_followup`).
       2. *All-contacts lower-bound SAR*: cases divided by all traced contacts.
     - Stratify SAR by `health_zone`, `ward` (only where contacts `>= 20`), `contact_age` group, and `contact_sex`.
     - If stratifying by vaccination, only classify contacts as vaccinated before exposure if `date_vaccination` precedes `date_first_contact` by a stated immune-onset lag (e.g., `>= 14` days); do not pool post-exposure vaccinations with pre-exposure vaccinations (WHO, 2017; Halloran et al., 2010).
   - **Infection SAR (`serosurvey`)**:
     - Calculate apparent seropositivity $\hat{p}_{\text{app}} = k / n$ with Wilson 95% CI.
     - When assay sensitivity ($Se$) and specificity ($Sp$) are known (e.g., $Se = 0.873$, $Sp = 0.989$ in `data_dictionary`), compute the **Rogan-Gladen adjusted infection SAR** (Rogan & Gladen, 1978):
       $$\hat{p}_{\text{true}} = \text{clip}\!\left(\frac{\hat{p}_{\text{app}} + Sp - 1}{Se + Sp - 1},\; 0,\; 1\right)$$
       with 95% CI via non-parametric bootstrap (e.g., 2,000 resamples; Efron & Tibshirani, 1993) or sensitivity/specificity-adjusted limits when validation sample sizes are known (Láng & Reiczigel, 2014).
     - Contrast clinical SAR against infection SAR to estimate surveillance ascertainment among infected contacts.

7. **Contextualize with surveillance performance (if `alerts` is available)**
   - Compute ward-level investigation proportion (`investigated / alerts`) and validation/testing completeness alongside ward ARs, and note whether high-AR wards also have higher investigation or testing rates.

8. **Write outputs and verify**
   - Save all tables, figures, and a concise report to the output directory, then run every verification check in **Success criteria** before finishing.

## Outputs
Save all deliverables in an output folder (default: `outputs/attack_rates/`):
- **Tabular outputs (CSV)**:
  - `attack_rates_geo.csv`: overall, `health_zone`, and `ward` rows with confirmed cases, confirmed+suspected cases, population, crude AR (`%` and per `1,000`), Wilson 95% CIs, age-standardized AR, and (if available) alert investigation rate.
  - `attack_rates_age.csv`: age-group rows plus `Unknown age`, with confirmed and confirmed+suspected counts, population, AR (`%` and per `1,000`), Wilson 95% CIs, and ARR vs. reference group.
  - `secondary_attack_rates.csv` *(if `contacts`/`serosurvey` present)*: overall and stratified clinical SAR (both bounds) and Rogan-Gladen infection SAR with 95% CIs.
- **Visualisations (PNG, 300 dpi)**:
  - `fig_attack_rate_by_ward.png`: ranked ward attack-rate plot (Confirmed vs. Confirmed + Suspected with 95% CIs), and/or choropleth map when GeoJSON boundaries are present.
  - `fig_attack_rate_by_age.png`: age-specific attack rates with 95% CIs.
  - `fig_sar_comparison.png` *(if contact/serosurvey data present)*: clinical SAR vs. Rogan-Gladen infection SAR with 95% CIs.
- **Summary report (`attack_rate_report.md`)** that must report:
  - Input file paths, extract cutoff date, and source of denominators.
  - Data-cleaning and deduplication audit table (initial rows, duplicates removed, ruled-out non-cases excluded, missing `age`/`ward` counts).
  - Case definitions used (primary vs. sensitivity), statistical methods (Wilson CI, age-standardization weights, Rogan-Gladen $Se$/$Sp$ and source), and any skipped stratifications (e.g., sex-specific AR if denominators are unavailable).
  - Key epidemiological findings, top affected wards/age groups, and surveillance-bias context.

## Success criteria
- **Accounting identity holds**: Ward case counts sum to the overall case count (accounting for any `Unknown ward`); age-group case counts plus `Unknown age` sum to the overall case count; summed ward populations match the reference census total.
- **Clean numerators verified**: Zero ruled-out (`Not a case`) records enter any attack-rate numerator, and deduplication counts are explicitly logged and reproducible.
- **Mathematically valid rates and CIs**: Every stratum satisfies $0 \le \text{CI}_{\text{low}} \le \text{AR} \le \text{CI}_{\text{high}} \le 100\%$, and Confirmed-only AR $\le$ Confirmed + Suspected AR in all strata.
- **Cross-output consistency**: Headline numbers in `attack_rate_report.md`, CSV tables, and figure annotations agree identically, and all files are non-empty.
- **Bias and completeness transparency**: Pending suspected cases, missing stratifiers, uneven ward surveillance/testing completeness (if `alerts` exists), and right-censored/lost contacts (if `contacts` exists) are quantified and discussed.

## Limitations and human review
- **Known limits and assumptions**:
  - **Surveillance ascertainment bias**: Population attack rates reflect *notified/tested* cases rather than true cumulative infection incidence; spatial differences in alert investigation or lab capacity can distort ward rankings.
  - **Right-censoring**: Late-period cases awaiting testing (`Suspected case`) and contacts still `under_followup` bias end-of-extract attack rates downward.
  - **Reactive vaccination & immortal time bias**: Because vaccination rolls out during the outbreak, naive vaccinated vs. unvaccinated attack rates without person-time modeling suffer from immortal time bias and calendar-time confounding and must not be interpreted as vaccine effectiveness (Suissa, 2008; WHO, 2017).
  - **Closed-population assumption**: Static census denominators ignore population movement between wards, births, and deaths.
  - **Name-based linkage & privacy**: Contact and serosurvey linkage by name may miss matches or collide on homonyms; never include personal names (`case_name`, `from`, `to`, `contact_name`) in any output table or report.
- **Human review required before use**:
  - Verify that the deduplication rule and case definition (Confirmed vs. Confirmed + Suspected) match local surveillance reporting conventions.
  - Review top-ranked wards alongside investigation/testing completeness to separate genuine transmission hotspots from surveillance artifacts.
  - Check whether small case counts (`< 5`) need suppression before external sharing.

## References

### Outbreak Attack Rates, Risk Ratios & Case Definitions
- **Centers for Disease Control and Prevention (CDC).** (2012). *Principles of Epidemiology in Public Health Practice: An Introduction to Applied Epidemiology and Biostatistics* (3rd ed.). U.S. Department of Health and Human Services. *(Defines outbreak attack rate, secondary attack rate, and case-definition stratification.)*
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
Record all attack-rate assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) alongside outputs and verify:
- [ ] **Closed static census denominators (`origin: Data-dictated`)**: Population denominators assume negligible migration, births, or non-outbreak deaths during the wave (`handling: Limitation`).
- [ ] **Uniform surveillance ascertainment (`origin: Data-dictated`)**: Geographic comparisons assume equal alert investigation and testing across areas (flag where investigation rates vary) (`handling: Bias-Analysis`).
- [ ] **Right-censoring of pending cases & contacts (`origin: Data-dictated`)**: Pending suspected cases and contacts still under follow-up bias crude AR/SAR downward (`handling: Sensitivity`).
- [ ] **Age-standardization weights & immune lag (`origin: Analyst choice`)**: Direct standardization weights and pre-contact vaccination lag (`>= 14d`) stated; naive vaccinated vs unvaccinated ARs are **never** interpreted as causal VE (use `intervention-effectiveness`) (`handling: Bias-Analysis`).
- [ ] **Rogan–Gladen assay Se/Sp & name linkage (`origin: Literature/External`)**: Assay Se/Sp have documented provenance (zero invented defaults); name-based contact linkage homonym/typo risk noted (`handling: Sensitivity`).
