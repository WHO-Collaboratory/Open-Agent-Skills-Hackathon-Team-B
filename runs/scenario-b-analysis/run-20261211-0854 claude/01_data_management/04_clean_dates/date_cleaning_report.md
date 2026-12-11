# Date Cleaning Report: `data-scenario-B/raw/outbreak_data_2026-04-29.xlsx`

Policy: **`clean_into_labeled_columns`** — cleaned dates written to labeled **`<col>__clean`** columns alongside unmodified **`<col>__raw`** columns; **raw workbook SHA-256 unchanged** (`648dac3f2b646f39`); **0 dates imputed**.

**Upstream prerequisites:** `dq-dimensions` (**PASS**, `runs/scenario-b-analysis/run-20261211-0854/01_data_management/02_quality`) and `dq-date-flags` (**PASS**, `runs/scenario-b-analysis/run-20261211-0854/01_data_management/03_dates`).

**Z3 check: PASS.** 129 rules hold (Z3 5.5.0): upstream prerequisites passed, raw immutability, zero imputation or invented dates, logical plan coherence, post-cleaning ISO/range/order validity, exact 1:1 change-log accounting, and zero personal data leakage. Checked: `date_cleaning_plan.json` (sha256 `ecaa7e83536e7e6f`); formalisation in `date_cleaning_plan.smt2`.

**1,547 cell changes logged across 5 sheets; 0 unresolved item(s) remaining.**

## Changes made and why (by rule)

| Rule ID | Action kind | Cells changed | Reason |
|---|---|---:|---|
| `CLN_STD_ISO` | `standardize_iso` | 0 | Write every unambiguous date (Excel date cells in contacts/vaccinations/serosurvey/alerts and linelist date_vaccination; ISO text elsewhere) as canonical ISO YYYY-MM-DD in <col>__clean so all sheets share one storage format. |
| `CLN_CLR_UNP` | `clear_unparseable` | 0 | Invalid calendar dates and placeholder tokens cannot be interpreted and are set to blank (none were found by dq-date-flags; declared so the rule is explicit). |
| `CLN_AMB_LOC` | `parse_ambiguous_locale` | 0 | No source locale is documented in the briefing, so ambiguous DD/MM vs MM/DD dates would not be guessed (none were found). |
| `CLN_CLR_RNG` | `clear_out_of_range` | 0 | Dates before the plausible floor (2026-03-01; vaccination before the 24 March 2026 campaign start) or after the data cut-off 2026-04-28 cannot be true and are cleared (none were found). |
| `CLN_HEAP_LL_REPORTING` | `clear_on_heap_conflict` | 604 | date_reporting on the detected heap day 2026-04-16 (1.52x the local median) that also falls before date_onset or after date_test (the briefing orders investigation before testing; all 595 such inversions in the line list sit on this one day) is most likely a batch-entry date overwriting the true reporting date; it is cleared rather than swapped. Non-conflicting rows on that day are kept with a caveat. |
| `CLN_SWAP_LL_ONSET_REPORTING` | `swap_columns` | 904 | date_onset after date_reporting where swapping the two satisfies every linelist order rule is the signature of transposed entry; swap only those rows (swap_consistent in dq-date-flags). |
| `CLN_SWAP_LL_ONSET_TEST` | `swap_columns` | 0 | date_onset after date_test where swapping satisfies every linelist order rule indicates transposed entry; swap only those rows. |
| `CLN_SWAP_LL_ONSET_ADMISSION` | `swap_columns` | 2 | date_onset after date_admission where swapping satisfies every linelist order rule indicates transposed entry; swap only those rows. |
| `CLN_SWAP_LL_ONSET_OUTCOME` | `swap_columns` | 14 | date_onset after date_outcome where swapping satisfies every linelist order rule indicates transposed entry; swap only those rows. |
| `CLN_RES_ORD_LL` | `resolve_remaining_order_conflict` | 23 | Any order conflict left after heap clearing and consistent swaps cannot be attributed to one date, so both conflicting dates are cleared to blank and no impossible chronology reaches downstream delay estimates. |
| `CLN_RES_ORD_CT` | `resolve_remaining_order_conflict` | 0 | Any first/last contact inversion (none found) is cleared rather than guessed. |

## Before vs after cleaning (chronological & range integrity)

| Sheet | Output file | Cleaned columns | Out-of-range (before -> after) | Order violations (before -> after) |
|---|---|---|---:|---:|
| `alerts` | `cleaned_dates_alerts.csv` | `date__clean` | 0 -> 0 | 0 -> 0 |
| `contacts` | `cleaned_dates_contacts.csv` | `date_first_contact__clean`, `date_last_contact__clean`, `date_vaccination__clean` | 0 -> 0 | 0 -> 0 |
| `linelist` | `cleaned_dates_linelist.csv` | `date_onset__clean`, `date_reporting__clean`, `date_test__clean`, `date_admission__clean`, `date_outcome__clean`, `date_first_contact__clean`, `date_last_contact__clean`, `date_vaccination__clean` | 0 -> 0 | 1,181 -> 0 |
| `serosurvey` | `cleaned_dates_serosurvey.csv` | `date_sampled__clean` | 0 -> 0 | 0 -> 0 |
| `vaccinations` | `cleaned_dates_vaccinations.csv` | `date__clean` | 0 -> 0 | 0 -> 0 |

## Order-rule detail (before vs after)

### Sheet `contacts`

| Order rule | Violations before | Violations after |
|---|---:|---:|
| `ORD_CT_FIRST_CONTACT_LAST_CONTACT` | 0 | 0 |

### Sheet `linelist`

| Order rule | Violations before | Violations after |
|---|---:|---:|
| `ORD_LL_ONSET_REPORTING` | 468 | 0 |
| `ORD_LL_ONSET_TEST` | 7 | 0 |
| `ORD_LL_REPORTING_TEST` | 595 | 0 |
| `ORD_LL_ONSET_ADMISSION` | 15 | 0 |
| `ORD_LL_ONSET_OUTCOME` | 96 | 0 |
| `ORD_LL_ADMISSION_OUTCOME` | 0 | 0 |
| `ORD_LL_FIRST_CONTACT_LAST_CONTACT` | 0 | 0 |
| `ORD_LL_FIRST_CONTACT_ONSET` | 0 | 0 |

## Row-level `clean_status` breakdown

### Sheet `alerts` (1,740 rows)

| `clean_status` | Rows | Share |
|---|---:|---:|
| `clean_unchanged` | 1,740 | 100.00% |

### Sheet `contacts` (6,354 rows)

| `clean_status` | Rows | Share |
|---|---:|---:|
| `clean_unchanged` | 6,354 | 100.00% |

### Sheet `linelist` (52,957 rows)

| `clean_status` | Rows | Share |
|---|---:|---:|
| `clean_unchanged` | 50,846 | 96.01% |
| `cleaned_with_caveat` | 1,060 | 2.00% |
| `cleaned_valid` | 1,051 | 1.98% |

### Sheet `serosurvey` (542 rows)

| `clean_status` | Rows | Share |
|---|---:|---:|
| `clean_unchanged` | 542 | 100.00% |

### Sheet `vaccinations` (1,080 rows)

| `clean_status` | Rows | Share |
|---|---:|---:|
| `clean_unchanged` | 1,080 | 100.00% |

## Sample documented cell changes (PII-free, by Excel row)

| Sheet | Excel row | Column | Old raw | New clean | Action | Rule ID | Trigger |
|---|---:|---|---|---|---|---|---|
| `linelist` | 53 | `date_onset` | `2026-03-30` | `2026-03-20` | `swap_columns` | `CLN_SWAP_LL_ONSET_REPORTING` | `SWAP:date_onset>date_reporting` |
| `linelist` | 53 | `date_reporting` | `2026-03-20` | `2026-03-30` | `swap_columns` | `CLN_SWAP_LL_ONSET_REPORTING` | `SWAP:date_onset>date_reporting` |
| `linelist` | 88 | `date_onset` | `2026-03-26` | `2026-03-24` | `swap_columns` | `CLN_SWAP_LL_ONSET_REPORTING` | `SWAP:date_onset>date_reporting` |
| `linelist` | 88 | `date_reporting` | `2026-03-24` | `2026-03-26` | `swap_columns` | `CLN_SWAP_LL_ONSET_REPORTING` | `SWAP:date_onset>date_reporting` |
| `linelist` | 107 | `date_reporting` | `2026-04-16` | `(blank)` | `clear_heap_conflict` | `CLN_HEAP_LL_REPORTING` | `HEP_LL_REPORTING;ORD_LL_REPORTING_TEST` |
| `linelist` | 146 | `date_onset` | `2026-04-01` | `2026-03-27` | `swap_columns` | `CLN_SWAP_LL_ONSET_REPORTING` | `SWAP:date_onset>date_reporting` |
| `linelist` | 234 | `date_reporting` | `2026-04-16` | `(blank)` | `clear_heap_conflict` | `CLN_HEAP_LL_REPORTING` | `HEP_LL_REPORTING;ORD_LL_REPORTING_TEST` |
| `linelist` | 296 | `date_reporting` | `2026-04-16` | `(blank)` | `clear_heap_conflict` | `CLN_HEAP_LL_REPORTING` | `HEP_LL_REPORTING;ORD_LL_REPORTING_TEST` |
| `linelist` | 353 | `date_reporting` | `2026-04-16` | `(blank)` | `clear_heap_conflict` | `CLN_HEAP_LL_REPORTING` | `HEP_LL_REPORTING;ORD_LL_REPORTING_TEST` |
| `linelist` | 385 | `date_reporting` | `2026-04-16` | `(blank)` | `clear_heap_conflict` | `CLN_HEAP_LL_REPORTING` | `HEP_LL_REPORTING;ORD_LL_REPORTING_TEST` |
| `linelist` | 992 | `date_onset` | `2026-04-16` | `(blank)` | `clear_order_conflict` | `CLN_RES_ORD_LL` | `ORD_LL_ONSET_REPORTING;ORD_LL_ONSET_TEST` |
| `linelist` | 992 | `date_reporting` | `2026-04-07` | `(blank)` | `clear_order_conflict` | `CLN_RES_ORD_LL` | `ORD_LL_ONSET_REPORTING;ORD_LL_ONSET_TEST` |
| `linelist` | 992 | `date_test` | `2026-04-09` | `(blank)` | `clear_order_conflict` | `CLN_RES_ORD_LL` | `ORD_LL_ONSET_REPORTING;ORD_LL_ONSET_TEST` |
| `linelist` | 1245 | `date_onset` | `2026-04-16` | `(blank)` | `clear_order_conflict` | `CLN_RES_ORD_LL` | `ORD_LL_ONSET_REPORTING;ORD_LL_ONSET_TEST` |
| `linelist` | 1245 | `date_reporting` | `2026-04-09` | `(blank)` | `clear_order_conflict` | `CLN_RES_ORD_LL` | `ORD_LL_ONSET_REPORTING;ORD_LL_ONSET_TEST` |

## Issues intentionally left unchanged

| Sheet | Columns | Issue | Reason |
|---|---|---|---|
| `linelist` | `date_onset`, `date_reporting`, `date_test`, `date_admission`, `date_outcome`, `date_first_contact`, `date_last_contact`, `date_vaccination` | Missing values (blanks) | Missing dates are never imputed; some may be recovered from duplicate copies of the same record in dq-data-clean; downstream analyses report completeness on <col>__clean. |
| `linelist` | `date_reporting` | Non-conflicting rows on heap day 2026-04-16 (on_heap_day_unverified) | The spike may be a genuine catch-up of reporting; rows whose chronology holds are kept and caveated; sensitivity analyses may exclude that reporting day. |
| `linelist` | `date_onset`, `date_reporting`, `date_test` | Long delays (DLY_* flags) and right-truncation near the cut-off | Long delays are possible and right-truncation is a property of the extract, not of single cells; handled by nowcasting downstream. |
| `linelist` | `outcome`, `date_outcome`, `hospital`, `date_admission` | Paired field missing (DEP_* flags) | A missing partner value cannot be inferred; left blank and reported. |
| `contacts` | `date_last_contact` | Blank last contact (459 rows) | Likely ongoing exposure or not yet recorded; never imputed. |

