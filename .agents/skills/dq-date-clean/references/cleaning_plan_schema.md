# date_cleaning_plan.json schema

One JSON file declares every approved date-cleaning rule, its scope, and its written rationale (`reason`). `scripts/run_date_clean.py` executes it without altering the raw workbook, and `scripts/check_date_clean.py` verifies immutability, zero imputation, complete change-log accounting, post-cleaning temporal validity, and privacy with Z3 before writing `date_cleaning_report.md`.

All sheet names, column names, rule IDs, and rationale must come from the current dataset's `outputs/05_date_flags/date_rules.json` and human review—never hardcode names or calendar dates from another scenario.

```json
{
  "context": {
    "workbook": "<path/to/raw_workbook.xlsx>",
    "dq_dir": "outputs/04_quality",
    "date_rules": "outputs/05_date_flags/date_rules.json",
    "flags_dir": "outputs/05_date_flags",
    "policy": "clean_into_labeled_columns",
    "clean_suffix": "__clean",
    "allow_imputation": false
  },
  "actions": [
    {
      "id": "CLN_STD_ISO",
      "kind": "standardize_iso",
      "sheet": "*",
      "columns": "*",
      "reason": "Standardize all unambiguous Excel and non-ISO dates into canonical ISO YYYY-MM-DD in <col>__clean"
    },
    {
      "id": "CLN_CLR_UNP",
      "kind": "clear_unparseable",
      "sheet": "*",
      "columns": "*",
      "reason": "Invalid calendar dates and placeholder tokens cannot be interpreted and are set to blank in <col>__clean"
    },
    {
      "id": "CLN_AMB_LOC",
      "kind": "parse_ambiguous_locale",
      "sheet": "*",
      "columns": "*",
      "locale": "clear",
      "reason": "Ambiguous numeric dates (DD/MM vs MM/DD where both <= 12) are not guessed without confirmed source locale"
    },
    {
      "id": "CLN_CLR_RNG",
      "kind": "clear_out_of_range",
      "sheet": "*",
      "columns": "*",
      "reason": "Dates outside configured [min_date, max_date] bounds (future or sentinel dates) are cleared to blank"
    },
    {
      "id": "CLN_SWAP_A_B",
      "kind": "swap_columns",
      "sheet": "<sheet_name>",
      "col_a": "<date_col_a>",
      "col_b": "<date_col_b>",
      "require_consistent": true,
      "reason": "Swap <date_col_a> and <date_col_b> only when inverted and swapping satisfies all chronological order rules on the row"
    },
    {
      "id": "CLN_HEAP_COL",
      "kind": "clear_on_heap_conflict",
      "sheet": "<sheet_name>",
      "column": "<date_col_b>",
      "heaping_rule": "HEP_<SH>_<COL>",
      "order_rules": ["ORD_<SH>_<A>_<B>"],
      "scope": "conflict_only",
      "reason": "Clear <date_col_b> to blank where it sits on a statistically detected batch-entry heap day and contradicts a chronological order rule; leave non-conflicting heap-day rows flagged"
    },
    {
      "id": "CLN_RES_ORD",
      "kind": "resolve_remaining_order_conflict",
      "sheet": "<sheet_name>",
      "policy": "clear_both",
      "reason": "For compound or ambiguous order conflicts not resolved by earlier rules, clear both conflicting dates to blank so no impossible chronology enters downstream analysis"
    }
  ],
  "not_cleaned": [
    {
      "sheet": "<sheet_name>",
      "columns": ["<date_col_a>"],
      "issue": "Missing values (blanks)",
      "reason": "Missing dates are never imputed; downstream analyses report completeness explicitly"
    }
  ]
}
```

## Required fields

- `context.policy`: must be `"clean_into_labeled_columns"`.
- `context.clean_suffix`: non-empty suffix labeling cleaned columns (default `"__clean"`, producing `<col>__clean`).
- `context.allow_imputation`: must be `false`.
- `context.dq_dir`: directory containing completed `dq-dimensions` outputs (`dq_checks.json`, `dq_findings.csv`, `dq_z3_report.json` with `"result": "PASS"`, and `dq_profile.md`). **Required prerequisite**: `run_date_clean.py` and `check_date_clean.py` refuse to run/pass unless `dq-dimensions` passed first.
- `context.date_rules`: path to `date_rules.json` produced by `dq-date-flags`.
- `context.flags_dir`: directory containing completed `dq-date-flags` outputs (`date_flags_<sheet>.csv`, `date_heaping_detected.csv`, `date_z3_report.json` with `"result": "PASS"`, and `date_audit_report.md`).
- `actions`: ordered list of cleaning steps. Every action MUST have a unique `id`, a valid `kind`, and a non-empty `reason`.
  - `standardize_iso`, `clear_unparseable`, `clear_out_of_range`: `sheet: "*"` and `columns: "*"` apply to every audited sheet/date column in `date_rules.json`, or specify a concrete sheet and list of columns.
  - `parse_ambiguous_locale`: `locale` is `"dmy"`, `"mdy"`, or `"clear"` (default safe behavior: clear to blank and record in `date_unresolved_log.csv`).
  - `swap_columns`: `require_consistent` should be `true` (only swaps when swapping satisfies every `order_rule` on that sheet for that row).
  - `clear_on_heap_conflict`: `scope` is `"conflict_only"` (clears only heap-day rows with a linked order conflict) or `"all_heap_day"` (clears all rows on any detected heap day for `heaping_rule`).
  - `resolve_remaining_order_conflict`: `policy` is `"clear_both"`, `"clear_columns"` (requires `"columns": [...]`), or `"leave_unresolved"`.
- `not_cleaned`: explicit record of known anomalies intentionally left unaltered (e.g. missing dates, plausible delays, right-truncation, unverified heap-day rows) with reasons.

## What `check_date_clean.py` proves with Z3

1. **Upstream Prerequisites (`PREREQ.*`)**: `dq-dimensions` has completed and passed Z3 (`dq_checks.json`, `dq_findings.csv`, `dq_profile.md`, and `dq_z3_report.json` with `result == "PASS"`), and `dq-date-flags` has completed and passed Z3 (`date_rules.json`, `date_audit_report.md`, and `date_z3_report.json` with `result == "PASS"`), both referencing the same raw workbook.
2. **Immutability (`IMM.*`)**: raw workbook SHA-256 unchanged, and every `<col>__raw` cell in every `cleaned_dates_<sheet>.csv` matches the raw workbook verbatim (`0` raw cells modified).
2. **Policy & No-Imputation (`POL.*`)**: `policy == "clean_into_labeled_columns"`, `allow_imputation == false`, `clean_suffix` non-empty, zero blank/placeholder raw cells turned into non-blank `<col>__clean` values, and every non-blank `<col>__clean` value traces deterministically back to the row's own raw date values (no invented dates).
3. **Rule Coherence (`PLN.*`, solved by Z3)**:
   - Every action ID is unique with a non-empty `reason` and references valid sheets/columns/rules from `date_rules.json`.
   - Temporal constraints (`date_columns` ranges, `order_rules`, `allowed_inversions`) carried from `date_rules.json` are jointly satisfiable in Z3.
   - Every `swap_columns` action `(col_a, col_b)` is proved logically coherent in Z3 (a record with `col_a > col_b` can satisfy all sheet `order_rules` after swapping).
4. **Post-Cleaning Validity (`POST.*`)**:
   - Every non-blank `<col>__clean` cell is strict ISO `YYYY-MM-DD`.
   - Every row labeled `clean_unchanged`, `cleaned_valid`, or `cleaned_with_caveat` satisfies 100% of range and chronological `order_rules` on its `<col>__clean` columns.
   - Every row that still violates any range or order rule on `<col>__clean` is labeled `unresolved` and recorded in `date_unresolved_log.csv`.
5. **Audit Trail Completeness (`AUD.*`)**:
   - Every cell where a semantic change occurred (`swap`, `clear`, `locale_parse`) has **exactly one** matching entry in `date_change_log.csv` with a non-empty `reason` and valid `rule_id`, and no ghost entries exist in `date_change_log.csv`.
   - Sheet row counts match the raw workbook exactly, and manifest totals match the CSV files.
6. **Privacy (`PRV.*`)**: no identifying column appears in any output CSV, and no name or alphanumeric identifier leaks into any output CSV or JSON file.
