# Published Dataset

The one dataset Domain 1 hands to Domains 2 to 4, and how the pipeline stays independent of any particular scenario. Status: **Proposed** (P27 to P30 in the [Decision Log](../Project/Decision-Log.md)), 11 December 2026.

[[_TOC_]]

## Why

The integration graph (`scenario_b_pipeline_graph.html`, from an end-to-end run on 11 December 2026) found that Domain 1's cleaned output could not be used by Domains 2 to 4. The cleaned files carried `<column>__clean` names and had their name columns stripped, so the contact, serosurvey and line-list tables no longer joined. Every analysis fell back to the organisers' processed file and removed duplicates again on its own, each in its own way. The analyses then disagreed on the number of records, and none of Domain 1's work reached them.

The fix is not to imitate the processed file: the next scenario may have no such file, and other sheets and columns. The fix is a published dataset described by its own schema, built from what a person approved at the mapping checkpoint.

## What is published

`export-data/scripts/publish_dataset.py` writes `outputs/12_export/published/`:

| File | Contents |
|---|---|
| `<table>.csv` | One per mapping config. Columns under their cleaned names (`target_column`), in mapping order, with no pipeline columns |
| `published_<extract date>.xlsx` | The same tables as sheets, with real dates and numbers |
| `schema.json` | For every table: its columns with type, **role** and pseudonymisation, its record id, its row count; and every declared **join** |
| `_data_dictionary.csv` | Table, column, role, type, pseudonymised, link and description of every published column |
| `_record_map_<table>.csv` | Each published row's record key in the pipeline and its rows in the raw data (provenance, no values) |
| `publish_manifest.json` | Each table's source file and checksum, rows, which columns were tokenised or recovered |

Rules:

- **Sources.** Per table, the first of `09_pii` (pseudonymised), `08_dedup`, `07_clean_data`. Reference and metadata tables may come from `02_extract`. Per column, the cleaned value (`<name>__clean`) where there is one.
- **Duplicates are removed once,** in Domain 1. The record id is unique in every published table.
- **Identifiers become tokens that still join.** A column marked as personal data holds a pseudonymous token computed as `pii-redaction` computes it. The same person gets the same token in every table, so a contact's `from` still finds the case it names. A column the cleaning stripped is recovered from the extracted table and tokenised. That needs `pii-redaction`'s key, which the publisher never creates.
- **Nothing is guessed.** A table or column with no source, or a column without a role, stops the publisher. Nothing is filled in.

## Roles: finding columns by meaning, in any scenario

`pipeline-harness/references/roles.yaml` lists what a column can **mean**: `record_id`, `person_name`, `person_link`, `classification`, `onset_date`, `report_date`, `test_date`, `outcome`, `area_l1`, `area_l2`, `age`, `sex`, `count`, `share`, `date`, ... and `other` when none fits. Each role states the types that fit it: a date role holds dates, a count holds numbers.

At the mapping checkpoint, every column gets a `semantic_role`, and every column that refers to a row of another table gets a `links_to` (`<table>.<column>`). This is mapping config schema 1.1; `data-mapping-configs` proposes the roles and a person confirms them with the other decisions. The published `schema.json` carries them. A later skill asks "which column is the onset date?" or "which column links contacts to cases?" and gets the answer from the schema, whatever this scenario calls them. `rt-estimation/scripts/prepare_rt_inputs.py` is the first adapter built this way: it finds cases, onsets, exposure windows, test results and infector–infectee pairs by role alone.

## What the gate checks

`harness.py gate export` recomputes from the approved mapping configs, the sources and `roles.yaml`, never from the publisher's own manifest:

| Obligation | In words |
|---|---|
| `every_table_listed` | The published tables are exactly those of `schema.json`, which are exactly the mapping configs |
| `schema_is_the_approved_mapping` | Every column has the name, role, link and pseudonymisation the mapping config states |
| `every_column_has_a_role` | Every column has a role from `roles.yaml` and a type |
| `plain_columns_only` | No `__clean`, `__raw`, `row_id`, `record_uid` or similar is published; headers equal the schema |
| `one_row_per_record` | Record ids are unique |
| `content_equals_sources` | Every row and every value equals its source |
| `identifiers_pseudonymised` | Personal-data columns hold tokens, and one source value always gives one token, different values different tokens |
| `links_preserved` | Every declared join links at least as many rows as it did in the sources |
| `workbook_equals_csv` | The workbook holds exactly the CSV tables |
| `reference_layout_if_given` | Optional: if the run names a reference layout (`harness.py set reference_schema=<file>`), the tables and columns equal it |

The semantic set `published` adds: every column has exactly one known role, the declared type fits the role, every person link declares its target, and every link points to a column that identifies a person or a record in a published table.

On the scenario B workbook, with the deduplication fixture as source, the published dataset passed all 19 obligations and the semantic set. The three declared links joined exactly as well after tokenising as before.

## One denominator for Domains 2 to 4

In an end-to-end run (`harness.py set analysis_input=export`), each Domain 2 to 4 skill reads the published dataset and does **not** remove duplicates again. After it runs, the pipeline records what it read:

```bash
python .agents/skills/pipeline-harness/scripts/harness.py inputs descriptive --skill B2_epi_case-counts \
  --dataset outputs/12_export/published/linelist.csv --records linelist=<rows it loaded>
```

The gate's obligation `one_denominator` then requires that the file is the published one, unchanged since it was read, and that the record count equals the published count. Case-definition filters applied later in an analysis are not counted here; a second de-duplication is. Probe `one_denominator` shows a stage that used fewer records being stopped.

## Scenario-agnostic inputs

Nothing in the harness names a scenario's files any more. The input folders are run settings:

```bash
python .agents/skills/pipeline-harness/scripts/harness.py init --set raw_dir=<raw export folder> \
  --set processed_dir=<processed folder, if any> --set briefing=<briefing file>
```

Both folders become read-only for the run. Raw data may be Excel workbooks or CSV files; the validators read either. The defaults in `layout.yaml` point at scenario B. Probe `other_scenario` starts a run on a made-up scenario: two CSV files with different names and columns, in another folder. There the layout still proves, the folders are protected, and a name leaking into an analysis table is still caught.

## Domain 2 to 4 skills: what to change

| Change | Why |
|---|---|
| Read `outputs/12_export/published/` (or a file in it) when the pipeline runs end to end | One cleaned, de-duplicated dataset for all |
| Find columns through `schema.json` roles, not names | Works on the next scenario unchanged |
| Do not de-duplicate again; report the rows loaded | One denominator |
| Write to the folder `harness.py paths` gives | Layout; the skills' own defaults are outside it |

The fixes already made in the skills:

- The shared loader of `nowcasting`, `forecasting` and `severity-estimation` (`load_surveillance_data.R`) skipped any file whose path contained `outputs`. That made the published folder unreadable; the skip list now applies only below the folder being scanned. Tested with R: the published folder went from 0 readable files to 19, and the project root still skips `outputs/`.
- `rt-estimation` has `prepare_rt_inputs.py`. Its files ran through the skill's own `fit_delay.R` and `estimate_rt.R`.
- `teamb4-sitrep` embedded every confirmed case's age, per ward, in the page, and stamped the build day as the extract date. The sitrep team fixed both on day two (PR #28: ages as counts in five-year bands per area, extract date as `--extract-date`). The gate's new obligation `no_record_level_arrays` finds all 30 per-ward age lists in a page built by the old code, and none in a page built by the current one, so the problem cannot come back unnoticed.
