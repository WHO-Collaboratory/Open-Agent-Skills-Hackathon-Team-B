---
name: data-management-pipeline
description: Orchestrates all Domain 1 data management skills in dependency order on a raw outbreak dataset — from PICOT aims, workbook extraction, column mapping configs, 12-dimension profiling, date flagging/cleaning, and non-date cleaning through deduplication, PII pseudonymisation/linked tokens, post-cleaning validation, and multi-format export — while maintaining the end-to-end transformation decisions log. Agrees settings first, enforces hard Z3 and human confirmation gates, prevents duplicated steps, and writes a PII-free pipeline summary. Use when the user asks to clean or prepare a whole dataset for analysis, or to run the Domain 1 data management pipeline. Not for a single isolated step.
---

# Data management pipeline

Coordinates all Domain 1 data management skills so that a raw dataset becomes a validated, analysis-ready handover package with a complete, PII-free transformation decisions log. This skill contains no cleaning logic of its own: each step is executed by its dedicated skill in `.agents/skills/<skill-name>/SKILL.md`, with clear boundaries so no work is duplicated or dropped between steps.

## Inputs

- Required: the raw dataset (typically a multi-sheet `.xlsx` workbook plus any companion spatial files such as `*.geojson`).
- Optional:
  - A scenario briefing or description of what the data is for (e.g. `README.md`).
  - An existing data dictionary (or a `data_dictionary` sheet inside the workbook).
  - Settings from an earlier run (`outputs/00_pipeline/settings.json`).

## Tools and resources

- The step skills, each in its own folder next to this one (`../{skill-name}/SKILL.md`). Read a step's skill when you reach that step, not before.
- **Runtime prerequisites (check up front during step 2, never install without user agreement):**
  - Language-agnostic skills (`data-extraction-skill`, `deduplicate-records`, `pii-redaction`, `export-data`) follow the user's chosen `language` (`R` or `Python`) in `outputs/00_pipeline/settings.json`.
  - Z3-verified skills require Python 3 with `z3-solver` and `openpyxl` (`picot-aims`, `dq-dimensions`, `dq-date-flags`, `dq-date-clean`, `dq-data-clean`).
  - `dq-dimensions` additionally requires R with `readxl`, `stringdist`, and `jsonlite`.
  - `data-mapping-configs` and `data-validation` use Python 3 (stdlib; `openpyxl` / `shapely` optional for `data-validation`).

## Pipeline steps and skill contracts

Every step writes to its own numbered folder (never overwriting raw data or an earlier step's output folder):

| Step | Flipchart stage | Skill | Primary input | Output location | Changes data? | Optional |
|---|---|---|---|---|---|---|
| **0** | Research question, objectives, requirements | `picot-aims` | Raw `.xlsx` + briefing | `outputs/01_aims/` | No | No |
| **1** | Split raw workbook into individual CSVs | `data-extraction-skill` | Raw `.xlsx` | `<raw>/extracted_files/<workbook>/` | No | No |
| **2** | Column mappings, data dictionary & reference suggestions | `data-mapping-configs` | Extracted CSVs + `data_dictionary.csv` | `file_mappings/` | No | No |
| **2b** | 12-dimension quality profiling *(hard Z3 gate for Step 3)* | `dq-dimensions` | Raw `.xlsx` *(read-only)* + briefing + `aims.json` + `file_mappings/` + GeoJSONs | `outputs/02_quality/` | No | No |
| **3a** | Date anomaly audit & flagging *(hard Z3 gate for Step 3b)* | `dq-date-flags` | Raw `.xlsx` *(read-only)* + `outputs/02_quality/` + `aims.json` | `outputs/03_dates/` | No | No |
| **3b** | Date cleaning into `<col>__clean` *(hard Z3 gate for Step 3c)* | `dq-date-clean` | Raw `.xlsx` *(read-only)* + `outputs/02_quality/` + `outputs/03_dates/` | `outputs/04_clean_dates/` | Yes *(new CSVs)* | No |
| **3c** | Non-date value cleaning *(pipeline mode — no dedup/PII drop)* | `dq-data-clean` | Raw `.xlsx` *(read-only)* + `outputs/02_quality/` + `outputs/04_clean_dates/` + `aims.json` + `file_mappings/` | `outputs/05_clean_data/` | Yes *(new CSVs)* | No |
| **4** | Deduplication (Tier 1 exact, Tier 2 blank-tolerant, Tier 3 fuzzy) | `deduplicate-records` | `outputs/05_clean_data/cleaned_<sheet>.csv` + `file_mappings/` + `aims.json` | `outputs/06_deduplication/` | Yes *(new CSVs)* | No |
| **5** | PII pseudonymisation & encrypted vault *(also creates Step 6 tokens)* | `pii-redaction` | Copies of Step 4 CSVs + reference CSVs + `data_dictionary.csv` staged in `outputs/07_pii_redacted/` + `file_mappings/` | `outputs/07_pii_redacted/` | Yes *(staged folder)* | Yes |
| **6** | Linked data (cross-table relational linkage check) | Handled via `pii-redaction` (`PER-` tokens) + `data-mapping-configs` (`_reference_datasets.json`), verified in Step 7 | `outputs/07_pii_redacted/` + `file_mappings/_reference_datasets.json` | Recorded in `transformation_log.md` & verified in `outputs/08_validation/` | No | Yes |
| **7** | Post-cleaning validation & pre-export readiness gate | `data-validation` | `outputs/07_pii_redacted/` *(or `06_deduplication/` if Step 5 skipped)* + `file_mappings/` + GeoJSONs + `aims.json` | `outputs/08_validation/` | No | No |
| **8** | Export in chosen formats + read-back verification | `export-data` | Validated tables from Step 5 *(or Step 4)* + `file_mappings/` + `data_dictionary.csv` + GeoJSONs | `outputs/09_export/` | No *(format only)* | No |
| **9** | Transformation decisions document | Maintained by this orchestrator across all steps | Every step's logs, advisories, manifests, and user decisions | `outputs/00_pipeline/transformation_log.md` *(+ optional wiki sync)* | No | No |

### Key boundary rules (no duplicated or broken work)
- **Why Steps 0, 2b, 3a, 3b, 3c read the raw `.xlsx` read-only:** Excel cell storage types and 1-indexed `excel_row` keys are needed for Z3 immutability and completeness proofs (`dq-dimensions` → `dq-date-flags` → `dq-date-clean` → `dq-data-clean`). None of these steps ever modify the raw workbook. Step 3c bridges cleanly into CSVs (`outputs/05_clean_data/cleaned_<sheet>.csv`), and from Step 4 onward every step strictly consumes the previous step's CSV output folder.
- **No duplicated deduplication or premature PII removal in Step 3c:** Inside the pipeline, run `dq-data-clean` in **pipeline mode** (`"drop_identifying_columns": false`, `"pii_deferred_to": "pii-redaction"`, omitting `deduplicate_staged` and `link_key_groups`). That way Step 4 (`deduplicate-records`) still has raw identifiers and names for Tier 2/3 fuzzy deduplication, and Step 5 (`pii-redaction`) still has the originals to build the encrypted vault and cross-file `PER-` link tokens. *(If the user explicitly opts out of Step 5 `pii-redaction` AND still wants PII stripped before export, confirm whether to run `dq-data-clean` with `drop_identifying_columns: true` + `link_key_groups`, or keep PII and note it in `export_manifest.md`.)*
- **Non-destructive PII redaction (Step 5):** Never redact `data-scenario-B/raw/extracted_files/` or `outputs/06_deduplication/` in place during a pipeline run. Stage copies of Step 4's deduplicated CSVs plus unchanged reference sheets and `data_dictionary.csv` into `outputs/07_pii_redacted/`, keep pipeline provenance columns (`row_id`, `record_uid`, `source_excel_rows`, `n_source_rows`) unredacted, and run `pii-redaction` on `outputs/07_pii_redacted/`.
- **How Step 6 (Linked data) is satisfied:** `pii-redaction` assigns identical keyed HMAC-SHA256 `PER-` tokens to matching names across every file in `outputs/07_pii_redacted/` (`linelist`, `contacts`, `serosurvey`), preserving person-level joins without exposing PII, while `file_mappings/_reference_datasets.json` declares reference/spatial keys (`ward`, `health_zone`, `hospital`). Step 6 explicitly checks that these cross-file link columns and reference lookups are present and aligned before Step 7 (`data-validation`) verifies join rates and spatial integrity.

## Instructions

1. **Look for an earlier run.** If `outputs/00_pipeline/settings.json` exists, show the user its settings and the status of each step from `outputs/00_pipeline/transformation_log.md`, and ask whether to continue from the first unfinished step or start again. Do not repeat a finished step unless asked.

2. **Agree the settings and check runtimes** in one short exchange before any step runs. Ask only for what the user has not already said:
   - where the raw data (and any companion GeoJSON/reference files) is, and whether there is a briefing or data dictionary;
   - the programming language for language-agnostic steps: R or Python;
   - the export format or formats for Step 8: CSV, Excel workbook, Parquet, or another;
   - whether to include optional Step 5 (`pii-redaction` + encrypted vault + Step 6 cross-file `PER-` tokens) — recommended `yes` whenever personal data exists;
   - the output root folder, if not `outputs/`.

   Check whether the required runtimes (`R` + `readxl`/`stringdist`/`jsonlite`, Python 3 + `z3-solver`/`openpyxl`) are available and report anything missing before starting. Repeat the settings back and wait for the user to confirm them.

3. **Record the settings** in `outputs/00_pipeline/settings.json` with the keys `data`, `companion_files`, `briefing`, `data_dictionary`, `language`, `formats`, `optional_steps`, `output_folder`, and `confirmed_on`. Step skills read `language` and `formats` from this file.

4. **Start the Transformation Decisions Document (Step 9)** at `outputs/00_pipeline/transformation_log.md` with the confirmed settings, raw input SHA-256 checksums, and runtime versions as its first entry.

5. **Run the steps in the order of the table.** For each step:
   - Tell the user in one line which step is starting.
   - Read that step's skill (`../<skill-name>/SKILL.md`) and follow it as written. Do not shorten it, and do not improvise its logic inline.
   - Enforce hard upstream prerequisites (`dq-dimensions` Z3 PASS before `dq-date-flags`; `dq-date-flags` Z3 PASS before `dq-date-clean`; `dq-date-clean` Z3 PASS before `dq-data-clean`).
   - Pass each step the exact inputs listed in the table above (using pipeline mode for `dq-data-clean`, staging copies into `outputs/07_pii_redacted/` for `pii-redaction`, passing `file_mappings/` + `aims.json` + GeoJSONs into `data-validation` and `export-data`).
   - Let the step skill's own questions and stops reach the user. Never answer ambiguity or policy questions on the user's behalf.
   - When the step ends, verify that the outputs its skill promises exist, then confirm that a structured, PII-free entry was appended to `outputs/00_pipeline/transformation_log.md` (and that the step's wiki log entry was added to `Documentation/Wiki-Guide.md` if present): step number & skill, status (`done`, `skipped`, or `stopped`), inputs & outputs, **Decisions** (user choices, policy settings, mappings, overrides), **Caveats** (residual limitations, unresolved items, assumptions, warnings), rows/cells affected, and links to the step's detailed report/logs.

6. **Mandatory human confirmation gates** (in addition to any stop a step skill raises):
   - **After Step 2 (`data-mapping-configs`):** confirm all column mappings (`snake_case` names, PII flags, reference datasets) and verify zero `needs_review` columns remain before cleaning starts.
   - **After Step 2b / 3a (`dq-dimensions` and `dq-date-flags`):** review profiling & date-audit questions (e.g., ambiguous synonyms, `dmy`/`mdy` locale, heap-day policy) and get user approval before Step 3b/3c modify values.
   - **Before Step 5 (`pii-redaction`, if enabled):** confirm `_pii_columns.csv` (columns to pseudonymise/remove vs keep as geography, facility, or provenance keys) and confirm where the vault key outside the project will be backed up.
   - **Before Step 8 (`export-data`):** show Step 7's `readiness_gate` and `CRITICAL`/`HIGH` findings (`outputs/08_validation/data_quality_report.md`), confirm whether to proceed to export, and confirm final exported column naming (`target_column` names from `file_mappings/`, `<col>__clean` promotion, and whether to keep or drop technical provenance columns).

7. **If a step's skill is missing or fails:**
   - If a required skill folder is not installed, stop and ask the user whether to skip or halt; never improvise a missing skill.
   - If a step fails (e.g., Z3 check FAIL, `pii-redaction verify` FAIL, or `export-data` read-back mismatch), stop immediately, report what blocked it, and record the stop in `transformation_log.md`.

8. **Finalise Step 9 (`transformation_log.md`), write the handover report (`pipeline_summary.md`), and update `Documentation/Wiki-Guide.md`.**
   - Verify `outputs/00_pipeline/transformation_log.md` has one complete, PII-free entry for every step (0 through 8) containing that step's **Decisions** and **Caveats**, plus links to every step's audit log.
   - Write `outputs/00_pipeline/pipeline_summary.md` (the closing handover report) and present a concise summary to the user with explicit sections for:
     - **Pipeline status:** table of all steps (0–9) with their status and Z3 / `readiness_gate` outcome;
     - **Data mappings from the upstream `data-mapping-configs` skill (Step 2):** list every confirmed mapping config in `file_mappings/<dataset>.json` (noting source → normalised lowercase `snake_case` target column renames, types, confirmed PII flags, and recorded ambiguity decisions) plus the consolidated reference dataset index (`file_mappings/_reference_datasets.json`, separating workspace reference files from recommended code lists/aliases);
     - **Key decisions:** consolidated list of every user decision, policy choice, mapping resolution, and override made across Steps 0–8 (drawn from `transformation_log.md` and per-step logs);
     - **Caveats and unresolved items:** consolidated list of every residual limitation, data-quality caveat (random blanking, cleared/unverified heap-day dates, fragile name-based joins, occupancy uncertainty, quasi-identifier re-identification risk, CSV/Excel format caveats), and unresolved review item left for human adjudication;
     - **What changed:** cell edits, duplicate merges, blanks recovered, and PII columns pseudonymised, taken strictly from step manifests/reports;
     - **Handover artifacts:** paths to the exported files (`outputs/09_export/`), the data mappings (`file_mappings/`), the PII vault & key reminder (if Step 5 ran), and `outputs/00_pipeline/transformation_log.md`.
   - **Update `Documentation/Wiki-Guide.md`:** if `Documentation/Wiki-Guide.md` exists, insert a concise, PII-free closing subsection (newest first) under `## Data management pipeline & handover log` summarising the run timestamp, step statuses, applied data mappings (`file_mappings/`), key **Decisions**, key **Caveats**, and relative links to `outputs/00_pipeline/pipeline_summary.md` and `outputs/00_pipeline/transformation_log.md` (never paste names, tokens, record IDs, or vault keys). Also remind the user to add major team-level decisions to `Documentation/Project/Decision-Log.md`.

**Personal data.** Never print names, record identifiers, or raw PII values in the chat, `settings.json`, `transformation_log.md`, or `pipeline_summary.md`.

**Source files.** No step may modify raw source files. Verify raw file integrity via upstream SHA-256 hashes.

## Outputs

In `outputs/00_pipeline/`:

- `settings.json`: confirmed pipeline settings.
- `transformation_log.md`: Step 9 deliverable — chronological, PII-free transformation and decision record covering every step (0–8) with counts, user decisions, and links to step reports.
- `pipeline_summary.md`: closing executive handover report, including step statuses, applied data mappings (`file_mappings/*.json` and `_reference_datasets.json` from `data-mapping-configs`), consolidated **Key decisions**, consolidated **Caveats and unresolved items**, change counts, and final output paths.

Each step also writes its own outputs into its dedicated folder (`outputs/01_aims/` through `outputs/09_export/`, plus `extracted_files/` and `file_mappings/`).

## Success criteria

- `settings.json` exists and was confirmed by the user before Step 0 ran.
- Every step (0–8) has a status, **Decisions**, and **Caveats** recorded in `transformation_log.md` (`done`, `skipped` with reason, or `stopped` with reason), carried into `pipeline_summary.md`, and logged in `Documentation/Wiki-Guide.md` (if present), with all hard Z3 prerequisites (`picot-aims`, `dq-dimensions`, `dq-date-flags`, `dq-date-clean`, `dq-data-clean`) verified as `PASS`.
- Step 2 (`file_mappings/`) was confirmed before cleaning; Step 3c did not duplicate Step 4 deduplication or prematurely strip PII needed by Steps 4–5; Step 5 did not mutate earlier folders; and Step 7 (`readiness_gate`) was reviewed before Step 8 export.
- Raw data SHA-256 checksums are unchanged from start to finish.
- Zero personal data appears in `transformation_log.md`, `pipeline_summary.md`, or chat output.

## Limitations and human review

- The orchestrator enforces step order, contracts, and existence of verified outputs; domain correctness still depends on human review at each confirmation gate.
- `dq-dimensions` requires R in addition to Python + Z3 regardless of the user's chosen language for language-agnostic steps; if R is unavailable, stop and inform the user rather than bypassing the hard Z3 profiling gate.
- Step 6 (Linked data) relies on exact normalised token matching (`PER-` tokens from `pii-redaction` after Step 4 deduplication); spelling typos across different sheets (e.g., a misspelled name in `contacts` vs `linelist`) remain unmatched and are surfaced in Step 7's `data_quality_report.md` for human review.
- A person must review all unresolved items in `pipeline_summary.md` and `outputs/08_validation/data_quality_report.md` before releasing `outputs/09_export/` to downstream domains.
