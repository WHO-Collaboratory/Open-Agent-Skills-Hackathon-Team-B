---
name: dq-date-flags
description: Dataset-agnostic date audit and anomaly flagging across any outbreak workbook in flag-only mode without modifying raw date values. Auto-discovers date columns, detects format/locale/storage issues, range and sentinel violations, missing and paired dates, chronological order conflicts, implausible delays, and statistical batch-entry date heaping; assigns advisory root-cause diagnostics (swap candidates vs heap conflicts); proves completeness, temporal consistency, immutability, and zero PII leakage with Z3; and writes row-level audit tables and a verified report. Use when asked to audit, flag, diagnose, or prepare dates for cleaning on any outbreak dataset.
---

# Date audit and anomaly flagging (flag-only)

## Inputs
- Required: the raw data workbook (`.xlsx`) supplied by the user or scenario briefing (works with or without a `data_dictionary` sheet, and with any sheet or column naming convention).
- Required: `study_start` and `data_end` (ISO dates `YYYY-MM-DD`), taken from `outputs/04_quality/dq_checks.json` or `outputs/01_aims/aims.json` if present, otherwise from the scenario briefing or user prompt.
- Optional (recommended): `outputs/04_quality/dq_checks.json` and `outputs/04_quality/dq_findings.csv` from `dq-dimensions`. When provided, `check_date_flags.py` proves that every date column and every `dq_date_order` rule from `dq-dimensions` is carried forward.

## Tools and resources
- Python 3 (standard library suffices for `date_overview.py` and `run_date_flags.py`; `openpyxl` is used automatically if installed).
- Python 3 with `z3-solver` for the formal check: `python -m pip install z3-solver` (on Windows try `python`, then `py`).
- **Pipeline pathway (`outputs/00_pipeline/settings.json`):** never install packages without user permission. If `z3_pathway == "skip_z3"` (e.g. R-only or `z3-solver` unavailable), execute the same flag-only audit rules in the user's chosen language per `../data-management-pipeline/references/dependency-map.md` (preserving raw immutability and zero PII) and log `Z3 skipped` as a caveat.
- In this skill's folder (`.agents/skills/dq-date-flags/`):
  - `references/date_flag_taxonomy.md`: dataset-agnostic anomaly families, advisory root-cause classes, and plausible inversions NOT to flag. Read it first.
  - `references/date_rules_schema.md`: exact format of `date_rules.json` and the rules Z3 proves.
  - `scripts/xlsx_reader.py`: `.xlsx` reader preserving storage types and classifying date format issues (`excel_date`, `text_iso`, `text_non_iso`, `ambiguous_format`, `unparseable`).
  - `scripts/date_overview.py`: read-only reconnaissance that auto-discovers date columns across all sheets (via `dq_checks.json`, `data_dictionary`, and value sampling).
  - `scripts/run_date_flags.py`: evaluates `date_rules.json` in `flag_only` mode and writes row-level audit tables, summary CSV, heaping table, and audit log.
  - `scripts/check_date_flags.py`: Z3 verifier that writes `date_audit_report.md` only on PASS.
  Do not edit the scripts.

## Instructions

Work through the steps in order. After each step tell the user in two or three lines what it found. Write everything to `outputs/05_date_flags/`.
**Change nothing in the raw data and never alter any date value**: this skill operates strictly in `flag_only` mode so a human reviewer can inspect diagnostics and approve cleaning rules before any values are edited.
**Never assume sheet or column names from another dataset**: discover every sheet, column, identifying field, and plausible date relationship from the current workbook, its data dictionary (if present), and the briefing.
**Never print or export a name or an id** (`identifying_columns`): every row-level audit CSV keys rows solely by 1-indexed `excel_row`.

1. **Read the taxonomy, schema, and current dataset context.** Read `references/date_flag_taxonomy.md` and `references/date_rules_schema.md`. Collect `workbook`, `study_start`, `data_end`, identifying columns (`id`, `name`, or other personal identifiers), date columns, and any existing date-order checks from `outputs/04_quality/dq_checks.json` if present (otherwise from `outputs/01_aims/aims.json`, the briefing, and the workbook itself).
2. **Inspect every date column across all sheets (read-only).** Run:
   ```
   python .agents/skills/dq-date-flags/scripts/date_overview.py --workbook <workbook> --out outputs/05_date_flags/date_overview.md [--dq-checks outputs/04_quality/dq_checks.json]
   ```
   Read `outputs/05_date_flags/date_overview.md`. Note every discovered date column, its storage and format mix (`Excel date`, `ISO text`, `Non-ISO`, `Ambiguous`, `Unparseable`), date range (watch for future dates, century typos, or sentinel dates like `1900-01-01`), blank counts, pairwise inversions (`a > b`), candidate daily-count spikes, and any day-of-month heaping.
3. **Author `outputs/05_date_flags/date_rules.json`** following `references/date_rules_schema.md`, tailored strictly to the sheets and columns present in the current workbook:
   - Set `"policy": "flag_only"` and list every `identifying_columns` pair across all sheets.
   - Add every discovered date column to `date_columns` with a justified `min_date` and `max_date` (never after `data_end`), `expected_storage`, and `allow_blank` (`true` for structurally optional events, `false` for core record dates).
   - Add `dependent_rules` (D05) for every paired non-date/date or start/end relationship implied by the current workbook's schema (e.g. a recorded clinical event requiring its date, or a date requiring its paired status).
   - Add `order_rules` (D07) for every natural chronological invariant (`earlier <= later`) supported by the current schema and epidemiology, carrying forward every `dq_date_order` check from `dq_checks.json` (if supplied) and adding any additional natural pairs revealed by `date_overview.md`.
   - Document epidemiologically plausible inversions for this dataset under `allowed_inversions` with explicit reasons—never add `order_rules` for plausible inversions.
   - Add `delay_rules` distinguishing extreme plausibility bounds (`category: "plausibility"`, D09) from reporting-lag / truncation warnings (`category: "timeliness_truncation"`, D10), using thresholds justified by the pathogen/briefing or empirical distribution.
   - Add data-driven `heaping_rules` (`window_days`, `ratio_threshold`, `min_excess` scaled to each sheet's typical daily volume—**never hardcode specific calendar dates**) for continuous individual-level event dates, and mark fixed daily summary grids or scheduled campaign/survey dates as `not_applicable` (`scope: "heaping"`) with a reason.
   - Add `diagnostic_patterns` (`swap_candidate`, `heaping_conflict`) for any pairs showing order inversions or spike-overlapping conflicts so rows receive advisory root-cause classes without modifying any value.
4. **Run the flag-only audit engine:**
   ```
   python .agents/skills/dq-date-flags/scripts/run_date_flags.py --rules outputs/05_date_flags/date_rules.json --outdir outputs/05_date_flags
   ```
   Inspect `date_flag_summary.csv`, `date_heaping_detected.csv`, and `date_audit_log.json` to confirm counts are sensible and `total_date_cells_modified` is `0`.
5. **Run the Z3 formal verification:**
   ```
   python .agents/skills/dq-date-flags/scripts/check_date_flags.py --rules outputs/05_date_flags/date_rules.json --outdir outputs/05_date_flags
   ```
   - **PASS (exit 0)**: `outputs/05_date_flags/date_audit_report.md`, `date_rules.smt2`, and `date_z3_report.json` are written. Go to step 6.
   - **FAIL (exit 1)**: every violated rule (and Z3 unsat core for temporal contradictions) is listed; any stale `date_audit_report.md` is removed. Fix `date_rules.json`, re-run step 4, then step 5. Never pass by removing a genuine check, adding a false `not_applicable` reason, or editing the scripts. After three failed runs, stop and report the broken rules.
6. **Log decisions and caveats to the handover document and wiki.**
   - Append a concise, PII-free entry to `outputs/00_pipeline/transformation_log.md` (and carry forward into the handover report `outputs/00_pipeline/pipeline_summary.md`) recording date-audit **decisions** (`min_date`/`max_date` bounds, `allowed_inversions`, heaping detector thresholds, `not_applicable` justifications) and **caveats** (detected heap days, ambiguous locale dates, swap candidates, reporting-lag/truncation flags, and open policy questions for cleaning).
   - If `Documentation/Wiki-Guide.md` exists, add a concise, PII-free subsection (newest first) under `## Data management pipeline & handover log` with the UTC timestamp, `dq-date-flags` Z3 status, diagnostic counts, key **Decisions**, **Caveats**, and link to `outputs/05_date_flags/date_audit_report.md` (never quote names or IDs). If absent, skip and say so.
7. **Report to the user.** Summarise: total rules evaluated, rules flagged, high-severity format/range/order conflicts, diagnostic breakdown (`swap_consistent`, `swap_ambiguous`, `likely_batch_entry_heap`, `on_heap_day_unverified`, `order_conflict_other`, `format_or_range_error`), detected heap days, confirmation that `0` raw date cells were modified, Z3 PASS status, and the decisions needed before a downstream cleaning step alters any values. Never write `date_audit_report.md` by hand.

## Outputs
All in `outputs/05_date_flags/`:
- `date_overview.md`: read-only reconnaissance of storage/format types, ranges, blanks, pairwise comparisons, and spike/heaping candidates across all sheets.
- `date_rules.json`: formal specification of all date rules, allowed inversions, heaping detectors, and diagnostic patterns for the current dataset.
- `date_flags_<sheet>.csv`: one PII-free audit table per sheet keyed by `excel_row`, preserving every raw date cell verbatim (`<col>__raw`, `<col>__storage`, `<col>__iso`) alongside boolean `flag_<rule_id>` columns, `n_date_flags`, `n_anomaly_flags`, `n_high_flags`, `max_severity`, `diagnostic_class`, `flag_summary`, and `review_status`.
- `date_flag_summary.csv`: one row per rule with flagged count, percentage, notes, and first 15 Excel rows.
- `date_heaping_detected.csv`: every statistically detected heap day with local median, spike ratio, excess rows, and order-conflict overlap.
- `date_audit_log.json`: machine-readable audit manifest including before/after raw workbook SHA-256 hashes and zero-modification proof counters.
- `date_rules.smt2`, `date_z3_report.json`: Z3 formalisation and pass/fail report.
- `date_audit_report.md`: generated strictly on Z3 PASS.

## Success criteria
- `date_z3_report.json` says `PASS` and `date_audit_report.md` exists.
- Raw workbook SHA-256 is unchanged and `total_date_cells_modified` is `0` (independently verified cell-by-cell against every `date_flags_<sheet>.csv`).
- Every date column in the workbook (and every date-order rule in `dq_checks.json`, if supplied) is covered or marked `not_applicable` with a reason.
- All temporal rules (`order_rules`, ranges, `delay_rules`, `allowed_inversions`, `swap_candidate` patterns) are proved jointly consistent by Z3.
- Zero personal identifiers (`id`, `name`, or other identifying columns) appear in any output file or chat message.

## Limitations and human review
- This skill flags and diagnoses date anomalies only; it intentionally does **not** swap, clear, parse-guess, or impute dates. A person must review `date_audit_report.md` and `date_heaping_detected.csv` and approve cleaning policies before any downstream cleaning skill modifies values.
- Ambiguous numeric dates (`DD/MM/YYYY` vs `MM/DD/YYYY` where both parts `<= 12`) are flagged as `FMT_*_AMBIGUOUS` rather than silently guessed; a reviewer must confirm the source locale convention.
- Statistical heaping detection flags days that spike sharply above their local neighbours; legitimate operational bursts (e.g. a mass campaign or catch-up clinic) can also spike and must be distinguished from batch-entry errors by a reviewer.
- A row classified `swap_consistent` satisfies all chronological rules when two dates are swapped, but a human reviewer should still confirm that swapping is the intended remediation rather than setting conflicting dates to missing.


## Assumptions Checklist
Record all date-audit assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `date_rules.json` / `date_audit_log.json` and verify:
- [ ] **Clinical exceptions vs impossibilities (`origin: Literature/External`)**: Plausible inversions (nosocomial `admission < onset`, pre-symptomatic `test < onset`, ongoing contact `last_contact > onset`) explicitly separated from chronological impossibilities (`handling: Sensitivity`).
- [ ] **Pathogen delay bounds vs truncation (`origin: Literature/External`)**: D09 plausibility bounds match the pathogen and are distinguished from D10 right-truncation (`handling: Sensitivity`).
- [ ] **Heaping vs operational bursts (`origin: Analyst choice`)**: Statistical date-heaping thresholds distinguish batch-entry artefacts from real outbreak or campaign surges (`handling: Bias-Analysis`).
- [ ] **Date locale convention (`origin: Data-dictated`)**: `DD/MM` vs `MM/DD` interpretation verified from unambiguous dates and data dictionary before flagging swaps (`handling: Sensitivity`).
