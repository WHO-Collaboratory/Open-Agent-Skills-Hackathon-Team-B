# Stage 1 (Data Management) summary — Scenario B, Kirmi City A(H5N12)

Input: `data-scenario-B/raw/outbreak_data_2026-04-29.xlsx` (+ raw `areas.geojson`, `health_zones.geojson`),
briefing `README.md`. Raw files unchanged (SHA-256 verified by each skill). No PII in any output
(scan in `logs/07_assemble_logs.log`: no names or ids found).

## Z3 results

| Skill | Output | Result | Runs |
|---|---|---|---|
| picot-aims | `01_aims/` | PASS, 442 rules (12 aims, 25 requirements) | 1 |
| dq-dimensions | `02_quality/` | PASS, 2,551 rules (246 checks -> 315 findings, 72 present) | 3 (run 1 FAIL: custom functions not detected due to spacing, and count-in-example collided with an id; run 2 PASS; run 3 PASS after adding reporting<=test order) |
| dq-date-flags | `03_dates/` | PASS, 636 rules | 3 (run 1 crashed on a duplicate rule id; run 2 PASS; run 3 PASS with new order rule) |
| dq-date-clean | `04_clean_dates/` | PASS, 129 rules | 2 (both PASS; rerun after the new order rule) |
| dq-data-clean | `05_clean_data/` | PASS, 248 rules | 3 (run 1 FAIL: 4 exported duplicate pairs left (same name, mistyped id); fixed by an extra dedup stage; runs 2-3 PASS) |

## Record counts after deduplication vs briefing

| | Raw rows | Cleaned | Briefing | Diff |
|---|---:|---:|---:|---:|
| Records | 52,957 | 51,681 | 51,673 | +8 (0.015%) |
| Confirmed | 8,852 | 8,642 | 8,642 | 0 |
| Not a case | 42,133 | 41,109 | 41,103 | +6 |
| Suspected | 1,972 | 1,930 | 1,928 | +2 |
| Deaths, confirmed+suspected | 122 | 120 | 122 | -2 (2 duplicate death copies; briefing counts them) |

## Top data problems (dq-dimensions, raw)

| Rule | Count | % |
|---|---:|---:|
| D02 sex written 20 ways (C012) | 37,791 | 71.4 |
| D11/D06 duplicate records: +1,284 rows vs briefing (C236); exact copies 407, shared ids 996 rows, near-dup candidates 1,218 rows | 1,284 | 2.5 |
| D02 age with unit words ('10 ans', '12 yrs', '4y') (C025) | 1,507 | 2.9 |
| D02 case_type variants ('conf', 'discarded', 'negative', 'susp'...) (C011) | 1,417 | 2.7 |
| D07/D09 reporting-date batch heap 2026-04-16: reporting after test (C173) 595, onset after reporting (C171) 468 | 1,063 | 2.0 |

Also: outcome variants 1,181 (2.2%), id format noise 1,195 (2.3%), ward variants/typos 761 (1.4%).

## Main cleaning actions (`cleaning_changelog.csv`, 46,707 rows)

- Dates: ISO in `<col>__clean`; 604 heap-day reporting dates cleared; 460 inverted pairs swapped; 23 cells cleared for residual conflicts; 0 imputed.
- Categories: 39,935 mappings (case_type, sex -> f/m, outcome -> recovered/died); 562 ward fixes; 1,507 ages extracted; 991 trims; 889 ids normalised in memory.
- Dedup: 1,276 copies merged in 10 non-conflicting stages; 17 conflicting id pairs kept apart.
- PII stripped; names replaced by exact-match link tokens.

## Unresolved / needs confirmation (`unresolved_issues.md`)

Agent decisions: discarded/negative -> Not a case; discharged/alive -> recovered; Bakro/Taabr ward typos; heap clearing limited to conflicting rows; fuzzy/composite merge rules. Unresolved: 17 id collisions, +8 residual records, deaths -2, ~1,040 kept heap-day reporting dates, name linkage gaps (8.9%/8.5%), blanks not imputed.

## Handoff (`handoff_check.md`, `handoff_column_map.csv`)

Processed workbook = 52,957 rows (not deduplicated). Cleaned dates renamed `<col>__clean`; ids/names stripped (tokens). Agreement 100% on all non-linelist sheets and on class, ward, zone, hospital; >=99.6% on other linelist fields except `date_reporting` (98.8%: 611 cells blank in cleaned that processed corrected). Use processed for reporting dates/delays and name/id linkage; deduplicate processed with `handoff_linelist_row_map.csv` before any count.

## Files

- `01_aims/`: aims.json, aims.smt2, z3_report.json, formalized_aim.md
- `02_quality/`: overview.md, dq_checks.json, dq_custom.R, dq_findings.csv, dq_checks.smt2, dq_z3_report.json, dq_profile.md
- `03_dates/`: date_overview.md, date_rules.json, date_flags_<sheet>.csv (5), date_flag_summary.csv, date_heaping_detected.csv, date_audit_log.json, date_rules.smt2, date_z3_report.json, date_audit_report.md
- `04_clean_dates/`: date_cleaning_plan.json, cleaned_dates_<sheet>.csv (5), date_change_log.csv, date_unresolved_log.csv, date_cleaning_manifest.json, date_cleaning_plan.smt2, date_clean_z3_report.json, date_cleaning_report.md
- `05_clean_data/`: data_cleaning_plan.json, cleaned_<sheet>.csv (8), data_change_log.csv, dedup_merge_log.csv, data_unresolved_log.csv, data_cleaning_manifest.json, data_cleaning_plan.smt2, data_clean_z3_report.json, data_cleaning_report.md
- Top level: cleaning_changelog.csv, unresolved_issues.md, handoff_check.md, handoff_column_map.csv, handoff_value_agreement.csv, handoff_linelist_row_map.csv, STAGE1_SUMMARY.md
- `scripts/`: make_dq_checks.py, make_date_rules.py, make_data_cleaning_plan.py, handoff_check.py, assemble_logs.py
- `logs/`: every skill run and Z3 check log, handoff_aggregates.json
