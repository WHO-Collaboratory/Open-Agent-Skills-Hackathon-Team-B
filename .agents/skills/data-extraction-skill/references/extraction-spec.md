# Extraction specification, version 1.0

The contract every extraction script must meet, in any language. Two scripts written from this page, in different languages, must produce **byte-identical CSV files** and run records with the same content. That is what lets a pipeline switch language between runs and still compare each run with the previous one.

"Same content" means: equal after parsing the JSON, ignoring `run_id`, `run_name` and `engine`, and comparing `findings` as a set of (`level`, `check`, `sheet`, `column`, `count`). The wording of messages and the order of findings that tie may differ. The advisory, the wiki entry and the console output are for people, and their wording may differ too.

Where this page says "must", a script that does otherwise is wrong and has to be fixed before its output is used.

## 1. Settings

| Setting | Default | Meaning |
|---|---|---|
| source | `data-scenario-B/raw` | A file, or a folder whose files are all processed |
| output root | `outputs/02_extract/` (the pipeline layout: `pipeline-harness/references/layout.yaml`) | Where the per-file output folders and the run log go. Never inside the source folder: `data-scenario-B/` is read-only |
| previous | none | An output folder whose `_manifest.json` to compare with, overriding the lookup in section 12 |
| force | off | Re-extract even when the source is unchanged |

Scripts run from the project root and take these as command-line arguments: the source as the first positional argument, then `--output-root <folder>`, `--previous <folder>`, `--force`. Every path a script writes into a file is relative to the project root and uses forward slashes.

When the source is a folder, process every regular file directly inside it (not in subfolders), sorted by name in code-point order (not the locale's collation), except files whose names start with `.` or `_`.

## 2. Run identity

- `run_id`: the UTC start time of the run, `YYYYMMDDTHHMMSSZ`. One run id for all files processed in one run.
- `run_name`: `YYYY-MM-DD HH:MM UTC: <source file name>`. This is the wiki subsection title.

## 3. Identifying the format

Decide the format from the file's contents, in this order. The extension is used only to report a mismatch. Tests 4 to 6 search the whole file. Tests 7 to 11 look at the first 64 KiB after removing a UTF-8 byte order mark and leading whitespace (space, tab, CR, LF).

| # | Test | Format | What happens |
|---|---|---|---|
| 1 | Name starts with `~$` | `lock_file` | Skipped. Info `file.lock_file`: the workbook is probably open in Excel |
| 2 | File is 0 bytes | `empty` | Error `file.empty` |
| 3 | Starts with bytes `50 4B 03 04` or `50 4B 05 06` (ZIP) | see 3a to 3d | If the ZIP's entry list cannot be read: format `damaged`, error `file.damaged` |
| 3a | ZIP has `xl/workbook.xml` | `xlsx`, or `xlsm` if it also has `xl/vbaProject.bin` | Extracted |
| 3b | ZIP has `xl/workbook.bin` | `xlsb` | Error `file.unsupported_format` |
| 3c | ZIP has an entry `mimetype` containing `application/vnd.oasis.opendocument.spreadsheet` | `ods` | Extracted if the language has an ODS reader installed, otherwise error `file.unsupported_format` |
| 3d | Any other ZIP | `zip` | Error `file.unsupported_format` |
| 4 | Starts with bytes `D0 CF 11 E0 A1 B1 1A E1` (OLE2) and contains `EncryptionInfo` in UTF-16LE | `encrypted` | Error `file.encrypted` |
| 5 | OLE2 and contains `Workbook` or `Book` in UTF-16LE | `xls` | Extracted if the language has an XLS reader installed, otherwise error `file.unsupported_format` |
| 6 | Any other OLE2 file | `ole` | Error `file.unsupported_format` |
| 7 | Starts with `<html`, `<!doctype html` or `<table` (any case) | `html` | Error `file.unsupported_format`: a web page saved with a spreadsheet extension |
| 8 | Starts with `<?xml` and the first 64 KiB contain `urn:schemas-microsoft-com:office:spreadsheet` | `spreadsheetml2003` | Error `file.unsupported_format` |
| 9 | Starts with `{` or `[` | `geojson` if it parses as JSON with top-level `"type": "FeatureCollection"`, else `json` | Not a workbook. Warning `json.invalid` if it does not parse |
| 10 | First 64 KiB contain a NUL byte | `binary` | Error `file.unsupported_format` |
| 11 | Anything else | `tsv` if the first line has more tabs than each of `,` `;` `|`, otherwise `csv` | Not a workbook. Checked as in section 4 |

Expected extensions: `xlsx` for xlsx, `xlsm` for xlsm, `xls` for xls, `ods` for ods, `xlsb` for xlsb, `csv` or `txt` for csv, `tsv`, `tab` or `txt` for tsv, `geojson` or `json` for geojson, `json` for json, `html` or `htm` for html, `xml` or `xls` for spreadsheetml2003, and `xlsx`, `xlsm`, `xlsb` or `xls` for encrypted. Any other extension: warning `file.extension_mismatch` (compare in lower case). Formats not in this list (lock_file, empty, damaged, zip, ole, binary) are not checked, and `extension_matches` is `null`.

## 4. Files that are not workbooks

They are checked and logged but not extracted, and no output folder is made.

- **csv / tsv:** warning `csv.not_utf8` if the file is not valid UTF-8. Parse it with a real CSV parser using the detected delimiter; warning `csv.ragged_rows` with the count of rows whose field count differs from the first row's.
- **geojson / json:** warning `json.invalid` if it does not parse.

These are the only findings for such files. Status: `not_a_workbook` (or `skipped` for lock files). One line in the run log (section 15).

## 5. Workbook structure (xlsx and xlsm)

Read from the package parts, whichever library reads the cells:

- `xl/workbook.xml`: each `<sheet>` element, in document order, gives the sheet name, its position (1, 2, ...), its relationship id, and its visibility from the `state` attribute (`visible` when absent, `hidden`, `veryHidden`). `<workbookPr date1904="1">` or `"true"` means the 1904 date system.
- `xl/_rels/workbook.xml.rels`: maps each relationship id to its part. A sheet whose relationship type does not end in `/worksheet` (a chartsheet, dialogsheet or macrosheet) is skipped with info `workbook.non_worksheet_skipped`.
- Each worksheet part:
  - error cells: `<c>` elements with `t="e"`;
  - formulas without a value: `<c>` elements that contain `<f` but no `<v>` with content, and are not error cells;
  - merged ranges: elements named exactly `mergeCell` (not the `mergeCells` wrapper).

For `xls` and `ods` these three counts are `null` (not checked) and every sheet is `visible` unless the library reports otherwise. They are also `null` for a sheet that could not be read (`sheet.read_failed`).

No sheets at all: error `workbook.no_sheets`.

## 6. Reading a sheet

1. **Cell types.** Every cell is one of: `text`, `number`, `date`, `boolean`, `empty`.
   - A number whose number format is a date or time format is a `date`: built-in format ids 14 to 22, 27 to 36, 45 to 47, 50 to 58 and 71 to 81, or a custom format code that, in any of its `;` sections, after removing quoted text, `\`-escaped characters and `[...]` parts other than `[h]`, `[m]`, `[s]`, contains `d`, `m`, `y`, `h` or `s` in any case. This is readxl's rule (checked with readxl 1.5); use a library's own detection only if it gives the same result.
   - A zero-length text, an error cell and a formula with no cached value are all `empty`.
   - A formula with a cached value has the type of that value.
2. **The table** is the smallest rectangle that holds every non-empty cell. Its first row is the header; the rest are data rows. Fully empty rows inside the rectangle are kept (count them in `empty_rows_inside`). Nothing outside the rectangle is written.
3. A sheet with no non-empty cell: warning `sheet.empty`, no CSV. A table with a header but no data rows: warning `sheet.no_data_rows`, CSV with the header only.
4. If a sheet cannot be read, for any reason: error `sheet.read_failed` for that sheet, no CSV, and carry on with the other sheets. **A failing sheet never stops the run.**

## 7. Writing values

Each cell becomes text exactly as follows. Header cells follow the same rules.

| Type | Written as |
|---|---|
| empty | nothing (an empty field) |
| text | the text exactly as stored: no trimming, no case change, no cleaning |
| number | C `printf` format `%.15g` (Python `'%.15g' % x`, R `sprintf("%.15g", x)`). So `29` not `29.0`, `0.03666`, `1e-05`. Write `-0` as `0` |
| date with no time part, after rounding | `YYYY-MM-DD` |
| date with a time part | `YYYY-MM-DDTHH:MM:SS`, rounded to the nearest second, halves rounded up |
| time only (serial from 0 to below 1) | `HH:MM:SS` |
| boolean | `TRUE` or `FALSE` |

**Date serials.** Which rule applies depends on the whole-day part of the serial. In the 1900 date system, serials 1 to 59 count from 1899-12-31; serial 60 is 29 February 1900, which does not exist (Excel's leap-year bug), and is written as empty; serials from 61 count from 1899-12-30. In the 1904 date system, serials count from 1904-01-01. This is what readxl does. Rounding is to the nearest second of the time of day, halves up; a value within a millisecond of a half second may still round differently in two libraries, which real exports practically never contain.

## 8. CSV format

- UTF-8 without a byte order mark. Comma delimiter. Every line, including the last, ends with a single LF (`\n`).
- A field is quoted with `"` if, and only if, it contains a comma, a double quote, a CR or an LF. Double quotes inside a quoted field are doubled. No other field is quoted, including empty fields and fields with leading or trailing spaces. A row of one empty field is an empty line, not `""`.
- Every row has exactly as many fields as the header.

Library CSV writers differ in what they quote, in line endings and in how they print numbers. Check yours against these rules (see the language notes), or write a small quoting function.

## 9. File names

The CSV for a sheet is `<file name>.csv` in the output folder (section 10), where the file name is the sheet name with:

1. each of `\ / : * ? " < > |` and each control character (U+0000 to U+001F) replaced by `_`;
2. leading spaces, and trailing spaces and dots in any mix, removed (spaces here means U+0020);
3. `_` appended if the result is a Windows reserved name (`CON`, `PRN`, `AUX`, `NUL`, `COM1` to `COM9`, `LPT1` to `LPT9`, any case);
4. `sheet_<position>` used if the result is empty.

Assign file names to all worksheets in position order before reading any of them. Info `sheet.file_name_changed` when the file name from steps 1 to 4 differs from the sheet name. If two sheets give the same file name, ignoring the case of ASCII letters A to Z only, the later one gets `__<position>` appended and warning `sheet.file_name_collision`.

## 10. Output folder

The output folder is `<output root>/<source file name without its extension>/`. With the default output root:

```text
outputs/
  02_extract/                       the output root
    _extraction_log.csv             one line per file per run (section 15)
    <source file name without its extension>/    the output folder
      <sheet>.csv                   one per extracted sheet
      _manifest.json                the run record (section 13)
      _extraction_advisory.md       the advisory for people (section 14)
      _wiki_entry.md                the wiki log entry for this run (section 16)
```

The run files start with `_`, so they sort apart from the CSVs.

Rules for replacing an earlier run in the same folder:

- Write each file to a temporary name in the same folder, then rename it over the old one.
- Delete a CSV that the `_manifest.json` already in this output folder lists but this run did not write (its sheet was dropped or failed): info `output.stale_csv_removed`, one per file, with `sheet` set to the sheet name from that run record. Downstream steps must never pick up a CSV from an earlier run by mistake.
- Never delete any other file. Files in the output folder that neither run wrote, ignoring names that start with `.`: warning `output.unknown_files`, with the count.
- If the source could not be extracted at all (status `not_extracted`), write only `_extraction_advisory.md` and `_wiki_entry.md`. Leave the CSVs and `_manifest.json` of the last good run as they are, and say so in the advisory.

**Unchanged source.** If this folder already has a `_manifest.json` with the same `spec_version`, the same source `sha256`, the same script `sha256`, and every CSV it lists is present, and force is off: rewrite nothing, status `unchanged`, info `file.unchanged`, add a line to the run log and report it.

## 11. Checks on each extracted sheet

### Header

| Check | Level | Count |
|---|---|---|
| `sheet.header_blank` | warning | Header cells that are empty |
| `sheet.header_duplicate` | warning | Non-blank header cells whose text equals an earlier header cell's (blank headers are counted only by `sheet.header_blank`) |
| `sheet.header_padded` | warning | Header cells that start or end with a padding character |
| `sheet.hidden` | warning | 1, when visibility is `hidden` or `veryHidden`. The sheet is still extracted |
| `sheet.error_cells` | warning | Error cells (written as empty) |
| `sheet.formulas_without_value` | warning | Formula cells with no cached value (written as empty) |
| `sheet.merged_ranges` | info | Merged ranges (only the top-left cell holds the value) |
| `sheet.empty_rows_inside` | info | Fully empty rows inside the table |
| `sheet.roundtrip_mismatch` | error | Set when reading the written CSV back (all fields as text) does not give the same header, row count and column count. The CSV is then deleted and the sheet counts as not extracted |

Padding characters are space, tab, CR, LF and no-break space (U+00A0). Use exactly this set in every language: built-in "whitespace" classes differ between languages.

### Column profile

Column checks apply only to tables with at least one data row (a header-only sheet gets `sheet.no_data_rows` and nothing else). A blank header cell is `""` in `header` and in the profile's `name`.

For every column, count the data cells of each type: `text`, `number`, `date`, `boolean`, `empty`. For text cells, also count:

- `numeric_text`: after removing padding characters, matches `^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]+)?$`;
- `date_text`: after removing padding characters, matches `^[0-9]{4}-[0-9]{2}-[0-9]{2}([ T][0-9]{2}:[0-9]{2}(:[0-9]{2})?)?$` or `^[0-9]{1,2}[/.-][0-9]{1,2}[/.-][0-9]{2,4}$`;
- `padded_text`: starts or ends with a padding character.

Use `[0-9]`, not `\d`: in some languages `\d` also matches non-Latin digits.

`dominant_type` is the non-empty type with the highest count, ties broken in the order text, number, date, boolean; `empty` if the column has no non-empty cell.

| Check | Level | Count |
|---|---|---|
| `column.all_empty` | warning | 1 |
| `column.mixed_types` | info | Non-empty cells not of the dominant type, when above 0 |
| `column.numbers_as_text` | info | `numeric_text`, when above 0 |
| `column.dates_as_text` | info | `date_text`, when above 0 |
| `column.padded_text` | info | `padded_text`, when above 0 |

A column is named by its header text in findings, or `column <n>` (its position) when the header is blank.

### Data dictionary

A sheet is the data dictionary when its name contains `dictionary` (any case) and its header has a column named `sheet` and a column named `column`, `variable` or `field` (any case, padding removed). If several sheets qualify, use the first by position; if several header cells are named `column`, `variable` or `field`, use the first in header order. Rows with a blank column name describe a whole sheet. Compare names exactly, after removing padding. Column checks apply only to sheets the dictionary mentions.

| Check | Level | One finding per |
|---|---|---|
| `dictionary.sheet_missing` | warning | Sheet named in the dictionary but not in the workbook (the finding's `sheet` is the missing sheet's name) |
| `dictionary.column_missing` | warning | Sheet with documented columns missing from its header (count, names in the message) |
| `dictionary.sheet_undocumented` | info | Worksheet not mentioned in the dictionary, other than the dictionary itself, whether or not it was extracted |
| `dictionary.column_undocumented` | info | Sheet with header columns the dictionary does not list (count, names in the message) |

## 12. Comparing with the previous run

**Series and extract date.** The extract date is the first date in the file name written as `YYYY-MM-DD`, `YYYY_MM_DD` or `YYYYMMDD`: a real calendar date in 1900 to 2099, with the same separator in both places, and not preceded or followed by another digit. The series is the file name with that date replaced by `*`, for example `outbreak_data_*.xlsx`. A file name with no date is its own series.

**Which run is "previous", first match wins:**

1. the folder given in the `previous` setting (if it has no `_manifest.json`, there is no previous run);
2. `_manifest.json` in this file's own output folder;
3. among `<output root>/*/_manifest.json` with the same series and a different source file: if the file name has an extract date, the one with the latest extract date before it (ties: the latest `run_id`); if it has none, the one with the latest `run_id`.

The comparison runs only when this run wrote at least one CSV. No previous run: info `compare.first_run`.

**What is compared:**

| Check | Level | One finding per |
|---|---|---|
| `compare.source_changed_in_place` | warning | Same file name and output folder, different `sha256` |
| `compare.sheet_dropped` | warning | Sheet in the previous run, not in this one |
| `compare.sheet_added` | info | Sheet in this run, not in the previous one |
| `compare.sheet_renamed` | warning | A dropped and an added sheet with identical headers (same names, same order). Reported as a possible rename instead of a drop and an add; the finding's `sheet` is the new name. Pair them in position order |
| `compare.sheet_order_changed` | info | Run, when sheets present in both are in a different order |
| `compare.column_dropped` | warning | Sheet with columns no longer present (count, names in the message) |
| `compare.column_added` | info | Sheet with new columns (count, names in the message) |
| `compare.column_order_changed` | info | Sheet whose shared columns are in a different order |
| `compare.column_type_changed` | warning | Column whose `dominant_type` changed (both old and new in the message) |
| `compare.rows_decreased` | warning | Sheet with fewer data rows (count is the decrease) |
| `compare.rows_increased` | info | Sheet with more data rows (count is the increase) |
| `engine.language_changed` | info | Run, when the previous run used another language. The comparison still holds |
| `engine.script_changed` | info | Run, when the script's `sha256` differs from the previous run's |

Column comparisons apply only to sheets extracted in both runs. Columns are matched by name, using the first occurrence of each non-blank name; blank names are ignored. A sheet that failed this time is not "dropped": its `sheet.read_failed` error already covers it.

## 13. Run record: `_manifest.json`

UTF-8 JSON, keys in this order. Counts are integers; unknown values are `null`. Indentation and line breaks do not matter: run records are compared by content.

```json
{
  "spec_version": "1.0",
  "run_id": "20261210T150400Z",
  "run_name": "2026-12-10 15:04 UTC: outbreak_data_2026-04-29.xlsx",
  "status": "complete_with_advisories",
  "engine": {
    "language": "R",
    "language_version": "4.6.1",
    "libraries": {"readxl": "1.5.0.1"},
    "script": "scripts/extract_workbook.R",
    "script_sha256": "..."
  },
  "source": {
    "file": "outbreak_data_2026-04-29.xlsx",
    "path": "data-scenario-B/raw/outbreak_data_2026-04-29.xlsx",
    "bytes": 4012345,
    "sha256": "...",
    "format": "xlsx",
    "extension_matches": true,
    "series": "outbreak_data_*.xlsx",
    "extract_date": "2026-04-29",
    "date_system": "1900"
  },
  "output_folder": "outputs/02_extract/outbreak_data_2026-04-29",
  "previous_run": {"run_id": "...", "run_name": "...", "manifest": "outputs/02_extract/.../_manifest.json", "source_file": "...", "sha256": "..."},
  "totals": {"sheets_in_file": 9, "sheets_extracted": 9, "rows_extracted": 63791, "errors": 0, "warnings": 0, "infos": 0},
  "sheets": [
    {
      "position": 1,
      "name": "linelist",
      "visibility": "visible",
      "csv": "linelist.csv",
      "extracted": true,
      "rows": 52957,
      "columns": 18,
      "header": ["id", "case_name", "..."],
      "empty_rows_inside": 0,
      "error_cells": 0,
      "formulas_without_value": 0,
      "merged_ranges": 0,
      "column_profile": [
        {"position": 1, "name": "id", "dominant_type": "text", "text": 0, "number": 0, "date": 0, "boolean": 0, "empty": 0, "numeric_text": 0, "date_text": 0, "padded_text": 0}
      ]
    }
  ],
  "findings": [
    {"level": "warning", "check": "sheet.hidden", "sheet": "facilities", "column": null, "count": 1, "message": "Sheet is hidden in Excel. It was extracted."}
  ]
}
```

- `csv` is the CSV's file name in the output folder.
- `previous_run` is `null` on a first run. `sheets` lists every sheet in the workbook, extracted or not. A sheet that was not extracted has `csv`, `rows`, `columns`, `header`, `empty_rows_inside` and `column_profile` set to `null`.
- `findings` are ordered errors, then warnings, then infos; within a level by sheet position (file-level findings first), then column position; ties in the order found. File-level findings have `sheet: null`. A finding whose table gives no count has `count: 1`.
- `totals.errors`, `totals.warnings` and `totals.infos` count findings, not the sum of their `count` values.
- `status`:

| Status | When |
|---|---|
| `complete` | At least one CSV written, no errors or warnings |
| `complete_with_advisories` | At least one CSV written, at least one warning, no errors |
| `partial` | At least one CSV written, at least one error |
| `not_extracted` | No CSV written, for any reason: a file-level error, every sheet failed, or every sheet was empty |
| `unchanged` | Section 10, unchanged source |
| `not_a_workbook` | Section 4 |
| `skipped` | Lock file |

## 14. Advisory: `_extraction_advisory.md`

Markdown, in this order:

1. `# Extraction advisory: <source file name>`
2. One paragraph: run name, status label, `<n> of <m> sheets extracted, <rows> data rows`, and what it was compared with (the previous run name, or "no previous run (first run)").
3. `## Needs attention`: one bullet per error and warning, most severe first, each saying what was found, where (sheet, column), how many, and what a person should do. Or the line "Nothing needs attention."
4. `## Sheets`: a table with columns Sheet, CSV, Rows, Columns, Visibility, Notes. Notes lists the check names of the findings about that sheet that have no column. Escape `|` in cells as `\|`.
5. `## Changes since the previous run`: one bullet per `compare.*`, `engine.*` and `output.stale_csv_removed` finding. With no previous run: "First run: this run is the reference for the next one." With a previous run and no such finding: "No changes to sheets, columns or row counts."
6. `## Column notes`: the info findings for columns, grouped by sheet, as bullets.
7. `## Rerun`: the command as it was run, from the project root.
8. A final line: "Counts and names of sheets and columns only. This file never contains cell values."

Status labels: Complete; Complete, with advisories; Partial: some sheets were not extracted; Not extracted; Unchanged since the previous run; Not a workbook; Skipped.

## 15. Run log: `_extraction_log.csv`

In the output root. One line per processed file per run, appended; header written when the file is created. Same CSV rules as section 8. A field that does not apply is empty: the three sheet and row counts when no sheet list was read (lock files, files that are not workbooks, file-level errors), and `sha256` of a lock file. An `unchanged` line copies `sheets_in_file`, `sheets_extracted` and `rows_extracted` from the existing run record, has 0 errors, 0 warnings and 1 info (`file.unchanged`), and its `previous_run_id` is that record's `run_id`. Columns, in order, with no spaces in the header line:

`run_id, run_name, source_file, format, status, sheets_in_file, sheets_extracted, rows_extracted, errors, warnings, infos, previous_run_id, language, sha256`

## 16. Wiki entry: `_wiki_entry.md`

The block the agent pastes into the wiki log. Not written for `unchanged`, `not_a_workbook` or `skipped`.

```markdown
### <run name>

- **Status:** <status label>. <n> of <m> sheets extracted, <rows> data rows. Data extract date: <D Month YYYY, or "not in the file name">.
- **Compared with:** <previous run name>, or no previous run (first run).
- **Changes:** <one short clause per compare finding, joined with semicolons>, or none.
- **Needs attention (Open):** followed by nested bullets, one per error or warning. When there are none, the line is `- **Needs attention:** nothing.`
- **Notes:** <short summary of the info findings, grouped: for example "dates stored as text in 8 columns of `linelist`">.
- **Advisory:** `<path to _extraction_advisory.md>`. Script: `<script path>` (<language>).
```

## 17. Script behaviour

- **Header comment** at the top of the script: generated by the data-extraction-skill, spec version, date generated, language, and the usage line.
- **Never stop on a data problem.** A bad file or sheet becomes a finding and the run moves on. Exit with code 0 whenever the run finishes. A non-zero exit means the script itself has a bug.
- **Console output:** one line per file: status, file name, sheets extracted of total, rows, errors, warnings, and the path of the advisory.
- **No cell values outside the CSVs.** The advisory, run record, run log, wiki entry and console output contain only file, sheet and column names, types and counts. The data contains personal data.
- **Install nothing.** If a library is missing, stop before running and tell the user what is needed.

## 18. Conformance checks

After the first run of a newly written script, the agent checks:

1. For every extracted sheet, the CSV parses to `rows + 1` records of `columns` fields each. A record spans several lines when a text contains a line break; an empty line is one empty field.
2. A sample of number cells is written without `.0`, dates as `YYYY-MM-DD`, and text with its padding kept.
3. `_manifest.json` has every key in section 13, in order, with the `status` the findings imply.
4. The advisory, run log, wiki entry and console output contain no cell values. Search them for a few values taken from a name or id column.
5. Running the script again on the same file reports `unchanged` and changes no file's modification time except `_extraction_log.csv`.
