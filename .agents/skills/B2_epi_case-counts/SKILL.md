---
name: B2_epi_case-counts
description: >-
  Counts suspected, confirmed, and ruled-out alerts, and the proportion of
  tested alerts that are confirmed. Writes a CSV. Use when asked for case
  counts, suspected versus confirmed, or the share of test results that
  are confirmed.
---

# Case counts

Count who is in the line list, by classification. This is the denominator
for later descriptive analyses. The delay-adjusted case fatality skill is
separate.

## Inputs

- De-duplicated line list: if `outputs/descriptive-epi/B2_epi_confirmed-count/linelist_deduplicated.xlsx`
  exists, read its `linelist` sheet instead of the processed workbook's `linelist` sheet.
  It is the same line list with duplicate records of the same person removed and names
  dropped (`B2_epi_confirmed-count`). Say which one was used. Other sheets still come from
  the processed workbook.
- Required: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`,
  sheets `linelist` and `alerts`. Do not use the raw workbook.
- Columns: `case_type`, `outcome`, `date_onset`, `date_test`, `health_zone`,
  `ward`. From `alerts`: `date`, `alerts`, `investigated`, `validated`.
- Last day included: 28 April 2026. Do not copy names.

## Tools and resources

- R, `readxl`. Counts are arithmetic. Do not fit a model.

## Instructions

1. Count records by `case_type` in the de-duplicated line list, and give the
   row counts of the processed sheet beside them so the duplicates are visible
   (`B2_epi_confirmed-count/confirmed_count.csv` has both). Without the
   de-duplicated file, count rows and say that duplicates were not removed. Confirmed means tested positive, Not a case
   means tested negative, Suspected means not tested yet. Say so.
2. Among rows with a `date_test`, the proportion confirmed is confirmed
   cases divided by (confirmed + Not a case). Give a Clopper-Pearson 95%
   interval from `binom.test()`. Suspected cases stay out of this
   denominator because they have no result. Report their count beside it.
3. Repeat the counts and the proportion by health zone and by week of
   `date_onset`. Weeks with no onset date are a "missing onset" row.
4. From `alerts`, sum alerts, investigated, and validated. Compare
   validated alerts with the line-list row count and state that they need
   not match, because the alerts sheet counts by date of alert.
5. Count deaths (`outcome == "died"`) by case type, but do not estimate a
   case fatality ratio here.

## Outputs

Write `outputs/descriptive-epi/case-counts/case_counts.csv` with columns
`stratum_type`, `stratum`, `confirmed`, `suspected`, `not_a_case`,
`tested`, `proportion_confirmed`, `proportion_low`, `proportion_high`,
`confirmed_deaths`, `suspected_deaths`. Proportions are proportions, not
percentages. Blank cells, not the word NA, when a proportion is undefined.
Write `outputs/descriptive-epi/case-counts/case_counts.md` with the
definitions, the overall counts, and the alerts comparison.

## Success criteria

- The three case types sum to the line-list rows, apart from any unexpected
  classification, which is counted and named.
- The confirmed proportion uses only tested rows, and the interval contains
  the point estimate.
- Suspected cases are reported and are not inside the tested denominator.

## Limitations and human review

- A confirmed proportion is not a positivity rate over time and place; that
  is the lab-positivity skill. It is not an attack rate.
- A person should check that "Not a case" was kept out of later disease
  numerators.


## Assumptions Checklist
Record all case-count assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `case_counts.md` and verify:
- [ ] **Case-status & test mapping (`origin: Data-dictated`)**: `Confirmed` = test positive, `Not a case` = test negative, `Suspected` = awaiting test, and `date_test` accurately flags tested records (`handling: Sensitivity`).
- [ ] **Pending-test denominator bias (`origin: Data-dictated`)**: Excluding pending suspected cases from the tested positivity denominator assumes pending specimens have similar positivity (`handling: Sensitivity`).
- [ ] **Alerts vs line-list alignment (`origin: Data-dictated`)**: Alerts sheet counts by alert date while line list counts by onset/report date; differences are explained rather than forced to match (`handling: Limitation`).
- [ ] **Deduplication basis (`origin: Data-dictated`)**: Counts reflect deduplicated unique individuals rather than raw alert rows (`handling: Sensitivity`).
