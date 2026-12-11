---
name: dq-date-clean
description: Dataset-agnostic date cleaning skill that creates labeled cleaned date columns (<col>__clean) alongside unmodified raw values (<col>__raw) and documents every cell change and its rationale. Enforces a hard prerequisite gate requiring dq-dimensions (and dq-date-flags) to have passed Z3 first, never modifies the raw workbook, never imputes missing dates, proves immutability, zero-imputation, post-cleaning temporal validity, exact change-log accounting, and zero PII leakage with Z3, and writes cleaned tables, change/unresolved logs, and a verified report. Use when asked to clean dates, produce cleaned date columns, or apply approved date-cleaning rules on any outbreak dataset.
---

# Date cleaning into labeled columns (with full audit trail)

## Prerequisites (hard gate — must pass before cleaning)
This skill **must not run** until both upstream audit stages have completed and passed Z3 on the same raw workbook:
1. **`dq-dimensions`** (e.g. `outputs/04_quality/`): `dq_checks.json`, `dq_findings.csv`, `dq_profile.md`, and `dq_z3_report.json` with `"result": "PASS"`.
2. **`dq-date-flags`** (e.g. `outputs/05_date_flags/`): `date_rules.json`, `date_flags_<sheet>.csv`, `date_heaping_detected.csv`, `date_audit_report.md`, and `date_z3_report.json` with `"result": "PASS"`.

Both `scripts/run_date_clean.py` and `scripts/check_date_clean.py` enforce these gates programmatically and in Z3. If `dq-dimensions` has not been run yet, **stop and run `dq-dimensions` first** (then `dq-date-flags`) before authoring a cleaning plan.

> **Pipeline pathway (`outputs/00_pipeline/settings.json`):** When `z3_pathway == "skip_z3"` (e.g., R-only environment without Python/`z3-solver`), keep the same logical prerequisite order (`dq-dimensions` → `dq-date-flags` → `dq-date-clean`) in the user's chosen language per `../data-management-pipeline/references/dependency-map.md` (preserving `<col>__clean` + `<col>__raw`, zero raw edits, and zero imputation) and log `Z3 skipped` under **Decisions** and **Caveats**. When `decision_mode == "batch_in_handover"`, apply conservative non-imputing defaults and record every policy choice in `pipeline_summary.md` as *Pending human sign-off*.

## Inputs
- Required: the raw data workbook (`.xlsx`) audited by `dq-dimensions` and `dq-date-flags`.
- Required: completed `dq-dimensions` output directory (`dq_dir`, typically `outputs/04_quality/`) with `dq_z3_report.json` saying `PASS`.
- Required: completed `dq-date-flags` output directory (`flags_dir`, typically `outputs/05_date_flags/`) with `date_rules.json` and `date_z3_report.json` saying `PASS`.
- Optional: explicit user policy choices answering the open questions in `date_audit_report.md` (for example whether to swap consistent pairs, clear batch-entry heap conflicts only vs entire heap days, confirm `dmy`/`mdy` locale for ambiguous dates, and how to handle remaining compound order conflicts).

## Tools and resources
- Python 3 (standard library suffices for `run_date_clean.py`; `openpyxl` is used automatically if installed).
- Python 3 with `z3-solver` for the formal check: `python -m pip install z3-solver` (on Windows try `python`, then `py`).
- In this skill's folder (`.agents/skills/dq-date-clean/`):
  - `references/cleaning_actions.md`: supported dataset-agnostic cleaning actions, labeled column conventions, and `clean_status` definitions. Read it first.
  - `references/cleaning_plan_schema.md`: exact format of `date_cleaning_plan.json` and the Z3 rules proved by `check_date_clean.py`.
  - `scripts/xlsx_reader.py`: standalone `.xlsx` reader preserving raw values and date format classes.
  - `scripts/run_date_clean.py`: checks prerequisites, applies `date_cleaning_plan.json` into labeled `<col>__clean` columns, and writes cleaned tables, change log, unresolved log, and manifest.
  - `scripts/check_date_clean.py`: Z3 verifier that writes `date_cleaning_report.md` only on PASS.
  Do not edit the scripts.

## Instructions

Work through the steps in order. After each step tell the user in two or three lines what it found or produced. Write everything to `outputs/06_clean_dates/`.
**Never modify the raw workbook and never overwrite raw date cells**: always write cleaned values into newly labeled `<col>__clean` columns alongside verbatim `<col>__raw` columns.
**Never impute or invent dates**: blank and placeholder cells remain blank `""` in `<col>__clean`.
**Never assume sheet or column names from another dataset**: derive every rule strictly from the current workbook's `dq-dimensions` and `dq-date-flags` outputs.
**Never print or export personal identifiers** (`id`, `name`, or other identifying columns): key every cleaned table and log strictly by 1-indexed `excel_row`.

1. **Verify upstream prerequisites (`dq-dimensions` first, then `dq-date-flags`).**
   - Check that `dq_dir` contains `dq_checks.json`, `dq_findings.csv`, `dq_profile.md`, and `dq_z3_report.json` with `"result": "PASS"` for the target raw workbook. If any are missing or failed, **stop and run `dq-dimensions` first**.
   - Check that `flags_dir` contains `date_rules.json`, `date_heaping_detected.csv`, `date_audit_report.md`, and `date_z3_report.json` with `"result": "PASS"` for the same workbook. If not, run `dq-date-flags` before proceeding.
2. **Review the date audit and confirm cleaning choices.** Read `references/cleaning_actions.md`, `references/cleaning_plan_schema.md`, `date_audit_report.md`, and `date_flag_summary.csv`. Note which anomaly types are actually present in this dataset (non-ISO formats, ambiguous locale dates, unparseable values, out-of-range/sentinel dates, detected heap days, swap candidates, compound order conflicts). If any high-impact policy choice is ambiguous (such as `dmy` vs `mdy` locale, or clearing an entire heap day vs conflicts only), ask the user to confirm before applying; otherwise use conservative, non-imputing defaults (clear unparseable/out-of-range/ambiguous, clear heap conflicts only, swap only `swap_consistent` pairs, and explicitly handle remaining order conflicts).
3. **Author `outputs/06_clean_dates/date_cleaning_plan.json`** following `references/cleaning_plan_schema.md`:
   - Set `"policy": "clean_into_labeled_columns"`, `"clean_suffix": "__clean"`, `"allow_imputation": false`, and point `dq_dir`, `date_rules`, and `flags_dir` to the verified upstream directories.
   - Declare `actions` in safe deterministic order:
     1. `standardize_iso` (unambiguous non-ISO dates → `YYYY-MM-DD`)
     2. `clear_unparseable` (invalid calendar dates and placeholders → blank)
     3. `parse_ambiguous_locale` (`"dmy"` or `"mdy"` only if confirmed; otherwise `"clear"`)
     4. `clear_out_of_range` (dates outside `[min_date, max_date]`, future dates, sentinel dates → blank)
     5. `clear_on_heap_conflict` **before** `swap_columns` (so batch-entry heap conflicts are cleared rather than misclassified as swaps)
     6. `swap_columns` with `"require_consistent": true` (swaps only pairs where swapping satisfies **all** `order_rules` on that row)
     7. `resolve_remaining_order_conflict` (`"clear_both"`, `"clear_columns"`, or `"leave_unresolved"`)
   - Write a clear, specific `reason` on **every** action explaining *why* those cells are changed.
   - Populate `not_cleaned` to document issues intentionally left unchanged (e.g. missing dates, plausible delays, right-truncation, unverified non-conflicting heap-day rows).
4. **Run the cleaning engine:**
   ```
   python .agents/skills/dq-date-clean/scripts/run_date_clean.py --plan outputs/06_clean_dates/date_cleaning_plan.json --outdir outputs/06_clean_dates
   ```
   Inspect `date_cleaning_manifest.json`, `date_change_log.csv`, and `date_unresolved_log.csv` to verify before-vs-after violation drops and confirm every change has a clear reason.
5. **Run the Z3 formal verification:**
   ```
   python .agents/skills/dq-date-clean/scripts/check_date_clean.py --plan outputs/06_clean_dates/date_cleaning_plan.json --outdir outputs/06_clean_dates
   ```
   - **PASS (exit 0)**: `outputs/06_clean_dates/date_cleaning_report.md`, `date_cleaning_plan.smt2`, and `date_clean_z3_report.json` are written. Go to step 6.
   - **FAIL (exit 1)**: every violated rule is listed and any stale `date_cleaning_report.md` is removed. Fix `date_cleaning_plan.json` (or missing upstream prerequisites), re-run step 4, then step 5. Never pass by disabling checks or editing the scripts. After three failed runs, stop and report the broken rules.
6. **Log decisions and caveats to the handover document and wiki.**
   - Append a concise, PII-free entry to `outputs/00_pipeline/transformation_log.md` (and carry forward into the handover report `outputs/00_pipeline/pipeline_summary.md`) recording approved date-cleaning **decisions** (locale choice, swap policy, heap-conflict scope, rules applied and cell counts changed) and **caveats** (increased missingness from cleared corrupted dates, `on_heap_day_unverified` residual caveats, and entries in `date_unresolved_log.csv` and `not_cleaned`).
   - If `Documentation/Wiki-Guide.md` exists, add a concise, PII-free subsection (newest first) under `## Data management pipeline & handover log` with the UTC timestamp, `dq-date-clean` Z3 status, cells changed, key **Decisions**, **Caveats**, and link to `outputs/06_clean_dates/date_cleaning_report.md` (never quote names or IDs). If absent, skip and say so.
7. **Report to the user.** Summarise: confirmation that `dq-dimensions` and `dq-date-flags` passed first, which labeled `<col>__clean` columns were created, total cells changed grouped by rule and reason ("what changed and why"), before-vs-after range and chronological violation counts, remaining unresolved items, confirmation of `0` raw modifications and `0` imputed dates, and Z3 PASS status. Never write `date_cleaning_report.md` by hand.

## Outputs
All in `outputs/06_clean_dates/`:
- `date_cleaning_plan.json`: formal specification of every approved cleaning action and its reason.
- `cleaned_dates_<sheet>.csv`: one PII-free table per audited sheet keyed by `excel_row`, containing verbatim `<col>__raw`, labeled **`<col>__clean`** (canonical ISO `YYYY-MM-DD` or blank), `<col>__clean_action`, `<col>__clean_reason`, `n_changes_on_row`, `change_summary`, `residual_caveats`, and `clean_status`.
- `date_change_log.csv`: cell-level audit log with one row per changed cell (`sheet`, `excel_row`, `column`, `old_raw`, `old_iso`, `new_clean`, `action`, `rule_id`, `trigger_flags`, `reason`).
- `date_unresolved_log.csv`: every anomaly left unresolved (`sheet`, `excel_row`, `columns`, `issue_class`, `reason_unresolved`).
- `date_cleaning_manifest.json`: machine-readable summary with raw workbook SHA-256 hashes, before/after metrics, and action counts.
- `date_cleaning_plan.smt2`, `date_clean_z3_report.json`: Z3 formalisation and pass/fail report.
- `date_cleaning_report.md`: human-readable summary of all changes made and why, generated strictly on Z3 PASS.

## Success criteria
- `date_clean_z3_report.json` says `PASS` and `date_cleaning_report.md` exists.
- Both `dq-dimensions` and `dq-date-flags` prerequisites are verified as `PASS` on the same raw workbook.
- Raw workbook SHA-256 is unchanged, every `<col>__raw` cell matches the raw workbook verbatim, and `0` dates were imputed or invented.
- Every cleaned date column is clearly labeled (`<col>__clean`), strict ISO `YYYY-MM-DD` (or blank), and every non-unresolved row satisfies 100% of range and chronological order rules.
- Every cell change is matched 1:1 in `date_change_log.csv` with a `rule_id` and `reason` (zero silent edits), and zero personal identifiers appear in any output.

## Limitations and human review
- Clearing corrupted dates (such as batch-entry heap conflicts or compound order conflicts) increases missingness in `<col>__clean` rather than fabricating values; downstream analyses must report completeness on `<col>__clean`.
- Non-conflicting rows on a detected heap day (`on_heap_day_unverified`) retain their value under `scope: "conflict_only"` with a caveat in `residual_caveats`; a reviewer must decide whether sensitivity analyses should exclude that day.
- This skill cleans date columns only (not categorical spellings, numeric units, or duplicate records); join `cleaned_dates_<sheet>.csv` back by `excel_row` before deduplication so duplicate-row merging can further recover missing cleaned dates.


## Assumptions Checklist
Record all date-cleaning assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `date_cleaning_plan.json` / report and verify:
- [ ] **Deterministic rule ordering (`origin: Analyst choice`)**: Clearing heap conflicts before testing day/month swaps avoids falsely "repairing" batch-entry corruption (`handling: Sensitivity`).
- [ ] **Swap vs corruption (`origin: Analyst choice`)**: Swapping `DD`/`MM` is only applied when the swapped date satisfies all chronological and range constraints (`handling: Bias-Analysis`).
- [ ] **Induced missingness (`origin: Data-dictated`)**: Clearing unresolvable corrupt dates increases missingness, which downstream models must treat explicitly (MCAR/MAR audit) rather than ignore (`handling: Limitation`).
- [ ] **Zero imputation (`origin: Operational`)**: Missing or cleared dates are never imputed; `<col>__raw` remains bit-for-bit intact (`handling: Sensitivity`).
