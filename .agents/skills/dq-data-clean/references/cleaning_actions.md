# General Data Cleaning Actions and Provenance Policy

This reference defines the dataset-agnostic cleaning primitives supported by `dq-data-clean`, how upstream Domain 1 outputs are consumed, and the strict immutability, no-imputation, and privacy rules.

## Core principles

1. **Never modify the raw data.** The raw workbook is read-only and verified unchanged via SHA-256 before, after, and at Z3 check time. All outputs go to new files under `outputs/07_clean_data/`.
2. **Consume upstream Domain 1 outputs first.** `dq-data-clean` requires `dq-dimensions` (and `dq-date-clean` when the workbook has date columns) to have passed Z3 first, reusing their discovered column kinds, synonyms, allowed value sets, identifying columns, and verified `<col>__clean` date columns.
3. **Never fabricate or impute values.** Blank cells remain blank unless a verified duplicate record of the *same entity* supplies a non-blank value during staged deduplication (recorded as blank recovery in `dedup_merge_log.csv`).
4. **Document every change and why.** Every cell change is logged in `data_change_log.csv` with `rule_id` and `reason` (with personal-identifier values redacted to `[REDACTED_PII]` + value shape). Every duplicate merge is logged in `dedup_merge_log.csv`. Every unresolvable conflict is logged in `data_unresolved_log.csv`.
5. **Zero personal data in outputs (D12).** All identifying columns (`id`, `name`, or columns marked `identifying`) are processed strictly in memory for format standardization, duplicate detection, and optional cross-sheet link pseudonymization, then stripped from every exported CSV and replaced by an opaque `record_uid` and `source_excel_rows`.

## Supported cleaning actions

| Action `kind` | DQ dimension | What it does | Logged in |
|---|---|---|---|
| `merge_clean_dates` | D02, D03, D07 | Joins verified `<col>__clean` date columns from `outputs/06_clean_dates/cleaned_dates_<sheet>.csv` by `excel_row` | Manifest (provenance linked to `dq-date-clean`) |
| `trim_whitespace` | D02 | Strips leading/trailing whitespace and collapses repeated internal spaces on target columns | `data_change_log.csv` (`trim_whitespace`) |
| `normalize_placeholders` | D04 | Replaces configured placeholder tokens (e.g. `NA`, `N/A`, `null`, `-`) with blank `""` (or a specified canonical token) | `data_change_log.csv` (`normalize_placeholders`) |
| `map_categories` | D02 | Maps case, spacing, punctuation, abbreviation, and approved synonym variants to canonical labels (normalising case/punctuation/whitespace before lookup) | `data_change_log.csv` (`map_categories`) |
| `fix_typos_to_allowed` | D03 | Corrects invalid category values to a verified allowed list (from a reference list, another sheet, or a `.geojson` property) using an explicit `typo_map` and/or unique bounded edit-distance matching (`max_edit_distance`, `min_similarity`); unmapped invalid values are cleared or flagged unresolved per `on_unmapped` | `data_change_log.csv` (`fix_typos_to_allowed`) & `data_unresolved_log.csv` |
| `extract_numeric` | D02, D03 | Strips embedded unit words/symbols from numeric columns (e.g. `"12 yrs"` → `12`), validates `[min, max]`, and handles out-of-range or unparseable values per `on_invalid` (`"clear"` or `"leave_unresolved"`) | `data_change_log.csv` (`extract_numeric` / `clear_invalid_numeric`) & `data_unresolved_log.csv` |
| `normalize_id_in_memory` | D02, D12 | Standardizes identifier formats strictly in memory (strip regex prefix, trailing `.0`, leading zeros, whitespace) for key deduplication; logs only value-free shape transitions (`[REDACTED_PII]`) | `data_change_log.csv` (`normalize_id_in_memory`, redacted) |
| `validate_pair_lookup` | D07, D08 | Checks that `(col_a, col_b)` pairs exist in a reference pair list (e.g. a `.geojson` file with two properties or another sheet); logs mismatches in `data_unresolved_log.csv` | `data_unresolved_log.csv` |
| `deduplicate_staged` | D06 | Runs ordered de-duplication stages (exact rows, exact blocking keys, optional fuzzy string similarity within a blocking key). Merges candidate pairs only when `non_conflicting` (all shared non-blank columns agree) and `min_shared_nonblank` holds; coalesces complementary blanks from merged copies. Conflicting key pairs are **never** auto-merged and are logged to `data_unresolved_log.csv` | `dedup_merge_log.csv` & `data_unresolved_log.csv` |
| `pseudonymize_link_keys` | D08, D12 | Optional: assigns run-local sequential opaque tokens (`LINK_000001`, ...) across declared cross-sheet identifying columns (matched on normalized text in memory) so cross-sheet joins work without exporting names or IDs | `cleaned_<sheet>.csv` (`<col>__link_token`) |
| `reconcile_targets` | D11 | Compares cleaned row counts, category counts, or numeric sums against validation targets from `aims.json` / briefing and records observed vs expected differences in the manifest and report | `data_cleaning_manifest.json` & report |
