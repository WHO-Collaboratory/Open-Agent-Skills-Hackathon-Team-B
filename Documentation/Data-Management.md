# Data Management

Domain 1: turning the briefing and the raw workbook into something the other domains can depend on, with a clear record of what was found, what was changed and what could not be resolved. Status: **Proposed.** Written 10 December 2026; skills table, folders and checks updated 11 December 2026 for the shared [Pipeline](Pipeline.md) layout and gate.

| Page | Use it for |
|---|---|
| [Formal Checks](Data-Management/Formal-Checks.md) | How the Domain 1 skills check their own output files with Z3 before writing the readable version |
| [Pipeline](Pipeline.md) | How every step is gated, approved and packaged, and where every step writes ([Data Layout](Pipeline/Data-Layout.md)) |

> [!NOTE]
> This section describes methods and files only. It quotes no figures from the data, so that a test run that reads the wiki learns nothing about the answers. See [The wiki is visible to test runs](Skill/Testing-and-Evaluation.md#the-wiki-is-visible-to-test-runs).

## Skills

In pipeline order. Each step writes to its own folder under `outputs/` ([Data Layout](Pipeline/Data-Layout.md)) and passes the [Stage Gate](Pipeline/Stage-Gate.md) before the next may use it. ✋ marks a checkpoint a person approves. `data-management-pipeline` runs them in this order.

| # | Skill | What it does | Folder (`outputs/…`) | Changes data? | Gate validator recomputes |
|---|---|---|---|---|---|
| 1 | `picot-aims` | Requirements from the briefing with their line numbers, and aims in PICOT form linked to the data dictionary; Z3-checked | `01_aims/` ✋ | No | time windows, requirements served |
| 2 | `data-extraction-skill` | One CSV per sheet, values as stored, with an advisory | `02_extract/` | No | rows, header and non-blank cells per sheet, from the workbook |
| 3 | `data-mapping-configs` | One mapping config per table: names, types, roles, links, personal data, reference lists, decisions | `03_mapping/` ✋ | No | every CSV column mapped, none left for review, every column with a role |
| 4 | `dq-dimensions` | Every way the data could be wrong, in 12 dimensions, checked on every column and sheet; Z3-checked | `04_quality/` | No | one finding per check |
| 5 | `dq-date-flags` | Date problems flagged, nothing changed; Z3-checked | `05_date_flags/` | No | one flag row per data row |
| 6 | `dq-date-clean` | Cleaned dates beside raw dates, every changed cell logged; Z3-checked | `06_clean_dates/` | New files | raw kept verbatim, every change logged, dates in the study window |
| 7 | `dq-data-clean` | All other values cleaned, staged merges logged; Z3-checked | `07_clean_data/` ✋ | New files | cleaned records partition the raw rows |
| 8 | `deduplicate-records` | Duplicates removed in tiers, every removal documented | `08_dedup/` | New files | rows in = kept + removed |
| 9 | `pii-redaction` (optional) | Names and identifiers replaced by keyed tokens on copies; originals in an encrypted vault | `09_pii/` ✋ | New files | rows kept, every column classed, nothing redacted in place |
| 11 | `data-validation` | Read-only validation across tables and boundaries, with a readiness gate | `11_validation/` ✋ | No | readiness gate passed |
| 12 | `export-data` | The published dataset with `schema.json` (`publish_dataset.py`), then any extra formats | `12_export/` | New files | the dataset against the approved mapping and its sources; links still join |

Each skill finds, decides or writes new files; none changes the source files or an earlier step's folder. As the brief requires, Domain 1 works from the **raw** workbook (see [Hackathon Brief](Project/Hackathon-Brief.md#the-four-domains)). Step 10 (linked data) has no skill yet.

## Output files

Written relative to the project root, so in a test run they land inside the run folder. Every step's files are listed in its `SKILL.md` and its contract (`pipeline-harness/references/contracts.yaml`). The files other domains are most likely to read:

| File | Written by | Contents |
|---|---|---|
| `outputs/01_aims/aims.json`, `formalized_aim.md` | `picot-aims` | The requirements and the aims; the readable version only if the check passes |
| `outputs/03_mapping/<table>.json` | `data-mapping-configs` | Column names, types, personal-data flags and reference lists of each table |
| `outputs/04_quality/dq_findings.csv`, `dq_profile.md` | `dq-dimensions` | One row per check; the readable profile only if the check passes |
| `outputs/12_export/published/` | `export-data` | The published, pseudonymised dataset Domains 2 to 4 read in an end-to-end run, with `schema.json` ([Published Dataset](Pipeline/Published-Dataset.md)) |
| `outputs/00_pipeline/` | `pipeline-harness` | The gate's records of every step, approvals and the log ([Stage Gate](Pipeline/Stage-Gate.md#what-the-gate-writes)) |
| `*.smt2`, `*z3_report.json` | the Z3-checked skills | The formalisation and its result. See [Formal Checks](Data-Management/Formal-Checks.md) |

Other domains read the published export in an end-to-end run, and may read the aims and the mapping (open question T10, answered by the layout: see [Data Layout](Pipeline/Data-Layout.md#the-folders)).

## The 12 dimensions

What `dq-dimensions` asks of every column (D02, D03, D04, D09, D12) or every sheet (the rest). A dimension that does not apply has to be marked not applicable, with a reason.

| Code | Dimension | The question |
|---|---|---|
| D01 | Structure | Does the sheet look as the data dictionary says? |
| D02 | Representation | Is the same value always written the same way? |
| D03 | Validity | Is each value allowed? |
| D04 | Completeness | Is the value there? |
| D05 | Dependent completeness | When one field is filled in, is the field that must go with it filled in too? |
| D06 | Uniqueness | Is each record in the data once? |
| D07 | Within-record consistency | Do the fields of one record agree with each other? |
| D08 | Cross-sheet consistency | Do sheets that describe the same things agree? |
| D09 | Plausibility | Is the value possible but unlikely? |
| D10 | Timeliness and truncation | Does the data cover the period it claims to, and how late does it arrive? |
| D11 | Agreement with the briefing | Does the data match the figures the briefing gives? |
| D12 | Personal data | Does the column identify a person? |

## How this relates to other pages

- [Data Quality](Data/Data-Quality.md) records what profiling found and proposes a staged de-duplication rule. `dq-dimensions` flags candidate duplicates but merges nothing; the merging belongs to the cleaning skill. Whether that skill uses the staged rule is [open question T11](Project/Open-Questions.md).
- [Analytical Pitfalls](Data/Analytical-Pitfalls.md) lists mistakes of analysis. The dimensions here are about the data itself; the two lists overlap on duplicates and blanks.
- Names are personal data. Both skills keep names and identifiers out of every output file and out of the chat. The `dq-dimensions` check fails if any finding shows a value from a column that identifies people.

## What the skills need

| Need | For |
|---|---|
| R with `readxl`, `stringdist`, `jsonlite` | Running the data-quality checks |
| Python 3 with `pyyaml`, `z3-solver`, `openpyxl`, `rdflib`, `pyshacl`, `owlrl` | The stage gate and the semantic checks ([Pipeline](Pipeline.md#quick-start)) |
| Python 3 with `z3-solver`, `openpyxl` | The formal checks |
| No network | Once the packages are installed |
