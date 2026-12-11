# FAIR Package

The run ends as an RO-Crate: one self-describing folder that others can find, open, check and reuse without us. Status: **Proposed** (P25 in the [Decision Log](../Project/Decision-Log.md)), 11 December 2026. Skill: `fair-package`. Adapted from AJ's `fair-package` stage.

[[_TOC_]]

## What is in it

`outputs/90_package/crate/` follows RO-Crate 1.2 and the Process Run Crate profile (0.5). Files keep their paths from the project, so anyone who knows the layout knows where to look.

| Part | Contents |
|---|---|
| Inputs | the briefing and the boundary files, copied; the workbooks described by path, size and sha256, not copied (see below) |
| Pipeline records | `outputs/00_pipeline/`: settings, input manifest, run manifest, stage records, validation results, every `.smt2` file with Z3's answers, semantic results, approvals, the hash-chained log. `pii_fingerprints.json` is never included |
| Stage outputs | every stage that passed its gate, as it was gated |
| Data dictionary | every column of a published Domain 1 table is a `variableMeasured`, with the description from the workbook's data dictionary and the type from the mapping config |
| Research materials | `materials/skills/<skill>/`: every skill that ran, the harness, the semantic layer and this skill |
| Provenance | a `CreateAction` per stage (its skill as instrument, the upstream folders and inputs as object, its folder as result), a `CreateAction` per gate (the harness, with its validation and formal files), a `ReviewAction` per approval with the person's name |
| Formal re-check | `formal/verify_formal.py` re-runs every obligation in every `.smt2` file and compares with the recorded answer |
| Metadata | `ro-crate-metadata.json` (title, description, date, licence, creators, keywords, profile; size, media type and sha256 of every file) and `ro-crate-preview.html` |

## Row-level data

By default (`row_level_data: reference_only`) no row-level file goes into the crate: the raw and processed workbooks, and the CSV, Excel and Parquet files of the row-level stages (`02_extract`, `05` to `10`, `12_export`). Each appears as a `#withheld/<path>` entity with its size and sha256, so a holder of the data can show it is the same file. Including them is a person's decision (`row_level_data: include`), and even then the pseudonymised export, not the raw data, is what should be shared.

## Decisions that are a person's

The licence, the creators, whether row-level data are included, and whether and where the crate is published. The skill refuses to build without `title`, `description`, `license` (an IRI), `creators` and `keywords` in the run settings, and proposes only the descriptive fields itself.

## Checking it

`harness.py gate package` recomputes every checksum and size from the files, checks that the File entities are exactly the files in the crate, that no row-level file slipped in, that every gated stage has a `CreateAction` and every approval a `ReviewAction`, scans everything for identifying values, and runs the SHACL shapes of set `crate`. From the crate's folder anyone can then re-run the proofs:

```bash
python formal/verify_formal.py      # uses the z3 command if installed, else the z3-solver package
```

In the probe `package_end_to_end` (aims, extraction and mapping gated and approved), the gate passed, `verify` was OK, and `verify_formal.py` reproduced every recorded Z3 answer. Probe `package_row_level_leak` copies one extracted CSV into a crate built with the default policy: the gate fails on `row_level_policy_respected`.

## Limits

- The package stage's own gate result cannot be inside the crate (a crate cannot hold the checksum of its own check); it stays in `outputs/00_pipeline/`.
- Domain 2 to 4 tables carry no `variableMeasured`: there is no data dictionary of analysis outputs yet (open question T20).
- Not yet run through an external validator (`roc-validator`); do that before any deposit.
