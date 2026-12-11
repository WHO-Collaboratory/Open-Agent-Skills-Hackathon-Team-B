# Full Data Cleaning Report: `data-scenario-B/raw/outbreak_data_2026-04-29.xlsx`

Policy: **`clean_into_new_files_only`** — raw workbook **SHA-256 unchanged** (`648dac3f2b646f39`); **0 values imputed**; **all personal identifiers stripped** from exported tables.

**Upstream prerequisites:** `dq-dimensions` (**PASS**, `runs/scenario-b-analysis/run-20261211-0854/01_data_management/02_quality`) and `dq-date-clean` (**PASS**, `runs/scenario-b-analysis/run-20261211-0854/01_data_management/04_clean_dates`).

**Z3 check: PASS.** 248 rules hold (Z3 5.5.0): upstream prerequisites passed, raw immutability, plan coherence, exact row conservation and disjoint Excel-row partitioning, post-cleaning date/category/numeric/uniqueness validity, audit-log accounting, and zero personal data leakage. Checked: `data_cleaning_plan.json` (sha256 `96d53a8a8d4ab3da`); formalisation in `data_cleaning_plan.smt2`.

**43,884 cell changes logged, 1,276 duplicate rows merged, 17 unresolved item(s) flagged.**

## Cleaned sheets & row conservation

| Sheet | Output file | Rows before | Rows after | Duplicates merged | Blanks recovered by dedup | Identifying columns stripped |
|---|---|---:|---:|---:|---:|---|
| `linelist` | `cleaned_linelist.csv` | 52,957 | 51,681 | 1,276 | 107 | `case_name`, `id` |
| `contacts` | `cleaned_contacts.csv` | 6,354 | 6,354 | 0 | 0 | `from`, `to` |
| `vaccinations` | `cleaned_vaccinations.csv` | 1,080 | 1,080 | 0 | 0 | *(none)* |
| `serosurvey` | `cleaned_serosurvey.csv` | 542 | 542 | 0 | 0 | `contact_name`, `named_by`, `participant_id` |
| `alerts` | `cleaned_alerts.csv` | 1,740 | 1,740 | 0 | 0 | *(none)* |
| `facilities` | `cleaned_facilities.csv` | 30 | 30 | 0 | 0 | *(none)* |
| `population` | `cleaned_population.csv` | 120 | 120 | 0 | 0 | *(none)* |
| `mobility` | `cleaned_mobility.csv` | 900 | 900 | 0 | 0 | *(none)* |

## Changes made and why (by rule)

| Rule ID | Action kind | Cells changed | Reason |
|---|---|---:|---|
| `CLN_MERGE_DATES` | `merge_clean_dates` | 0 | Adopt the Z3-verified <col>__clean dates from dq-date-clean (ISO; 452+7+1 consistent date swaps; 604 batch-entry reporting dates on heap day 2026-04-16 cleared; 23 cells cleared for residual order conflicts) before any deduplication, so duplicate copies are compared on corrected dates. |
| `CLN_TRIM_ALL` | `trim_whitespace` | 991 | Leading/trailing and doubled spaces (D02 findings C010, C018-C023, C028, C046) are entry noise and block exact matching of labels and duplicates. |
| `CLN_PH_CONTACT_STATUS` | `normalize_placeholders` | 0 | Generic missing-value tokens become blank. 'unknown' in contacts.status is a documented category in the data dictionary and is deliberately NOT listed as a placeholder. |
| `CLN_MAP_CASE_TYPE` | `map_categories` | 1,417 | Case, abbreviation and synonym variants of the three classifications in the data dictionary (D02 C011). 'negative' = tested negative = Not a case by the briefing definition; 'discarded' mapped to Not a case (agent decision, needs human confirmation). |
| `CLN_MAP_SEX_LINELIST` | `map_categories` | 37,529 | Sex written 20 ways in the line list (F/f/female/Woman/Feminin/f., M/m/male/Man/Masculin/m.; D02 C012); mapped to the f/m coding already used in the contacts and serosurvey sheets so all sheets share one coding. |
| `CLN_MAP_SEX_CONTACTS` | `map_categories` | 0 | Sex written 20 ways in the line list (F/f/female/Woman/Feminin/f., M/m/male/Man/Masculin/m.; D02 C012); mapped to the f/m coding already used in the contacts and serosurvey sheets so all sheets share one coding. |
| `CLN_MAP_SEX_SEROSURVEY` | `map_categories` | 0 | Sex written 20 ways in the line list (F/f/female/Woman/Feminin/f., M/m/male/Man/Masculin/m.; D02 C012); mapped to the f/m coding already used in the contacts and serosurvey sheets so all sheets share one coding. |
| `CLN_MAP_OUTCOME` | `map_categories` | 989 | The dictionary defines outcome as death or recovery. Case/abbreviation variants mapped; 'discharged' and 'alive' mapped to recovered (agent decision, needs human confirmation); 'dead'/'Deceased' to died. |
| `CLN_MAP_VACC` | `map_categories` | 0 | Enforce the two dictionary labels (already clean; declared so post-cleaning validity is proved). |
| `CLN_MAP_CONTACTS_STATUS` | `map_categories` | 0 | Enforce the labels the data dictionary allows (already clean; declared so post-cleaning validity is proved). |
| `CLN_MAP_SEROSURVEY_RESULT` | `map_categories` | 0 | Enforce the labels the data dictionary allows (already clean; declared so post-cleaning validity is proved). |
| `CLN_MAP_FACILITIES_TYPE` | `map_categories` | 0 | Enforce the labels the data dictionary allows (already clean; declared so post-cleaning validity is proved). |
| `CLN_MAP_POPULATION_AGE_GROUP` | `map_categories` | 0 | Enforce the labels the data dictionary allows (already clean; declared so post-cleaning validity is proved). |
| `CLN_WARD_LINELIST_WARD` | `fix_typos_to_allowed` | 562 | Wards must be one of the 30 wards in areas.geojson. Case/space variants (BARKO, barko, Tabar ) are normalised to the reference spelling; letter-swap typos Bakro->Barko and Taabr->Tabar (D03 C091; the only ward within edit distance 2 and consistent with the recorded health zone) are corrected (agent decision, needs human confirmation). |
| `CLN_WARD_CONTACTS_WARD` | `fix_typos_to_allowed` | 0 | Wards must be one of the 30 wards in areas.geojson. Case/space variants (BARKO, barko, Tabar ) are normalised to the reference spelling; letter-swap typos Bakro->Barko and Taabr->Tabar (D03 C091; the only ward within edit distance 2 and consistent with the recorded health zone) are corrected (agent decision, needs human confirmation). |
| `CLN_WARD_VACCINATIONS_WARD` | `fix_typos_to_allowed` | 0 | Wards must be one of the 30 wards in areas.geojson. Case/space variants (BARKO, barko, Tabar ) are normalised to the reference spelling; letter-swap typos Bakro->Barko and Taabr->Tabar (D03 C091; the only ward within edit distance 2 and consistent with the recorded health zone) are corrected (agent decision, needs human confirmation). |
| `CLN_WARD_SEROSURVEY_WARD` | `fix_typos_to_allowed` | 0 | Wards must be one of the 30 wards in areas.geojson. Case/space variants (BARKO, barko, Tabar ) are normalised to the reference spelling; letter-swap typos Bakro->Barko and Taabr->Tabar (D03 C091; the only ward within edit distance 2 and consistent with the recorded health zone) are corrected (agent decision, needs human confirmation). |
| `CLN_WARD_ALERTS_WARD` | `fix_typos_to_allowed` | 0 | Wards must be one of the 30 wards in areas.geojson. Case/space variants (BARKO, barko, Tabar ) are normalised to the reference spelling; letter-swap typos Bakro->Barko and Taabr->Tabar (D03 C091; the only ward within edit distance 2 and consistent with the recorded health zone) are corrected (agent decision, needs human confirmation). |
| `CLN_WARD_FACILITIES_WARD` | `fix_typos_to_allowed` | 0 | Wards must be one of the 30 wards in areas.geojson. Case/space variants (BARKO, barko, Tabar ) are normalised to the reference spelling; letter-swap typos Bakro->Barko and Taabr->Tabar (D03 C091; the only ward within edit distance 2 and consistent with the recorded health zone) are corrected (agent decision, needs human confirmation). |
| `CLN_WARD_POPULATION_WARD` | `fix_typos_to_allowed` | 0 | Wards must be one of the 30 wards in areas.geojson. Case/space variants (BARKO, barko, Tabar ) are normalised to the reference spelling; letter-swap typos Bakro->Barko and Taabr->Tabar (D03 C091; the only ward within edit distance 2 and consistent with the recorded health zone) are corrected (agent decision, needs human confirmation). |
| `CLN_WARD_MOBILITY_ORIGIN` | `fix_typos_to_allowed` | 0 | Wards must be one of the 30 wards in areas.geojson. Case/space variants (BARKO, barko, Tabar ) are normalised to the reference spelling; letter-swap typos Bakro->Barko and Taabr->Tabar (D03 C091; the only ward within edit distance 2 and consistent with the recorded health zone) are corrected (agent decision, needs human confirmation). |
| `CLN_WARD_MOBILITY_DESTINATION` | `fix_typos_to_allowed` | 0 | Wards must be one of the 30 wards in areas.geojson. Case/space variants (BARKO, barko, Tabar ) are normalised to the reference spelling; letter-swap typos Bakro->Barko and Taabr->Tabar (D03 C091; the only ward within edit distance 2 and consistent with the recorded health zone) are corrected (agent decision, needs human confirmation). |
| `CLN_HZ_LINELIST` | `fix_typos_to_allowed` | 0 | Health zone must be one of the 5 zones of health_zones.geojson (already clean; declared so it is enforced). |
| `CLN_HZ_CONTACTS` | `fix_typos_to_allowed` | 0 | Health zone must be one of the 5 zones of health_zones.geojson (already clean; declared so it is enforced). |
| `CLN_HZ_VACCINATIONS` | `fix_typos_to_allowed` | 0 | Health zone must be one of the 5 zones of health_zones.geojson (already clean; declared so it is enforced). |
| `CLN_HZ_SEROSURVEY` | `fix_typos_to_allowed` | 0 | Health zone must be one of the 5 zones of health_zones.geojson (already clean; declared so it is enforced). |
| `CLN_HZ_ALERTS` | `fix_typos_to_allowed` | 0 | Health zone must be one of the 5 zones of health_zones.geojson (already clean; declared so it is enforced). |
| `CLN_HOSPITAL` | `fix_typos_to_allowed` | 0 | Hospital must be one listed in the facilities sheet (already clean; declared so it is enforced). |
| `CLN_AGE_LINELIST` | `extract_numeric` | 1,507 | Ages carry unit words in French/English ('10 ans', '12 yrs', '4y', '16 years'; D02 C025, 1,507 rows); the number is kept, unit dropped, range 0-110 checked. Invalid values are kept and logged, not cleared. |
| `CLN_AGE_CONTACTS` | `extract_numeric` | 0 | Ages carry unit words in French/English ('10 ans', '12 yrs', '4y', '16 years'; D02 C025, 1,507 rows); the number is kept, unit dropped, range 0-110 checked. Invalid values are kept and logged, not cleared. |
| `CLN_AGE_SEROSURVEY` | `extract_numeric` | 0 | Ages carry unit words in French/English ('10 ans', '12 yrs', '4y', '16 years'; D02 C025, 1,507 rows); the number is kept, unit dropped, range 0-110 checked. Invalid values are kept and logged, not cleared. |
| `CLN_NUM_VACCINATIONS_DOSES` | `extract_numeric` | 0 | Counts must be non-negative integers (already clean; declared so it is enforced). |
| `CLN_NUM_ALERTS_ALERTS` | `extract_numeric` | 0 | Counts must be non-negative integers (already clean; declared so it is enforced). |
| `CLN_NUM_ALERTS_INVESTIGATED` | `extract_numeric` | 0 | Counts must be non-negative integers (already clean; declared so it is enforced). |
| `CLN_NUM_ALERTS_VALIDATED` | `extract_numeric` | 0 | Counts must be non-negative integers (already clean; declared so it is enforced). |
| `CLN_NUM_FACILITIES_BEDS` | `extract_numeric` | 0 | Counts must be non-negative integers (already clean; declared so it is enforced). |
| `CLN_NUM_POPULATION_POPULATION` | `extract_numeric` | 0 | Counts must be non-negative integers (already clean; declared so it is enforced). |
| `CLN_NUM_MOBILITY_SHARE` | `extract_numeric` | 0 | Shares must lie in [0, 1] (already clean; declared so it is enforced). |
| `CLN_NORM_ID` | `normalize_id_in_memory` | 889 | Alert ids carry an 'ID-' prefix, a '.0' suffix, leading zeros or trailing spaces (D02 C009, 1,195 rows); normalised in memory only, so copies of one alert share a key for deduplication. Ids are never exported. |
| `CLN_PAIR_LINELIST` | `validate_pair_lookup` | 0 | After ward correction every ward must lie in its recorded health zone (areas.geojson); mismatches are logged, not changed. |
| `CLN_PAIR_CONTACTS` | `validate_pair_lookup` | 0 | After ward correction every ward must lie in its recorded health zone (areas.geojson); mismatches are logged, not changed. |
| `CLN_PAIR_VACCINATIONS` | `validate_pair_lookup` | 0 | After ward correction every ward must lie in its recorded health zone (areas.geojson); mismatches are logged, not changed. |
| `CLN_PAIR_SEROSURVEY` | `validate_pair_lookup` | 0 | After ward correction every ward must lie in its recorded health zone (areas.geojson); mismatches are logged, not changed. |
| `CLN_PAIR_ALERTS` | `validate_pair_lookup` | 0 | After ward correction every ward must lie in its recorded health zone (areas.geojson); mismatches are logged, not changed. |
| `CLN_DEDUP_LINELIST` | `deduplicate_staged` | 0 (1,276 merges) | The line list has ~1,284 more rows than the briefing's 51,673 records (D11 C236): exact copies (407), copies under a re-formatted id, and copies with a misspelt or blank name/id, and copies re-entered under a mistyped id (same name and ward, ids within 3 edits) or with both id and name blank (composite keys on ward, class and three dates). Copies are merged only when every field both copies fill agrees (require_non_conflicting) and at least 8 (composite stage: 10) fields are shared; blanks are filled only from the other copy of the same record. Pairs that share an id but disagree are kept apart and logged. |

## Staged deduplication breakdown (`dedup_merge_log.csv`)

| Stage ID | Rows merged | Blanks recovered |
|---|---:|---:|
| `S0_EXACT` | 437 | 0 |
| `S1_ID` | 79 | 40 |
| `S2_NAME_WARD` | 37 | 5 |
| `S2B_FUZZY_NAME` | 645 | 52 |
| `S2E_NAME_WARD_ID_TYPO` | 5 | 0 |
| `S2C_FUZZY_NAME_REPORTING` | 37 | 3 |
| `S2D_FUZZY_NAME_TEST` | 2 | 0 |
| `S3_COMPOSITE` | 26 | 1 |
| `S3B_COMPOSITE_DATES` | 1 | 2 |
| `S3C_COMPOSITE_NO_NAME_ID` | 7 | 4 |

## Reconciliation against briefing validation targets (D11)

| Target ID | Label | Observed (cleaned) | Expected (briefing) | Difference | Abs % diff |
|---|---|---:|---:|---:|---:|
| `TGT_RECORDS` | Deduplicated line-list records vs briefing 51,673 | 51,681 | 51,673 | +8 | 0.015% |
| `TGT_CONFIRMED` | Confirmed vs briefing 8,642 | 8,642 | 8,642 | 0 | 0.0% |
| `TGT_NOT_A_CASE` | Not a case vs briefing 41,103 | 41,109 | 41,103 | +6 | 0.015% |
| `TGT_SUSPECTED` | Suspected vs briefing 1,928 | 1,930 | 1,928 | +2 | 0.104% |
| `TGT_DEATHS` | Deaths among alerts not ruled out vs briefing 122 | 120 | 122 | -2 | 1.639% |
| `TGT_POPULATION` | Census population vs briefing 858,000 | 857,900 | 858,000 | -100 | 0.012% |

## Remaining unresolved items (`data_unresolved_log.csv`)

| Sheet | Issue class | Items | Sample Excel rows |
|---|---|---:|---|
| `linelist` | `conflicting_duplicate_key` | 17 | 26466, 42302, 7990, 30838, 52696, 21347, 21994, 39835, 39864, 52345 |

## Issues intentionally left unchanged

| Sheet | Columns | Issue | Reason |
|---|---|---|---|
| `linelist` | `sex`, `age`, `date_onset`, `date_reporting`, `outcome`, `vaccination_status` | Random missingness (D04) | Blanks are never imputed except where recovered by merging verified duplicate copies of the same record. |
| `linelist` | `id` | Ids shared by records that disagree on other fields (conflicting duplicate keys) | Could be two people under one id or one person with an entry error; never force-merged, logged in data_unresolved_log.csv for review. |
| `linelist` | `outcome`, `date_outcome`, `hospital`, `date_admission` | Paired field missing (D05 C141-C143) | A partner value cannot be inferred from the record; left blank and reported. |
| `contacts` | `from` | Naming case not found among line-list names (D08 C205, 8.9%) and serosurvey named_by (C206, 8.5%) | Name-based linkage fails where the line-list copy of the name is blank or misspelt; links are not guessed. Tokens are exact (normalised) matches only. |
| `alerts` | `validated` | Sum of validated alerts (64,182) exceeds line-list records (D08 C208) | Alerts are counted by date of alert, including validation after the extract and alerts later found to be duplicates; an aggregate reporting-lag difference, not a cell error. |
| `population` | `population` | Census total 857,900 vs briefing 858,000 (D11 C243) | The census sheet matches areas.geojson (857,900) exactly; the briefing figure is rounded. No change. |
| `linelist` | `date_reporting` | Reporting heap day 2026-04-16 (non-conflicting rows) | Kept with a caveat by dq-date-clean; may be a genuine catch-up. |
| `vaccinations` | `doses` | Outlying daily dose counts (D09 C212) and 192 zero-dose ward-days | Plausible under supply-limited reactive vaccination; not errors. |
| `facilities` | `beds` | One hospital with 242 beds (D09 C217) | The referral hospital; plausible. |

