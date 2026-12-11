---
name: b2-attack-rate
description: Schema-agnostic calculation of overall, stratified (geographic, demographic, or exposure-cohort), age-standardized, and secondary attack rates with 95% confidence intervals and sensitivity analyses from any outbreak dataset. Automatically discovers tables (or consumes upstream schema_mapping.json), maps columns and case-status encodings, adapts to available denominators and age bins, and runs only applicable modules. Use when asked to compute attack rates, cumulative incidence proportions, age-adjusted attack rates, or secondary attack rates (SAR) by area, age group, or contact cohort.
---

# Attack Rate Calculation (Schema-Agnostic)

Single canonical Domain 2 skill for population, closed-cohort, age-standardized, and secondary attack rates. Works both standalone on any outbreak dataset and inside `B2_epi_descriptive-epi` / `full-pipeline` (consuming upstream `schema_mapping.json` and already-deduplicated inputs without duplicating work).

## Inputs
- **Required (one of the following analytical setups)**:
  - **Population surveillance setup**:
    - **Case dataset** (line list *or* pre-aggregated case counts in `.csv`, `.tsv`, `.xlsx`, `.parquet`, `.duckdb`, `.sqlite`, `.json`, or `.rds`) containing at least a case classification/status column (if non-cases/alerts are present) and one or more stratification columns (e.g., geographic unit, age or age band, sex, risk group). In pipeline mode, read Domain 1's exported dataset (`outputs/12_export/`) or the orchestrator's verified case source; in standalone mode, use cleaned/processed data rather than raw uncleaned exports.
    - **Denominator dataset** (table, sheet, GeoJSON/Shapefile attribute table, or user-supplied population total) giving the population at risk for the matching geographic and/or demographic strata.
  - **Closed-cohort / exposure setup** *(e.g., point-source, institutional, or household outbreak)*:
    - **Cohort table** with one row per person at risk, a case/outcome indicator, and one or more exposure or subgroup columns (e.g., household, ward/unit, food item, vaccination status).
- **Optional (auto-detected and used if present)**:
  - **Upstream orchestrator handoffs**: `schema_mapping.json` (from `B2_epi_descriptive-epi`) and `B2_epi_case-counts/case_counts.csv` / `alerts_summary.csv` (to reuse verified schema mappings, deduplication status, and area-level surveillance investigation metrics without recomputing them).
  - **Contact-tracing dataset** (traced contacts with outcome/case flag, follow-up status, exposure dates, demographics, and/or vaccination dates) for **Secondary Attack Rates (SAR)**.
  - **Contact serosurvey dataset** (antibody/infection test results among traced contacts, plus validated assay sensitivity $Se$ and specificity $Sp$ from metadata, data dictionary, or user input) for **Rogan-Gladen adjusted Infection SAR**. *(Population-level seroprevalence and IFR estimation belong to Domain 3 `severity-estimation`.)*
  - **Surveillance performance / alerts dataset** (alerts, investigations, validations, or testing denominators by area/time) for Module E when not already provided by `B2_epi_case-counts`.
  - **Spatial boundary file** (`.geojson`, `.gpkg`, `.shp`) joinable to the geographic unit column for choropleth mapping.
  - **User parameters**: `--output-dir` (or pipeline `write_to`, overriding default), explicit column/value overrides, rate multiplier (`%`, `per 1,000`, `per 10,000`, or `per 100,000`), analysis date window, reference stratum for Attack Rate Ratios (ARR), external standard population for direct age standardization (default: internal study population age structure), immune-onset lag for pre-exposure vaccination (default: `14` days), and small-cell flagging threshold (default: `< 5` cases or denominator `< 30`).

## Tools and resources
- **Python** (e.g., via `uv run --with duckdb --with pandas --with scipy --with matplotlib --with openpyxl`):
  - `duckdb` / `sqlite3` for database files and SQL aggregations
  - `pandas` or `polars`, plus `openpyxl` (`.xlsx`) and `pyarrow` (`.parquet`), for tabular ingestion
  - `scipy` / `numpy` for Wilson score 95% CIs, log-scale ARR CIs, direct age standardization, and bootstrap Rogan-Gladen CIs
  - `matplotlib` (and `geopandas` or `json`+`matplotlib.patches` for spatial layers) for figures
- **R** (alternative): `DBI`, `duckdb`, `readr`, `readxl`, `arrow`, `dplyr`, `tidyr`, `binom`, `epitools`, `sf`, `ggplot2`
- **No fixed schema assumed**: Never hardcode file paths, table/sheet names, column names, category labels, age brackets, or assay $Se$/$Sp$. Always read upstream `schema_mapping.json` when available, or build and log one in standalone mode.

## Instructions

1. **Resolve schema, upstream handoffs, and deduplication status**
   - **Orchestrated / pipeline mode**: If `schema_mapping.json` from `B2_epi_descriptive-epi` (or Domain 1's already-deduplicated/pseudonymised `outputs/12_export/`) is provided, load and verify it directly. **Do not re-run schema discovery or re-deduplicate** already-deduplicated inputs—log the upstream source and record count verbatim. Note explicitly if name/token-based contact linkage uses pseudonymised tokens (`PER-`) or requires the key-bearing table in memory (never exporting PII).
   - **Standalone mode** *(only when no upstream `schema_mapping.json` exists)*:
     - Inspect all available data files, database tables, workbook sheets, and any embedded data dictionary or README.
     - Classify each source into a semantic role (`cases`, `denominators`, `contacts`, `serosurvey`, `surveillance_funnel`, `geography`, `metadata`), infer $T_{\text{cutoff}}$ from metadata or max event date, and write `schema_mapping.json` mapping columns to canonical roles (`record_id`, `person_key`, `case_status`, `outcome`, `geo_unit`, `geo_parent`, `age`/`age_unit`/`age_band`, `sex`, `exposure_group`, timelines, `pop_count`, `contact_outcome`, `followup_status`, `sero_result`) plus explicit `schema_gaps`.
     - Before dropping or filtering rows, write `data_quality.csv` (total rows, raw `case_status` counts, missing/duplicate `record_id`, missing key stratifiers, negative date intervals, impossible values) and perform a single auditable 3-stage deduplication in memory (1: exact rows; 2: duplicate non-null `record_id` keeping most complete row; 3: null-ID near-duplicates on person/location/onset keys), logging exact counts removed at each stage.
   - If multiple candidate tables, columns, or status labels could plausibly serve the same role and materially change results, **pause and confirm with the user** before computing.

2. **Standardize labels, align denominators, and filter non-cases**
   - Map unique values of `case_status` (case-insensitive, trimmed) into **Confirmed**, **Probable / Suspected**, and **Excluded / Non-case** (reusing `schema_mapping.json` when present).
   - Exclude ruled-out / non-case records from all attack-rate numerators and log the exact count excluded.
   - Never silently drop eligible cases missing a stratification variable (`age`, `geo_unit`, `sex`, etc.): keep them in the overall numerator and display an explicit `Unknown` row in stratified tables so stratum counts sum to the overall total.
   - Harmonize join keys (whitespace, casing, accents, punctuation, code vs. name) across `cases`, `denominators`, and `geography`; cross-check population totals between tabular denominators and spatial boundaries and log any discrepancy.
   - **Dynamic age-bin alignment**:
     - Parse exact age-band boundaries from `denominators` (converting `age_unit` months/days to years if needed) and bin numeric `age` dynamically to match.
     - If `cases` only has pre-binned `age_band`, verify exact match or coarsen to a common partition; if incompatible, skip age-specific AR, log the gap in `schema_gaps`, and explain why.
   - **Denominator-driven stratification rule**: Only compute stratified attack rates for dimensions with matching denominators (compute sex-specific AR *if and only if* sex-stratified denominators exist; never fabricate a 50/50 split—report sex case counts/proportions and log the missing denominator in `schema_gaps`).

3. **Stop and inform the user when prerequisites fail**
   - Stop and ask how to proceed if:
     - No usable denominator exists for the requested attack-rate type, or `> 10%` of eligible cases fail to match denominator strata after key normalization.
     - Case status cannot separate confirmed/suspected cases from ruled-out non-cases.
     - Total eligible cases are `< 10` for multi-stratum population analysis (report overall AR only unless small-cohort exact analysis is requested).
     - The input appears to be an uncleaned raw export with conflicting encodings, corrupt dates, or impossible values (`AR > 100%`, negative ages) that cannot be safely resolved without domain confirmation.

4. **Define numerators, rate formulas, and uncertainty**
   - **Primary numerator**: deduplicated **Confirmed** cases (or all cases if no confirmation breakdown exists).
   - **Sensitivity numerator**: **Confirmed + Probable/Suspected** cases whenever probable or pending suspected cases exist, to bound laboratory backlog sensitivity.
   - **Cumulative Attack Rate** (CDC, 2012; Rothman et al., 2008):
     $$\text{AR} = \frac{c}{N}$$
     Report as percentage ($100 \times c/N$) and an appropriate per-population scale (`per 1,000` when overall AR $\ge 0.1\%$, `per 10,000` or `per 100,000` when overall AR $< 0.1\%$).
   - **95% Confidence Intervals**: Use **Wilson score intervals** (standard across Domain 2; avoids negative bounds and erratic Wald coverage for small counts or extreme proportions; Wilson, 1927; Newcombe, 1998; Brown et al., 2001):
     $$\text{CI}_{95\%} = \frac{\hat{p} + \frac{z^2}{2N} \pm z\sqrt{\frac{\hat{p}(1-\hat{p})}{N} + \frac{z^2}{4N^2}}}{1 + \frac{z^2}{N}}, \quad z = 1.959964$$
   - **Attack Rate Ratios (ARR)**: Compute relative to a clearly stated reference stratum (e.g., largest adult age band, lowest/median geographic stratum, or unexposed cohort) using log-scale 95% CIs (Katz et al., 1978).

5. **Run applicable Attack Rate modules (skip and document unavailable modules)**
   - **Module A — Overall & Stratified Population AR** *(if population denominators exist)*:
     - Compute overall AR and stratified AR for every dimension present in both `cases` and `denominators` (`geo_parent`, `geo_unit`, `age_band`, `sex`, or custom strata), sorted descending within geography and naturally within age. Flag strata with `< 5` cases or denominator `< 30`.
   - **Module B — Direct Age-Standardized Geographic AR** *(if `denominators` is cross-stratified by `geo × age_band` and `cases` has age)*:
     - Weight each area's age-specific rates by standard population age weights ($w_a = N_a / N_{\text{std}}$, defaulting to the total study population; Ahmad et al., 2001; Breslow & Day, 1987). Compute 95% CIs (preferring gamma-based intervals for small counts; Fay & Feuer, 1997) and note the share of cases excluded for missing age.
   - **Module C — Exposure / Closed-Cohort AR** *(if a cohort table with exposure columns exists)*:
     - Compute exposed vs. unexposed ARs, Attack Rate Difference (ARD), and ARR with 95% CIs for each exposure factor.
   - **Module D — Secondary Attack Rate (SAR)** *(if `contacts` and/or contact `serosurvey` exist)*:
     - **Notified clinical SAR (`contacts`)** (CDC, 2012; Halloran et al., 2010): Tabulate contact outcomes and report both (1) **excluding lost-to-followup/unknown** (noting right-censoring among contacts still under follow-up) and (2) **all-traced lower bound**. Stratify by available geography (only where contacts `>= 20`), age band, sex, and—if vaccination and exposure dates exist—pre-exposure vaccination separated by an explicit immune-onset lag (e.g., `>= 14` days before first contact; WHO, 2017). Never pool post-exposure vaccinations with pre-exposure vaccinations, and **never** interpret naive vaccinated vs. unvaccinated ARs as causal VE (delegate to `intervention-effectiveness`).
     - **Serological / Infection SAR (contact `serosurvey`)**: Report apparent positivity with Wilson 95% CI. If validated assay $Se$ and $Sp$ are supplied in metadata or by the user, compute the **Rogan-Gladen true infection SAR** (Rogan & Gladen, 1978):
       $$\hat{p}_{\text{true}} = \text{clip}\!\left(\frac{\hat{p}_{\text{app}} + Sp - 1}{Se + Sp - 1},\; 0,\; 1\right)$$
       with 95% CI via non-parametric bootstrap (2,000 resamples; Efron & Tibshirani, 1993) or validation-adjusted limits when validation sample sizes are available (Láng & Reiczigel, 2014). Never invent $Se$/$Sp$; if unknown, report apparent seropositivity only.
   - **Module E — Surveillance Completeness Context** *(if `B2_epi_case-counts` area metrics or `surveillance_funnel` / alerts exist)*:
     - **Reuse** area-level investigation, validation, and testing completeness from `B2_epi_case-counts` when available instead of recomputing; otherwise compute from `surveillance_funnel` / alerts. Join alongside geographic ARs and evaluate correlation to separate transmission intensity from surveillance effort.

6. **Write outputs and verify**
   - Save only aggregate tables, figures, script, and report to the output folder (zero row-level PII or direct identifiers), then verify every check in **Success criteria**.

## Outputs
Honor any caller-supplied `--output-dir` / pipeline `write_to` path. Default standalone output folder: `outputs/20_descriptive/b2-attack-rate/`.
- **Audit & provenance artifacts**:
  - `schema_mapping.json` *(standalone mode, or copy/reference to upstream orchestrator mapping)* and `data_quality.csv` *(standalone mode only when not already generated by `B2_epi_descriptive-epi`)*.
  - Reproducible analysis script (`calculate_attack_rates.py` or `.R`).
- **Tabular outputs (CSV, aggregates only, generated for each applicable module)**:
  - `attack_rates_geo.csv` *(Module A/B/E)*: overall and geographic strata with confirmed and sensitivity counts, denominators, crude AR (`%` and per-population scale), Wilson 95% CIs, ARRs, age-standardized AR (if Module B ran), surveillance metrics (if Module E ran), and small-cell flags.
  - `attack_rates_demographic.csv` *(Module A)*: age-group (plus `Unknown`), sex (only if sex denominators exist), or other stratified ARs with Wilson 95% CIs and ARRs.
  - `attack_rates_cohort.csv` *(Module C, if applicable)*: exposed vs. unexposed ARs, ARDs, and ARRs with 95% CIs.
  - `secondary_attack_rates.csv` *(Module D, if applicable)*: clinical SAR bounds and/or contact serological infection SAR with 95% CIs.
- **Visualisations (PNG, 300 dpi, generated for applicable modules)**:
  - `fig_attack_rate_geo.png`: ranked geographic AR dot/errorbar plot (primary vs. sensitivity with 95% CIs), paired with a choropleth map when spatial boundaries are provided.
  - `fig_attack_rate_demographic.png`: age-specific (and/or other demographic) AR chart with 95% CIs and ARR labels.
  - `fig_sar_comparison.png` *(if Module D ran)*: clinical SAR bounds vs. infection SAR and/or vaccination-timing SAR.
- **Summary report (`attack_rate_report.md`)** containing:
  - Input inventory, extract/cutoff date, deduplication source (upstream vs. standalone audit), and explicit schema & value mapping.
  - Active vs. skipped/failed modules and a **schema gaps & to-do list**.
  - Statistical methods, key results, tables, embedded figures, verification status, and caveats.

## Success criteria
- **Explicit provenance & no duplicate dedup**: Either upstream `schema_mapping.json` / deduplication source is logged verbatim or standalone `schema_mapping.json` + `data_quality.csv` exist without undocumented proxies.
- **Accounting identity holds**: Stratified case counts (including explicit `Unknown` rows) sum identically to overall totals across every dimension, and summed denominators match total population at risk.
- **Clean numerators & zero PII**: Zero ruled-out/non-case records enter any attack-rate numerator, and zero personal names or direct record identifiers appear in any output file.
- **Mathematically valid rates and CIs**: Every stratum satisfies $0 \le \text{CI}_{\text{low}} \le \text{AR} \le \text{CI}_{\text{high}} \le 100\%$ and Confirmed-only AR $\le$ Confirmed + Suspected/Probable AR in every stratum.
- **Cross-output consistency & bias transparency**: Headline numbers agree across CSVs, figures, and `attack_rate_report.md`, and pending cases, missing stratifiers, surveillance-completeness variation, and follow-up censoring are explicitly quantified.

## Limitations and human review
- **Known limits and assumptions**:
  - **Surveillance ascertainment bias**: Population attack rates reflect detected/notified cases rather than true cumulative infections; uneven investigation or lab capacity across areas can distort geographic rankings.
  - **Right-censoring**: Pending test results, reporting delays, and contacts still under follow-up bias late-outbreak attack rates downward.
  - **Reactive vaccination & immortal time bias**: Naive vaccinated vs. unvaccinated attack rates without person-time modeling suffer from immortal time bias and calendar-time confounding and must not be interpreted as causal vaccine effectiveness (Suissa, 2008; WHO, 2017; delegate to `intervention-effectiveness`).
  - **Closed-population assumption**: Static denominators ignore migration, inter-area mobility, births, and non-outbreak deaths during the risk period.
  - **Privacy & linkage risk**: Never output personal identifiers (`name`, `phone`, `address`, raw `id`) in tables or reports. Name-based contact linkage may miss matches or collide on homonyms.
- **Human review required before use**:
  - Review `schema_mapping.json` to confirm inferred column roles, case-status buckets, age bins, and deduplication basis match local surveillance definitions.
  - Inspect geographic hotspots alongside surveillance-completeness metrics to separate true transmission surges from testing or investigation artifacts.
  - Confirm whether small cells (`< 5` cases or denominator `< 30`) require suppression prior to external sharing.

## References

### Outbreak Attack Rates, Risk Ratios & Case Definitions
- **Centers for Disease Control and Prevention (CDC).** (2012). *Principles of Epidemiology in Public Health Practice: An Introduction to Applied Epidemiology and Biostatistics* (3rd ed.). U.S. Department of Health and Human Services.
- **Rothman, K. J., Greenland, S., & Lash, T. L.** (2008). *Modern Epidemiology* (3rd ed.). Lippincott Williams & Wilkins.
- **Katz, D., Baptista, J., Azen, S. P., & Pike, M. C.** (1978). Obtaining confidence intervals for the risk ratio in cohort studies. *Biometrics*, 34(3), 469–474.

### Binomial Proportion Confidence Intervals
- **Wilson, E. B.** (1927). Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association*, 22(158), 209–212.
- **Newcombe, R. G.** (1998). Two-sided confidence intervals for the single proportion: comparison of seven methods. *Statistics in Medicine*, 17(8), 857–872.
- **Brown, L. D., Cai, T. T., & DasGupta, A.** (2001). Interval estimation for a binomial proportion. *Statistical Science*, 16(2), 101–133.

### Direct Age Standardization
- **Ahmad, O. B., Boschi-Pinto, C., Lopez, A. D., Murray, C. J. L., Lozano, R., & Inoue, M.** (2001). *Age standardization of rates: a new WHO standard* (GPE Discussion Paper Series: No. 31). World Health Organization.
- **Breslow, N. E., & Day, N. E.** (1987). *Statistical Methods in Cancer Research, Volume II: The Design and Analysis of Cohort Studies* (IARC Scientific Publications No. 82). International Agency for Research on Cancer.
- **Fay, M. P., & Feuer, E. J.** (1997). Confidence intervals for directly standardized rates: a method based on the gamma distribution. *Statistics in Medicine*, 16(7), 791–801.

### Secondary Attack Rates & Vaccination Timing / Immortal Time Bias
- **Halloran, M. E., Longini, I. M., Jr., & Struchiner, C. J.** (2010). *Design and Analysis of Vaccine Studies*. Springer.
- **Suissa, S.** (2008). Immortal time bias in pharmacoepidemiology. *American Journal of Epidemiology*, 167(4), 492–499.
- **World Health Organization (WHO).** (2017). *Evaluation of influenza vaccine effectiveness: a guide to the design and interpretation of observational studies*. World Health Organization.

### Serological Adjustment & Bootstrap Uncertainty
- **Rogan, W. J., & Gladen, B.** (1978). Estimating prevalence from the results of a screening test. *American Journal of Epidemiology*, 107(1), 71–76.
- **Láng, Z., & Reiczigel, J.** (2014). Confidence limits for prevalence of disease adjusted for estimated sensitivity and specificity. *Preventive Veterinary Medicine*, 113(1), 13–22.
- **Efron, B., & Tibshirani, R. J.** (1993). *An Introduction to the Bootstrap*. Chapman & Hall/CRC.

## Assumptions Checklist
Record all attack-rate assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `attack_rate_report.md` / `schema_mapping.json` and verify:
- [ ] **Schema & case-status mapping (`origin: Data-dictated`)**: Upstream or auto-discovered tables, case-status encodings, deduplication basis, and dynamic age bins verified by a reviewer (`handling: Sensitivity`).
- [ ] **Closed static denominators & no fabricated splits (`origin: Data-dictated`)**: Population denominators assume negligible migration/births/non-outbreak deaths; never assumes 50/50 sex splits when sex denominators are absent (`handling: Limitation`).
- [ ] **Uniform ascertainment & right-censoring (`origin: Data-dictated`)**: Area differences in alert investigation and pending follow-up/suspected cases flagged explicitly (`handling: Bias-Analysis`).
- [ ] **Age-standardization weights & immune lag (`origin: Analyst choice`)**: Direct standardization weights and pre-contact vaccination lag (`>= 14d`) stated; naive vaccinated vs. unvaccinated ARs are **never** interpreted as causal VE (delegate to `intervention-effectiveness`) (`handling: Bias-Analysis`).
- [ ] **Rogan–Gladen assay Se/Sp & linkage (`origin: Literature/External`)**: Rogan–Gladen runs only with documented assay Se/Sp (zero invented defaults); name-based contact linkage homonym/typo risk noted (`handling: Sensitivity`).
