# Gap Analysis

What the Team B pipeline needed in order to run AJ's data-quality, ontology, formalisation and RO-Crate approach across the whole pipeline, not just inside single skills. Status: **Proposed**, 11 December 2026. Compared: this repository on 11 December 2026 (`main` at `c8fe5d9`, after the Domain 3 consolidation of PR #24) and AJ's `epi-pipeline` v0.8 (`albertjanvanhoek/Hackathon`, `49e762d`).

[[_TOC_]]

## In short

Inside a skill, the Domain 1 skills already did what AJ's suite does: structured output, a Z3 check, a readable file only on a pass. What was missing was everything **between** skills: one place to write, a check that a stage's outputs are right before the next stage uses them, a record that nothing changed afterwards, a person's approval tied to what they saw, and a package at the end. The pipeline skill said so itself: it "checks that each step's outputs exist, not that they are correct".

## Component by component

| AJ's `epi-pipeline` component | In Team B before | What we added |
|---|---|---|
| Formal research question, locked before data (PECO) | `picot-aims` (PICOT, Z3) | Made `aims` a checkpoint; SHACL shapes on the aims (set `aims`) |
| Stage contracts (`contracts.yaml`: outputs, columns, checks, obligations) | none | `pipeline-harness/references/contracts.yaml` for every Domain 1 stage, the package, and defaults for Domains 2 to 4 |
| Data dictionary for every contracted table | workbook `data_dictionary` sheet; mapping configs | Semantic shapes require every column to be described, typed and flagged for personal data; dictionary published in the crate as `variableMeasured` |
| Independent validators that recompute from upstream | none between stages (each skill checks its own outputs) | `scripts/validators/`: extract, mapping, quality, date flags, clean dates, clean data, dedup, PII, validation, export, aggregate, package |
| Z3 obligations for every step, vacuity guard, re-runnable instances | per skill, for that skill's own files | Nine shared obligations plus each stage's own, one self-contained `.smt2` per stage, `verify_formal.py` in the crate |
| Read-only input snapshot, manifest (code digest, git, packages, solver) | per skill, partly (some record the raw workbook's sha256) | `harness.py init`: one snapshot and manifest for the run |
| Integrity after every stage | none | Inputs, every upstream folder and the read-only roots rechecked at every gate (exit 3) |
| Human approvals bound to hashes; resume refuses on mismatch | stops in the chat | `approve.py` (terminal only), approvals bound to output digests, checked by every later gate and by `verify` |
| OWL/SHACL semantic layer | none | `semantic-check`: ontology, four sets of shapes, consistency and vacuity guards |
| FAIR package (RO-Crate 1.2, Process Run Crate) | none | `fair-package` |
| Architecture as data, proved consistent with the harness | none | `layout.yaml`, proved by `harness.py layout` (smaller than AJ's `architecture.yaml`: folders, reads, domains, policies) |
| Component switches for evaluation, declared in the record | none | `--eval --disable validator,z3,semantic,privacy,integrity`, recorded in each stage record; refused in real runs |
| Skill standard and lint | `skill-template` | `lint_skills.py`: installed, named, registered, no legacy or foreign paths; template sections for Domain 1 |
| Tool policy, deny rules, hook, activity log | none | `TOOL_POLICY.md`, `assets/guardrails/` |
| Adversarial probes | per skill, some fixtures with checksums | `tests/run_probes.py`, 27 probes across the gate |

## What we found broken

Found while mapping AJ's approach onto the repository. Each is fixed or tracked.

| Problem | Effect | Now |
|---|---|---|
| Two skills wrote to `outputs/04_…` (`04_clean_dates`, `04_deduplication`) and two to `outputs/08_…` (`08_validation`, `08_export`) | the numbers no longer showed the order, and two stages shared a number | renumbered in pipeline order, `01` to `12` ([Data Layout](Data-Layout.md#what-moved)) |
| `pii-redaction` and `data-validation` read `outputs/06_deduplication`; `deduplicate-records` wrote `outputs/04_deduplication` | the pipeline could not run through: PII redaction would not find its input | one folder, `08_dedup` |
| `data-extraction-skill` wrote into `data-scenario-B/raw/extracted_files/` | the read-only input folder changed with every run | writes to `outputs/02_extract/` |
| `pii-redaction` redacted the extracted CSVs **in place** | the extraction could no longer be checked against the workbook (probe `extract_blanked_column` shows the gate rejecting exactly this state); names went into git before redaction (open question T14) | redacts copies in `outputs/09_pii/`; the gate fails if a vault or `pii_key` column turns up anywhere else |
| Mapping configs in `file_mappings/` at the project root | outside `outputs/`, so not in any run's record | `outputs/03_mapping/` |
| Domain 3 skills default to their own folders outside the layout (`--output-dir` defaults such as a skill-named folder under `outputs/`, or `rt_output`). An earlier version of this page said they overwrite each other's `outputs/modeling_assumptions.csv`: **that was wrong**. The SKILL.md texts name that file, but the scripts write it inside each skill's own output folder | outputs scattered outside the registered folders | registered folders `31_nowcast/` to `37_uncertainty/`, with one subfolder per skill where a stage has several; `full-pipeline` passes the folder to each skill. The skills' own defaults still need changing by their owners (open question T17) |
| Approval of the data dictionary and of the validation results happened in the chat | nothing tied the approval to the files that were reviewed | hash-bound approvals |

## What the integration graph found

`scenario_b_pipeline_graph.html` (pushed 11 December 2026, from an end-to-end run before PR #24) marks each handoff between skills as direct, adapter or broken. Checked against the code, and what was done:

| Finding | Checked | Fix |
|---|---|---|
| Domain 1's cleaned CSVs (`__clean` names, name columns stripped) cannot be read by Domains 2 to 4, so all fell back to the processed file and removed duplicates again: record counts differed between skills | confirmed in `dq-data-clean`'s outputs | A published dataset built from the approved mapping, with `schema.json` and column roles, and one denominator checked at every Domain 2 to 4 gate ([Published Dataset](Published-Dataset.md)). Deliberately **not** a copy of the processed file's shape, so it works on other scenarios |
| The nowcast loader rejects input paths containing `outputs/` | confirmed in `load_surveillance_data.R` (all three copies) | The skip list applies below the scanned folder only; tested with R |
| `rt-estimation` needs an adapter | confirmed: its R scripts read flat CSVs | `prepare_rt_inputs.py`, by role; tested with the skill's R scripts |
| `teamb4-sitrep` embedded individual ages per ward and stamped the build day as the extract date | confirmed in the code of 11 December morning | Fixed by the sitrep team (PR #28: five-year age bands, `--extract-date`); gate obligation `no_record_level_arrays` added so it stays fixed |
| `modeling-audit` audits only the `outbreak-*` skills | fixed already by PR #24 | none needed |

The graph itself still names skills removed by PR #24, and folders outside the layout. A graph built from the gate's records (`outputs/00_pipeline/stages/`) would not go stale; that is on the roadmap.

## What changed in existing skills

| Skill | Change |
|---|---|
| `data-management-pipeline` | Rewritten: `harness.py init`, `paths` before and `gate` after every step, checkpoints approved by a person in a terminal, `verify` at the end; steps table now lists every Domain 1 skill with its stage and folder |
| `data-extraction-skill` | Output root `outputs/02_extract/` (SKILL.md and specification) |
| `pii-redaction` | Redacts copies in `outputs/09_pii/`; never in place |
| `export-data` | `scripts/publish_dataset.py`: the published dataset with `schema.json` (step 12 in pipeline mode) |
| `data-mapping-configs` | Mapping config schema 1.1: optional `semantic_role` and `links_to`, validated by `manage_mappings.py`; the skill proposes them |
| `nowcasting`, `forecasting`, `severity-estimation` | `load_surveillance_data.R` can read a folder under `outputs/` |
| `rt-estimation` | `scripts/prepare_rt_inputs.py` |
| `data-mapping-configs`, `dq-dimensions`, `dq-date-flags`, `dq-date-clean`, `dq-data-clean`, `deduplicate-records`, `data-validation`, `export-data` | Paths only: 120 lines rewritten by `migrate_paths.py` from the legacy paths listed in `layout.yaml`. No logic changed; every changed Python script still compiles |

Domain 2 to 4 skills were not edited. `lint_skills.py` lists where each still writes outside its registered folder, as warnings for their owners.

## Not ported yet

| AJ's component | What it does | What it would take here |
|---|---|---|
| Proof-checked Bend 2 core (`framework/bend/`) and the author-time mutation experiment | the decision logic (verdict rule, claim licensing) written in a language whose checker refuses a program that breaks its laws; mutants are refused before they run | a decision rule to state: the SitRep's headline and trend wording would be the candidate |
| Specification-adequacy experiment | tests whether the laws themselves are strong enough, against task-invalid variants | the above first |
| Ablation experiment | switches each guard off against a classified fault corpus and measures detection, silent harm, false alarms and time | the switches exist (`--eval --disable`); needs a fault corpus beyond the 27 probes and a runner |
| Run dashboard and review dashboard with PIN approvals | live view of every stage × check, and approving from a browser | the gate's records have what a dashboard would show; the approval path would need the PIN mechanism |
| Formal hypothesis and learning loop | a hypothesis stated before the data, judged by rule, and a hash-chained ledger across runs | a question type whose estimand is fixed (for example the growth rate) |
| Evaluation set with scoreboard and calibration | synthetic cases with known truth; a baseline only a person promotes | synthetic workbooks with planted errors for Domain 1 |
| Requirements traced and proved with Z3 (`requirements.yaml`) | every request mapped to the component that implements and the check that verifies it | this page and [Approaches](Approaches.md) are the readable start |

## Sources

- AJ's suite: `epi-pipeline/README.md`, `docs/ARCHITECTURE.md`, `framework/SKILL_STANDARD.md`, `framework/TOOL_POLICY.md`, `contracts.yaml`, `skills/epi-clean/SKILL.md`, `skills/fair-package/SKILL.md` in `albertjanvanhoek/Hackathon`.
- This repository: every `SKILL.md` under `.agents/skills/`, `.gitignore`, and this wiki.
