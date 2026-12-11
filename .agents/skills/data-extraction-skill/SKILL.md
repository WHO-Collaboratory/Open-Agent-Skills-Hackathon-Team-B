---
name: data-extraction-skill
description: First step of the data pipeline. Identifies and validates the format of a raw data file, then extracts every sheet of an Excel workbook into its own CSV file under outputs/02_extract/<file name>/ (never inside the read-only raw folder), and writes an advisory of problems found and of sheets, columns or rows added or dropped since the previous extraction. Language-agnostic: the agent writes the extraction script in R or Python from a bundled specification. Use when asked to extract, unpack, split or convert an Excel or xlsx workbook or raw data export to CSV, to run the extraction step of the pipeline, or to check a new data extract for changed sheets.
---

# Data extraction

Turn a raw workbook into one CSV per sheet, check the file on the way in, and leave an advisory and a run record so the next extraction can be compared with this one. Extraction does not clean anything: values are written exactly as stored.

The skill ships no code. [references/extraction-spec.md](references/extraction-spec.md) is the contract. You write the script from it in the language chosen in step 2, so that any language gives the same CSV files and the same run record.

## Inputs
- Required: a source file or folder. Default `data-scenario-B/raw/` (every file in it is identified; workbooks are extracted).
- Optional: the language for the script (R or Python, or another the user names); a previous output folder to compare with; force (re-extract an unchanged file).

## Tools and resources
- [references/extraction-spec.md](references/extraction-spec.md): formats, checks, value and CSV rules, run record, advisory, run log, wiki entry. **Read all of it before writing or changing a script.**
- [references/language-notes.md](references/language-notes.md): library choices and known traps in R and Python. Read the part for the chosen language.
- [references/wiki-rules.md](references/wiki-rules.md): how to write to the project wiki.
- A language runtime with an Excel reader, and libraries for ZIP, JSON and SHA-256. Install nothing without the user's agreement.

## Instructions
1. **Locate the project root** (the folder with `data-scenario-B/`) and work from it. Use relative paths everywhere.
2. **Choose the language.** First match wins:
   1. the language the user named;
   2. `outputs/00_pipeline/settings.json` (key `language`), if it exists;
   3. the language of an existing `scripts/extract_workbook.*`, so the pipeline stays consistent between runs;
   4. a language that has an Excel reader installed;
   5. otherwise ask the user, saying what is installed.
3. **Check the runtime and libraries** for that language (see the language notes). If something is missing, stop and tell the user what to install. Do not install it yourself.
4. **Create or reuse the script** at `scripts/extract_workbook.<ext>` in the project root:
   - If it exists and its header names spec version 1.0, reuse it unchanged.
   - If it names an older spec version, tell the user what changed and rewrite it only if they agree.
   - If it does not exist, write it from the specification, with the header comment of spec section 17.
   - `scripts/` is git-ignored in this project, so the script is not committed. If `git check-ignore scripts/` says it is not ignored, mention it in your summary, but do not edit `.gitignore`.
5. **Run it** from the project root with the pipeline's output root, for example `Rscript scripts/extract_workbook.R data-scenario-B/raw --output-root outputs/02_extract` or `python3 scripts/extract_workbook.py data-scenario-B/raw --output-root outputs/02_extract`. `data-scenario-B/` is read-only: nothing is ever written inside it (`pipeline-harness/references/layout.yaml`). It never stops on a bad file or sheet: it extracts what it can and writes an advisory. A crash or non-zero exit is a bug in the script; fix it and rerun.
6. **If you wrote or changed the script in this run, check it** against spec section 18 (conformance). If it fails, fix the script, not the outputs, and rerun.
7. **Update the handover document and the wiki (decisions and caveats).**
   - Append a concise, PII-free entry to `outputs/00_pipeline/transformation_log.md` (and carry forward into the handover report `outputs/00_pipeline/pipeline_summary.md`) listing any extraction **decisions** (language chosen, handling of skipped/changed/hidden sheets, `--force` choices) and **caveats** (warnings/errors from "Needs attention", format issues, numbers/dates stored as text, leading/trailing spaces).
   - If `Documentation/Wiki-Guide.md` exists, follow [references/wiki-rules.md](references/wiki-rules.md): paste each new `_wiki_entry.md` as the first subsection of the "Data extraction log" section and include explicit **Decisions** and **Caveats** bullets (counts and sheet/column names only — never cell values). If the wiki is not there, skip this step and say so.
8. **Report to the user**, briefly:
   - one line per file: status, sheets extracted, rows;
   - everything under "Needs attention" in the advisory, warnings and errors first, in plain words;
   - changes since the previous run;
   - where the CSVs, advisory and script are, and the command to rerun.

   Counts and names of sheets and columns only. Never quote cell values.

## Outputs
For each workbook, in `outputs/02_extract/<file name without extension>/`:
- `<sheet name>.csv`: one per sheet, UTF-8, values as stored.
- `_extraction_advisory.md`: what was found and what needs a person.
- `_manifest.json`: the run record the next run compares with.
- `_wiki_entry.md`: the log entry pasted into the wiki.

Also `_extraction_log.csv` in `outputs/02_extract/` (one line per file per run), the script in `scripts/`, and the wiki entry in `Documentation/Wiki-Guide.md`.

## Success criteria
- Every sheet is either a CSV with the same number of rows and columns as the sheet, or listed in the advisory with the reason it was not extracted.
- The advisory names the previous run it was compared with (or says it is the first run) and lists every sheet, column or row-count change.
- No cell value appears in the advisory, run record, run log, wiki entry or summary.
- Running again on an unchanged file reports "unchanged" and rewrites nothing.
- Nothing was written under `data-scenario-B/`. In a pipeline run, `python .agents/skills/pipeline-harness/scripts/harness.py gate extract` passes: it recounts every sheet's rows, header and non-blank cells from the workbook.
- A script written from the same specification in another language produces byte-identical CSVs.

## Limitations and human review
- **Extraction is not cleaning.** Text such as `2 years` in an age column, dates stored as text and inconsistent codes are written as they are, and counted in the advisory for the cleaning step.
- `.xlsx` and `.xlsm` are always supported. `.xls` and `.ods` only if the chosen language has a reader for them. Other formats get an advisory asking for the file to be saved as `.xlsx`.
- Formulas are exported as their saved values. Comments, images, charts, pivot tables and formatting are not exported.
- A "possible rename" is a guess from identical headers. A person must confirm it.
- The script is written by a model. The conformance checks catch the common errors, not all of them.
- **Before the CSVs are used downstream, a person must review** every warning and error in the advisory, especially dropped sheets or columns, falling row counts and hidden sheets.


## Assumptions Checklist
Record all extraction assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `_extraction_advisory.md` and verify:
- [ ] **Cached formula values (`origin: Data-dictated`)**: Saved Excel formula values reflect intended outputs; formulas are not recalculated during extraction (`handling: Limitation`).
- [ ] **Excel serial date epoch (`origin: Data-dictated`)**: Workbook date serial epoch (`1899-12-30` vs `1904`) verified against sample dates (`handling: Sensitivity`).
- [ ] **Header row & sheet structure (`origin: Data-dictated`)**: Row 1 contains column headers across every sheet and no merged/multi-row headers silently shifted columns (`handling: Sensitivity`).
- [ ] **Zero silent cleaning (`origin: Analyst choice`)**: No value standardisation, imputation, or row drops occurred during extraction (`handling: Sensitivity`).
- [ ] **Sheet-rename heuristic (`origin: Analyst choice`)**: Matching headers across extracts flagged as possible sheet renames are confirmed by a reviewer (`handling: Limitation`).
