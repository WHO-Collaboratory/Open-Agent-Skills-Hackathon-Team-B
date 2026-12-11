---
name: deduplicate-records
description: Finds and removes duplicate records in tabular data (CSV or Excel),
  including near-duplicates that differ only by blanks, identifier formatting or
  small spelling differences, and documents every removed row. Use when the user
  asks to deduplicate, find duplicates, remove repeated records or check whether
  rows are unique in a line list, register or any other record-level table.
---

# Deduplicate records

Removes repeated records from a table without losing information: the rows
of a duplicate group are merged into one, and every removed row is listed
with the row it matched and the rule that matched it.
Works on any record-level table. Nothing about a particular dataset is
assumed; the columns that identify a record come from the dataset's mapping
config or from the user.

## Inputs

- Required: one or more tables, as CSV files or sheets of an Excel workbook.
- Optional:
  - A mapping config per table, as written by the `data-mapping-configs`
    skill: `outputs/03_mapping/{table}.json`, giving the table's role and, for
    each column, its type, whether it holds personal data, and whether the
    mapping is confirmed. Another data dictionary with the same information
    serves equally.
  - Optional expected post-deduplication record count (from the briefing or
    upstream aims `validation_target`) checked in step 9.
  - The programming language chosen for the project (R or Python).
  - An expected number of records after deduplication.
  - A match tolerance for name columns (default: see step 6).

When running inside `data-management-pipeline`, the inputs come from step 7
(`outputs/07_clean_data/cleaned_<sheet>.csv`, or `outputs/02_extract/` when
deduplicating raw-ID/name tables). Values should already be standardised
(consistent labels, types and date formats). If they are not, say so before
continuing: `F` and `female` in the same column will hide duplicates.

## Tools and resources

- Use the programming language already chosen in this conversation or
  recorded in the project settings (`outputs/00_pipeline/settings.json`, key
  `language`). If there is none, ask the user: R or Python.
- Prefer functions that need no extra installation: in R, base R and `adist()`
  for edit distance; in Python, the standard library (`csv`, `difflib`) or
  pandas if it is already installed. Ask before installing a package.
- Write one script that performs the whole deduplication, using relative
  paths only, so the run can be repeated.
- Do not print names or identifiers in the chat or in the report. Refer to
  rows by `row_id`.

## Instructions

1. **Settle the language** as described above.

2. **Classify each table.** Deduplicate only record-level tables (one row per
   person, event or item). For aggregate or reference tables (one row per
   combination of, for example, date and area), only check that the
   combination is unique and report any repeats; do not remove or merge rows.
   If a mapping config exists, a table whose `dataset_role` is `reference` or
   `metadata` is never deduplicated. A `transactional` table can still be an
   aggregate, so judge it from its columns.

3. **Agree the columns.** For each record-level table, establish:
   - the identifier column, if there is one;
   - the comparison columns: those that describe the record;
   - the name columns: free text where spelling may vary.

   If the table has a mapping config, derive them from its `columns`:

   | Role | Columns in the config |
   |---|---|
   | Identifier | `inferred_type` is `identifier` |
   | Name columns (candidates) | `contains_pii` is true and `inferred_type` is `string` |
   | Comparison columns | all others |

   The table may carry either the `source_column` or the `target_column`
   names (and cleaned date columns labeled `<col>__clean` from `dq-date-clean` /
   `dq-data-clean`); match on whichever it uses. Exclude pipeline provenance
   columns (`record_uid`, `source_excel_rows`, `n_source_rows`, `row_id`) from
   comparison columns—preserve them alongside the kept row for audit traceability.
   Tell the user which columns were derived for each role, by column name only.

   **Always ask the user to confirm the name columns**, even when the config
   is confirmed. The config does not say which columns are names, and the
   rule above also catches other free text such as an address. A column the
   user does not confirm as a name is treated as a comparison column and
   must match exactly.

   Also ask the user to confirm before continuing if there is no config, if
   the config gives no identifier or more than one, or if any column's
   `status` is not `confirmed`. Without a config, propose the columns from
   the data. Do not proceed on unconfirmed columns, and do not edit the
   config. *(Exception: if `outputs/00_pipeline/settings.json` explicitly sets
   `decision_mode: "batch_in_handover"`, proceed using conservative exact-match
   comparison columns, keep all ambiguous/conflicting groups in
   `{table}_duplicates_review.csv`, and record every assumed role in
   `pipeline_summary.md` as Pending human sign-off.)*

4. **Add a row number.** Add a column `row_id` holding each row's position in
   the input, unless one exists. Use it, not the identifier, to refer to rows:
   identifiers may be missing or repeated.

5. **Compare on normalised copies.** For comparison only, trim whitespace,
   ignore letter case and treat empty strings and missing values as blank.
   Never write the normalised values back to the data.

6. **Find duplicates in tiers**, from most to least certain. A row matched in
   one tier is not tested again.

   | Tier | Rule |
   |---|---|
   | 1. Exact | All columns equal. |
   | 2. Blank-tolerant | Every comparison column is equal or blank in at least one of the two rows; the identifier is equal or blank in one row. |
   | 3. Near | As tier 2, but a name column may differ by a small spelling difference (edit distance of at most 2, and at most 20% of the longer value), or the identifier may differ. |

   For tiers 2 and 3, two rows match only if they agree on enough evidence:
   at least half of the comparison columns non-blank and equal, including at
   least one column with many distinct values (such as a date or a name).
   Two rows that disagree on any non-blank comparison column other than a
   name column are not duplicates.

   Do not compare every row with every other row. Group rows that share
   values on a few comparison columns and compare within groups; repeat with
   different column sets so that a blank in one column does not hide a pair.

7. **Set aside what is unclear** instead of removing it. Write these to the
   review file and keep the rows in the data:
   - rows with the same identifier but conflicting content;
   - groups of more than three matching rows;
   - tier 3 pairs when the same near-match could apply to more than one row.

8. **Merge each group into one row.** Keep the row with the most non-blank
   values; if tied, the row with an identifier; if still tied, the first row.
   Where the kept row is blank and a removed row has a value, fill the blank
   with that value (from the earliest such row). Never overwrite a value that
   is already there. Record every filled cell in the filled values file.

9. **Stop and ask the user** if more than 10% of a table's rows would be
   removed, if no comparison columns could be agreed, or if the result
   differs from an expected record count by more than 1%.

10. **Log decisions and caveats to the handover document and wiki.**
    - Append a concise, PII-free entry to `outputs/00_pipeline/transformation_log.md` (and carry forward into the handover report `outputs/00_pipeline/pipeline_summary.md`) recording deduplication **decisions** (confirmed identifier/name/comparison column roles, fuzzy-match tolerance, table classifications, and any stop/override resolutions from step 9) and **caveats** (rows removed per tier, cells filled, count of ambiguous/conflicting rows left in `{table}_duplicates_review.csv` for human review, and any discrepancy vs expected record counts).
    - If `Documentation/Wiki-Guide.md` exists, add a concise, PII-free subsection (newest first) under `## Data management pipeline & handover log` with the UTC timestamp, `deduplicate-records` counts, key **Decisions**, **Caveats**, and link to `outputs/08_dedup/deduplication_report.md` (refer to rows by `row_id` counts only — never print names or identifiers). If absent, skip and say so.

11. **Write the outputs and report**, then state plainly what was removed
    and what was left for review.

## Outputs

Saved in the project's output folder if one has been set, otherwise in
`outputs/08_dedup/`. One set per record-level table (and pass through or list
unchanged reference/aggregate tables so `pii-redaction` receives the complete
table set):

- `{table}_deduplicated.csv`: the table without the removed rows, with
  `row_id`. Values are unchanged except blanks filled in step 8.
- `{table}_duplicates_removed.csv`: one row per removed row, with its
  `row_id`, the `row_id` of the kept row, the tier and the columns that
  differed.
- `{table}_values_filled.csv`: one row per filled cell, with the `row_id` of
  the kept row, the column, and the `row_id` of the row the value came from.
- `{table}_duplicates_review.csv`: the `row_id`s of the rows set aside in
  step 7, with the reason.
- `deduplication_report.md`: for each table, rows in, rows kept, rows removed
  per tier, cells filled, rows set aside; every tier 3 match as a pair of
  `row_id`s with the columns that differed; the columns used for each role
  and whether they came from the mapping config or from the user; the
  tolerance used; any stop raised in step 9.
- The script that produced them.

The input files are never modified.

## Success criteria

- For every table, rows in equals rows kept plus rows removed.
- Every removed row names the kept row it matched and the tier that matched it.
- No two kept rows are identical, and no identifier value occurs twice among
  kept rows unless those rows are in the review file.
- Running the skill again on the deduplicated file removes nothing.
- Apart from the added `row_id` and the cells listed in the filled values
  file, every value in a kept row is identical to the input, and no
  non-blank value was overwritten.

## Limitations and human review

- Different records can look the same: two people with the same name, age and
  place, or one person recorded for two separate events. The fewer comparison
  columns there are, the more likely this is. A person must check the tier 3
  matches and a sample of tier 2.
- Duplicates that disagree on a non-blank comparison column are not found.
  Standardising values first reduces this.
- The tolerance for name columns is a judgement. Report it, and change it only
  on the user's instruction.
- The review file must be resolved by a person before the data is used for
  counts.


## Assumptions Checklist
Record all deduplication assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `deduplication_report.md` and verify:
- [ ] **Pre-standardised inputs (`origin: Data-dictated`)**: Category values, dates, and whitespace are standardised beforehand so formatting variants do not hide duplicates (`handling: Sensitivity`).
- [ ] **Record-level granularity (`origin: Data-dictated`)**: Table represents one row per individual/event (not pre-aggregated counts where identical rows are valid) (`handling: Limitation`).
- [ ] **Near-duplicate thresholds (`origin: Analyst choice`)**: Edit distance (`<= 2` and `<= 20%`) and `>= 50%` shared comparison columns separate true duplicates from homonyms or repeat episodes (`handling: Sensitivity`).
- [ ] **Kept-row priority & stop gates (`origin: Analyst choice`)**: Priority rule (most non-blank → has ID → first row) and `> 10%` removal / `> 1%` count-deviation stop thresholds reviewed (`handling: Limitation`).
