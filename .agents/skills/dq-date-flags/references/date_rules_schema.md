# date_rules.json schema

One JSON file declares every date rule, allowed inversion, heaping detector, and diagnostic hypothesis for the current dataset. `scripts/run_date_flags.py` evaluates it without modifying any data, and `scripts/check_date_flags.py` proves completeness, logical consistency, immutability, and privacy with Z3 before writing `date_audit_report.md`.

All sheet names, column names, date bounds, and thresholds must come from the current dataset's workbook, data dictionary, briefing, and reconnaissance (`date_overview.md`)—never hardcode names or calendar dates from another scenario.

```json
{
  "context": {
    "workbook": "<path/to/raw_workbook.xlsx>",
    "study_start": "YYYY-MM-DD",
    "data_end": "YYYY-MM-DD",
    "policy": "flag_only",
    "dq_checks": "outputs/04_quality/dq_checks.json"
  },
  "identifying_columns": [
    {"sheet": "<sheet_name>", "column": "<id_or_name_column>"}
  ],
  "date_columns": [
    {
      "sheet": "<sheet_name>",
      "column": "<date_col_a>",
      "min_date": "YYYY-MM-DD",
      "max_date": "YYYY-MM-DD",
      "expected_storage": "date",
      "allow_blank": false,
      "missing_severity": "medium",
      "placeholders": ["NA", "N/A", "unknown", "none", "-", ""]
    }
  ],
  "dependent_rules": [
    {
      "id": "DEP_<SH>_<EVENT>_<DATE>",
      "sheet": "<sheet_name>",
      "if_present": "<event_or_status_column>",
      "requires": "<paired_date_column>",
      "severity": "medium",
      "rule": "Plain-language rule describing why the paired column is required",
      "question": "Optional decision a human reviewer must settle before cleaning"
    }
  ],
  "order_rules": [
    {
      "id": "ORD_<SH>_<A>_<B>",
      "sheet": "<sheet_name>",
      "earlier": "<date_col_a>",
      "later": "<date_col_b>",
      "severity": "high",
      "rule": "<date_col_b> must not precede <date_col_a>",
      "question": "Optional decision for human review"
    }
  ],
  "allowed_inversions": [
    {
      "sheet": "<sheet_name>",
      "first": "<date_col_x>",
      "second": "<date_col_y>",
      "reason": "Epidemiological reason why <date_col_x> < <date_col_y> is plausible"
    }
  ],
  "delay_rules": [
    {
      "id": "DLY_<SH>_<A>_<B>_<MAX>",
      "sheet": "<sheet_name>",
      "from": "<date_col_a>",
      "to": "<date_col_b>",
      "max_days": 30,
      "category": "plausibility",
      "severity": "medium",
      "rule": "Delay from <date_col_a> to <date_col_b> exceeds threshold"
    }
  ],
  "heaping_rules": [
    {
      "id": "HEP_<SH>_<COL>",
      "sheet": "<sheet_name>",
      "column": "<date_col_b>",
      "window_days": 7,
      "ratio_threshold": 1.45,
      "min_excess": 100,
      "severity": "medium",
      "rule": "Daily count spikes sharply above surrounding days (possible batch-entry date)"
    }
  ],
  "diagnostic_patterns": [
    {
      "id": "DIAG_<SH>_SWAP_<A>_<B>",
      "sheet": "<sheet_name>",
      "kind": "swap_candidate",
      "col_a": "<date_col_a>",
      "col_b": "<date_col_b>",
      "rule": "Check whether hypothetically swapping <date_col_a> and <date_col_b> resolves all order_rules on the row"
    },
    {
      "id": "DIAG_<SH>_HEAP_<COL>",
      "sheet": "<sheet_name>",
      "kind": "heaping_conflict",
      "heaping_rule": "HEP_<SH>_<COL>",
      "order_rules": ["ORD_<SH>_<A>_<B>"],
      "rule": "Check whether order conflicts sit on a statistically detected heap day"
    }
  ],
  "not_applicable": [
    {
      "scope": "heaping",
      "sheet": "<summary_or_survey_sheet>",
      "column": "<date_col>",
      "reason": "Why this scope does not apply (e.g. fixed daily summary grid or scheduled survey window)"
    }
  ]
}
```

## Required fields

- `context.policy`: must be `"flag_only"`. Raw date values are never edited.
- `context.dq_checks`: optional path to `dq_checks.json` from `dq-dimensions` (omit or set `null` if `dq-dimensions` was not run). When present, `check_date_flags.py` proves that every date column and every `dq_date_order` rule from `dq_checks.json` is carried forward.
- `identifying_columns`: every `id`, `name`, or personally identifying column in the workbook. These are excluded from all outputs and verified for zero leakage.
- `date_columns`: every date column across every sheet discovered in the workbook (or listed in `not_applicable` with `scope: "date_column"` and a reason).
  - `expected_storage`: `"date"` (also logs low-severity `FMT_*_TEXT` when ISO dates are stored as text) or `"any"` (only flags unparseable, ambiguous, or non-ISO formats).
  - `allow_blank`: `true` if blanks are structurally expected (optional clinical/intervention events), `false` if every record should carry a date.
- `order_rules`: every natural chronological invariant `earlier <= later` on a sheet.
- `allowed_inversions`: pairs explicitly permitted to occur in either direction (`first < second` is epidemiologically valid), with a required `reason`.
- `delay_rules`: upper-bound delay flags (`to - from > max_days`, evaluated only when `to >= from`). `category` is `"plausibility"` (D09) or `"timeliness_truncation"` (D10).
- `heaping_rules`: data-driven daily spike detectors (`window_days`, `ratio_threshold`, `min_excess`). Never hardcode specific calendar dates—scale `min_excess` to the sheet's daily volume (from `date_overview.md`).
- `diagnostic_patterns`: purely advisory row classifications (`swap_candidate`, `heaping_conflict`). Never applied to modify raw data.

## Auto-generated column-level flag IDs

For each entry in `date_columns`, `run_date_flags.py` evaluates:
- `FMT_<SHEET>_<COL>_UNPARSEABLE` (high): non-blank cell cannot be parsed as a valid calendar date.
- `FMT_<SHEET>_<COL>_AMBIGUOUS` (high): numeric date string is ambiguous between `DD/MM/YYYY` and `MM/DD/YYYY` (both components `<= 12`; never guessed).
- `FMT_<SHEET>_<COL>_NON_ISO` (medium): unambiguous non-ISO date string (e.g. slash or month-name format).
- `FMT_<SHEET>_<COL>_TEXT` (low, informational, when `expected_storage == "date"`): valid ISO date stored as text instead of a native Excel date.
- `RNG_<SHEET>_<COL>` (high): parsed date `< min_date` or `> max_date` (catches future dates, century typos, and sentinel dates).
- `MIS_<SHEET>_<COL>` (using `missing_severity`): blank or placeholder cell (actionable when `allow_blank` is `false`; recorded for completeness reporting when `allow_blank` is `true`).

## What `check_date_flags.py` proves with Z3

1. **Policy & Immutability (`POL.*`)**: `policy == "flag_only"`, raw workbook SHA-256 unchanged, and every raw date value in every `date_flags_<sheet>.csv` matches the raw workbook cell-for-cell (`0` modified cells).
2. **Coverage (`COV.*`)**: every date column in the workbook (and every date column + `dq_date_order` check in `dq_checks.json`, if supplied) is covered or marked `not_applicable` with a reason.
3. **Logical Consistency (`TIM.*`, `ORD.*`, `DLY.*`, `INV.*`, `DIAG.*`, solved by Z3)**:
   - `study_start <= data_end`, every `min_date <= max_date <= data_end`.
   - For each sheet, Z3 finds a valid timeline satisfying all `date_columns` ranges and all `order_rules` simultaneously (no cycles or impossible chains).
   - Every `allowed_inversion` (`first < second`) is jointly satisfiable with all ranges and all direct or transitive `order_rules` on that sheet (no contradiction).
   - Every `delay_rule` has `max_days >= 0` and is jointly satisfiable with the sheet's ranges and `order_rules`.
   - Every `swap_candidate` `(col_a, col_b)` is logically coherent: Z3 proves there exists a record with `col_a > col_b` whose swapped values satisfy all `order_rules` and ranges on that sheet.
4. **Audit Accounting (`AUD.*`)**: every rule has one summary row, `status == "flagged"` iff `n_flagged > 0`, `0 <= n_flagged <= n_checked`, CSV row counts match raw workbook sheet row counts, and every boolean column count in `date_flags_<sheet>.csv` matches `date_flag_summary.csv`.
5. **Privacy (`PRV.*`)**: no identifying column is referenced by any rule or present in any `date_flags_<sheet>.csv`, and no name or alphanumeric identifier leaks into any summary, heaping, or audit log output.
