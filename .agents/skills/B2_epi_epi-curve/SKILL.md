---
name: B2_epi_epi-curve
description: >-
  Generate epidemiological curves (epicurves) from outbreak line-list data,
  preferring science-reviewed RECON and Epiverse R packages (such as incidence2,
  incidence, linelist, grates, and EpiCurve) when available and falling back
  cleanly to locally available R or Python tools for cross-laptop
  interoperability. Evaluates date completeness and accuracy, selects the
  appropriate time unit and case definitions, produces stratified epicurves
  (clinical outcome, location, companion reporting date), reports missing data,
  sources, limits, and exact software/package versions used, and writes a
  separate decision log. Use when asked to create epidemic curves, epi-curves,
  or incidence time-series plots from line-list outbreak data.
---

# Epidemic Curve Generation

Single canonical Domain 2 skill for generating self-documenting epidemic curves (overall and stratified) with explicit date-completeness checks, time-unit justification, visual right-truncation shading, and a standalone decision log. Formal timeliness estimation and delay-distribution modeling belong to `b2-time-to-clinical-presentation` and Domain 3 `delay-distribution`; reporting-delay correction belongs to `nowcasting`.

## Inputs

- **Required:**
  - Outbreak line-list file (`.xlsx`, `.csv`, `.tsv`, `.rds`, `.parquet`, `.duckdb`, or `.sqlite`) containing at least:
    - One or more case-level date columns (`onset_date`, `report_date`, `test_date`, `admission_date`, `outcome_date`).
    - Case classification column (`case_status`: Confirmed, Probable, Suspected, Not a case / ruled out).
    - Record identifier(s) for deduplication auditing when running standalone.
- **Optional:**
  - **Upstream orchestrator handoffs:** `schema_mapping.json` and already-deduplicated case input from `B2_epi_descriptive-epi` or Domain 1 `outputs/12_export/` (avoiding repeated deduplication), plus empirical onset-to-reporting lag from `b2-time-to-clinical-presentation` if already run.
  - Stratification columns: clinical outcome (`outcome`, `admission_date` / hospitalisation) and geographic location (`geo_parent`, `geo_unit`, facility).
  - Data dictionary or metadata specifying column definitions, case definitions, and the **extract / cutoff date** ($T_{\text{cutoff}}$).
  - Companion milestone dates (e.g., vaccination start date, policy changes) for optional plot annotations.
  - User parameters: `--output-dir` / pipeline `write_to`, preferred R package (`incidence2` vs. `EpiCurve`), specific stratifications to include/exclude, and small-cell flagging threshold (default `< 5`).

## Tools and resources

- **Preferred science-reviewed outbreak packages (use if available):**
  - **RECON / Epiverse-TRACE R ecosystem:** `incidence2` (with `grates` for ISO weeks, epiweeks, days, and months), `incidence`, `linelist`, and `aweek`.
  - **CRAN epicurve package:** `EpiCurve` (Epiconcept).
- **Cross-laptop interoperability (graceful fallback):**
  - Check for installed R versions and whether RECON/Epiverse or `EpiCurve` packages are available.
  - If unavailable (e.g., offline, restricted permissions, or missing R), fall back cleanly to the best locally available plotting stack (in priority order: R `ggplot2`, base R `graphics`/`grDevices`, or Python `matplotlib`/SVG).
- **Mandatory software & package provenance:**
  - Report exact **software runtime, package names, and version numbers** on every figure caption and in `decision_log.md`, noting whether RECON/Epiverse packages were available or a fallback was used.

## Instructions

1. **Check available tools, resolve schema, and protect privacy**
   - Check locally available runtimes (preferring the latest installed R version if present) and RECON/Epiverse / `EpiCurve` availability; record exact versions.
   - If `schema_mapping.json` from `B2_epi_descriptive-epi` is present, reuse its column and `case_status` mappings and $T_{\text{cutoff}}$; otherwise inspect the input file and data dictionary and record filename, sheet/table, row count, columns, and $T_{\text{cutoff}}$.
   - Treat all personal identifiers (`person_key`, names, phone numbers, raw `record_id`) as sensitive PII—never display them in plots, captions, summary CSVs, or `decision_log.md`.

2. **Respect upstream deduplication (do not repeat when orchestrated)**
   - **Orchestrated / pipeline mode:** If reading Domain 1's `outputs/12_export/` or the orchestrator's canonical deduplicated dataset, **do not re-deduplicate**—log the upstream source and record count verbatim.
   - **Standalone mode:** Audit and remove duplicates once in memory (exact rows → duplicate non-null IDs coalescing non-null fields if zero conflicts → null-ID near-duplicates) and log exact counts removed.
   - Verify date parsing (including Excel serial date origin `1899-12-30` when applicable), flag impossible date sequences (`report_date < onset_date`, `outcome_date < onset_date`), and flag dates after $T_{\text{cutoff}}$.

3. **Select the Y-axis case definition(s)**
   - Exclude ruled-out records (`Not a case` / test-negative alerts) from the primary epidemic curve, documenting the exact count excluded.
   - Decide whether to plot **Confirmed only**, **Confirmed + Probable**, or **Confirmed + Suspected** stacked by `case_status`. If untested `Suspected` cases are concentrated in recent days (pending lab results), stack `Confirmed` and `Suspected` so recent transmission is visible while preserving diagnostic certainty.

4. **Evaluate and select the X-axis date variable(s)**
   - Audit every candidate date column (`onset_date`, `report_date`, `test_date`, `admission_date`, `outcome_date`) for completeness (`n` and `%` missing among included cases) and epidemiological validity (plausibility, digit/heaping artefacts, proximity to true infection timing).
   - **Selection rule:**
     - Use `onset_date` as primary X-axis when missingness is `< 20%` and dates are plausible.
     - If `onset_date` has `>= 20%` missingness, severe quality issues, or strong right-truncation in recent days, also generate a companion epicurve by `report_date` (or use `report_date` as primary and explain why).
     - Use `outcome_date` (or `onset_date` stratified by outcome) when specifically illustrating mortality over time, noting onset-to-death lag.

5. **Choose the temporal aggregation unit (unified Domain 2 rule)**
   - Inspect total outbreak span (earliest to latest eligible case date) and daily volume:
     - **Span `< 60 days`:** Daily epicurve (captures acute peaks, incubation waves, and weekend effects).
     - **Span `60–90 days`:** Produce both a **daily** epicurve (acute trend detail) and an **ISO week** (Monday-start; state convention explicitly) epicurve (summary reporting), flagging any partial final week.
     - **Span `> 90 days` to `12 months`:** **ISO week** (or MMWR week—state which), flagging any partial final week.
     - **Span `> 12 months`:** **Months**.

6. **Determine the visual right-truncation shading window (not headline timeliness)**
   - To prevent readers from misinterpreting incomplete recent onset days as a downturn, shade the final $k$ days of onset-based epicurves using the empirical 75th–90th percentile of `report_date - onset_date` (reusing the empirical quantile from `b2-time-to-clinical-presentation` if already run, or computing the empirical P75–P90 solely for plot shading).
   - **Scope boundary:** Do **not** present this naive empirical lag as the outbreak's headline timeliness estimate or fit parametric delay models here—truncation-controlled timeliness belongs to `b2-time-to-clinical-presentation`, formal delay-distribution modeling belongs to `delay-distribution`, and delay correction belongs to `nowcasting`.

7. **Generate primary and stratified epicurves**
   - Always generate a **primary overall epicurve** (stacked by case definition, using `incidence2::incidence()` + `plot()` or `EpiCurve::EpiCurve()` when available, else the selected fallback).
   - Generate additional stratified epicurves when epidemiologically informative:
     - **Companion reporting-date curve** (`report_date` alongside `onset_date`) when right-truncation or missing onset dates could distort interpretation.
     - **By location** (faceted/stacked by `geo_parent` or top-affected `geo_unit`s) when multiple areas are affected; explicitly state whether Y-axis scales are fixed or free.
     - **By clinical outcome** (`died` vs. `recovered` vs. `pending`, or dedicated mortality/hospitalisation curve) when outcomes are recorded.
   - **Visual standards:** Preserve zero-count time intervals (no skipped dates/weeks); use colorblind-safe palettes (Okabe-Ito or Viridis); readable fonts (`>= 10–12 pt`); non-overlapping date labels; optionally annotate documented milestones (e.g., vaccination start).

8. **Embed required metadata on every figure**
   Every epicurve figure **must** visibly display in its subtitle, caption, and/or annotation:
   1. **Missing data count & percentage** excluded from *that specific graph*.
   2. **Data source** (filename/dataset, sheet/table, and extract/cutoff date $T_{\text{cutoff}}$).
   3. **Key limits visibly displayed** (shaded right-truncation window on onset plots, partial-week warning, pending-outcome censoring note on outcome plots, deduplication/exclusion counts).
   4. **Software, packages, and versions used** (e.g., `R 4.4.x (incidence2 2.x, ggplot2 3.x)` or fallback stack).

9. **Write the decision log, aggregated summary CSV, and reproducible script**
   - Write `decision_log.md` documenting software/packages/versions, deduplication source/counts, case-definition choices, candidate date completeness table, time-unit rationale, stratifications included/skipped, right-truncation shading window, and small-cell (`< 5`) review notes.
   - Write `epicurve_summary_counts.csv` (aggregated counts per date/stratum—zero PII) and `generate_epicurves.R` (or `.py`).

10. **Stop and alert the user when prerequisites fail**
    - Stop and ask/inform the user if total eligible cases `< 10` (suggest a tabular timeline instead), no date column has `< 50%` missingness or date formats are unparseable, or conflicting duplicate records cannot be safely resolved.

## Outputs

Honor any caller-supplied `--output-dir` / pipeline `write_to` path. Default standalone output folder: `outputs/20_descriptive/B2_epi_epi-curve/`.
1. **Epicurve figures** (300 dpi `.png`, optional `.svg`/`.pdf`):
   - `epicurve_01_overall_onset_daily.png` *(or `_weekly.png` per time-unit rule)*
   - `epicurve_02_overall_reporting_daily.png` *(if onset lag/missingness warrants)*
   - `epicurve_03_by_location.png` *(if geographically relevant)*
   - `epicurve_04_by_outcome.png` *(if outcome data relevant)*
2. **Decision log** (`decision_log.md`)
3. **Aggregated counts table** (`epicurve_summary_counts.csv`, zero PII) and **reproducible script** (`generate_epicurves.R` or `.py`)

## Success criteria

1. **Preferred packages & software provenance:** RECON/Epiverse (`incidence2`, `incidence`, `linelist`, `grates`) or `EpiCurve` used when available, clean fallback otherwise; exact runtime/package versions displayed on every figure and in `decision_log.md`.
2. **Every graph is self-documenting:** Displays missing-data count/%, data source & $T_{\text{cutoff}}$, case definitions, visible limits (shaded truncation window / partial-week note), and software/package versions.
3. **Justified choices:** `decision_log.md` documents quantitative completeness/accuracy checks for all candidate dates, time-unit rationale, case definitions, and stratification choices.
4. **Data integrity reconciled:** Plotted counts + missing-date counts + excluded ruled-out counts reconcile exactly with the deduplicated input total (zero unexplained record loss, zero PII).
5. **Reproducible execution:** Running the saved script cleanly regenerates all outputs matching `decision_log.md`.

## Limitations and human review

- **Displayed limits:** Right-truncation / reporting delay undercounts recent onset days; untested `Suspected` cases concentrate in recent days; outcome-stratified curves suffer from right-censoring; missing dates may be MNAR; apparent spikes/drops can reflect investigation, testing, weekend, or batch-entry artefacts.
- **Human review required before release:** Confirm deduplication rules, case definitions, chosen X-axis date(s), time unit, and right-truncation window; review fine location/outcome panels for small cells (`< 5`) and zero PII; verify no narrative presents right-truncated declines as an epidemic peak or intervention success.

## Assumptions Checklist
Record all epicurve assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `decision_log.md` and verify:
- [ ] **Onset vs. reporting date choice (`origin: Analyst choice`)**: Missingness threshold (`< 20%`) for preferring onset date documented; missing-date cases may be MNAR (`handling: Sensitivity`).
- [ ] **Visual right-truncation shading (`origin: Data-dictated`)**: Shaded incomplete window (empirical P75–P90 onset-to-report lag) is for visual caution only; headline timeliness belongs to `b2-time-to-clinical-presentation` and delay correction to `nowcasting` (`handling: Limitation`).
- [ ] **Time-unit & epiweek convention (`origin: Analyst choice`)**: Daily/weekly/monthly threshold (`< 60d`, `60–90d`, `> 90d`) and ISO (Mon-start) vs. MMWR (Sun-start) convention stated (`handling: Sensitivity`).
- [ ] **Surveillance artefacts vs. transmission (`origin: Data-dictated`)**: Stacked suspected cases reflect pending lab backlog, and apparent dips/spikes are checked for testing/reporting artefacts (`handling: Bias-Analysis`).
