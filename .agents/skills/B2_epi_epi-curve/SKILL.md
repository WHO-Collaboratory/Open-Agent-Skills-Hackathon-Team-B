---
name: epi-curve
description: Generate epidemiological curves (epicurves) from outbreak line-list
  data, preferring science-reviewed RECON and Epiverse R packages (such as
  incidence2, incidence, linelist, grates, and EpiCurve) when available and
  falling back cleanly to locally available R or Python tools for cross-laptop
  interoperability. Evaluates date completeness and accuracy, selects the
  appropriate time unit and case definitions, produces stratified epicurves
  (e.g., clinical outcome, location), reports missing data, sources, limits,
  and exact software/package versions used, and writes a separate decision log.
  Use when asked to create epidemic curves, epi-curves, or incidence time-series
  plots from line-list outbreak data.
---

# Epidemic Curve Generation

> **Authoring note:** Criteria, checks, and rules introduced beyond the original prompt are explicitly marked **`[Added by AI]`** so they can be reviewed, refined, or removed before finalising the skill.

## Inputs

- **Required:**
  - Outbreak line-list file (`.xlsx`, `.csv`, `.rds`, or `.parquet`) containing at least:
    - One or more case-level date columns (e.g., `date_onset`, `date_reporting`, `date_test`, `date_admission`, `date_outcome`).
    - Case classification / definition column (e.g., `case_type`: Confirmed, Probable, Suspected, Not a case / ruled out).
    - `[Added by AI]` Record identifier(s) (e.g., `id`, or composite key fields) so duplicates can be audited before counting cases.
- **Optional:**
  - Stratification columns: clinical outcome (`outcome`, `date_admission` / hospitalisation) and geographic location (`health_zone`, `ward`, district, facility).
  - `[Added by AI]` Data dictionary sheet or metadata specifying column definitions, case definitions, and the **data extract / cutoff date** (critical for quantifying right-truncation).
  - `[Added by AI]` Companion datasets or milestone dates (e.g., `vaccinations` start date, `alerts` table, policy change dates, or `population` denominators for per-capita context).
  - `[Added by AI]` User-specified preferences (target output folder, preferred R package between `incidence2` and `EpiCurve`, specific stratifications to include/exclude).

## Tools and resources

- **Preferred science-reviewed outbreak packages (use if available):**
  - **RECON / Epiverse-TRACE R ecosystem:** `incidence2` (with `grates` for ISO weeks, epiweeks, days, and months), `incidence`, `linelist`, and `aweek`.
  - **CRAN epicurve package:** `EpiCurve` (Epiconcept).
- **Cross-laptop interoperability (graceful fallback):**
  - Check for installed R versions and whether RECON/Epiverse or `EpiCurve` packages are available.
  - If those packages are not available on the laptop (e.g., offline, restricted permissions, or missing R), do not block the analysis: fall back cleanly to the best locally available plotting stack (in priority order: R `ggplot2`, base R `graphics`/`grDevices`, or Python plotting/SVG libraries).
- **Mandatory software & package provenance:**
  - Always report the exact **software runtime, package names, and version numbers** used to create the graphs (in figure captions and in `decision_log.md`), and note whether RECON/Epiverse packages were available or a fallback was used.

## Instructions

1. **Check available tools and inspect data structure**
   - Check locally available runtimes (preferring the latest installed R version if present) and whether RECON/Epiverse packages (`incidence2`, `incidence`, `linelist`, `grates`, `aweek`) or `EpiCurve` are installed. Use RECON/Epiverse packages if available; otherwise select the best available local fallback and record the exact software, packages, and versions used.
   - Read the input file and its data dictionary (if present). Record the file name, sheet name, row count, column names, and extract/cutoff date.
   - `[Added by AI]` Protect privacy: treat all personal identifiers (`case_name`, `id`, etc.) as sensitive PII — never display individual names or IDs in plots, captions, console summaries, or the decision log.

2. **Audit data quality and deduplicate before plotting** `[Added by AI]`
   - Check for exact duplicate rows and partial duplicates (e.g., matching `id` or identical person/ward/onset records where one copy has missing fields). Coalesce non-null fields if safe, verify zero conflicting values, and log the exact number of duplicate records removed.
   - Verify date parsing (including Excel serial date conversion using origin `1899-12-30` when applicable), flag impossible date sequences (e.g., `date_reporting < date_onset`, `date_outcome < date_onset`), and flag dates after the extract/cutoff date.

3. **Select the Y-axis case definition(s)**
   - Inspect all values in the case classification column (e.g., `Confirmed case`, `Probable case`, `Suspected case`, `Not a case`, missing).
   - Exclude ruled-out records (`Not a case` / test-negative alerts) from the primary epidemic curve, documenting the exact count excluded.
   - Decide whether to plot **Confirmed only**, **Confirmed + Probable**, or **Confirmed + Suspected** stacked by `case_type`. If untested `Suspected` cases are concentrated in the most recent days (pending lab results), stack `Confirmed` and `Suspected` so recent transmission is visible while preserving diagnostic certainty.

4. **Evaluate and select the X-axis date variable(s)**
   - Audit every candidate date column (`date_onset`, `date_reporting`, `date_test`, `date_admission`, `date_outcome`) for:
     - **Completeness:** count and `%` missing among included cases.
     - **Accuracy & epidemiological validity:** plausibility checks, digit/heaping artefacts, and proximity to true infection timing (`date_onset` is epidemiologically preferred over `date_reporting` or `date_test` for tracking transmission dynamics).
   - `[Added by AI]` **Selection rule:**
     - Use `date_onset` as the primary X-axis when missingness is acceptable (typically `< 20%`) and dates are epidemiologically plausible.
     - If `date_onset` has high missingness (`>= 20%`), severe quality errors, or strong right-truncation in recent days, also generate a companion epicurve by `date_reporting` (or use `date_reporting` as primary and explain why).
     - Use `date_outcome` (or `date_onset` stratified by outcome) when specifically illustrating mortality over time, noting the delay from onset to death.

5. **Choose the temporal aggregation unit (days, epiweeks, or months)**
   - Inspect the total time span (earliest to latest case date) and daily case volume, then choose the unit that best reveals outbreak dynamics without excessive noise or over-smoothing:
     - `[Added by AI]` **Days:** preferred for acute or rapidly evolving outbreaks spanning `< 8–10 weeks` (or when daily peaks, incubation-period waves, or weekend reporting effects matter).
     - `[Added by AI]` **Epiweeks (ISO weeks / Monday-start or MMWR weeks — state which):** preferred for outbreaks spanning `~8 weeks to 12 months`, or when daily counts are sparse/noisy; clearly flag any partial final week.
     - `[Added by AI]` **Months:** preferred for endemic or multi-year time series (`> 12 months`).
   - When the span sits near a boundary (e.g., 8–12 weeks), consider producing both a **daily** epicurve (for acute trend detail) and a **weekly** epicurve (for summary reporting).

6. **Estimate reporting lag and right-truncation limits** `[Added by AI]`
   - Compute the empirical delay distribution (`date_reporting - date_onset`: median, IQR, and 90th percentile) from cases with both dates.
   - Define the **right-truncation window** at the end of onset-based curves (e.g., the final $k$ days corresponding to the 75th–90th percentile of onset-to-reporting lag, or at minimum the median lag) and visually shade or annotate it directly on the plot so readers do not misinterpret reporting lag as a real downturn.

7. **Determine relevant stratifications and generate multiple epicurves**
   - Always generate a **primary overall epicurve** (e.g., stacked by case definition, using `incidence2::incidence()` + `plot()` or `EpiCurve::EpiCurve()` if available, or the selected local fallback).
   - Evaluate whether additional stratified epicurves add epidemiological value and generate them when relevant:
     - **By clinical outcome** (e.g., `died` vs `recovered` vs `pending`, or a dedicated mortality/hospitalisation epicurve) when deaths or severe outcomes are present and sufficient to show severity dynamics.
     - **By location** (e.g., faceted or stacked by `health_zone`, district, or top-affected `ward`s) when multiple geographic units are affected and spatial spread or staggered waves are evident.
     - `[Added by AI]` **Companion date-axis curve** (e.g., by `date_reporting` alongside `date_onset`, or daily alongside epiweeks) whenever right-truncation or missing onset dates could distort interpretation.
   - `[Added by AI]` **Visual & design standards for every graph:**
     - Preserve zero-count time intervals (no skipped dates/weeks on the X-axis).
     - Use a colorblind-safe palette (e.g., Okabe-Ito or Viridis) and readable font sizes (`>= 10–12 pt`) with non-overlapping date labels.
     - If faceting by location, state explicitly whether Y-axis scales are fixed or free (use fixed scales to compare magnitude, free scales only when highlighting wave timing across differently sized areas).
     - Optionally annotate major outbreak milestones (e.g., vaccination start date) if documented in the data.

8. **Embed required metadata on every graph (missing data, source, limits, and software)**
   - Every single epicurve figure **must** explicitly display in its subtitle, caption, and/or on-plot annotation:
     1. **Missing data count & percentage** excluded from *that specific graph* (e.g., missing date variable, plus missing stratification variable if stratified).
     2. **Data source** (exact filename, sheet name, and extract/cutoff date).
     3. **Key limits displayed visibly** (e.g., shaded right-truncation window on onset plots, partial epiweek warning, pending-outcome censoring note on outcome plots, and deduplication/exclusion counts).
     4. **Software, packages, and versions used** to generate the graph (e.g., `R 4.6.1 (base graphics/grDevices)` or `R 4.6.1 (incidence2 2.x, ggplot2 3.x)`).

9. **Write the separate decision log and reproducible script**
   - Save a standalone decision log file (`decision_log.md`) documenting every analytical decision made, the evidence/numbers inspected before deciding, alternatives considered, rationale, and the exact software, packages, and versions used (including whether RECON/Epiverse packages were available).
   - `[Added by AI]` Save the complete, self-contained script (`generate_epicurves.R` or `.py`) that reproduces all figures and logs runtime/package versions.

10. **Stop and alert the user when data conditions prevent reliable epicurves** `[Added by AI]`
    - Stop and ask/inform the user if:
      - Total eligible cases are too few (`< 10` cases) to form a meaningful epicurve (suggest a tabular timeline/line-list summary instead).
      - No date column has `< 50%` missingness or date formats are ambiguous/unparseable.
      - Conflicting duplicate records cannot be safely resolved without domain confirmation.

## Outputs

Save all outputs in a dedicated output folder (e.g., `outputs/epicurves/` or the user-specified directory):

1. **Multiple epicurve figures** (saved as high-resolution `.png` at 300 dpi `[Added by AI]` and optionally vector `.svg`/`.pdf`), clearly named by content, for example:
   - `epicurve_01_overall_onset_daily.png` — Primary epicurve by symptom onset, stacked by case definition, with shaded right-truncation zone.
   - `epicurve_02_overall_reporting_daily.png` *(if onset lag/missingness warrants)* — Companion epicurve by reporting date.
   - `epicurve_03_by_location.png` *(if geographically relevant)* — Faceted/stacked epicurve by health zone or ward.
   - `epicurve_04_by_outcome.png` *(if mortality/severity is relevant)* — Epicurve stratified by clinical outcome (or dedicated deaths/hospitalisations curve).
   - *(Each figure displays its own missing-data count/%, data source, case definition scope, visible limits, and software/packages/versions used.)*
2. **Separate decision log file** (`decision_log.md`):
   - Structured record of every decision made:
     - Software, packages, and exact version numbers used (and availability check for RECON/Epiverse/`EpiCurve`)
     - Data quality & deduplication actions (raw vs deduplicated counts)
     - Case definition inclusion/exclusion choices
     - X-axis date column comparison table (completeness %, plausibility, choice & rationale)
     - Time unit selection (days vs epiweeks vs months, epiweek convention, partial periods)
     - Stratifications selected and any stratifications deliberately skipped (with reasons)
     - Right-truncation window estimation and limitations noted
3. `[Added by AI]` **Reproducible script** (`generate_epicurves.R` / `.py`) and **aggregated plot data summary table** (`epicurve_summary_counts.csv`, containing only aggregated counts — zero PII).

## Success criteria

1. **Preferred packages & full software provenance:** RECON/Epiverse packages (`incidence2`, `incidence`, `linelist`, `grates`) or `EpiCurve` are used when available, with clean interoperable fallback otherwise, and the exact software, package names, and version numbers used are explicitly reported on every figure and in `decision_log.md`.
2. **Every graph is self-documenting:** Inspecting any output PNG/SVG confirms it displays (a) the exact missing-data count and percentage for that graph, (b) the exact data source and extract date, (c) clear axis/legend labels with case definitions, (d) visible limits (such as a shaded right-truncation window or partial-week note), and (e) software/package versions used.
3. **Justified date, unit, and stratification choices:** `decision_log.md` exists as a separate file and documents quantitative completeness/accuracy checks for all candidate date columns, why the chosen time unit (days/epiweeks/months) fits the outbreak span, which case definitions were included/excluded, and why each outcome/location epicurve was produced or omitted.
4. `[Added by AI]` **Data integrity reconciled:** Deduplicated case counts plotted plus reported missing-date counts and excluded ruled-out counts reconcile exactly with the input line-list row count (zero unexplained record loss and zero PII leaked).
5. `[Added by AI]` **Reproducible execution:** Running the saved script cleanly regenerates every output figure and matches the counts logged in `decision_log.md`.

## Limitations and human review

- **Displayed limits (must be communicated on plots and in the decision log):**
  - **Right-truncation / reporting delay:** Recent days on onset-based epicurves systematically undercount true incidence because newly symptomatic cases have not yet been reported or entered.
  - **Pending laboratory tests & outcomes:** Untested `Suspected` cases are concentrated in recent days (lab turnaround lag), and outcome-stratified epicurves suffer from right-censoring (pending outcomes underestimate recent mortality).
  - **Missing dates & unmeasured ascertainment:** Cases missing onset/reporting dates are excluded from plotted bars (and may not be missing completely at random); routine line-list curves only reflect *detected and investigated* alerts, not undetected or asymptomatic infections.
  - `[Added by AI]` **Surveillance artefacts:** Apparent spikes or drops can reflect changes in alert investigation rates, testing capacity, weekend/holiday reporting, or batch data entry rather than true transmission changes.
- **What a human epidemiologist must review before release:**
  - Confirm that the deduplication rules and case definition groupings match the outbreak response's official sitrep conventions.
  - Validate that the chosen X-axis date(s), time unit, and right-truncation cutoff window are appropriate for the target decision-makers.
  - Review location and outcome stratifications for small-cell privacy concerns (e.g., wards with `< 5` cases or deaths) and confirm no PII appears anywhere in the figures or decision log.
  - `[Added by AI]` Verify that narrative interpretation does not mistakenly present right-truncated onset declines as an epidemic peak or intervention success.


## Assumptions Checklist
Record all epicurve assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `decision_log.md` and verify:
- [ ] **Onset vs reporting date choice (`origin: Analyst choice`)**: Missingness threshold (`< 20%`) for preferring onset date documented; missing-date cases may be MNAR (`handling: Sensitivity`).
- [ ] **Stationary right-truncation window (`origin: Data-dictated`)**: Shaded incomplete window (P75–P90 of onset-to-report lag) assumes stationary reporting lag; delegate full delay correction to `nowcasting` (`handling: Limitation`).
- [ ] **Time-unit & epiweek convention (`origin: Analyst choice`)**: Daily vs weekly aggregation and ISO (Mon-start) vs MMWR (Sun-start) convention stated (`handling: Sensitivity`).
- [ ] **Surveillance artefacts vs transmission (`origin: Data-dictated`)**: Stacked suspected cases reflect pending lab backlog, and apparent dips/spikes are checked for testing/reporting artefacts (`handling: Bias-Analysis`).
