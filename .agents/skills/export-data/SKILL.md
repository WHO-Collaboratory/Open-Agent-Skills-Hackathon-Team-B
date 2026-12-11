---
name: export-data
description: Exports cleaned tabular data in the format or formats the user
  picks (CSV, Excel workbook, Parquet or another on request), with consistent
  types, dates and blanks, then reads every file back to prove nothing changed
  on the way. Use when the user asks to export, save, convert or hand over a
  dataset or workbook in a given file format for other people or tools to use.
---

# Export data

Writes the tables of a dataset in one or more file formats chosen by the
user, and checks the written files against the source. This skill changes
the format only, never the content.

## Inputs

- Required: one or more tables, as sheets of an Excel workbook, existing CSV
  files, or tables produced earlier in this conversation.
- Required: the output format or formats. Use those already chosen for this
  project; if none have been chosen, ask (see step 2).
- Optional:
  - Mapping configs in `outputs/03_mapping/*.json` (from `data-mapping-configs`) and/or
    a data dictionary giving each column's target `snake_case` name, type
    (`text`, `integer`, `decimal`, `date`, `date-time`, `true/false`), and
    `contains_pii` flag. If present, they decide the types and target names.
  - `outputs/11_validation/validation_summary.json` (from `data-validation`):
    check `readiness_gate` before exporting; if `CRITICAL` blocking issues remain,
    stop and ask the user for explicit approval before exporting.
  - The programming language chosen for the project (R or Python).
  - An output folder.
  - Companion files that belong with the data, such as boundary files (`*.geojson`).

## In the pipeline: publish the one dataset Domains 2 to 4 read

In a pipeline run (`outputs/00_pipeline/` exists), step 12 first **publishes** the dataset,
then exports any extra formats the user chose:

```bash
python .agents/skills/export-data/scripts/publish_dataset.py [--key-file <pii-redaction key>] [--extract-date YYYY-MM-DD]
```

It writes `outputs/12_export/published/`: one CSV per table, a workbook with the same tables,
`schema.json`, `_data_dictionary.csv`, `_record_map_<table>.csv` and `publish_manifest.json`.
What it publishes comes from the mapping configs approved at the `mapping` checkpoint, not from
any scenario-specific file: the configs' `target_column` names, their `semantic_role` (from
`../pipeline-harness/references/roles.yaml`) and their `links_to`. So it works on any scenario.

- Sources, per table: `09_pii`, else `08_dedup`, else `07_clean_data` (reference and metadata
  tables may come from `02_extract`). Per column: `<name>__clean` if present, else `<name>`.
- Columns marked `contains_pii` hold pseudonymous tokens computed as `pii-redaction` does (its
  specification, section 5), so a declared link (a contact's `from` → the line list's name)
  still joins. A column the cleaning stripped is recovered from the extracted table and
  tokenised. That needs `pii-redaction`'s key; it is never created here.
- No pipeline column (`__clean`, `__raw`, `row_id`, `record_uid`, `source_excel_rows`) is
  published. The map from each published row back to the pipeline's record and the raw rows
  is in `_record_map_<table>.csv`.
- A table or column with no source, or a column without a role, is an error. Nothing is filled
  in.

Then `harness.py gate export` checks it against the mapping configs and the sources: tables,
names, roles, record ids unique, every value equal to its source, identifiers pseudonymised
consistently, every declared link joining at least as well as before, and the workbook equal to
the CSVs. A reference layout (for example an organisers' processed workbook) is checked only if
the run names one: `harness.py set reference_schema=<file>`.

## Tools and resources

- Use the programming language already chosen in this conversation or
  recorded in the project settings (`outputs/00_pipeline/settings.json`, key
  `language`). If there is none, ask the user: R or Python.
- Prefer functions that need no extra installation. Excel and Parquet need a
  package (for example readxl and writexl or openxlsx in R, openpyxl in
  Python; arrow in R, pyarrow in Python). Ask before installing one.
- Write one script that performs the whole export, using relative paths only,
  so the run can be repeated.

## Instructions

1. **Settle the language** as described above.

2. **Settle the formats.** Use the formats already chosen in this
   conversation or recorded in the project settings
   (`outputs/00_pipeline/settings.json`, key `formats`). If there are none,
   ask the user which they want and let them pick more than one. Offer:

   | Format | Good for | Keep in mind |
   |---|---|---|
   | CSV | Any tool; long-term storage | Carries no types; one file per table |
   | Excel workbook | People who review data by eye | Spreadsheet software may reinterpret values when edited |
   | Parquet | Analysis in R or Python; large tables | Keeps types; not readable by eye |
   | Another format | A specific tool the recipients use | No format-specific rules in this skill; the common rules in step 4 still apply |

   Do not choose for the user, and do not add a format they did not pick.

3. **List what will be exported.** Name every table with its number of rows
   and columns, and say which will be written. Skip nothing silently: a table
   that is left out is named, with the reason.

4. **Fix each column's type and final column names before writing.** Take types
   from `outputs/03_mapping/*.json` or the data dictionary if present, otherwise from
   the data. Treat identifiers, codes, pseudonym tokens (`PER-`, `REC-`, `pii_key`),
   and phone or postal numbers as text even when they look like numbers, so that
   leading zeros and long values survive.

   If tables come from earlier pipeline steps (`dq-date-clean`, `dq-data-clean`,
   `deduplicate-records`, `pii-redaction`), they may contain cleaned date suffixes
   (`<col>__clean`), raw source column names (before applying `target_column` from
   `outputs/03_mapping/`), and technical provenance columns (`record_uid`,
   `source_excel_rows`, `n_source_rows`, `row_id`). Confirm with the user whether
   to export canonical `target_column` names (promoting `<col>__clean` to the
   canonical date name and dropping internal scaffolding while keeping `pii_key`
   if redacted) or retain the full audit columns. *(If `outputs/00_pipeline/settings.json`
   sets `decision_mode: "batch_in_handover"`, default to canonical `target_column`
   names with `<col>__clean` promoted and `pii_key` kept if redacted, and record
   the choice in `export_manifest.md` and `pipeline_summary.md` as Pending human
   sign-off.)* Record the choice in the manifest.

   These rules hold in every format:
   - The same rows in the same order, and the same columns with the same
     names in the same order. No added index or row-name column.
   - A blank stays blank. Never write `NA`, `NaN`, `NULL`, `None` or similar
     as text.
   - Text is unchanged, including letter case and inner spaces.
   - Numbers are not rounded.

5. **Write each chosen format** by its rules.

   **CSV**: one file per table, named after the table in lower case with
   spaces replaced by `_`.

   | Aspect | Rule |
   |---|---|
   | Encoding | UTF-8 |
   | Separator and quoting | Comma; a field containing a comma, quote or line break is enclosed in double quotes, and a quote inside it is doubled |
   | Header | One row of column names |
   | Blank values | An empty field |
   | Dates | `YYYY-MM-DD` |
   | Date-times | `YYYY-MM-DD HH:MM:SS`; state the time zone in the manifest if known |
   | Whole numbers | Digits only: no `.0`, no thousands separator, no scientific notation |
   | Decimals | A dot as decimal mark, no thousands separator, no scientific notation |
   | True/false | `TRUE` and `FALSE` |

   **Excel workbook**: one workbook, one sheet per table.

   | Aspect | Rule |
   |---|---|
   | Sheet names | The table's name; if longer than 31 characters, shorten it and record the full name in the manifest |
   | Header | One row of column names in row 1; no merged cells, formulas or formatting |
   | Blank values | An empty cell |
   | Dates and date-times | Real date cells, not text |
   | Numbers | Number cells |
   | Identifiers and codes | Text cells |
   | Size | If a table has more than 1,048,575 rows, stop and tell the user it does not fit on a sheet |

   **Parquet**: one file per table, named as for CSV.

   | Aspect | Rule |
   |---|---|
   | Column types | As fixed in step 4: text as string, dates as date, whole numbers as integer |
   | Blank values | Null |
   | Identifiers and codes | String |

   **Another format**: apply the rules in step 4 and the format's own
   conventions, and record in the manifest that this skill has no specific
   rules for it.

6. **Export the data dictionary** in each chosen format, if there is one: as
   `data_dictionary` alongside the table files, or as a sheet of the workbook.

7. **Copy companion files unchanged** into the output folder, if the user
   named any.

8. **Read every written file back** and compare it with the source: number of
   rows, column names and order, number of blanks per column, and every value.
   Compare values as they should appear under the rules above. If anything
   differs, correct the export and repeat this step. Do not report success on
   a file that has not passed.

9. **Write the manifest, log decisions and caveats to the handover document and wiki, and report to the user.**
   - Write `export_manifest.md` listing the files written, rows and columns of each, the data mappings applied from the upstream `data-mapping-configs` skill (`outputs/03_mapping/*.json` and `outputs/03_mapping/_reference_datasets.json`, if present), and the result of the read-back comparison.
   - Append a concise, PII-free entry to `outputs/00_pipeline/transformation_log.md` (and carry forward into the handover report `outputs/00_pipeline/pipeline_summary.md`) recording export **decisions** (formats chosen, target column naming / `<col>__clean` promotion / provenance-column choice, tables excluded, companion files copied, and any approved `readiness_gate` overrides) and **caveats** (CSV lack of type metadata, Excel reinterpretation risk, suspicious values exported unchanged, and personal-data notices).
   - If `Documentation/Wiki-Guide.md` exists, add a concise, PII-free subsection (newest first) under `## Data management pipeline & handover log` with the UTC timestamp, `export-data` read-back verification status, formats exported, key **Decisions**, **Caveats**, and link to `outputs/12_export/export_manifest.md` (never print names or identifiers). If absent, skip and say so.

**Do not change content.** If a value looks wrong (an impossible date, an
unexpected label), export it as it is and mention it in the report. Fixing
it belongs to the cleaning steps.

**Stop and ask the user** if a table has two columns with the same name, if a
column mixes types that the dictionary does not explain (for example dates
and free text), or if a file that this skill did not write would be
overwritten. Files listed in an earlier `export_manifest.md` in the same
folder are this skill's own and are replaced without asking.

**Personal data.** Do not print names or identifiers in the chat. If the
data dictionary marks columns as personal data and they are being exported,
say so in the report and the manifest; do not remove them unless asked.

## Outputs

Saved in the output folder the user or project has set, otherwise in
`outputs/12_export/`, with one subfolder per format when more than one was
chosen:

- The table files in each chosen format.
- The data dictionary in each chosen format, if one was provided.
- Companion files, unchanged, if any were named.
- `export_manifest.md`: the formats chosen and by whom; for each file, the
  source table, rows, columns, and whether the read-back comparison passed;
  the data mappings applied from `outputs/03_mapping/*.json` (and reference index
  `outputs/03_mapping/_reference_datasets.json`) produced by the upstream
  `data-mapping-configs` skill (source → target column renames, `<col>__clean`
  promotions, and types); the rules used; tables not exported and why; any
  columns marked as personal data; values noticed as suspicious but exported
  unchanged.
- The script that produced them.

The source files are never modified.

## Success criteria

- Every table listed for export exists in every format the user chose, and
  in no format they did not choose.
- Each written table has the same number of rows and the same column names,
  in the same order, as its source.
- Reading each file back gives the same value in every cell and the same
  number of blanks in every column as the source.
- Identifiers are written exactly as in the source: no lost leading zeros,
  no added `.0`, no scientific notation; and dates are dates, not reformatted
  text.
- The source files are unchanged and the manifest lists every file written.

## Limitations and human review

- CSV carries no types. A program that opens a file may still reinterpret
  values: spreadsheet software can turn identifiers into numbers and drop
  leading zeros, or show non-English characters wrongly. The data dictionary
  that travels with the files is the reference for types.
- An Excel workbook can be edited by its recipients, and spreadsheet software
  may change values when it does. It suits review better than storage.
- Formatting inside a source workbook (colours, comments, formulas, merged
  cells) is not exported. A cell with a formula is exported as its value.
- For a format without specific rules in this skill, only the common rules
  and the read-back comparison protect the content.
- The comparison in step 8 shows that the files match the source. It says
  nothing about whether the source is correct.
- A person should open one exported file in the tool the recipients will use
  and confirm it reads as expected.


## Assumptions Checklist
Record all export assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `export_manifest.md` and verify:
- [ ] **Upstream cleaning & validation (`origin: Operational`)**: Source tables are already cleaned, deduplicated, and validated — export never alters cell content (`handling: Sensitivity`).
- [ ] **Authoritative schema & string-forced IDs (`origin: Data-dictated`)**: Data dictionary defines column types and identifier/code columns are forced to string to preserve leading zeros (`handling: Sensitivity`).
- [ ] **Format limitations (`origin: Operational`)**: CSV carries no embedded types (spreadsheet auto-formatting risk noted); Parquet/Excel type fidelity verified via cell-by-cell read-back (`handling: Limitation`).
- [ ] **Timezone & blank representation (`origin: Analyst choice`)**: Datetime timezone conventions and missing-value tokens (`""` vs `NA`) documented consistently across formats (`handling: Sensitivity`).
