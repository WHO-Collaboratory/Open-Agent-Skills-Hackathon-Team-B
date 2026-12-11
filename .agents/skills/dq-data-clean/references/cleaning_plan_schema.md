# data_cleaning_plan.json schema

One JSON file declares every approved cleaning step across all sheets of the workbook, its scope, and its written rationale (`reason`). `scripts/run_data_clean.py` executes it without altering the raw workbook, and `scripts/check_data_clean.py` verifies upstream prerequisites, raw immutability, post-cleaning validity, exact row conservation, audit-log accounting, and zero PII leakage with Z3 before writing `data_cleaning_report.md`.

All sheet names, column names, allowed lists, synonyms, blocking keys, and targets must come from the current dataset's `dq-dimensions`, `dq-date-clean`, and `picot-aims` outputs—never hardcode names or figures from another scenario.

```json
{
  "context": {
    "workbook": "<path/to/raw_workbook.xlsx>",
    "dq_dir": "outputs/04_quality",
    "clean_dates_dir": "outputs/06_clean_dates",
    "aims_json": "outputs/01_aims/aims.json",
    "policy": "clean_into_new_files_only",
    "allow_imputation": false,
    "drop_identifying_columns": true
  },
  "actions": [
    {
      "id": "CLN_MERGE_DATES",
      "kind": "merge_clean_dates",
      "sheet": "*",
      "reason": "Adopt Z3-verified cleaned date columns (<col>__clean) from dq-date-clean before deduplication"
    },
    {
      "id": "CLN_TRIM_ALL",
      "kind": "trim_whitespace",
      "sheet": "*",
      "columns": "*",
      "reason": "Remove accidental leading/trailing whitespace across text and category fields"
    },
    {
      "id": "CLN_MAP_CAT",
      "kind": "map_categories",
      "sheet": "<sheet_name>",
      "column": "<category_col>",
      "allowed": ["<canonical_a>", "<canonical_b>"],
      "synonyms": {
        "<canonical_a>": ["<variant_1>", "<variant_2>"],
        "<canonical_b>": ["<variant_3>"]
      },
      "reason": "Standardize case, abbreviation, and approved synonym variants from dq_checks.json"
    },
    {
      "id": "CLN_TYPO_AREA",
      "kind": "fix_typos_to_allowed",
      "sheet": "<sheet_name>",
      "column": "<area_col>",
      "allowed_geojson": {"path": "<path/to/boundaries.geojson>", "property": "<area_prop>"},
      "typo_map": {"<known_typo>": "<canonical_area>"},
      "max_edit_distance": 2,
      "min_similarity": 0.75,
      "on_unmapped": "leave_unresolved",
      "reason": "Correct verified misspellings against the authoritative boundary reference list"
    },
    {
      "id": "CLN_NUM_EXTRACT",
      "kind": "extract_numeric",
      "sheet": "<sheet_name>",
      "column": "<numeric_col>",
      "min": 0,
      "max": 120,
      "integer": true,
      "on_invalid": "clear",
      "reason": "Extract plain numeric values from unit-suffixed strings and validate range"
    },
    {
      "id": "CLN_NORM_ID",
      "kind": "normalize_id_in_memory",
      "sheet": "<sheet_name>",
      "column": "<id_col>",
      "strip_prefix_regex": "^[A-Za-z]+[-_\\s]*",
      "strip_trailing_dot_zero": true,
      "strip_leading_zeros": true,
      "reason": "Standardize identifier format noise in memory for duplicate matching without exporting IDs"
    },
    {
      "id": "CLN_PAIR_GEO",
      "kind": "validate_pair_lookup",
      "sheet": "<sheet_name>",
      "col_a": "<child_area_col>",
      "col_b": "<parent_region_col>",
      "ref_geojson": {"path": "<path/to/boundaries.geojson>", "properties": ["<child_prop>", "<parent_prop>"]},
      "reason": "Verify every child geographic unit pairs with its authoritative parent region"
    },
    {
      "id": "CLN_DEDUP_MAIN",
      "kind": "deduplicate_staged",
      "sheet": "<sheet_name>",
      "require_non_conflicting": true,
      "min_shared_nonblank": 6,
      "stages": [
        {"stage_id": "S0_EXACT", "mode": "exact_row"},
        {"stage_id": "S1_ID", "mode": "blocking_key", "keys": ["<id_col>"], "flag_conflicts": true},
        {"stage_id": "S2_NAME_AREA", "mode": "blocking_key", "keys": ["<name_col>", "<area_col>"]},
        {
          "stage_id": "S2B_FUZZY_NAME",
          "mode": "fuzzy_name_block",
          "name_col": "<name_col>",
          "block_keys": ["<area_col>", "<date_col>"],
          "min_similarity": 0.85,
          "max_edit_distance": 2
        },
        {"stage_id": "S3_COMPOSITE", "mode": "blocking_key", "keys": ["<col1>", "<col2>", "<col3>", "<col4>", "<col5>", "<col6>"]}
      ],
      "reason": "Merge verified exact and partial-blank duplicate records using non-conflicting staged blocking keys while preserving conflicting keys for review"
    }
  ],
  "link_key_groups": [
    {
      "group_id": "PERSON_LINK",
      "token_prefix": "PERSON_",
      "columns": [
        {"sheet": "<sheet_a>", "column": "<name_col_a>", "output_column": "person_link_token"},
        {"sheet": "<sheet_b>", "column": "<name_col_b>", "output_column": "source_person_link_token"}
      ],
      "reason": "Preserve cross-sheet relational joins via opaque sequential tokens without exporting personal names"
    }
  ],
  "validation_targets": [
    {
      "id": "TGT_TOTAL_RECORDS",
      "sheet": "<sheet_name>",
      "metric": "row_count",
      "expected": 1000,
      "tolerance_pct": 1.0,
      "label": "Total deduplicated records vs briefing"
    },
    {
      "id": "TGT_CLASS_A",
      "sheet": "<sheet_name>",
      "metric": "count_where",
      "column": "<category_col>",
      "values": ["<canonical_a>"],
      "expected": 250,
      "tolerance_pct": 1.0,
      "label": "Class A count vs briefing"
    }
  ],
  "not_cleaned": [
    {
      "sheet": "<sheet_name>",
      "columns": ["<col>"],
      "issue": "Random missingness",
      "reason": "Blanks are never imputed except where recovered by merging verified duplicate copies of the same record"
    }
  ]
}
```

## Required fields

- `context.policy`: must be `"clean_into_new_files_only"`.
- `context.allow_imputation`: must be `false`.
- `context.drop_identifying_columns`:
  - `true` in **standalone mode** (strips identifying columns from exported CSVs and proves zero PII across all CSVs and logs).
  - `false` with `context.pii_deferred_to: "pii-redaction"` in **pipeline mode** (`data-management-pipeline` Step 3c), so Step 4 (`deduplicate-records`) can match on identifiers/names and Step 5 (`pii-redaction`) can pseudonymise and vault them. Even in pipeline mode, `data_change_log.csv`, `dedup_merge_log.csv`, `data_unresolved_log.csv`, `data_cleaning_manifest.json`, and all non-identifying CSV columns are Z3-verified to contain zero PII.
- `context.dq_dir`: completed `dq-dimensions` output directory (`dq_z3_report.json` must say `PASS`). **Hard prerequisite.**
- `context.clean_dates_dir`: completed `dq-date-clean` output directory (`date_clean_z3_report.json` must say `PASS`). **Required whenever the workbook contains date columns** (set `null` only if `dq_checks.json` has zero date columns).
- `context.aims_json`: optional path to `outputs/01_aims/aims.json` from `picot-aims`.
- `actions`: ordered list of cleaning steps. Every action MUST have a unique `id`, valid `kind`, and non-empty `reason`.
- `link_key_groups`: optional cross-sheet pseudonymization groups for relational joins without exporting names/IDs.
- `validation_targets`: optional briefing validation figures (`row_count`, `count_where`, `count_where_multi`, `sum`) reconciled after cleaning.

## What `check_data_clean.py` proves with Z3

1. **Upstream Prerequisites (`PREREQ.*`)**: `dq-dimensions` passed Z3 on the same raw workbook, and (if date columns exist) `dq-date-clean` passed Z3 on the same raw workbook.
2. **Raw Immutability (`IMM.*`)**: raw workbook SHA-256 unchanged before, after, and at verification time.
3. **Plan & Policy Coherence (`POL.*`, `PLN.*`, solved by Z3)**:
   - `policy == "clean_into_new_files_only"`, `allow_imputation == false`, and either `drop_identifying_columns == true` (standalone) or `drop_identifying_columns == false` with `pii_deferred_to == "pii-redaction"` (pipeline).
   - Every action ID is unique with a valid kind and non-empty `reason`.
   - Every `map_categories` canonical label lies in its allowed set (when provided); every `extract_numeric` has `min <= max` (solved by Z3).
4. **Post-Cleaning Validity & Row Conservation (`POST.*`, solved by Z3 + empirical full-table verification)**:
   - For every sheet, `rows_before == rows_after + rows_merged_away` (Z3 integer conservation proof — zero lost or invented rows!).
   - Every mapped category column contains only allowed canonical values (or blank) after cleaning.
   - Every extracted numeric column contains only valid numbers in `[min, max]` (or blank) after cleaning.
   - Every deduplicated sheet has `0` exact duplicate rows remaining (on non-identifying columns + `source_excel_rows` disjointness: every raw `excel_row` appears in **exactly one** cleaned record's `source_excel_rows`!).
   - Every cleaned date column is strict ISO `YYYY-MM-DD` (or blank).
5. **Audit Trail Accounting (`AUD.*`)**:
   - `data_change_log.csv`, `dedup_merge_log.csv`, `data_unresolved_log.csv`, and `data_cleaning_manifest.json` exist and match exact counts.
   - Every change-log entry cites a declared `rule_id` and non-empty `reason`.
6. **Privacy (`PRV.*`)**:
   - In standalone / harness-gated mode (`drop_identifying_columns: true`), zero identifying columns (`id`, `name`, or marked `identifying`) or PII values appear in ANY exported CSV, log, or manifest in `outputs/07_clean_data/`.
   - In deferred-PII pipeline mode (`drop_identifying_columns: false`, `pii_deferred_to: "pii-redaction"`), identifying columns are preserved strictly for downstream `deduplicate-records` and `pii-redaction`, while zero PII leaks into any non-identifying column, audit log (`data_change_log.csv`, `dedup_merge_log.csv`, `data_unresolved_log.csv`), or `data_cleaning_manifest.json` in `outputs/07_clean_data/`.
