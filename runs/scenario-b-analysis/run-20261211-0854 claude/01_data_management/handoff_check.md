# Stage 1 handoff check: cleaned CSVs vs processed workbook

Compared: `05_clean_data/cleaned_<sheet>.csv` (dq-data-clean, Z3 PASS) against
`data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`. Every cleaned record was
expanded to its `source_excel_rows`, so each processed row (same Excel row as raw) is compared
with the cleaned value of the record it ended up in. Aggregate counts only; no names or ids.
Script: `scripts/handoff_check.py`. Detail: `handoff_column_map.csv` (column names),
`handoff_value_agreement.csv` (cell agreement per column), `logs/handoff_aggregates.json`,
`handoff_linelist_row_map.csv` (Excel row -> cleaned `record_uid`, `kept_row`).

## 1. Row counts

| Sheet | Processed rows | Cleaned records | Merged away | Processed rows covered |
|---|---:|---:|---:|---:|
| linelist | 52,957 | 51,681 | 1,276 | 52,957 |
| contacts | 6,354 | 6,354 | 0 | 6,354 |
| vaccinations | 1,080 | 1,080 | 0 | 1,080 |
| serosurvey | 542 | 542 | 0 | 542 |
| alerts | 1,740 | 1,740 | 0 | 1,740 |
| facilities | 30 | 30 | 0 | 30 |
| population | 120 | 120 | 0 | 120 |
| mobility | 900 | 900 | 0 | 900 |

**The processed workbook is not deduplicated** (52,957 line-list rows, 1,284 above the briefing's
51,673). The cleaned line list is deduplicated (51,681; +8 vs briefing, 0.015%).

## 2. Column-name differences (`handoff_column_map.csv`)

- Every date column is renamed `<col>__clean` (ISO `YYYY-MM-DD` text; processed stores Excel dates):
  linelist 8, contacts 3, vaccinations `date__clean`, serosurvey `date_sampled__clean`, alerts `date__clean`.
- PII columns stripped: `linelist.id`, `serosurvey.participant_id` (no replacement other than
  `record_uid` / `source_excel_rows`); names replaced by opaque run-local tokens:
  `case_name -> person_link_token`, `contacts.from -> from_person_link_token`,
  `contacts.to -> to_person_link_token`, `serosurvey.named_by -> named_by_person_link_token`,
  `serosurvey.contact_name -> contact_person_link_token` (one token space, exact normalised-name match).
- Added in every cleaned sheet: `record_uid`, `source_excel_rows`, `n_source_rows`.
- All other columns keep the raw = processed canonical names (raw and processed share column names).

## 3. Value agreement on key fields

Cell agreement (equal or both blank) is **100%** for every column of contacts, vaccinations,
serosurvey, alerts, facilities, population and mobility, and for linelist `case_type`,
`health_zone`, `ward`, `hospital`, `date_first_contact`, `date_last_contact`. Labels match the
processed coding (`f`/`m`, `recovered`/`died`, the three case classes, 30 ward names).

| Linelist column | Agreement | Cleaned blank / processed filled | Cleaned filled / processed blank | Different |
|---|---:|---:|---:|---:|
| sex | 99.996% | 0 | 1 | 1 |
| age | 99.996% | 0 | 2 | 0 |
| date_onset | 99.924% | 7 | 0 | 33 |
| date_reporting | 98.784% | 611 | 0 | 33 |
| date_test | 99.987% | 7 | 0 | 0 |
| date_admission | 99.998% | 0 | 0 | 1 |
| outcome | 99.998% | 0 | 1 | 0 |
| date_outcome | 99.979% | 2 | 2 | 7 |
| vaccination_status | 99.643% | 0 | 189 | 0 |
| date_vaccination | 99.943% | 0 | 30 | 0 |

"Cleaned filled / processed blank" cells are blanks recovered from a duplicate copy of the same
record during deduplication (processed keeps raw blanks by design).

**Classification and outcome counts**

| | Processed, all rows | Processed, kept rows only | Cleaned | Briefing |
|---|---:|---:|---:|---:|
| Confirmed case | 8,852 | 8,642 | 8,642 | 8,642 |
| Not a case | 42,133 | 41,108 | 41,109 | 41,103 |
| Suspected case | 1,972 | 1,930 | 1,930 | 1,928 |
| died (all classes) | 169 | 166 | 166 | – |
| deaths among confirmed + suspected | 122 | 120 | 120 | 122 |
| recovered | 41,574 | 40,581 | 40,581 | – |

(The one Not-a-case difference between the processed kept rows and cleaned is a blank-recovered
or merged record; the briefing's 122 deaths match the processed workbook *before* deduplication:
two of those deaths are duplicate copies, one an exact copy and one a copy under a misspelt name.)

**Date ranges** (processed vs cleaned): identical minima and maxima for every linelist date
(onset/reporting/test 2026-03-02 to 2026-04-28; admission/outcome 2026-03-03 to 2026-04-28;
first contact 2026-03-11 to 2026-04-26; last contact 2026-03-16 to 2026-04-28; vaccination
2026-03-24 to 2026-04-28). Non-blank counts are lower in cleaned because of deduplication and
cleared cells (e.g. reporting 48,728 vs 49,948).

**Ward names**: identical sets in every sheet (30 wards; serosurvey 29).

## 4. Where the processed workbook and the cleaned CSVs differ, and why

1. **Reporting-date heap 2026-04-16.** The processed workbook corrected ~608 reporting dates
   that a batch entry set to 2026-04-16. Our conservative rule could only identify the 604 that
   contradict onset or test order and cleared them (blank, never imputed); the rest of the
   heap-day rows are kept with a caveat. The processed workbook holds the true values.
2. **Onset/reporting and onset/outcome inversions.** 452 onset/reporting pairs were swapped
   (processed agrees for most); 33 onset and 33 reporting cells, and 7 outcome dates, differ from
   processed where the processed fix was not a swap (e.g. onset corrected alone).
3. **Deduplication.** Processed keeps all 52,957 rows; cleaned merges 1,276 duplicate copies.
4. **PII and linkage.** Cleaned CSVs have no ids or names; linkage uses exact-match tokens only.

## 5. Which downstream uses must fall back to the processed workbook

| Use | Source | Why |
|---|---|---|
| Any count of records/cases/deaths (epi curves, attack rates, CFR denominators) | **Cleaned** `cleaned_linelist.csv`, or processed filtered to `kept_row == TRUE` via `handoff_linelist_row_map.csv` | Processed is not deduplicated: +1,276 rows (+2.4%) would inflate every count |
| Reporting dates, onset-to-reporting delays, reporting-date curves, nowcasting | **Processed** `date_reporting` (on kept rows) | 604 heap-day reporting dates are blank in cleaned; processed has the corrected values |
| Onset-to-outcome / onset-to-admission delays | Processed (kept rows) preferred | 7-33 cells per column where processed has a better correction than a swap |
| Case-contact and contact-serosurvey linkage by name; anything needing record ids | **Processed** | Names and ids are stripped from cleaned; tokens are exact-match only (contacts naming case not found: 8.9%; serosurvey: 8.5%) |
| Ward/health-zone/sex/age/class/outcome/vaccination fields, and all non-linelist sheets | Either (100% or >99.6% agreement) | Same canonical labels; differences are blank recovery from duplicates |

Per the briefing, Domains 2-4 use the processed workbook; they must deduplicate it with
`handoff_linelist_row_map.csv` (keep `kept_row == TRUE`) before counting.
