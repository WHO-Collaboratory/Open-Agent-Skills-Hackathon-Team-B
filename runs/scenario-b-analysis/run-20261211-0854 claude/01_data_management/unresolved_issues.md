# Unresolved issues and agent decisions (Stage 1, Scenario B)

Sources: `05_clean_data/data_unresolved_log.csv` (17 rows), `04_clean_dates/date_unresolved_log.csv`
(0 rows), the `not_cleaned` sections of both cleaning plans, `02_quality/dq_profile.md` questions,
and `handoff_check.md`. Rows are referred to by Excel row only.

## A. Agent decisions — needs human confirmation

| # | Decision | Scope | Basis |
|---|---|---|---|
| 1 | `discarded` mapped to **Not a case** | 234 rows | Usual surveillance meaning of ruled out; dq_profile question on C011 |
| 2 | `negative` mapped to **Not a case** | 235 rows | Briefing: tested negative = Not a case |
| 3 | `discharged` and `alive` mapped to **recovered** | 386 + 183 rows | Dictionary: outcome is death or recovery (two outcomes) |
| 4 | Ward typos `Bakro` -> Barko, `Taabr` -> Tabar | 104 + 87 rows | Only ward within edit distance 2; recorded health zone agrees |
| 5 | Sex coded `f`/`m` (from F/female/Woman/Feminin/f., M/male/Man/Masculin/m.) | 20 spellings in the line list (71% of rows not in the reference spelling) | Coding already used in contacts and serosurvey sheets |
| 6 | Reporting dates on heap day 2026-04-16 cleared only where they contradict onset or test order (604); the other ~1,040 rows on that day kept with a caveat | linelist `date_reporting` | dq-date-clean conservative default (`conflict_only`); processed workbook shows ~608 of that day's dates were wrong |
| 7 | New order rule `date_reporting <= date_test` (investigation before testing) | linelist | Briefing: investigated alerts are validated, then tested. All 595 violations sat on the heap day |
| 8 | 460 date inversions resolved by swap (452 onset/reporting, 7 onset/outcome, 1 onset/admission) where swapping satisfies every order rule; 23 cells in residual conflicts cleared | linelist dates | dq-date-clean `swap_consistent`; processed differs on ~33 onset/reporting and 7 outcome cells |
| 9 | Near-duplicate merges (1,276 copies merged): exact rows 437; same normalised id 79; same name+ward 37; similar name (≤2 edits, sim ≥0.85) in same ward and onset/reporting/test date 684; same name+ward with id ≤3 edits 5; composite keys (ward, sex, age, three dates, class) for copies without name and id 34. Merged only when no field both copies fill disagrees | linelist | dq-data-clean staged rules; result 51,681 vs briefing 51,673 |
| 10 | `unknown` in contacts.status kept as a category, not a placeholder | 167 rows | Data dictionary lists it as a status |
| 11 | Plausible date floor 2026-03-01 (not 6 March) | all sheets | Alerts start 2026-03-02; pre-outbreak onsets (3,101 rows) are all Not a case |

## B. Unresolved (left as is, logged)

| Issue | Count | Where logged | Why unresolved |
|---|---:|---|---|
| Ids shared by records that disagree on 5-9 other fields and have different names (likely id collisions, different people) | 17 pairs | `data_unresolved_log.csv` (`conflicting_duplicate_key`) | Never force-merged |
| Residual surplus over briefing after dedup: records +8 (Not a case +6, Suspected +2; Confirmed exact) | 8 | `data_cleaning_manifest.json` reconciliation | Remaining copies conflict on a field or share too few fields to merge safely |
| Deaths among confirmed+suspected 120 vs briefing 122 | -2 | reconciliation | The 2 were duplicate copies of deaths (the briefing figure counts them); processed workbook also gives 120 after dedup |
| Reporting heap day 2026-04-16: non-conflicting rows kept | ~1,040 rows, ~4 still wrong per processed | `date_cleaning_report.md` caveats | Cannot be identified from raw data alone |
| Blank cells (never imputed): age 5.5%, sex 5.7%, onset 5.3% (+7 cleared), reporting 5.7% (+604 cleared), test 3.7%, outcome 21% (pending), vaccination_status 8.1% | see `dq_findings.csv` C133 | not_cleaned | Missing values are reported, not imputed |
| Outcome without date (2,241) / date without outcome (2,262); hospital without admission date (129) | | dq_findings C141-C143 | Partner value cannot be inferred |
| Contacts' naming case not found among line-list names: 8.9% (contacts), 8.5% (serosurvey) | 567 / 46 rows | dq_findings C205-C206 | Name typos or blank line-list names; links not guessed |
| Sum of validated alerts 64,182 vs 51,673 line-list records | +12,509 | dq_findings C208 | Alerts counted by date of alert incl. later validation; aggregate lag, not a cell error |
| Census population 857,900 vs briefing 858,000 | -100 | dq_findings C243 | Census = areas.geojson exactly; briefing figure rounded |
| Outliers kept: vaccination doses (11 ward-days), alert counts, referral hospital 242 beds | | dq_findings D09 | Plausible values |

## C. Open questions for a human

1. Confirm decisions A1-A4 (category and ward mappings).
2. Should the whole 2026-04-16 reporting day be excluded in delay/nowcast sensitivity analyses?
3. Are the 17 conflicting id pairs different people (current treatment) or entry errors?
4. Confirm the near-duplicate merge rules (A9), especially the fuzzy-name and composite stages.
