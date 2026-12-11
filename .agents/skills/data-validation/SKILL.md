---
name: data-validation
description: Perform comprehensive, read-only epidemiological dataset validation and data quality assessment across multi-sheet workbooks, tabular files, and spatial boundaries. Serves as Step 7 (pre-export readiness gate) in the Domain 1 data-management-pipeline after cleaning, deduplication, and PII redaction, and can also run standalone before cleaning or analysis. Classifies confirmed errors, potential issues, expected missingness, and informational findings into CRITICAL, HIGH, WARNING, and INFO tiers with explicit issue granularities, PII-safe logs, structured JSON summaries, readiness_gate, and reproducible scripts. Do not use for modifying, standardizing, or deduplicating datasets.
---

# Epidemiological Data Validation

Perform a read-only, reproducible quality audit of epidemiological surveillance datasets, supporting tables, and spatial boundaries. This skill **diagnoses and reports** data issues without altering source files or performing data cleaning.

> **Role in `data-management-pipeline` vs `dq-dimensions`:** `dq-dimensions` is the pre-cleaning 12-dimension profiling gate (Step 2b, feeding `dq-date-flags`/`dq-date-clean`/`dq-data-clean`). `data-validation` is the **Step 7 post-cleaning / pre-export validation & cross-table/spatial readiness gate** (consuming cleaned, deduplicated, and pseudonymised CSVs from `outputs/09_pii/` or `outputs/08_dedup/`, writing to `outputs/11_validation/`, and emitting `readiness_gate` before Step 8 `export-data`). It also works standalone on raw or processed workbooks.

## Inputs

### Input Contract

| Parameter | Required | Type / Format | Description & Discovery Behavior |
|---|---|---|---|
| `dataset_path` | Conditional | File or directory path (`.xlsx`, `.csv`, `.parquet`, or folder) | Primary epidemiological dataset or workbook. If omitted, discover raw/unprocessed tabular files in the workspace (excluding test-run and output directories). Explicitly declare format support and error clearly if an optional format driver (e.g., `.parquet`) is unavailable. |
| `spatial_paths` | Optional | One or more `.geojson`, `.json`, or `.gpkg` files | Administrative boundary files (lower-level and higher-level polygons with population/area attributes). Auto-discovered in the data directory if omitted; report explicitly if `.gpkg` support requires an uninstalled driver. |
| `data_dictionary` | Optional | Sheet/table name or file path | Metadata table mapping `(table/sheet, column, description)`. Auto-detected from sheets named `*dictionary*` or `*metadata*` when present. |
| `reference_dataset` | Optional | File path | Optional comparison dataset (e.g., a cleaned version) for structured schema/value/issue diffing. Must be genuinely implemented when supplied (never a silent no-op), while standalone validation MUST succeed without any reference file. |
| `schema_map` | Optional | File path (`.json`/`.yaml`) or inline mapping | Optional mapping from physical dataset column names and table names to canonical semantic roles (overrides or extends metadata-driven inference). In `data-management-pipeline`, load confirmed configs from `outputs/03_mapping/*.json` (Step 2). |
| `vocab_config` | Optional | File path (`.json`/`.yaml`) or inline mapping | Optional canonical value sets and synonym/abbreviation rules per semantic field (extends dictionary/frequency-based inference). |
| `id_semantics` | Optional | Enum (`auto`, `numeric`, `opaque_string`) | Controls identifier normalization: strip leading zeros **only** when identifier semantics represent numeric integers (`numeric`, or `auto` when verified from dictionary/value pattern without fixed-width string risk); default avoids altering potentially significant leading zeros in opaque string codes. |
| `fuzzy_threshold` | Optional | Float (`0.0–1.0`, default `0.85`) | Similarity threshold for non-destructive fuzzy name matching within demographic/temporal blocks (set `1.0` to disable fuzzy matching). |
| `extract_date` | Optional | ISO date (`YYYY-MM-DD`) | Surveillance data cutoff date. In `data-management-pipeline`, read `data_end` from `outputs/01_aims/aims.json` if present; otherwise infer from filename/metadata or record maximum observed date as an informational baseline. |
| `campaign_start_date` | Optional | ISO date (`YYYY-MM-DD`) | Intervention/vaccination start date, if applicable. If omitted, derive from aggregate intervention table or skip campaign-floor check with a structured capability note. |
| `outbreak_start_date` | Optional | ISO date (`YYYY-MM-DD`) | Earliest expected target-disease onset date, if known. In `data-management-pipeline`, read `study_start` from `outputs/01_aims/aims.json` if present; never hardcode; stratify early-date flags by case classification. |
| `stale_outcome_days` | Optional | Integer (default `14`) | Days elapsed from hospital admission to cutoff after which an open/pending stay without outcome or outcome date is flagged for follow-up. |
| `serosurvey_window_days` | Optional | Pair `[min, max]` | Expected sampling interval after last contact; derive from data dictionary/metadata when present or apply only when configured/documented. |
| `output_dir` | Optional | Directory path | Directory for validation artifacts (`outputs/11_validation/` when run inside `data-management-pipeline`; defaults to `./validation_outputs/` standalone). |
| `pii_columns` | Optional | List of column names | Personal identifier columns (plus any columns flagged `contains_pii: true` in `outputs/03_mapping/*.json` or metadata/dictionary) to redact/pseudonymize in logs and verify redacted in post-Step 5 runs. |

## Tools and resources

- **Runtime & packages**: Python 3.10+ with `openpyxl` (for `.xlsx`), standard-library `csv`/`json`/`hmac`/`hashlib`/`difflib`, optional `pyarrow` or `polars` (when `.parquet` inputs are supported/requested), and `shapely` (with a pure-Python ray-casting fallback) for true point-in-polygon and polygon-dissolve checks; optional `geopandas`/`fiona`/`sqlite3` if `.gpkg` is supported. *(Pipeline language pathway: if `outputs/00_pipeline/settings.json` sets `language: "R"` in an R-only environment without Python, implement the same read-only checks and `readiness_gate` outputs in R per `../data-management-pipeline/references/dependency-map.md` and log the language pathway in the handover report.)*
- **Dependency declaration**: Embed PEP 723 inline script metadata (`# /// script`) or emit a dependency manifest (`requirements.txt`) so the validation script can be re-executed reproducibly (e.g., via `uv run` or `python`).
- **Capability transparency**: Explicitly record in `validation_summary.json` (`metadata.capabilities`) which input formats, optional parameters, and spatial checks are supported, executed, or skipped, and raise an explicit error (never silent failure or silent no-op) when an unsupported format or unimplemented parameter is requested.
- **Read-only constraint**: Open all input files in read-only mode. Never overwrite, edit, sort, or save over original input datasets.

## Instructions

### 1. Enforce the Validation vs. Cleaning Boundary
1. **Do not clean or mutate data**: Validation identifies, measures, classifies, and logs issues; it does not standardize values, impute blanks, drop duplicates, merge fuzzy matches, or overwrite input tables.
2. **Preserve originals**: Verify input file checksums (SHA-256) at start and finish to guarantee zero modifications to source files.
3. **Avoid scenario hardcoding**: Never hardcode dataset paths, country/place names, pathogen parameters, expected record counts, hospital names, scenario dates, or rigid single-schema assumptions. Load reference lists (administrative units, facilities, referral flags, age groups, sampling windows) dynamically from discovered metadata, spatial files, and `schema_map`/`vocab_config`.

### 2. Discover Datasets, Schemas, and Metadata
1. **Inventory inputs**: List all discovered tabular files/sheets and spatial files, recording row counts, column counts, file sizes, and pre/post SHA-256 hashes.
2. **Parse data dictionary & verify semantic definitions**: If a data dictionary sheet/file exists, verify 100% bidirectional coverage (columns missing from dictionary and dictionary entries missing from tables), and extract table semantics, indicator definitions, date-basis definitions (e.g., alert date vs. onset/reporting date), geographic attribution semantics (e.g., case residence vs. naming-case unit), and PII hints.
3. **Map table roles and semantic fields dynamically**: Classify tables by schema and dictionary semantics (`linelist`, `contacts`, `vaccinations`, `serosurvey`, `alerts`, `facilities`, `population`, `mobility`, `data_dictionary`, spatial layers). Map physical columns to canonical semantic roles using `schema_map`, dictionary descriptions, and synonym/alias matching so downstream checks operate across varied header conventions.
4. **Normalize transiently in memory only**: Normalize whitespace, casing, numeric units, date formats, and mapped vocabulary variants *in memory* so structural, temporal, duplicate, and cross-table checks are not masked by formatting noise—while logging formatting defects separately and preserving raw values for inspection.

### 3. Validate Structure, Completeness, Types, Vocabularies, and Ranges
Run checks per table and emit explicit findings (never burying supporting-table violations only in JSON prose):
1. **Completeness & conditional missingness**:
   - Compute null/blank counts and percentages for every column.
   - Distinguish **expected/structural missingness** (e.g., hospitalization fields blank for non-admitted cases, vaccination dates blank for unvaccinated individuals, genuinely pending outcomes before extract cutoff) from **broken conditional pairs** (e.g., facility without admission date or vice versa; outcome without outcome date or vice versa; confirmed/ruled-out classification missing test date; untested suspected status with test date; vaccinated status without vaccination date or unvaccinated/blank status with vaccination date).
   - Keep conditional states **mutually exclusive**: separate broken partial outcome pairs (e.g., `date_outcome` populated with blank `outcome`, or `outcome` populated with blank `date_outcome`) from genuinely open/pending cases (both `outcome` and `date_outcome` blank).
2. **Identifiers, data types & format consistency**:
   - **ID normalization & collision checks**: Check ID columns for mixed types, whitespace, float-formatted integers (e.g., `12345.0`), alphabetic/delimiter prefixes (e.g., `ID-`), and leading zeros. Strip leading zeros **only** when `id_semantics` supports numeric integer identifiers (`numeric` or validated `auto`); otherwise preserve leading zeros as potentially meaningful string characters. Always **preserve original raw identifiers**, log formatting anomalies separately, and explicitly detect **normalization collisions** where distinct raw ID values collapse to the same normalized key.
   - Check date columns (matching explicit date-column semantics rather than naive substring matches) for mixed string formats (`YYYY-MM-DD`, `DD/MM/YYYY`, `MM/DD/YYYY`), unparseable strings, or native datetime vs. text inconsistency.
   - Check numeric columns (age, doses, beds, counts, coordinates) for string encoding, unit suffixes (e.g., `years`, `yrs`, `y`, `ans`, `months`), non-numeric text, or boolean confusion.
3. **Controlled vocabularies & geographic labels**:
   - Compare categorical values (`case_classification`, `sex`, `outcome`, `vaccination_status`, `contact_status`, `test_result`, `facility_type`, `age_group`) against canonical vocabularies derived from `vocab_config`, the data dictionary, or dominant canonical forms; report whitespace, casing, unambiguous synonyms/abbreviations, and unmapped/corrupted values separately.
   - Validate all geographic columns (`admin2`, `admin1`) across every table against spatial boundary properties—**including records with misspelled or unstandardized raw names** (evaluated after in-memory normalization and fuzzy matching), rather than skipping non-canonical rows.
4. **Numeric, uniqueness & structural domain checks**:
   - Check age bounds (`0–120`), non-negative counts/doses/beds (`beds > 0` or `>= 0` per schema), proportion bounds (`0–1`), origin row sums in mobility matrices (`≈ 1.0`), surveillance funnel monotonicity (`0 <= validated <= investigated <= alerts`), self-referential contact links (`from == to`), duplicate keys in supporting tables, and complete expected grid coverage (`dates × admin_units`, `admin_units × age_groups`, `origin × destination`), emitting structured issues whenever violated.

### 4. Assess Uniqueness, Duplicate Semantics, and Non-Destructive Entity Resolution
1. **Primary key integrity**: Count missing primary keys (`id`), non-unique normalized non-null keys, and raw-to-normalized ID collisions. Compute extra duplicate rows accurately as `sum(group_size - 1)` across duplicate groups (handling multiplicity $\ge 2$ properly).
2. **Distinguish formatting-only vs. substantive conflicts**: When comparing records within a duplicate normalized-ID group, compare **in-memory normalized semantic values** across all non-ID attributes (ignoring pure formatting noise already logged separately, such as `'Female'` vs. `'f'` or `'29'` vs. `'29 years'`). Separate groups into:
   - **Exact semantic duplicates** (identical after in-memory normalization; optionally noting whether raw cells differed only in formatting).
   - **Substantive conflicting duplicates** (same normalized key with differing semantic attribute values, listing the exact conflicting columns).
3. **Full-row exact duplicates**: Count identical rows across all columns (separating null-ID exact full-row duplicates from non-null-ID duplicates).
4. **Composite-key duplicates across missing AND distinct IDs**:
   - Construct composite person/event keys (requiring non-null `(normalized_name, admin_unit, sex, age, date_onset)` or configured equivalent) **only when required components are present**—never coerce missing names or dates to `""`.
   - Evaluate composite-key matches across **all** qualifying records to detect: (a) null-ID rows matching non-null-ID rows, (b) null-ID rows matching other null-ID rows, and (c) **potential duplicates carrying distinct non-null IDs** (e.g., re-entries or transposed ID digits).
   - Flag records missing both primary `id` and `name` as unresolvable by key/name matching alone.
5. **Configurable fuzzy matching with corroboration (never auto-merge)**:
   - Within exact demographic and temporal blocks (e.g., shared `(admin_unit, sex, age, date_onset)` when non-null), run configurable fuzzy string matching (`fuzzy_threshold`) on normalized personal names to surface typo-corrupted near-duplicates among null-ID and distinct-ID records.
   - Emit a **confidence score** (`0.0–1.0`) and demographic/temporal corroboration summary for each candidate match, classify as `potential_issue` for **human review**, and **never automatically merge, drop, or mutate records** based on fuzzy matches.

### 5. Run Epidemiologically Sound Temporal, Clinical & Occupancy Checks
Apply biologically and operationally sound logic that separates impossibilities from plausible clinical/operational exceptions:
1. **Cutoff boundary**: If `extract_date` is known, flag dates strictly after the extract window (`CRITICAL`). Record `max_observed_date` alongside `extract_date` so census calculations do not conflate an extract-morning timestamp with an incomplete surveillance day.
2. **Biological/mathematical impossibilities vs. operational/clinical exceptions**:
   - **Hard sequence / interval impossibilities (`CRITICAL`)**: `date_first_contact > date_last_contact`; `date_vaccination > date_outcome` when `outcome` indicates death (post-mortem vaccination); `date_outcome < date_onset` for fatal outcomes (or verified impossible reversals).
   - **Plausible operational & clinical exceptions (classify as `WARNING` or `HIGH` `potential_issue` for review, NEVER universal `CRITICAL`)**:
     - `date_test < date_onset`: can represent **pre-symptomatic/contact screening** or asymptomatic testing prior to symptom onset, versus a date-entry error; stratify by whether the person appears in contact tracing / screening when available.
     - `date_admission < date_onset`: can represent **nosocomial/hospital-acquired infection** during an unrelated inpatient stay or pre-onset isolation admission, versus a date-entry error.
     - `date_reporting < date_onset`: can represent pre-symptomatic alert investigation or reporting-date typo.
     - `date_reporting > date_test`: can reflect delayed line-list entry of an already-tested specimen.
     - `date_admission > date_outcome`: may represent post-discharge readmission coding or date reversal (`HIGH`/`WARNING` review).
3. **Exposure vs. onset (avoid false positives)**:
   - Enforce `date_first_contact <= date_onset` as the biological exposure constraint (`HIGH` if violated).
   - Classify `date_last_contact > date_onset` (when `date_first_contact <= date_onset`) as `INFO` (valid ongoing household/caregiver exposure).
4. **Vaccination timing**:
   - Flag `date_vaccination < campaign_start_date` (`HIGH`/`confirmed_error` when campaign floor is confirmed).
   - Report `date_vaccination > date_onset` or `date_vaccination > date_outcome` (for non-fatal outcomes) as `INFO` (or `WARNING` if the register strictly records pre-exposure doses), noting time-varying exposure implications for downstream vaccine-effectiveness analysis.
5. **Pre-outbreak dates**:
   - Stratify `date_onset < outbreak_start_date` (or earliest confirmed target-disease onset when omitted) by `case_classification`: flag confirmed target-disease cases prior to index onset (`HIGH`/`CRITICAL`), while classifying ruled-out/non-confirmed alerts consistent with the alerts time series as `INFO`.
6. **Severity, hospitalization & bed-occupancy plausibility**:
   - Flag fatal cases lacking admission metadata (`WARNING` — community deaths vs. uncaptured hospitalization).
   - Flag hospitalized stays lacking **both** `outcome` and `date_outcome` after `> stale_outcome_days` (`WARNING`), keeping them separate from recent pending stays (`<= stale_outcome_days`, `INFO`) and broken partial outcome pairs (`HIGH`).
   - **Distinguish admissions from occupancy**: Report daily incident admissions separately from estimated daily bed occupancy (`[date_admission, date_discharge/outcome]`). Before estimating occupancy: (i) deduplicate records in memory, (ii) detect **overlapping inpatient stays** for the same person across rows/hospitals, (iii) **never** assume resolved cases with missing `date_outcome` remain hospitalized through cutoff, and (iv) compute **uncertainty bounds** (e.g., lower bound using complete stays with known admission and outcome/discharge dates vs. sensitivity bound incorporating genuinely pending stays capped at `max_observed_date` or observed median length-of-stay). Report the share of stays missing discharge dates/outcomes alongside any capacity exceedance warning, avoiding unsupported point-estimate overflow claims.

### 6. Perform Cross-Table Reconciliation and Spatial Validation
1. **Verify indicator & geographic semantics first**: Confirm from the data dictionary/metadata whether tables measure the same event date basis (alert date vs. onset/reporting date), capture scope, and geographic unit attribution (e.g., contact's residence vs. naming case's residence) before flagging discrepancies.
2. **Contact tracing & serosurvey linkage**:
   - Check exact, normalized, and corroborated fuzzy linkage from `contacts` (`from`, `to`) and `serosurvey` (`named_by`, `contact_name`) to `linelist` and `contacts`, requiring demographic corroboration (`age`, `sex`, `admin_unit`) to avoid false homonym collisions (`INFO` when names match but demographics disagree).
   - **Post-Step 5 pseudonymised inputs (`pii-redaction`):** When personal columns already hold deterministic keyed tokens (`PER-<hex>`, `REC-<hex>`) and `pii_key` is present, validate **exact cross-table token linkage** (confirming Step 6 relational links survived pseudonymisation) instead of raw-name fuzzy matching, and assert **zero unredacted raw PII** remains in any table before marking `readiness_gate.passed = true`.
   - Verify `contacts` `was_case` / `status` consistency against linked `linelist` classifications (`was_case == True` mapping to ruled-out `Not a case`, or `was_case == False` matching a confirmed/suspected case with concordant demographics).
   - Verify demographic (`age`, `sex`) and geographic agreement across `linelist`, `contacts`, and `serosurvey`, check `serosurvey` sampling windows when documented/configured, and summarize `serosurvey` positivity vs. `was_case` as an `INFO` epidemiological sanity check.
3. **Vaccination-date & aggregate-to-individual reconciliation**:
   - Reconcile aggregate `vaccinations` doses by `(date, admin_unit)` against individual `date_vaccination` counts in **both** `linelist` and `contacts`—calibrating severity by geographic semantics (e.g., `HIGH` when the individual's own residence ward reports `0` doses vs. `WARNING` when the table records only the naming case's ward).
   - Reconcile `date_vaccination` and `vaccination_status` **between linked individual records** (e.g., `contacts` where `was_case == True` vs. matched `linelist` rows).
   - Reconcile `alerts.validated` against `linelist` counts overall, **by administrative unit**, and **by time** (reporting unit capture ratios `linelist / validated` and distinguishing late-window reporting lag from systemic under-capture).
   - Reconcile `population` sums against spatial polygon population properties at every admin level, and check facility referral routing dynamically using `type == "referral"` from `facilities`.
4. **True spatial geometry & impact-based escalation**:
   - Validate polygon geometric validity (`is_valid`), point-in-polygon containment for facility coordinates (`longitude`, `latitude`) against assigned admin polygons (never bounding boxes alone), and higher-level admin dissolve checks (`unary_union` of lower-level polygons compared via symmetric difference, `area_km2`, and `population`).
   - Automatically detect swapped or misassigned admin boundaries across zones.
   - **Escalate spatial findings by downstream spatial impact**: verified boundary swaps, misassigned polygons, facilities outside assigned polygons, and denominator-distorting population mismatches → **`CRITICAL`**; non-swapped minor attribute rounding or sliver discrepancies with intact geometry → `WARNING` or `HIGH` depending on distortion.

### 7. Classify Findings by Category, Severity, and Granularity
Every logged entry MUST specify **finding category**, **severity tier**, and **granularity**—and **clean checks must be separated from issue counts**:
- **Granularity (`granularity`)**:
  - `row`: Single record defect (tagged with `row_index`, `record_id`, and pseudonymized `record_token`).
  - `group`: Multi-record cluster (e.g., duplicate ID group, composite duplicate cluster, fuzzy-match candidate pair, overlapping hospital stays).
  - `column`: Column-wide type/encoding/missingness defect (reporting exact `affected_records`).
  - `table`: Table-level structural/grid/dictionary failure.
  - `aggregate`: Cross-table or spatial-unit finding (e.g., ward capture ratio gap, facility capacity uncertainty, admin-1 polygon swap).
- **Finding Categories (`category`)**:
  1. `confirmed_error`: Objective violation of schema, integrity, biological/mathematical impossibility, or verified spatial misassignment.
  2. `potential_issue`: Ambiguous anomaly requiring epidemiological/operational review, fuzzy-match adjudication, or conflict-coalescing decision.
  3. `expected_missingness`: Structural blanks consistent with clinical/surveillance workflow.
  4. `informational`: Valid epidemiological edge cases or non-erroneous structural context (ongoing post-onset exposure, baseline non-confirmed alerts, homonym collisions, time-varying post-onset vaccinations).
- **Severity Tiers (`severity`)**:
  - `CRITICAL`: Verified integrity failures, biological impossibilities, or spatial boundary errors that **block intended downstream analysis** (e.g., post-cutoff dates, post-mortem vaccination, `date_first_contact > date_last_contact`, missing primary keys, exact/substantive duplicate IDs, unparseable/out-of-range critical fields preventing analysis, invalid polygon geometries, verified boundary swaps/misassignments, facility outside polygon).
  - `HIGH`: Substantially biases incidence, delays, severity, or cross-table linkage if unresolved (e.g., broken conditional pairs, `date_first_contact > date_onset`, unlinked `contacts`/`serosurvey` cases, `was_case` contradictions, unmapped unknown category/geographic/facility labels, fuzzy/composite duplicate candidates, unresolvable null-ID + null-name rows, large `alerts.validated` vs. `linelist` capture gaps, cross-table vaccination disagreements).
  - `WARNING`: **Deterministically recoverable formatting/encoding issues** (unless materially preventing analysis—e.g., string-encoded dates/numbers/coordinates, age unit suffixes, `.0`/prefix/whitespace/semantic-numeric leading-zero ID variants, unambiguous casing/whitespace/synonym vocabulary and ward variants) **plus** plausible clinical/operational exceptions (`date_test < date_onset`, `date_admission < date_onset`, `date_reporting < date_onset`, `date_reporting > date_test`), deaths without hospital records, stale open hospitalizations, uncertainty-flagged bed capacity pressure, and core missingness above threshold.
  - `INFO`: Expected missingness and valid epidemiological/structural context (never inflate issue totals with clean-check confirmations).
- **Clean checks (`clean_checks`)**: Store all zero-defect/passing checks in a dedicated `clean_checks` list in `validation_summary.json` and a dedicated summary section in `data_quality_report.md`—never emit them into `validation_issues.csv` or add them to `summary_counts.total_issues`.

### 8. Generate Reproducible, PII-Safe Outputs
1. **Protect PII with redaction or keyed pseudonymization**:
   - Never expose raw personal names, contact details, or dictionary-flagged PII in `validation_issues.csv`, `validation_summary.json`, `data_quality_report.md`, or console logs.
   - Prefer **redacted placeholders** (e.g., `[REDACTED]`) or **keyed/salted pseudonymization** (e.g., per-run HMAC-SHA256 using an ephemeral or secret salt) over unsalted hashes of personal names, which are vulnerable to dictionary reversal.
   - Identify affected records via `(table, row_index, non_PII_record_id_or_pseudonym)` and compute content-based tokens separately from `row_index` where cross-extract stability is needed.
   - Run an automated **post-generation PII leakage scan** across all output files before completion and fail if any raw PII token leaks.
2. **Programmatic report generation & unique record accounting**:
   - Render `data_quality_report.md` directly from `validation_summary.json` and `validation_issues.csv` inside the script with programmatic consistency assertions.
   - Report **both** issue entry counts stratified by `granularity × severity × category` **and** `unique_affected_records` per table and severity so multi-rule rows are never double-counted as separate damaged records.
3. **Structured exit status & optional reference diffing**:
   - Support `--fail-on-critical` (non-zero exit when `CRITICAL` issues exist; exit `0` otherwise).
   - When `reference_dataset` is supplied, execute a structured schema/row-count/issue comparison section (`reference_diff` in JSON and report) without ever depending on it for standalone validation.
4. **Log decisions and caveats to the handover document and wiki**:
   - Append a concise, PII-free entry to `outputs/00_pipeline/transformation_log.md` (and carry forward into the handover report `outputs/00_pipeline/pipeline_summary.md`) recording validation **decisions** (`readiness_gate` verdict, configured thresholds such as `id_semantics`/`fuzzy_threshold`/`stale_outcome_days`, and any approved exceptions) and **caveats** (summary of `CRITICAL`/`HIGH`/`WARNING` findings, unmatched cross-table token or name links, occupancy uncertainty bounds, spatial caveats, and items requiring human review before export).
   - If `Documentation/Wiki-Guide.md` exists, add a concise, PII-free subsection (newest first) under `## Data management pipeline & handover log` with the UTC timestamp, `data-validation` `readiness_gate` status, severity counts, key **Decisions**, **Caveats**, and link to `data_quality_report.md` (zero raw PII or unsalted tokens). If absent, skip and say so.

## Outputs

### Output Contract (for Downstream Skills)

Write all outputs into `output_dir` using relative paths inside generated code:

1. **`validate_dataset.py`** — Parameterized, standalone CLI validation script with PEP 723 metadata (`# /// script`) implementing all declared Input Contract flags and explicitly reporting supported/unsupported format capabilities.
2. **`validation_summary.json`** — Machine-readable summary containing:
   - `metadata`: `timestamp_utc`, `tool_versions`, `parameters`, `capabilities`, `input_files` (path, size, pre/post SHA-256), `pii_scan_passed`
   - `inventory`: discovered tables, semantic field mappings, row/column counts, bidirectional dictionary coverage
   - `summary_counts`: counts stratified by `granularity` (`row`, `group`, `column`, `table`, `aggregate`), `severity`, and `category`, plus `unique_affected_records` (excluding `clean_checks`)
   - `clean_checks`: dedicated list of verified zero-defect/passing checks (separated from issue totals)
   - `table_reports`: per-table completeness, types, ID normalization & collision audits, vocabularies, ranges, exact/substantive/fuzzy duplicate audits, and temporal/clinical checks
   - `cross_table_and_spatial`: linkage rates, vaccination & indicator-verified reconciliation, occupancy uncertainty bounds, and spatial geometry/swap diagnostics
   - `reference_diff` (if `reference_dataset` provided): structured comparison summary
   - `readiness_gate`: `passed` (boolean), `blocking_rules` (list of `CRITICAL` rule IDs), `human_review_required` (boolean)
3. **`validation_issues.csv`** — PII-safe issue log (excluding `clean_checks`) with columns:
   - `issue_id`, `granularity`, `table`, `row_index`, `record_id`, `raw_record_id`, `record_token`, `column`, `rule_id`, `category`, `severity`, `confidence_score`, `affected_records`, `observed_summary` (PII-redacted/pseudonymized), `expected_rule`, `recommended_action`
4. **`data_quality_report.md`** — Human-readable markdown report programmatically rendered from `validation_summary.json` and `validation_issues.csv`, covering executive readiness gate, granularity-separated severity matrix, clean checks, per-table & cross-table/spatial findings, occupancy uncertainty, and prioritized remediation steps.

## Success criteria

1. **Schema, metadata & capability coverage**: 100% of discovered tables, columns, and spatial files are inventoried and checked against the data dictionary (if present); every declared input parameter and format either executes cleanly or emits an explicit capability/unsupported error (zero silent no-ops).
2. **Zero source mutation**: Pre- and post-validation SHA-256 checksums of all original input files match 100%.
3. **Zero PII exposure & safe pseudonymization**: Automated post-generation scan confirms 0 unredacted personal identifiers across all outputs, and no unsalted personal-name hashes are exported.
4. **Rule accuracy & epidemiological validity**: Valid epidemiological patterns (ongoing post-onset contact, pre-index non-confirmed baseline alerts, time-varying post-onset vaccination, homonym collisions) are classified as `INFO`; plausible operational/clinical exceptions (`date_test < date_onset`, `date_admission < date_onset`, `date_reporting > date_test`) are classified as `WARNING`/`potential_issue` rather than universal impossibilities; pending vs. broken outcomes are mutually exclusive; and hospital occupancy separates admissions from stays with explicit uncertainty bounds.
5. **Severity calibration**: Deterministically recoverable formatting/encoding issues are classified as `WARNING` (unless materially blocking analysis), while `CRITICAL` is reserved strictly for verified blocking integrity failures, hard biological/mathematical impossibilities, and spatial boundary misassignments/swaps that distort downstream spatial analysis.
6. **Duplicate matching & non-destructive entity resolution**: Duplicate audits compare normalized semantic values to separate formatting-only differences from substantive conflicts, detect normalization collisions, preserve raw IDs, evaluate composite duplicates across missing and distinct IDs, and score fuzzy candidates with demographic/temporal corroboration without auto-merging.
7. **Issue granularity & numeric consistency**: Every finding carries explicit `granularity`, `clean_checks` are excluded from issue totals, `unique_affected_records` are reported alongside entry counts, and every number in `data_quality_report.md` is programmatically derived from `validation_summary.json` and matches `validation_issues.csv` 1:1.
8. **Standalone reproducibility & downstream readiness**: `validate_dataset.py` executes standalone using relative paths and CLI parameters without requiring any reference dataset, emits deterministic exit codes, and outputs a machine-checkable `readiness_gate`.

## Limitations and human review

- **What validation cannot resolve automatically**:
  - Substantive conflicting duplicate IDs require an explicit precedence/coalescing policy before deduplication.
  - Fuzzy-matched near-duplicates (`potential_issue` with confidence scores) and records missing both primary ID and name require human adjudication and/or external clinic/register lookup; fuzzy candidates must never be auto-merged.
  - Plausible clinical/operational exceptions (`date_test < date_onset`, `date_admission < date_onset`, `date_reporting > date_test`, community deaths without admission records) require domain confirmation to distinguish true exceptions from date-entry errors.
  - Aggregate vs. line-list capture gaps and hospital occupancy pressure under missing discharge dates require operational confirmation before finalizing surveillance completeness or surge estimates.
  - Swapped or mismatched spatial boundaries require confirming the authoritative geometry layer before choropleth mapping or spatial aggregation.
- **Human-review gate**: Before downstream cleaning, modeling, or reporting skills consume the dataset, an epidemiologist or data manager must review all `CRITICAL` and `HIGH` findings (plus fuzzy-match candidates and occupancy uncertainty) in `data_quality_report.md` and approve remediation policies.

## Changelog

### Refinements (v2.0) & Rationale
- **Identifier semantics & collision safety**: Added configurable `id_semantics` so leading zeros are normalized only when semantically numeric, required preservation of raw IDs, and mandated explicit detection of raw-to-normalized ID collisions.
- **Semantic duplicate separation & composite breadth**: Switched duplicate conflict checks to compare normalized semantic values (separating formatting-only noise from substantive conflicts), fixed group-size row counting (`group_size - 1`), and expanded composite checks across distinct non-null IDs as well as missing IDs.
- **Corroborated, non-destructive fuzzy entity resolution**: Added configurable `fuzzy_threshold` within demographic/temporal blocks, outputting confidence scores for human review while prohibiting automatic merges.
- **Severity recalibration**: Moved deterministically recoverable formatting/vocabulary defects from `CRITICAL` to `WARNING`, escalated verified spatial boundary misassignments/swaps to `CRITICAL` based on downstream spatial impact, and prevented double-counting between broken partial outcomes and stale hospitalizations.
- **Epidemiological & hospital occupancy realism**: Distinguished biological impossibilities from plausible clinical/operational exceptions (stopping universal `CRITICAL` flagging of `date_test < date_onset` and `date_admission < date_onset`), distinguished incident admissions from prevalent occupancy, added overlapping-stay checks, and required occupancy uncertainty bounds rather than naive cutoff point estimates.
- **Granularity & clean-check separation**: Added `granularity` (`row`, `group`, `column`, `table`, `aggregate`), reported `unique_affected_records`, and separated passing `clean_checks` out of issue totals and `validation_issues.csv`.
- **Cross-table semantics, privacy, generalizability & evaluation**: Required metadata verification of indicator/geographic semantics before cross-table comparison, added cross-table linked `date_vaccination` and demographic corroboration checks, replaced unsalted name-hash guidance with redaction or keyed pseudonymization plus automated PII leakage scans, added `schema_map`/`vocab_config` and explicit capability reporting (removing silent parameter no-ops), and expanded measurable success criteria across all evaluation dimensions.


## Assumptions Checklist
Record all validation assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `validation_summary.json` / `data_quality_report.md` and verify:
- [ ] **Identifier semantics (`origin: Data-dictated`)**: `id_semantics` (`numeric` vs `opaque_string` preserving leading zeros) confirmed before flagging ID format anomalies (`handling: Sensitivity`).
- [ ] **Fuzzy corroboration threshold (`origin: Analyst choice`)**: Non-destructive fuzzy threshold (`0.85`) used for flagging only — never auto-mutates data (`handling: Sensitivity`).
- [ ] **Biological impossibility vs clinical exceptions (`origin: Literature/External`)**: Nosocomial/pre-symptomatic/post-onset vaccination exceptions classified distinctly from hard impossibilities (`handling: Sensitivity`).
- [ ] **Operational thresholds & spatial authority (`origin: Analyst choice`)**: `stale_outcome_days` (14d), occupancy bounds under missing discharge dates, and authoritative GeoJSON boundary layer confirmed (`handling: Limitation`).
