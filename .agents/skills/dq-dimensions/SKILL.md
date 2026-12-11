---
name: dq-dimensions
description: Before any data cleaning, lists every way an outbreak dataset could be wrong (12 dimensions, from spelling variants and invalid values to duplicates, date order, cross-sheet totals and personal data), checks each one on every column and sheet, proves with Z3 that the checks are complete and consistent, and writes a data-quality profile. Changes no data. Use when asked to profile, audit or explore data quality, find what is wrong with a dataset, or prepare for data cleaning.
---

# Data-quality dimensions: what could be wrong, and is it?

## Inputs
- Required: the raw data workbook (`.xlsx`) supplied by the user or briefing,
  with a `data_dictionary` sheet (`sheet`, `column`, `description`) or sheet
  header rows when no `data_dictionary` sheet is present.
- Required: the scenario briefing (markdown or text file supplied by the user
  or workspace), for the study dates and any figures the data should match.
- Optional: `outputs/01_aims/aims.json` from the `picot-aims` skill. If it
  exists, take `study_start`, `data_end` and every `validation_target` from it.
- Optional: confirmed mapping configs in `outputs/03_mapping/*.json` and
  `outputs/03_mapping/_reference_datasets.json` from `data-mapping-configs` (if
  present, use them to cross-check column kinds, PII flags, and reference lookups).
- Optional: reference or boundary files the data refers to (e.g. `*.geojson`).

## Tools and resources
- R with readxl, stringdist and jsonlite: `install.packages(c("readxl", "stringdist", "jsonlite"))`.
- Python 3 with z3-solver and openpyxl, for the check only:
  `python -m pip install z3-solver openpyxl` (on Windows try `python`, then `py`).
- **Pipeline pathway (`outputs/00_pipeline/settings.json`):** never install
  packages without user permission. If `z3_pathway` is `"skip_z3"` (R-only),
  run `dq_overview.R` and `dq_run.R` in R and write `dq_profile.md` without
  `check_dq.py`; if running Python-only without R, run equivalent 12-dimension
  checks in Python (`../data-management-pipeline/references/dependency-map.md`)
  and log the pathway choice as a decision and caveat.
- In this skill's folder (`.agents/skills/dq-dimensions/`):
  - `references/dimensions.md`: the 12 dimensions and the column kinds. Read it first.
  - `references/checks_schema.md`: the format of `dq_checks.json` and the helpers.
  - `scripts/dq_overview.R`: a first look at every column.
  - `scripts/dq_helpers.R`: the checks. `scripts/dq_run.R`: runs them.
  - `scripts/check_dq.py`: the Z3 check, which writes the profile.
  Do not edit the scripts.

## Instructions

Work through the steps in order. After each step tell the user in two or
three lines what it found. Write everything to `outputs/04_quality/`.
**Change nothing in the data**: this skill finds problems, it does not fix
them. **Never print a name or an id** in the chat or in any file, including
while exploring: refer to rows by Excel row number.

1. **Read the dimensions and the context.** Read `references/dimensions.md`.
   From `aims.json` if present, else from the briefing, note `study_start`,
   `data_end` and every figure the data should match (record counts, cases by
   class, deaths, population).
2. **Look at every column.** Run
   `Rscript .agents/skills/dq-dimensions/scripts/dq_overview.R <workbook> outputs/04_quality/overview.md`
   and read it. It shows values for most columns and only value shapes for
   mostly-unique columns (names, ids).
3. **Give every column a kind** (`id`, `name`, `category`, `number`,
   `count`, `share`, `date`, `flag`, `coordinate`, `text`), from the data
   dictionary and the overview.
4. **Write the checks, dimension by dimension.** For D01 to D12 in order,
   write the checks for every column or sheet the dimension applies to, into
   `outputs/04_quality/dq_checks.json` (format: `references/checks_schema.md`).
   - Use `for_each` to run one check on many columns.
   - Allowed values come from the data dictionary, the briefing, a reference
     sheet or a map file, not from the values you happen to see.
   - Synonyms only where the meaning is plain (case, abbreviation, a
     translation). Where it is not ("alive" = recovered?), still list it,
     and add a `question` for a person to settle.
   - Cross-sheet (D08): every column that names something listed elsewhere
     (geographic units, facilities, people, codes) is looked up there; every
     total that should match another sheet is compared.
   - D11: one `dq_total` check per figure from step 1.
   - Where a dimension does not apply, add it to `not_applicable` with a reason.
   - For a check no helper covers, write a function in
     `outputs/04_quality/dq_custom.R` (see the schema).
5. **Run the checks:**
   `Rscript .agents/skills/dq-dimensions/scripts/dq_run.R outputs/04_quality/dq_checks.json outputs/04_quality/dq_custom.R`
   It writes `dq_findings.csv`. If a check fails to run, fix its arguments.
6. **Run the Z3 check:**
   `python .agents/skills/dq-dimensions/scripts/check_dq.py --checks outputs/04_quality/dq_checks.json --findings outputs/04_quality/dq_findings.csv --custom outputs/04_quality/dq_custom.R`
   - PASS (exit 0): `dq_profile.md` is written. Go to step 7.
   - FAIL (exit 1): every broken rule is listed. Add the missing checks or
     reasons, resolve contradicting rules, rerun step 5, then step 6. Never
     pass it by adding a not-applicable reason that is not true, or by editing
     the scripts. After three failed runs, stop and report the broken rules.
7. **Log decisions and caveats to the handover document and wiki.**
   - Append a concise, PII-free entry to `outputs/00_pipeline/transformation_log.md` (and carry forward into the handover report `outputs/00_pipeline/pipeline_summary.md`) recording profiling **decisions** (column kinds, allowed-value sources, synonym choices, `not_applicable` reasons) and **caveats** (top quality issues, open questions from `dq_profile.md` awaiting human settlement, and candidate duplicates/random blanking limits).
   - If `Documentation/Wiki-Guide.md` exists, add a concise, PII-free subsection (newest first) under `## Data management pipeline & handover log` with the UTC timestamp, `dq-dimensions` Z3 status, check/problem counts, key **Decisions**, **Caveats**, and link to `outputs/04_quality/dq_profile.md` (never quote names or IDs). If absent, skip and say so.
8. **Report.** Tell the user: number of checks, problems present, the five
   most serious problems (rule, count, percentage), and the questions to
   settle before cleaning. Do not write `dq_profile.md` by hand: it is
   generated from the checked files.

## Outputs
In `outputs/04_quality/`:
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
- No name or id appears in any output file or in the chat.
- The data files are unchanged.

## Limitations and human review
- A check finds only what it looks for. The dimensions list is broad, but a
  problem of a kind not listed will not be found.
- Near-duplicate pairs are candidates. A person decides whether they are the
  same person before anything is merged.
- Synonyms and allowed values are choices. A person checks them, and answers
  the questions in the profile, before the cleaning skill uses the profile.


## Assumptions Checklist
Record all profiling assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `dq_profile.md` / `dq_checks.json` and verify:
- [ ] **Column `kind` taxonomy (`origin: Analyst choice`)**: Every column's assigned `kind` (`id`, `name`, `category`, `date`, `numeric`) reflects true semantics (`handling: Sensitivity`).
- [ ] **Synonym equivalences (`origin: Analyst choice`)**: Proposed category synonyms (e.g. `"alive"` = `"recovered"`) are flagged for domain confirmation rather than assumed identical (`handling: Limitation`).
- [ ] **Authoritative allowed-value lists (`origin: Data-dictated`)**: Allowed values come from the data dictionary, briefing, or spatial boundaries without inventing categories (`handling: Sensitivity`).
- [ ] **Near-duplicate threshold (`origin: Analyst choice`)**: Blocking keys and string-distance bounds balance false merges vs missed duplicates (`handling: Sensitivity`).
- [ ] **Reconciliation benchmarks (`origin: Literature/External`)**: D11 cross-sheet and briefing totals represent authoritative benchmarks (`handling: Limitation`).
