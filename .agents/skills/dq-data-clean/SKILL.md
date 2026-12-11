---
name: dq-data-clean
description: Dataset-agnostic full data-cleaning skill that cleans all remaining non-date quality issues (whitespace, placeholders, category synonyms, invalid-value typos, unit-suffixed numbers, in-memory ID normalization, cross-field checks, and non-conflicting staged deduplication) by consuming upstream outputs from picot-aims, dq-dimensions, dq-date-flags, and dq-date-clean. Never modifies raw data, never imputes missing values, strips personal identifiers into PII-free analysis-ready CSVs, reconciles against briefing validation targets, proves prerequisites, immutability, row conservation, post-cleaning validity, audit-log accounting, and zero PII leakage with Z3, and generates a verified cleaning report. Use when asked to clean the rest of an outbreak dataset, deduplicate records, or assemble the final cleaned tables after profiling and date cleaning.
---

# Full data cleaning from upstream Domain 1 outputs (raw data never modified)

## Prerequisites (hard gate — must pass before running)
This skill **must not run** until the required upstream Domain 1 skills have completed and passed Z3 on the same raw workbook:
1. **`dq-dimensions`** (typically `outputs/04_quality/`): `dq_checks.json`, `dq_findings.csv`, `dq_profile.md`, and `dq_z3_report.json` with `"result": "PASS"`.
2. **`dq-date-clean`** (typically `outputs/06_clean_dates/`, required whenever `dq_checks.json` contains any `kind: "date"` column): `date_cleaning_manifest.json`, `cleaned_dates_<sheet>.csv`, `date_cleaning_report.md`, and `date_clean_z3_report.json` with `"result": "PASS"`.
3. **`picot-aims`** (optional, typically `outputs/01_aims/aims.json`): when present, pull `validation_target` figures from `aims.json` (and D11 checks in `dq_checks.json`) to reconcile the cleaned tables against the briefing.

Both `scripts/run_data_clean.py` and `scripts/check_data_clean.py` enforce these gates programmatically and in Z3. If `dq-dimensions` or `dq-date-clean` has not passed yet, **stop and run the missing upstream skill(s) first**.

> **Pipeline pathway (`outputs/00_pipeline/settings.json`):** When `z3_pathway == "skip_z3"` (e.g., R-only environment without Python/`z3-solver`), keep the same logical prerequisite order (`dq-dimensions` → `dq-date-clean` → `dq-data-clean`) in the user's chosen language per `../data-management-pipeline/references/dependency-map.md` (preserving raw immutability, zero imputation, and pipeline mode) and log `Z3 skipped` under **Decisions** and **Caveats**. When `decision_mode == "batch_in_handover"`, apply conservative defaults and record every policy choice in `pipeline_summary.md` as *Pending human sign-off*.

## Pipeline vs standalone scope (avoiding duplicated steps)
In the full Domain 1 pipeline (`data-management-pipeline`), **`dq-data-clean` owns step 7 (non-date value cleaning)** and coordinates with `deduplicate-records` (step 8) and `pii-redaction` (step 9):
- **Standard / harness-gated mode (default when `pipeline-harness` enforces `pii: forbidden` on `outputs/07_clean_data/`):** Set `"drop_identifying_columns": true` and optionally include `deduplicate_staged` and `link_key_groups` to produce PII-free cleaned tables in `outputs/07_clean_data/cleaned_<sheet>.csv`.
- **Deferred-PII pipeline mode (when handing raw IDs/names to `deduplicate-records` and `pii-redaction`):** Set `"drop_identifying_columns": false` and `"pii_deferred_to": "pii-redaction"` in `context`, and **omit** `deduplicate_staged` and `link_key_groups`. `dq-data-clean` merges `<col>__clean` dates from `dq-date-clean` and standardises all non-date values (whitespace, placeholders, categories, typos, numerics, pair lookups) into `outputs/07_clean_data/cleaned_<sheet>.csv`, preserving identifying columns for fuzzy deduplication and reversible PII vaulting while keeping all audit logs, manifest, report, and non-identifying columns strictly PII-free (Z3-verified).

## Inputs
- Required: the raw workbook (`.xlsx`) audited by `dq-dimensions` and `dq-date-clean` (read-only; never modified).
- Required: completed `dq-dimensions` output directory (`dq_dir`).
- Required (if workbook has date columns): completed `dq-date-clean` output directory (`clean_dates_dir`).
- Optional: `outputs/01_aims/aims.json` from `picot-aims`, confirmed mapping configs in `outputs/03_mapping/*.json` from `data-mapping-configs` (for confirmed column types, PII flags, and reference datasets), any authoritative reference/boundary files (`*.geojson`) referenced by `dq_checks.json`, and user answers to open questions in `dq_profile.md`.

## Tools and resources
- Python 3 (standard library suffices for `run_data_clean.py`; `openpyxl` is used automatically if installed).
- Python 3 with `z3-solver` for the formal check: `python -m pip install z3-solver` (on Windows try `python`, then `py`).
- In this skill's folder (`.agents/skills/dq-data-clean/`):
  - `references/cleaning_actions.md`: supported dataset-agnostic cleaning actions, staged deduplication semantics, and PII handling policy. Read it first.
  - `references/cleaning_plan_schema.md`: exact format of `data_cleaning_plan.json` and the Z3 rules proved by `check_data_clean.py`.
  - `scripts/xlsx_reader.py`: standalone `.xlsx` reader.
  - `scripts/run_data_clean.py`: checks upstream prerequisites, executes `data_cleaning_plan.json` into new PII-free cleaned CSVs + full change/merge/unresolved logs without modifying the raw workbook.
  - `scripts/check_data_clean.py`: Z3 verifier that writes `data_cleaning_report.md` only on PASS.
  Do not edit the scripts.

## Instructions

Work through the steps in order. After each step tell the user in two or three lines what it found or produced. Write everything to `outputs/07_clean_data/`.
**Never modify the raw workbook or any raw input file**: all outputs are written into new files under `outputs/07_clean_data/`.
**Never impute missing values**: blanks stay blank unless recovered from a verified duplicate copy of the exact same record during deduplication.
**Never assume sheet names, column names, labels, or counts from another dataset**: derive every rule directly from the current dataset's `dq_checks.json`, `dq_findings.csv`, `date_cleaning_manifest.json`, and `aims.json`.
**Never export personal data (D12) in logs or standalone tables**: in standalone mode (`drop_identifying_columns: true`), identifying columns (`id`, `name`, or marked `identifying`) are stripped from every exported CSV; in pipeline mode (`drop_identifying_columns: false`, `pii_deferred_to: "pii-redaction"`), identifying columns stay in `cleaned_<sheet>.csv` strictly as staging input for Step 4 (`deduplicate-records`) and Step 5 (`pii-redaction`), while all logs, manifest, report, and non-identifying columns remain 100% PII-free.

1. **Verify upstream prerequisites (`dq-dimensions` and `dq-date-clean`).**
   - Confirm `dq_dir` has `dq_checks.json`, `dq_findings.csv`, `dq_profile.md`, and `dq_z3_report.json` with `"result": "PASS"` for the target raw workbook. If not, **stop and run `dq-dimensions` first**.
   - If `dq_checks.json` lists any `date` columns, confirm `clean_dates_dir` has `date_cleaning_manifest.json`, `date_cleaning_report.md`, and `date_clean_z3_report.json` with `"result": "PASS"` for the same workbook. If not, **stop and run `dq-date-flags` and `dq-date-clean` first**.
2. **Collect cleaning requirements from upstream outputs.** Read `references/cleaning_actions.md`, `references/cleaning_plan_schema.md`, `dq_checks.json`, `dq_findings.csv`, `dq_profile.md`, and (if present) `aims.json`. Inventory every present non-date finding by dimension:
   - **D02 Representation**: whitespace, category spelling/synonym variants (reuse verified `synonyms` from `dq_checks.json`), unit-suffixed numbers, identifier format noise.
   - **D03 Validity**: invalid category typos against reference lists or `.geojson` boundary properties, out-of-range numbers.
   - **D04 Completeness**: placeholder tokens (`NA`, `unknown`, `-`) to normalize vs meaningful blanks to leave untouched.
   - **D06 Uniqueness**: exact duplicates, duplicate keys (with vs without conflicting fields), near-duplicates with spelling typos or random blanks.
   - **D07 / D08 Consistency**: geographic/hierarchy pairs and cross-sheet link keys.
   - **D11 Validation targets**: briefing record counts, class counts, deaths, or population totals to reconcile after cleaning.
   - If any ambiguous question from `dq_profile.md` has not yet been settled by the user (e.g. an uncertain synonym or conflicting ID rule), ask before finalizing the plan.
3. **Author `outputs/07_clean_data/data_cleaning_plan.json`** following `references/cleaning_plan_schema.md`:
   - Set `"policy": "clean_into_new_files_only"`, `"allow_imputation": false`, and link `dq_dir`, `clean_dates_dir`, and optional `aims_json`.
   - Choose PII & deduplication mode:
     - **Standard / harness-gated mode (`pii: forbidden` on `outputs/07_clean_data/`):** set `"drop_identifying_columns": true`, and include `deduplicate_staged` and optional `link_key_groups` (or omit `deduplicate_staged` if step 8 `deduplicate-records` handles deduplication).
     - **Deferred-PII pipeline mode (when passing raw IDs/names to `deduplicate-records` and `pii-redaction`):** set `"drop_identifying_columns": false` and `"pii_deferred_to": "pii-redaction"`, and **omit** `deduplicate_staged` and `link_key_groups`.
   - Order `actions` cleanly so value standardization completes **before** deduplication:
     1. `merge_clean_dates` (brings in Z3-verified `<col>__clean` columns from `dq-date-clean`)
     2. `trim_whitespace` and `normalize_placeholders` (where appropriate)
     3. `map_categories` and `fix_typos_to_allowed`
     4. `extract_numeric`
     5. `normalize_id_in_memory` (standalone mode; or omit in pipeline mode if raw ID formatting is handled by `deduplicate-records` / `pii-redaction`)
     6. `validate_pair_lookup` (post-fix check on geographic/parent pairs)
     7. `deduplicate_staged` *(standalone mode only — omit in pipeline mode so Step 4 `deduplicate-records` owns deduplication)*
   - Add `link_key_groups` *(standalone mode only — in pipeline mode, Step 5 `pii-redaction` creates deterministic cross-file HMAC-SHA256 `PER-` tokens across all sheets)*.
   - Add `validation_targets` from `aims.json` / D11 checks (note: row-count targets reconcile after Step 4 `deduplicate-records` when running in pipeline mode).
   - Add `not_cleaned` entries explaining every issue intentionally left untouched (e.g. random blanks, conflicting duplicate keys, unverified caveats, cross-sheet alert lag).
   - Provide a clear, specific `reason` on **every** action.
4. **Run the full data cleaning engine:**
   ```
   python .agents/skills/dq-data-clean/scripts/run_data_clean.py --plan outputs/07_clean_data/data_cleaning_plan.json --outdir outputs/07_clean_data
   ```
   Review `data_cleaning_manifest.json`, `dedup_merge_log.csv`, and `data_unresolved_log.csv`. Check that validation targets reconcile closely and conflicting duplicate keys were preserved rather than force-merged.
5. **Run the Z3 formal verification:**
   ```
   python .agents/skills/dq-data-clean/scripts/check_data_clean.py --plan outputs/07_clean_data/data_cleaning_plan.json --outdir outputs/07_clean_data
   ```
   - **PASS (exit 0)**: `outputs/07_clean_data/data_cleaning_report.md`, `data_cleaning_plan.smt2`, and `data_clean_z3_report.json` are written. Go to step 6.
   - **FAIL (exit 1)**: every violated rule is listed and any stale `data_cleaning_report.md` is removed. Fix `data_cleaning_plan.json` (or missing upstream prerequisites), re-run step 4, then step 5. Never pass by disabling checks or editing the scripts. After three failed runs, stop and report the broken rules.
6. **Log decisions and caveats to the handover document and wiki.**
   - Append a concise, PII-free entry to `outputs/00_pipeline/transformation_log.md` (and carry forward into the handover report `outputs/00_pipeline/pipeline_summary.md`) recording cleaning **decisions** (pipeline vs standalone mode, approved synonym/typo/numeric rules, `not_cleaned` choices, and cell-change counts) and **caveats** (items in `data_unresolved_log.csv`, unrecovered random blanks, deferred PII/deduplication status when in pipeline mode, and any validation-target gaps).
   - If `Documentation/Wiki-Guide.md` exists, add a concise, PII-free subsection (newest first) under `## Data management pipeline & handover log` with the UTC timestamp, `dq-data-clean` Z3 status, mode, cells changed, key **Decisions**, **Caveats**, and link to `outputs/07_clean_data/data_cleaning_report.md` (never quote names or IDs). If absent, skip and say so.
7. **Report to the user.** Summarise: upstream prerequisite pass confirmations, sheets cleaned and row conservation (`rows_before -> rows_after`, duplicates merged, blanks recovered by deduplication), cell changes by rule and why, briefing validation-target reconciliation, remaining unresolved items, confirmation of raw workbook immutability and zero PII in outputs, and Z3 PASS status. Never write `data_cleaning_report.md` by hand.

## Outputs
All in `outputs/07_clean_data/`:
- `data_cleaning_plan.json`: formal specification of every approved cleaning action, link-key group, validation target, and `not_cleaned` rationale.
- `cleaned_<sheet>.csv`: one PII-free, analysis-ready CSV per data sheet keyed by `record_uid` and `source_excel_rows`, with cleaned date columns labeled `<col>__clean`, standardized non-date columns, and optional opaque `__link_token` columns.
- `data_change_log.csv`: cell-level audit log of every value standardized/cleaned (`sheet`, `excel_row`, `column`, `old_value`, `new_value`, `action`, `rule_id`, `reason`; identifying values redacted to `[REDACTED_PII:<shape>]`).
- `dedup_merge_log.csv`: every duplicate merge (`sheet`, `stage_id`, `kept_excel_row`, `merged_excel_rows`, `shared_nonblank_cols`, `blanks_recovered`, `rule_id`, `reason`).
- `data_unresolved_log.csv`: every unresolved anomaly (conflicting duplicate keys, unmapped categories, invalid numerics, pair-lookup mismatches).
- `data_cleaning_manifest.json`: machine-readable manifest with raw workbook SHA-256 hashes, row conservation counts, change/merge counts, and target reconciliation.
- `data_cleaning_plan.smt2`, `data_clean_z3_report.json`: Z3 formalisation and pass/fail report.
- `data_cleaning_report.md`: human-readable cleaning summary generated strictly on Z3 PASS.

## Success criteria
- `data_clean_z3_report.json` says `PASS` and `data_cleaning_report.md` exists.
- Upstream `dq-dimensions` and `dq-date-clean` prerequisites are verified as `PASS` on the same raw workbook.
- Raw workbook SHA-256 is unchanged.
- For every sheet, `rows_before == rows_after + rows_merged_away` and every raw `excel_row` appears in exactly one cleaned record's `source_excel_rows`.
- All cleaned dates are strict ISO `YYYY-MM-DD`, mapped categories are canonical, extracted numerics are valid and in-range, deduplicated sheets have `0` exact duplicates remaining, and zero personal identifiers appear in any output file.

## Limitations and human review
- Staged deduplication uses deterministic non-conflicting matching and optional bounded fuzzy name matching within blocking keys; borderline pairs where both identifier and name are missing or where fields conflict are left unmerged in `data_unresolved_log.csv` for human inspection.
- Complementary blank recovery fills a blank cell only from a verified duplicate copy of the same record—true single-record missingness remains blank and must be reported by downstream analyses.
- Cross-sheet `link_key_groups` match on normalized text in memory; spelling typos or non-unique names across sheets can still cause unmatched links (as flagged under D08 in `dq-dimensions`).


## Assumptions Checklist
Record all cleaning assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `data_cleaning_plan.json` / report and verify:
- [ ] **Synonym & typo mappings (`origin: Analyst choice`)**: Standardisation rules never conflate distinct clinical or surveillance states (`handling: Sensitivity`).
- [ ] **Complementary blank recovery (`origin: Analyst choice`)**: Staged merging combines only true same-person duplicates with zero conflicting non-blank fields (`handling: Sensitivity`).
- [ ] **Fuzzy blocking bounds (`origin: Analyst choice`)**: Name blocking and edit-distance thresholds prevent merging distinct people with similar names (homonyms) (`handling: Bias-Analysis`).
- [ ] **Irreversible PII stripping & `__link_token` (`origin: Operational`)**: Dropping PII irreversibly (instead of an encrypted vault) is acceptable, and normalized-text `__link_token` misses misspelled cross-sheet names (`handling: Limitation`).
