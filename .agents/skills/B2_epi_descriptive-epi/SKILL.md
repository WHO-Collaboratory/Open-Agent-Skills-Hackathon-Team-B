---
name: B2_epi_descriptive-epi
description: >-
  Orchestrates Domain 2 descriptive epidemiology across any outbreak dataset:
  single-pass schema discovery, data-quality profiling, and deduplication;
  delegates to the six canonical Domain 2 skills (case counts, epidemic curve,
  attack rates, time to clinical presentation, onset to outcome, case fatality
  ratio); fills remaining lightweight descriptive summaries (demographics,
  geographic spread, incubation, vaccination status, contact follow-up) when
  supported by the data; and writes an index of aggregate CSV outputs and a
  decision-maker descriptive analysis. Use when asked to run descriptive
  epidemiology, orchestrate the descriptive skills, or produce a complete
  descriptive epi summary.
---

# Descriptive Epidemiology Orchestrator

Run one shared schema-discovery, data-quality, and deduplication pass, delegate each specialized analysis to its canonical Domain 2 skill without duplicating work, run lightweight inline summaries for any remaining descriptive topics supported by the data, and synthesize one descriptive report backed strictly by aggregate CSVs.

Do not replace any of the six installed Domain 2 topic skills with a shorter version—read each skill's `SKILL.md` and follow it.

## Inputs

- **Processed outbreak data (schema-agnostic discovery):**
  - **Pipeline mode (`full-pipeline` / `pipeline-harness`):** Read Domain 1's gated, deduplicated, PII-pseudonymised export in `outputs/12_export/` (plus spatial boundaries if present). Do **not** re-deduplicate already-deduplicated Domain 1 exports—verify and log the upstream record counts.
  - **Standalone mode:** Inspect processed files under the workspace data directory (e.g., `data-scenario-B/processed/` or any user-specified `.xlsx`, `.duckdb`, `.sqlite`, `.csv`, `.tsv`, `.parquet`, `.json`, or `.rds` plus optional `.geojson`/`.gpkg`/`.shp`). Never use uncleaned raw exports unless cleaning is explicitly requested and documented first.
- **Extract / cutoff date ($T_{\text{cutoff}}$):** Read from dataset metadata, data dictionary, or user prompt; if unstated, infer from the maximum event date across surveillance tables and log how it was determined.
- **Optional parameters:** Output root (default `outputs/20_descriptive/`; always honor harness `write_to` when running under `pipeline-harness`), official case/death totals to reconcile against (if any), and small-cell flagging threshold (default `< 5` events or denominator `< 30`).
- **Privacy & harness rule:** `outputs/20_descriptive/` is **`row_level: false`, `pii: forbidden`**. Never write personal names, phone numbers, addresses, raw record IDs, or row-level line lists into `outputs/20_descriptive/`. Any temporary in-memory/scratch deduplicated working table (standalone mode only) must stay in memory or in a scratch location outside `outputs/20_descriptive/` and be excluded from published outputs.

## Domain 2 Skill Roster & Single Ownership

Every analysis has **one** canonical owner—no topic is computed twice:

### A. Canonical Domain 2 Topic Skills (delegate via each skill's `SKILL.md`)

| Order | Skill folder | Exclusive ownership | Output subfolder (under output root) |
|---|---|---|---|
| 1 | `B2_epi_case-counts` | Classification counts (confirmed, probable/suspected, ruled-out), tested confirmation proportion (positivity overall, by area, and by onset week), surveillance alert funnel (`alerts` → `investigated` → `validated`), raw death counts by class | `B2_epi_case-counts/` |
| 2 | `B2_epi_epi-curve` | Primary & stratified epidemic curves (case definition, companion reporting date, location, clinical outcome); date completeness & time-unit selection (empirical lag used **only** for visual truncation shading) | `B2_epi_epi-curve/` |
| 3 | `b2-attack-rate` | Schema-agnostic overall, geographic, demographic, closed-cohort, and direct age-standardized attack rates; clinical & contact-serosurvey SAR; reuses `B2_epi_case-counts` area investigation completeness | `b2-attack-rate/` |
| 4 | `b2-time-to-clinical-presentation` | **Headline timeliness** & care-pathway delays (`onset → visit`, `onset → admission`, `onset → reporting`, `onset → test`, lab turnaround `sample/reporting → test`, `admission − reporting` ordering) with truncation-controlled summaries | `b2-time-to-clinical-presentation/` |
| 5 | `B2_epi_onset-to-outcome` | Descriptive illness duration (`onset → death` and `onset → recovery` competing risks via Aalen-Johansen + sensitivity bounds) and outcome-data anomaly checks (unit dropout, date heaping, entry=event equalities, day/month swaps) | `B2_epi_onset-to-outcome/` |
| 6 | `B2_epi_cfr_skill` | Crude (confirmed; confirmed + suspected) and Nishiura delay-adjusted CFR (`cfr::cfr_static()`) overall and stratified by age and sex, with 95% CIs and delay-mean sensitivity | `B2_epi_cfr_skill/` |

### B. Lightweight Inline Descriptive Modules (run by orchestrator when columns exist)

These descriptive summaries do not have separate topic skills; run only those supported by the discovered schema and write aggregate CSVs under `<output_root>/B2_epi_descriptive-epi/<module>/`:

| Order | Inline module | Needs | Produces (aggregates only) |
|---|---|---|---|
| 7 | `demographics` | `age` (or `age_band`) and/or `sex` | Age median/IQR/range; counts & `%` by age band and sex (with `Unknown` row); optional `age_sex_pyramid.png` |
| 8 | `geography` | `geo_unit` / `geo_parent` + event date | First and latest case date per area; newly affected areas in the latest period; contacts by area if available (reuses counts/ARs from `b2-attack-rate` without recomputing) |
| 9 | `incubation` | `first_exposure_date`/`last_exposure_date` + `onset_date` | Descriptive exposure-to-onset summary (`n`, median, IQR, range, `n` excluded) |
| 10 | `vaccination` | `vaccination_status` / `vax_doses` / `vaccination_date` | Descriptive vaccination-status distribution among cases by age and period; population coverage **only** if an official coverage or denominator source exists (never causal VE) |
| 11 | `contacts` | `contacts` table | Contacts per case, follow-up completion, contacts becoming cases, lost to follow-up (`n`, `%`, Wilson 95% CI), and descriptive transmission-chain sizes/generations where links exist |

### C. Explicit Domain 3 Delegation (Out of Scope for Domain 2)

Do **not** compute these inside Domain 2—record them as handoffs to Domain 3:
- Full severity pyramid (IFR, IHR, CHR, HFR, MCAR outcome-blanking IPW adjustment, continuous age-severity GAMs, clinical risk factors) → **`severity-estimation`**
- Production double-interval-censored / growth-adjusted delay PMFs (`delay-handoff.json`) for nowcasting or $R_t$ → **`delay-distribution`**
- Real-time nowcasting → **`nowcasting`**
- Reproduction number ($R_t$, $R_0$, growth rate) → **`rt-estimation`**
- Causal vaccine effectiveness or NPI impact → **`intervention-effectiveness`**

## Shared Statistical Conventions (Enforced Across All Modules)

- **Confidence intervals for proportions and attack rates:** Wilson score 95% CI by default (note exact Clopper-Pearson only as an optional check when $c = 0$).
- **Small cells & low precision:** Flag strata with `< 5` events or denominator `< 30` (for SAR geography require `>= 20` contacts); suppress empirical/AJ quantiles when `< 10` events; note privacy review for cells `< 5` before external sharing.
- **No silent proxy dates or fabricated denominators:** Missing onset dates are never silently replaced with reporting dates; never assume a 50/50 sex split when sex-specific population denominators are absent.

## Instructions

0. **Single-pass schema discovery & pre-flight validation (`B2_epi_descriptive-epi/schema_mapping.json`)**
   - Inspect all available processed files, database tables, workbook sheets, spatial layers, and any embedded data dictionary or README.
   - Classify each source into a semantic role: `cases`, `denominators`, `contacts`, `serosurvey`, `surveillance_funnel` (alerts), `vaccinations`, `facilities`, `mobility`, `geography`, or `metadata`.
   - Map source columns to canonical semantic roles and write `schema_mapping.json`:
     - Identifiers & privacy keys: `record_id`, `person_key` (flagged PII—used only in memory for deduplication/linkage, never exported)
     - Classification & outcomes: `case_status`, `outcome`
     - Geography & demographics: `geo_unit`, `geo_parent`, `age` (+ `age_unit`) or `age_band`, `sex`
     - Timelines: `onset_date`, `visit_date`, `admission_date`, `sample_date`, `report_date`, `test_date`, `outcome_date`, `first_exposure_date`, `last_exposure_date`, `vaccination_date`
     - Denominators, interventions & contacts: `pop_count`, `vax_doses`, `contact_from`, `contact_to`, `contact_age`, `contact_sex`, `contact_outcome`, `followup_status`, `sero_result`, `alerts_count`, `investigated_count`, `validated_count`
   - Bucket all unique `case_status` values (case-insensitive, trimmed) into **Confirmed**, **Probable / Suspected**, and **Excluded / Non-case**; pause and confirm with the user if any table, column, or status label is ambiguous.
   - Harmonize geographic join keys and parse exact denominator age bands; enforce the denominator-driven stratification rule.
   - **Pre-flight stop checks:** Stop and alert the user if the input is an uncleaned raw export with conflicting encodings/corrupt dates, if `case_status` cannot separate non-cases from cases, if `> 10%` of eligible cases fail to match denominator geographic keys after normalization, if impossible values (`AR > 100%`, negative ages) occur, or if `< 10` total eligible cases exist (describe case-by-case instead of running multi-stratum modules).
   - Record all absent semantic fields (`schema_gaps`) in `schema_mapping.json` and determine which skills/modules are eligible vs. `skipped`.

1. **Single pre-cleaning data-quality audit (`B2_epi_descriptive-epi/data_quality.csv`)**
   - Before any exclusion or deduplication, write one aggregate `data_quality.csv` (one row per check, zero PII): total line-list rows, counts of every raw `case_status` value, missing `record_id`, duplicate non-missing `record_id`, likely duplicate persons, missing values for each mapped key column (`onset_date`, `report_date`, `age`, `sex`, `geo_unit`, `outcome`), future/post-cutoff dates, impossible ages (`< 0` or `> 110`), negative date intervals (`report_date < onset_date`, `admission_date < onset_date`, `test_date < onset_date`, `outcome_date < onset_date`), and unmatched geographic keys against `denominators`.

2. **Single canonical deduplication pass (`B2_epi_descriptive-epi/dedup_summary.csv`)**
   - **If reading Domain 1's gated `outputs/12_export/`:** Record `deduplication_source = "domain1_export"` in `schema_mapping.json` and `dedup_summary.csv` without re-deduplicating.
   - **If reading a standalone processed dataset not yet deduplicated:** Perform **one** auditable 3-stage deduplication in memory (1: exact duplicate rows; 2: duplicate non-null `record_id` keeping the most complete / highest-classification record; 3: null-ID near-duplicates matching on `(person_key, geo_unit, onset_date, sex, age)`). Record the exact counts removed at each stage, unique persons by classification (`confirmed_unique`, `suspected_unique`, `not_a_case_unique`), and difference from any official total in `dedup_summary.csv` (aggregates only).
   - Pass this single canonical deduplicated dataset (and `schema_mapping.json`) to every downstream topic skill and inline module so **no child skill repeats deduplication** and every denominator counts unique people consistently. If `contacts` transmission-chain linkage requires raw name/key matching not present in a stripped table, log explicitly whether pseudonymised `PER-` tokens or un-deduplicated keys were used—never export names.

3. **Run the 6 canonical Domain 2 topic skills in order (Orders 1–6)**
   - For each eligible skill in Table A, read `.agents/skills/<skill>/SKILL.md` and run it with:
     - the canonical deduplicated input + `schema_mapping.json`,
     - output folder `<output_root>/<skill>/` (or the harness `write_to`),
     - any upstream aggregate handoff (e.g., `B2_epi_case-counts` area metrics passed to `b2-attack-rate`; `b2-time-to-clinical-presentation` empirical lag available to `B2_epi_epi-curve`).
   - If a skill's required columns are absent, mark it `skipped` (citing `schema_gaps`) in `index.csv`; if it fails, log the error as `failed` and continue. Never invent numbers.

4. **Run eligible inline descriptive modules (Orders 7–11)**
   - Run only the Table B modules whose required columns exist in `schema_mapping.json`, writing aggregate CSVs (and optional figures) under `<output_root>/B2_epi_descriptive-epi/<module>/`. Mark unavailable modules `skipped` in `index.csv` and add them to the to-do list.

5. **Write the synthesis (`B2_epi_descriptive-epi/descriptive_analysis.md`) and `index.csv`**
   - Present the descriptive narrative in this order, naming the exact source CSV for every figure:
     1. Schema, data provenance, and data quality (`schema_mapping.json`, `data_quality.csv`, `dedup_summary.csv`).
     2. Case counts, test confirmation proportion, and alert funnel (`B2_epi_case-counts/`).
     3. Epidemic trajectory over time (`B2_epi_epi-curve/`).
     4. Demographic profile (`demographics/`) and geographic spread (`geography/`).
     5. Population and secondary attack rates (`b2-attack-rate/`).
     6. **Timeliness and care-pathway delays** — sourced from **`b2-time-to-clinical-presentation/`** (truncation-adjusted; never quote the naive epicurve lag as headline timeliness) plus incubation if available (`incubation/`).
     7. Illness duration, outcome-data anomalies (`B2_epi_onset-to-outcome/`), and crude & delay-adjusted CFR (`B2_epi_cfr_skill/`), noting that IFR, HFR, and MCAR-blanking-adjusted severity belong to Domain 3 `severity-estimation`.
     8. Vaccination status among cases (`vaccination/`) and contact follow-up (`contacts/`).
   - End with a **to-do & human-review list** populated directly from `schema_gaps`, `skipped`/`failed` entries, and any Domain 3 handoffs needed.

## Outputs

Under `<output_root>/B2_epi_descriptive-epi/` (default `<output_root>` = `outputs/20_descriptive/`):
- `schema_mapping.json` (discovered sources, inferred $T_{\text{cutoff}}$, canonical column & `case_status` mappings, deduplication basis, age bins, denominator parity checks, and `schema_gaps`)
- `data_quality.csv` (aggregate pre-cleaning checks)
- `dedup_summary.csv` (aggregate record-to-unique-person reconciliation; zero row-level data)
- `index.csv` with columns `order`, `module_or_skill`, `kind` (`skill` or `inline`), `csv_paths`, `status` (`done`, `skipped`, or `failed`), `notes`
- `descriptive_analysis.md`
- Inline module subfolders (`demographics/`, `geography/`, `incubation/`, `vaccination/`, `contacts/`) for executed inline modules

And each delegated topic skill writes to `<output_root>/<skill>/` (orders 1–6).

## Success criteria

- `schema_mapping.json`, `data_quality.csv`, and `dedup_summary.csv` exist before topic skills run, and deduplication is executed **at most once** across the entire Domain 2 run.
- `index.csv` has one row for every item in Tables A and B (orders 1–11) with valid status (`done`, `skipped`, or `failed`), and every `done` row points to existing non-empty CSVs with headers.
- Every headline confirmed-case total reconciles explicitly to `confirmed_unique` in `dedup_summary.csv` (any subsetting—e.g., cases with valid onset dates in `B2_epi_onset-to-outcome`—is stated alongside `confirmed_unique`).
- Headline timeliness in `descriptive_analysis.md` comes from `b2-time-to-clinical-presentation` (truncation-controlled), not the naive epicurve shading lag.
- Zero personal names, direct PII, or row-level line lists appear anywhere under `outputs/20_descriptive/`.

## Limitations and human review

- The synthesis is strictly descriptive. It does not estimate causal vaccine effectiveness, $R_t$, nowcasts, or delay/blanking-adjusted CFR/IFR (all delegated to Domain 3).
- Missing dates or denominators recorded in `schema_gaps` stay on the to-do list rather than being filled with unlabelled proxies.
- A human epidemiologist must review `schema_mapping.json`, `data_quality.csv`, `dedup_summary.csv`, small-cell flags (`< 5`), and any outcome-recording anomalies flagged by `B2_epi_onset-to-outcome` before sharing.

## Assumptions Checklist
Record all descriptive-orchestration assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `schema_mapping.json` / `descriptive_analysis.md` and verify:
- [ ] **Processed input & cut-off accuracy (`origin: Data-dictated`)**: Input dataset is cleaned/processed (or Domain 1 gated export) and $T_{\text{cutoff}}$ matches the true surveillance extract date (`handling: Sensitivity`).
- [ ] **Single canonical deduplicated denominator (`origin: Data-dictated`)**: Deduplication runs once (or reuses Domain 1 export) so all skills and inline modules count identical unique persons (`handling: Sensitivity`).
- [ ] **Denominator-driven stratification (`origin: Data-dictated`)**: Population denominators are never fabricated (no assumed 50/50 sex split when sex denominators are absent) (`handling: Limitation`).
- [ ] **No silent proxy dates (`origin: Analyst choice`)**: Missing onset dates are never silently replaced with reporting dates without explicit labelling (`handling: Sensitivity`).
- [ ] **Descriptive scope boundary (`origin: Operational`)**: Purely descriptive analysis; `severity-estimation` (IFR/IHR/HFR/blanking-adjusted severity), `delay-distribution` (modelling handoffs), `nowcasting`, `rt-estimation`, and `intervention-effectiveness` are explicitly delegated to Domain 3 (`handling: Limitation`).
