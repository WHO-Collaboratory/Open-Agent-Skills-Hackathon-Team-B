---
name: fair-package
description: Packages a gated pipeline run as an RO-Crate 1.2 (Process Run Crate) with data, data dictionary, research materials, provenance per stage and approval, and the Z3 formalisation. Row-level data withheld by default. Use to make a run FAIR or prepare it for deposit.
---

# FAIR package: the run as an RO-Crate

One self-describing folder that someone else can open, check and reuse without the people who
ran the pipeline: what went in (by checksum), what each stage made, which skill made it, which
gate checked it, who approved it, and the formal results anyone can re-run. Adapted from AJ's
`fair-package` stage (epi-pipeline v0.2).

## Inputs
- Required: a pipeline run with gated stages (`outputs/00_pipeline/stages/`).
- Required, decided by a **person**, in `outputs/00_pipeline/settings.json` → `fair`:
  `title`, `description`, `license` (an IRI), `creators` (`[{"name": ..., "orcid": ...}]`),
  `keywords`. Set with `harness.py set 'fair={...}'` once the person has said what they are.
- `row_level_data`: `reference_only` (default: row-level files are described by checksum but
  not copied) or `include` (a person's decision, never the agent's).

## Tools and resources
- Python 3, the `pipeline-harness` skill (and `semantic-check` for the gate).
- `scripts/package.py`: builds the crate and checks it.
- `scripts/verify_formal.py`: copied into the crate as `formal/verify_formal.py`; re-runs every
  Z3 obligation of the run and compares with the recorded answers.

## Instructions
1. Check that the stages to package have passed (`harness.py status`). Only passed or approved
   stages go in.
2. If any `fair` field is missing, ask the person for it. Propose a title, description and
   keywords from the aims; never choose the licence, the creators or `include` for them.
3. Run `python .agents/skills/fair-package/scripts/package.py`. Exit 4 means a setting is missing.
4. Gate it: `harness.py gate package`. The gate recomputes every checksum, checks the File
   entities are exactly the files, that no row-level file slipped in, that every stage has a
   CreateAction and every approval a ReviewAction, scans the crate for identifying values, and
   runs the SHACL shapes of set `crate`.
5. Check the formal results travel: from `outputs/90_package/crate/`, run
   `python formal/verify_formal.py`. It must report 0 differences.
6. Tell the user where the crate is, how many files and how many withheld, and that
   **publishing or depositing it is their decision**.

## Outputs
In `outputs/90_package/`:
- `crate/ro-crate-metadata.json`, `crate/ro-crate-preview.html`: the RO-Crate 1.2 descriptor
  and a readable preview.
- `crate/data-scenario-B/...`, `crate/outputs/...`: the files, at the same paths as in the
  project. Row-level files appear as `#withheld/<path>` entities with size and sha256.
- `crate/outputs/00_pipeline/`: settings, manifests, stage records, validation and formal
  results (`.smt2` and Z3's answers), semantic results, approvals, the hash-chained log.
  `pii_fingerprints.json` is never included.
- `crate/materials/skills/<skill>/`: every skill that ran, the harness and this skill.
- `crate/formal/verify_formal.py`.
- `package_report.json`: PASS or FAIL of the builder's own check, files, withheld, stages.

## Success criteria
- `harness.py gate package` passes, and `formal/verify_formal.py` reports 0 differences.
- Every column of a published Domain 1 table is a `variableMeasured` with a description.
- No row-level file is in the crate unless `row_level_data` is `include`.

## Limitations and human review
- The crate's own gate result cannot be inside the crate (it would have to contain its own
  checksum); it stays in `outputs/00_pipeline/`.
- Tables of Domains 2-4 carry no `variableMeasured` yet: there is no data dictionary of
  analysis outputs. Adding one is on the roadmap.
- Not yet validated with an external RO-Crate validator here (roc-validator); do that before
  a deposit. A person decides the licence, the creators, and whether and where to publish.
