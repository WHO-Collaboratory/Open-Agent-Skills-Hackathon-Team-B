# Approaches

Every approach the pipeline uses to make its outputs something decision-makers can depend on, in one place. For each: what it does, what it guarantees, what it does **not** guarantee, and where it lives. Status: **Proposed**, 11 December 2026. Approaches marked *existing* were in the team's skills before this page; *new* ones came with the `pipeline-harness`, `semantic-check`, `fair-package` and `full-pipeline` skills, adapted from AJ's `epi-pipeline` (repository `albertjanvanhoek/Hackathon`).

[[_TOC_]]

## The idea behind all of them

An agent can produce outputs that look right and are wrong. A review of AJ's earlier pipeline showed it could pass every check it ran on itself while its outputs were wrong. Three principles follow, and every approach below serves one of them:

1. **Decide independently of the stage.** A stage never certifies itself. Something else recomputes from the stage's inputs and compares.
2. **State the rule before you look.** Questions, checks and decision rules are written down, and formally checked, before data are processed or results are read.
3. **Leave a trail someone else can re-check.** Every input, output, check, proof and approval is recorded with a checksum, and the whole run can be handed over and verified without us.

## Overview

| # | Approach | Status | Guarantees | Where |
|---|---|---|---|---|
| 1 | Aims in PICOT form, traced to the briefing | existing | every requirement quotes the briefing on the lines it cites; every aim names real columns and lies in the data's time window | `picot-aims` |
| 2 | Twelve data-quality dimensions before any cleaning | existing | every column is checked on every dimension that applies, or marked not applicable with a reason | `dq-dimensions` |
| 3 | Flag first, fix second, keep the raw value | existing | date problems are flagged without changing a cell; cleaning writes `__clean` beside `__raw` and logs every changed cell | `dq-date-flags`, `dq-date-clean`, `dq-data-clean` |
| 4 | Structured file first, readable file only on a Z3 pass | existing | the readable report cannot disagree with what was checked; a missing report means a failed check | Domain 1 skills ([Formal Checks](../Data-Management/Formal-Checks.md)) |
| 5 | One folder layout, proved | new | one folder per stage; a stage reads only earlier stages; Domains 2 to 4 read only published data; nothing written under the input folders | `pipeline-harness` ([Data Layout](Data-Layout.md)) |
| 6 | Stage contracts | new | every contracted output exists, is non-empty and has its columns | `contracts.yaml` |
| 7 | Independent validators | new | counts and changes are recomputed from upstream files, never taken from the stage's own report | `pipeline-harness/scripts/validators/` |
| 8 | Z3 obligations at every gate | new | the facts of 5 to 12 and the stage's own rules hold together, checked by a solver, in a file anyone can re-run | [Stage Gate](Stage-Gate.md) |
| 9 | Input snapshot and run manifest | new | what went in is known by checksum; code, packages, git commit and every skill's digest are recorded | `harness.py init` |
| 10 | Integrity at every gate | new | inputs and every passed stage's outputs are byte-identical to when they were checked; no stray writes | `harness.py gate`, `verify` |
| 11 | Checkpoints with approvals bound to the outputs | new | a person approved exactly the outputs that were gated; any later change voids the approval | `approve.py` |
| 12 | Privacy scan at every gate | new | no identifying value from the raw data appears verbatim in an output that must be free of them | `harness.py gate` |
| 13 | Pseudonymisation with an encrypted vault | existing, changed | names and ids replaced by keyed tokens that still link across tables; originals only in the vault; now on copies, never in place | `pii-redaction` |
| 14 | OWL 2 RL and SHACL beside Z3 | new | the metadata is consistent and linked: columns defined, categories with code lists, aims bound to columns, lineage back to the raw data, checkpoints approved | `semantic-check` ([Semantic Checks](Semantic-Checks.md)) |
| 15a | One published dataset with `schema.json` and column roles | new | Domains 2 to 4 read one cleaned, de-duplicated, pseudonymised dataset whose columns are found by meaning, in any scenario; every declared link still joins | `export-data`, `roles.yaml` ([Published Dataset](Published-Dataset.md)) |
| 15b | One denominator | new | every analysis used the published record count; nobody de-duplicated again | `harness.py inputs`, gate |
| 15 | FAIR package (RO-Crate 1.2) | new | one folder with data or their checksums, dictionary, materials, provenance per stage and approval, and re-runnable proofs | `fair-package` ([FAIR Package](FAIR-Package.md)) |
| 16 | Analytical integrity audit | existing | no data leakage in hindcasts, real estimation, honest calibration, models beat naive baselines | `modeling-audit`, P11 and P13 |
| 17 | Uncertainty and human review of results | existing | uncertainty is propagated and stated; a separate review file helps a person judge a result | `uncertainty-analysis`, `human-review-report` |
| 18 | Agent guardrails | new | an agent cannot casually write to inputs, records or the gate, or approve a checkpoint | [Guardrails](Guardrails.md) |
| 19 | Fault probes | new | each guard is shown to catch the error it is for | [Fault Probes](Fault-Probes.md) |
| 20 | Baseline and versioned skill tests | existing | each skill version is compared with a no-skill baseline in its own worktree | `ai-hackathon-testing` |

## 1. Aims in PICOT form, traced to the briefing

Approach 5 and 15a together make the pipeline **scenario-agnostic**: the input folders are run settings, and columns are found by their role, not their name ([Published Dataset](Published-Dataset.md#scenario-agnostic-inputs)).

`picot-aims` reads the briefing, extracts the requirements with their exact words and line numbers, and states each aim as Population, Intervention, Comparison, Outcome and Time, linked to columns of the data dictionary. A Z3 check (40 rules for one aim on the briefing) must pass before `formalized_aim.md` is written. The `aims` stage is a **checkpoint**: the question is fixed and approved before any data are processed. This is the counterpart of AJ's PECO question, locked before the data.

Not guaranteed: that the aims are the right questions. A person decides that at the checkpoint.

## 2. Twelve data-quality dimensions before any cleaning

`dq-dimensions` lists every way the data could be wrong (structure, representation, validity, completeness, dependent completeness, uniqueness, within-record and cross-sheet consistency, plausibility, timeliness, agreement with the briefing, personal data) and checks each one on every column and sheet. Z3 proves the checks are complete and their rules consistent. See [Data Management](../Data-Management.md#the-12-dimensions).

## 3. Flag first, fix second, keep the raw value

Date problems are flagged without changing anything (`dq-date-flags`, flag-only). Cleaning (`dq-date-clean`, `dq-data-clean`) then writes the cleaned value **next to** the raw one (`<col>__raw`, `<col>__clean`), logs every changed cell with its rule and reason, and lists what it could not resolve. This is AJ's split between a full ledger of transformations and a short list of decisions for a person.

The gate now checks the ledger independently: the `clean_dates` validator reads the raw workbook, compares each `__raw` with the cell it came from, recomputes which cells changed, and requires the change log to list exactly those cells with exactly those values.

## 4. Structured file first, readable file only on a Z3 pass

Each Domain 1 skill writes a structured file, a script checks it with Z3, and only on a pass is the readable report generated from it. A stale report is deleted on a failure. See [Formal Checks](../Data-Management/Formal-Checks.md). The gate requires that report to say PASS (obligation `own_formal_check_passed`).

## 5. One folder layout, proved

Every skill reads from and writes to the folders of `pipeline-harness/references/layout.yaml`: `outputs/00_pipeline` for the harness, `01` to `12` for Domain 1 in pipeline order, `20`s for Domain 2, `30`s for Domain 3, `40`s for Domain 4, `90` for the package. `data-scenario-B/` is read-only. A skill asks `harness.py paths <stage>` where to write and what it may read. `harness.py layout` proves with Z3 that the layout is well formed (one folder per stage; reads point only backwards; an execution order exists; Domains 2 to 4 read only the published export, the aims or the organisers' processed files; no Domain 2 to 4 stage writes row-level data). Details: [Data Layout](Data-Layout.md).

## 6 to 8. Contracts, independent validators, Z3 obligations

After a stage, `harness.py gate <stage>` checks its outputs against `contracts.yaml`, runs that stage's independent validator, and hands the facts both produce, with the integrity and privacy facts, to Z3 as one SMT-LIB file. Nine obligations hold for every stage (a vacuity guard first, then outputs present, own formal check passed, no identifying values, inputs unchanged, upstream unchanged, upstream gated, upstream checkpoints approved, no stray writes); each stage adds its own (rows match the workbook, rows partition the sheet, ledger covers changes, rows in = kept + removed, read-back equal, and so on). The rules for validators come from AJ's skill standard: recompute from upstream, compare per record and per group rather than totals, do not reuse the stage's code, use literal comparisons for identifiers. Details: [Stage Gate](Stage-Gate.md).

Not guaranteed: anything the obligations do not state. Z3 checks relations between facts; the facts are only as good as the validator that extracted them.

## 9 and 10. Snapshot, manifest, integrity

`harness.py init` records the checksum of every input file, the git commit, Python and package versions, the Z3 version and a digest of every skill folder. Every gate then rehashes the inputs and every passed upstream folder, and scans for files written where they should not be (under `data-scenario-B/`, new folders at the project root, unregistered folders in `outputs/`). Any change is exit code 3. `harness.py verify` repeats all of it for the whole run and checks the hash chain of the log.

## 11. Checkpoints with approvals bound to the outputs

Six stages are checkpoints: `aims`, `mapping`, `clean_data`, `pii`, `validation` and `reports`. Their gate ends in `AWAITING_APPROVAL`. A person reviews the outputs and runs `approve.py <stage> --by "Name"` in their own terminal; it refuses to run without an interactive console, so an agent's shell cannot use it. The approval records the digest of the outputs as gated. Every later gate checks it still matches: if the outputs changed after approval, nothing downstream passes. This replaces approval in the chat ("looks fine, continue"), which is bound to nothing.

## 12 and 13. Privacy

At `init`, the harness reads the identifying columns of the raw and processed workbooks (from the mapping configs once they exist, and from column names) and keeps a salted hash of every value, never the values. Every gate hashes every CSV cell and every phrase of every text output, and fails the stage if one matches, without showing it. Stages allowed to hold personal data are declared in the layout (`02_extract`, `08_dedup`); `09_pii` onwards must be pseudonymised, and Domains 2 to 4 must be free of identifying values. `pii-redaction` now redacts **copies** in `outputs/09_pii/`, never the extracted files in place.

The gate also looks for lists of individual values the name scan cannot see: an embedded list of ages or birth dates in a page, JSON or table fails `no_record_level_arrays`.

Not guaranteed: a name that was misspelt or abbreviated on its way into an output is not matched. Numeric identifiers are matched only in identifier-like CSV columns, because short numbers collide with counts and file sizes.

## 14. OWL 2 RL and SHACL beside Z3

Z3 checks values and counts; the semantic layer checks what the metadata means and how it links. The knowledge graph is built from upstream files, closed under OWL 2 RL with a small ontology that reuses schema.org, PROV-O and Dublin Core, and validated with SHACL shapes. Inference classifies (a column declared categorical becomes a `CategoricalVariable`), closes relations (a table's columns, transitive lineage) and exposes contradictions (one activity cannot be both a stage run and a gate run). The gate runs set `aims` for the aims, `dictionary` for the mapping and `crate` for the package. Details: [Semantic Checks](Semantic-Checks.md).

## 15. FAIR package

The run ends as an RO-Crate 1.2 following the Process Run Crate profile: the briefing and boundaries, every gated stage's outputs (row-level files withheld and described by checksum unless a person allows them), the data dictionary as `variableMeasured` on published tables, the skills that ran, one `CreateAction` per stage and per gate, one `ReviewAction` per approval, and every SMT-LIB file with a script that re-runs Z3 on them. Details: [FAIR Package](FAIR-Package.md).

## 16 and 17. Analytical integrity, uncertainty, human review

These were in place for Domain 3: `modeling-audit` (M1 to M12: leakage, real estimation, calibration honesty, naive baselines, parsimony, no personal data), benchmarking against naive baselines with zero-leakage hindcasts (P11), the modelling assumptions register (P14), `uncertainty-analysis` and `human-review-report`. In the full pipeline, `modeling_audit` runs after the modelling stages and before `reports`, and its folder is gated like any other.

## 18. Agent guardrails

A tool policy names what is the agent's and what is a person's (approving, choosing a licence, deciding to publish row-level data, changing the layout or the gate). For Claude Code, deny rules and a hook block writes to the inputs, the harness records and the gate itself, and block `approve.py`. They are speed bumps, and the page says so: what actually holds is the integrity check (detects) and, for real data, OS-level read-only permissions (prevents). Details: [Guardrails](Guardrails.md).

## 19. Fault probes

A guard that has never been seen to fail is a guess. `run_probes.py` breaks the pipeline in 36 ways, one at a time, in a copy of the project, and checks that the right gate step refuses each for the right reason. All 36 behave as expected (11 December 2026). Details: [Fault Probes](Fault-Probes.md).

## 20. Baseline and versioned skill tests

Unchanged: `ai-hackathon-testing` runs each version of a skill in its own worktree next to a no-skill baseline. See [Testing and Evaluation](../Skill/Testing-and-Evaluation.md). The fault probes test the guards; these runs test what a skill makes an agent do.

## Not ported yet

AJ's `epi-pipeline` has more, which we have not brought into the team pipeline. Each is listed with what it would take on [Gap Analysis](Gap-Analysis.md#not-ported-yet): a proof-checked Bend 2 core of the decision logic with an author-time mutation experiment, a specification-adequacy experiment, an ablation experiment that switches guards off against a fault corpus (the harness already records a switched-off guard, `--eval --disable`), a live run dashboard and a review dashboard with PIN-protected approvals, a formal hypothesis stated before the data with a learning loop over past runs, a scored evaluation set with calibration, and requirements traced and proved with Z3.
