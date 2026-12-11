# Stage Gate

What `harness.py gate <stage>` checks after every stage, and what a pass means. Status: **Proposed** (P21, P22 in the [Decision Log](../Project/Decision-Log.md)), 11 December 2026. Rules: `pipeline-harness/references/contracts.yaml`. Adapted from the harness of AJ's `epi-pipeline`, where a stage passes only with exit code 0 **and** a fresh passing validation **and** every formal obligation discharged.

[[_TOC_]]

## The run, from start to end

::: mermaid
graph TD
  I[harness.py init<br/>settings · input checksums · manifest · fingerprints · log] --> L[harness.py layout<br/>Z3: the layout is well formed]
  L --> P[harness.py paths STAGE<br/>where to write, what to read]
  P --> S[the stage's own skill]
  S --> G{harness.py gate STAGE}
  G -->|exit 0 passed| P
  G -->|exit 2 checkpoint| A[a person: approve.py STAGE in a terminal]
  A --> P
  G -->|exit 1 failed| S
  G -->|exit 3 integrity| X[stop: an input or an earlier stage changed]
  P -.->|after the last stage| V[harness.py verify]
:::

## What the gate does, in order

| Step | Checks | Fact(s) it hands to Z3 |
|---|---|---|
| 1 Layout | nothing new or changed under `data-scenario-B/`; no new folder at the project root except `outputs/`, scratch and declared paths; no unregistered folder in `outputs/` | `n_stray_writes` |
| 2 Contract | every output in `contracts.yaml` exists and is non-empty; CSVs carry the listed columns | `n_missing_outputs`, `n_bad_columns`, `n_output_files` |
| 3 Own check | where the stage checks itself with Z3, its report says PASS | `own_formal_required`, `own_formal_passed` |
| 4 Validator | the stage's independent validator recomputes from upstream files | the validator's facts (below) |
| 5 Privacy | no identifying value from the raw data in any CSV cell or text phrase of the outputs (per the layout's policy) | `pii_check_on`, `n_pii_hits` |
| 6 Integrity | every input file and every passed upstream folder byte-identical to when it was snapshotted or gated; every upstream stage passed; every upstream checkpoint approved for its current outputs | `n_inputs_changed`, `n_upstream_changed`, `n_upstream_not_passed`, `n_upstream_unapproved` |
| 7 Z3 | the shared obligations and the stage's own, over all facts above, in one SMT-LIB file | |
| 8 Semantic | where the contract names a set (`aims`, `dictionary`, `published`, `crate`): OWL 2 RL + SHACL ([Semantic Checks](Semantic-Checks.md)) | |

A stage passes only if every step passes. An obligation whose facts the validator did not produce **fails**; it is never dropped.

## Exit codes

| Code | Status | What to do |
|---|---|---|
| 0 | `PASSED` | Go on to the next stage |
| 2 | `AWAITING_APPROVAL` | A checkpoint passed its gate. A person reviews it and runs `approve.py` |
| 1 | `FAILED` | Read the failed checks and obligations; fix the stage by following its skill again |
| 3 | integrity failure | An input or an earlier stage's outputs changed. Stop |
| 4 | usage or layout error | Wrong stage name, no run yet, or `--disable` outside an evaluation run |

## The obligations every stage shares

Written as SMT-LIB theorems: the negation is asserted, and Z3 must answer `unsat`. The first is a consistency check that must answer `sat`: if the facts contradicted each other, every `unsat` would hold trivially (AJ's vacuity guard).

| Obligation | In words |
|---|---|
| `facts_consistent` | the facts do not contradict each other |
| `outputs_present` | every contracted output exists, is non-empty and has its columns |
| `own_formal_check_passed` | where a stage checks itself with Z3, that report says PASS |
| `no_identifying_values` | no identifying value from the raw data appears in an output that must be free of them |
| `inputs_unchanged` | raw and processed input files byte-identical to the snapshot |
| `upstream_unchanged` | every upstream stage's outputs byte-identical to what its gate passed |
| `upstream_gated` | every upstream stage this stage reads passed, or was skipped with a reason |
| `upstream_checkpoints_approved` | every checkpoint upstream approved by a person for exactly its current outputs |
| `no_stray_writes` | nothing written under a read-only root, or outside `outputs/` and the declared paths |

## The obligations and validators per stage

| Stage | Validator recomputes | Stage obligations |
|---|---|---|
| `aims` | aims, requirements, T windows against `study_start`/`data_end`, which requirements are served | `aims_present`, `time_windows_within_data`, `every_requirement_served` |
| `extract` | every sheet of every raw workbook, read with `openpyxl`: data rows, header, non-blank cells per column | `every_sheet_extracted`, `rows_match_workbook` (one per sheet), `headers_match_workbook`, `values_present_as_stored` |
| `mapping` | every extracted CSV's header against the configs | `every_dataset_mapped`, `every_column_mapped`, `targets_unique`, `nothing_left_for_review`, `pii_declared` |
| `quality` | one finding per check in `dq_checks.json` | `one_finding_per_check` |
| `date_flags` | flag rows per sheet against the workbook's data rows; `excel_row` valid | `rows_cover_sheet` (per sheet), `excel_rows_valid` |
| `clean_dates` | each `__raw` against the workbook cell; which cells changed; the change log against those cells; cleaned dates against the aims' window | `rows_cover_sheet`, `raw_kept_verbatim`, `ledger_covers_changes`, `clean_dates_in_window` |
| `clean_data` | that `source_excel_rows` partition each sheet's raw rows; `record_uid` unique; multi-row records in the merge log | `rows_partitioned` (per sheet), `no_row_twice`, `record_uids_unique`, `merges_logged`, `every_sheet_cleaned` |
| `dedup` | rows in, counted from the upstream table, against kept + removed | `rows_reconciled` (per table), `kept_unique`, `kept_and_removed_disjoint` |
| `pii` | rows per table against the input; every column classed; `pii_key` unique; no vault or `pii_key` outside `09_pii` | `rows_preserved`, `every_column_classed`, `row_keys_unique`, `nothing_redacted_in_place` |
| `validation` | the read-only validation's readiness gate | `readiness_gate_passed` |
| `export` | the published dataset against the approved mapping configs, its sources and `roles.yaml`: tables, names, roles, unique record ids, every value, tokens, every declared join, the workbook | `every_table_listed`, `schema_is_the_approved_mapping`, `every_column_has_a_role`, `plain_columns_only`, `one_row_per_record`, `content_equals_sources`, `identifiers_pseudonymised`, `links_preserved`, `workbook_equals_csv`, `reference_layout_if_given` ([Published Dataset](Published-Dataset.md#what-the-gate-checks)) |
| Domains 2 to 4 | every CSV has a proper header; in an end-to-end run, `_inputs.json` names the published dataset as published and its record count; no list of individual ages or birth dates in any page, JSON or table | `one_denominator`, `no_record_level_arrays` |
| `package` | checksums and sizes of every file in the crate; files against entities; row-level files; actions per stage and approval | `every_file_described`, `checksums_match`, `row_level_policy_respected`, `stages_provenanced` |

The validators follow AJ's rules for validators: recompute from upstream artefacts, never trust what the stage says about itself; compare per record, per sheet or per group, not only totals (conservation of totals is not correctness); do not reuse the stage's own code; an error inside a check fails that check and never crashes the gate; literal comparisons for identifiers.

## What the gate writes

All in `outputs/00_pipeline/`:

| File | Contents |
|---|---|
| `stages/<stage>.json` | status, time, every output file with its sha256, the folder's digest, the digests of the upstream folders it relied on, which components ran, and per skill where several fill the stage |
| `validation/<stage>.json` | every check and fact, and the details behind any failure (never a data value) |
| `formal/<stage>.smt2` | the whole formalisation: facts as constants, one `push`/`pop` block per obligation. Any SMT solver can check it again |
| `formal/<stage>.json` | Z3's answer per obligation, expected against got |
| `semantic/<set>.*` | the knowledge graph, the SHACL report and the result |
| `approvals/<stage>.json` | written by `approve.py`: who, when, and the digest approved |
| `log.jsonl` | one entry per init, gate, skip, setting and approval; each entry carries the hash of the one before, so an edited or deleted entry breaks the chain |

## Checkpoints and approvals

A checkpoint stage's gate ends in `AWAITING_APPROVAL` (exit 2). The person reviews the stage's readable outputs and runs, in their own terminal:

```bash
python .agents/skills/pipeline-harness/scripts/approve.py mapping --by "Your Name" --note "dictionary checked"
```

It refuses unless standard input and output are an interactive console, shows the digest, and asks for the stage name to be typed. Agent shells run commands with redirected input and are refused (probe `approve_refuses_without_terminal`). The approval names the digest of the outputs as they were gated; if anything in that folder changes afterwards, every later gate fails `upstream_checkpoints_approved` and `verify` reports it (probe `approval_void_after_change`). It is a practical barrier, not authentication: the name is not verified.

## Evaluation runs

To measure what a guard adds, an evaluation run may switch components off: `harness.py init --eval`, then `harness.py gate <stage> --eval --disable validator,z3,semantic,privacy,integrity`. Every stage record states which components ran. A real run refuses `--disable` (exit 4). With the validator off, its obligations fail for lack of facts rather than pass silently (probe `disabled_validator_declared`). This is the hook for AJ's ablation experiment, which is not ported yet.

## What a pass does not guarantee

- That a cleaning rule, a synonym or a duplicate decision was right. People decide those at the checkpoints.
- That an analysis in Domains 2 to 4 is correct. Their gates check form, privacy, layout and lineage; the statistics are checked by the domain skills and `modeling-audit`.
- That nothing is wrong of a kind no validator looks for.
