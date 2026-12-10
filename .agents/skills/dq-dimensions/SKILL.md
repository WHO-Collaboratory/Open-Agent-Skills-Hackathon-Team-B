---
name: dq-dimensions
description: Before any data cleaning, lists every way an outbreak dataset could be wrong (12 dimensions, from spelling variants and invalid values to duplicates, date order, cross-sheet totals and personal data), checks each one on every column and sheet, proves with Z3 that the checks are complete and consistent, and writes a data-quality profile. Changes no data. Use when asked to profile, audit or explore data quality, find what is wrong with a dataset, or prepare for data cleaning.
---

# Data-quality dimensions: what could be wrong, and is it?

## Inputs
- Required: the data workbook, with a `data_dictionary` sheet (sheet,
  column, description). In this repository Domain 1 uses
  `data-scenario-B/raw/outbreak_data_2026-04-29.xlsx`.
- Required: the briefing (here the "Scenario briefing" in `README.md`), for
  the study dates and the figures the data should match.
- Optional: `outputs/01_aims/aims.json` from the `picot-aims` skill. If it
  exists, take `study_start`, `data_end` and every `validation_target` from it.
- Optional: map files the data refers to (`*.geojson`), as reference lists.

## Tools and resources
- R with readxl, stringdist and jsonlite: `install.packages(c("readxl", "stringdist", "jsonlite"))`.
- Python 3 with z3-solver and openpyxl, for the check only:
  `python -m pip install z3-solver openpyxl` (on Windows try `python`, then `py`).
- In this skill's folder (`.agents/skills/dq-dimensions/`):
  - `references/dimensions.md`: the 12 dimensions and the column kinds. Read it first.
  - `references/checks_schema.md`: the format of `dq_checks.json` and the helpers.
  - `scripts/dq_overview.R`: a first look at every column.
  - `scripts/dq_helpers.R`: the checks. `scripts/dq_run.R`: runs them.
  - `scripts/check_dq.py`: the Z3 check, which writes the profile.
  Do not edit the scripts.

## Instructions

Work through the steps in order. After each step tell the user in two or
three lines what it found. Write everything to `outputs/02_quality/`.
**Change nothing in the data**: this skill finds problems, it does not fix
them. **Never print a name or an id** in the chat or in any file, including
while exploring: refer to rows by Excel row number.

1. **Read the dimensions and the context.** Read `references/dimensions.md`.
   From `aims.json` if present, else from the briefing, note `study_start`,
   `data_end` and every figure the data should match (record counts, cases by
   class, deaths, population).
2. **Look at every column.** Run
   `Rscript .agents/skills/dq-dimensions/scripts/dq_overview.R <workbook> outputs/02_quality/overview.md`
   and read it. It shows values for most columns and only value shapes for
   mostly-unique columns (names, ids).
3. **Give every column a kind** (`id`, `name`, `category`, `number`,
   `count`, `share`, `date`, `flag`, `coordinate`, `text`), from the data
   dictionary and the overview.
4. **Write the checks, dimension by dimension.** For D01 to D12 in order,
   write the checks for every column or sheet the dimension applies to, into
   `outputs/02_quality/dq_checks.json` (format: `references/checks_schema.md`).
   - Use `for_each` to run one check on many columns.
   - Allowed values come from the data dictionary, the briefing, a reference
     sheet or a map file, not from the values you happen to see.
   - Synonyms only where the meaning is plain (case, abbreviation, a
     translation). Where it is not ("alive" = recovered?), still list it,
     and add a `question` for a person to settle.
   - Cross-sheet (D08): every column that names something listed elsewhere
     (wards, hospitals, people) is looked up there; every total that should
     match another sheet is compared.
   - D11: one `dq_total` check per figure from step 1.
   - Required checks (see `references/checks_schema.md`): every date column
     gets `dq_spike`; every id and name column a typo check (`dq_dup_disagree`
     within duplicates, `dq_near_miss` against another sheet listing the same
     people, within the same ward); every sheet of people a staged
     `dq_near_dup` (blocks: the id; name and place; place and onset date; then
     combinations of five or six fields), comparing values after the same
     synonyms and units as the D02 checks.
   - Where a dimension does not apply, add it to `not_applicable` with a reason.
   - For a check no helper covers, write a function in
     `outputs/02_quality/dq_custom.R` (see the schema).
5. **Run the checks:**
   `Rscript .agents/skills/dq-dimensions/scripts/dq_run.R outputs/02_quality/dq_checks.json outputs/02_quality/dq_custom.R`
   It writes `dq_findings.csv`. If a check fails to run, fix its arguments.
   It takes about a minute on a line list of 50,000 rows.
6. **Run the Z3 check:**
   `python .agents/skills/dq-dimensions/scripts/check_dq.py --checks outputs/02_quality/dq_checks.json --findings outputs/02_quality/dq_findings.csv --custom outputs/02_quality/dq_custom.R`
   - PASS (exit 0): `dq_profile.md` is written. Go to step 7.
   - FAIL (exit 1): every broken rule is listed. Add the missing checks or
     reasons, resolve contradicting rules, rerun step 5, then step 6. Never
     pass it by adding a not-applicable reason that is not true, or by editing
     the scripts. After three failed runs, stop and report the broken rules.
7. **Report.** Tell the user: number of checks, problems present, the five
   most serious problems (rule, count, percentage), and the questions to
   settle before cleaning. Do not write `dq_profile.md` by hand: it is
   generated from the checked files.

## Outputs
In `outputs/02_quality/`:
- `overview.md`: the first look at every column.
- `dq_checks.json` (and `dq_custom.R` if needed): every check, formally.
- `dq_findings.csv`: one row per check: present or absent, count, percentage,
  examples without names or ids, first Excel rows affected.
- `dq_checks.smt2`, `dq_z3_report.json`: the Z3 formalisation and its result.
- `dq_profile.md`: only on a Z3 pass. A table of dimensions, a grid of
  columns against dimensions, every problem found with examples, the
  questions to settle, and what was marked not applicable.

## Success criteria
- `dq_z3_report.json` says PASS and `dq_profile.md` exists.
- Every column of the data dictionary appears in the grid with no blank cell.
- Every figure the briefing gives is compared with the data (D11).
- Every date column has a spike check, every name and id column a typo check,
  and every sheet of people a staged duplicate check, or a stated reason why not.
- No name or id appears in any output file or in the chat.
- The data files are unchanged.

## Limitations and human review
- A check finds only what it looks for. The dimensions list is broad, but a
  problem of a kind not listed will not be found.
- Near-duplicate pairs are candidates. A person decides whether they are the
  same person before anything is merged.
- Typing errors are found only where the right value is visible somewhere:
  in another copy of the same record, or on another sheet. A misspelt name or
  an id with swapped digits in a record that appears once, and nowhere else,
  cannot be found from the data.
- A spike check cannot judge the first and last two days of a series, and a
  flagged day can be a real surge: it is a question for a person, not an error.
- Synonyms and allowed values are choices. A person checks them, and answers
  the questions in the profile, before the cleaning skill uses the profile.
