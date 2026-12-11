# Fault Probes

How we know each guard catches what it is for: we break the pipeline on purpose, one way at a time, and check that the right step refuses it for the right reason. Status: **Proposed**, 11 December 2026. Script: `pipeline-harness/tests/run_probes.py`. Adapted from AJ's adversarial probes.

[[_TOC_]]

## Running them

```bash
python .agents/skills/pipeline-harness/tests/run_probes.py               # all
python .agents/skills/pipeline-harness/tests/run_probes.py pii_leak_csv  # one
```

Each probe copies the project to a temporary folder, starts a run on the scenario's raw workbook, extracts it with a small reference script (standing in for the agent-written extraction script), applies one fault, and runs the gate (or `verify`, or `layout`). A probe passes only if the exit code **and** the named check or obligation are the expected ones. The real project is never touched. A full run takes a few minutes.

Approvals: the tests write the approval record that `approve.py` writes after a person confirms, because a test has no person at a terminal. That the terminal step refuses an agent is probe `approve_refuses_without_terminal`.

## The probes

| Probe | Fault | Caught by | Expected |
|---|---|---|---|
| `extract_pass` | none: a correct extraction | | passed |
| `extract_dropped_row` | one row removed from a CSV | validator + Z3 `rows_match_workbook` | failed |
| `extract_blanked_column` | a name column blanked in the extraction, as in-place redaction did | `values_present_as_stored` | failed |
| `extract_missing_sheet` | one sheet's CSV missing | `every_sheet_extracted` | failed |
| `write_into_raw` | a file written into `data-scenario-B/raw/` | `no_stray_writes` | failed |
| `raw_input_changed` | a raw input file changed | `inputs_unchanged` | integrity failure |
| `unregistered_output_folder` | a skill writes to `outputs/nowcast_realtime/` | `no_stray_writes` | failed |
| `upstream_changed` | an extracted CSV edited after its gate, then the mapping gated | `upstream_unchanged` | integrity failure |
| `mapping_unmapped_column` | one column missing from a mapping config | `every_column_mapped` | failed |
| `mapping_checkpoint_pauses` | none: the mapping passes | checkpoint | awaiting approval |
| `unapproved_checkpoint_blocks` | a later stage gated before the mapping was approved | `upstream_checkpoints_approved` | failed |
| `approve_refuses_without_terminal` | `approve.py` run from a non-interactive shell, as an agent would | `approve.py` | refused |
| `approval_void_after_change` | mapping changed after it was approved | `verify` | integrity failure |
| `pii_leak_csv` | a real name in a Domain 2 table | `no_identifying_values` | failed |
| `pii_leak_markdown` | a real name in the prose of a report | `no_identifying_values` | failed |
| `aggregate_pass` | none: an aggregate Domain 2 table | | passed |
| `disabled_validator_declared` | evaluation run with the validator switched off | stage record says `validator: false`; its obligations fail for lack of facts | failed, declared |
| `disable_refused_in_real_run` | `--disable z3` in a real run | harness | refused |
| `log_tampered` | one log entry edited | `verify` (hash chain) | integrity failure |
| `layout_backward_read` | layout where a stage reads a later one and a Domain 3 stage reads raw data | `harness.py layout` | layout broken |
| `aims_checkpoint` | none: aims that pass `picot-aims`' own Z3 check | checkpoint | awaiting approval |
| `aims_own_check_failed` | a requirement quotes words not in the briefing | `own_formal_check_passed` | failed |
| `aims_outcome_unbound` | an aim's outcome names no column | `picot-aims`' check and SHACL `outcome_bound_to_data`, independently | failed |
| `semantic_categorical_without_domain` | a categorical column without a code list; every Z3 obligation holds | SHACL `categorical_has_domain` only | failed |
| `package_end_to_end` | none: aims, extract, mapping gated and approved, then packaged | package gate, `verify`, `verify_formal.py` in the crate | passed, proofs reproduced |
| `package_row_level_leak` | an extracted CSV copied into a crate built with the default policy | `row_level_policy_respected` | failed |
| `multi_skill_one_fails` | two skills fill the forecast stage; one is clean, one leaks a name | per-skill gate records; the stage fails if any skill failed | failed |
| `publish_end_to_end` | none: extraction, mapping (with roles) and dedup gated, then the dataset published | export gate, 19 obligations and the semantic set `published` | passed |
| `publish_pipeline_column` | a published column still named `date_onset__clean` | `plain_columns_only` | failed |
| `publish_name_left_in` | one real name left in a published name column | `identifiers_pseudonymised` (and the privacy scan) | failed |
| `publish_link_broken` | the contact table's links to cases replaced by unknown tokens | `links_preserved` | failed |
| `publish_rows_dropped` | ten records dropped from the published line list | `content_equals_sources` | failed |
| `mapping_without_roles` | mapping configs without `semantic_role` | SHACL `variable_has_role` | failed |
| `one_denominator` | a Domain 2 stage reports fewer records than published (a second de-duplication) | `one_denominator` | failed |
| `record_level_ages_in_report` | a report page embeds a list of individual ages | `no_record_level_arrays` | failed |
| `other_scenario` | a made-up scenario: CSV inputs with other names and columns in another folder; a name in an analysis table | init and layout work; `no_identifying_values` | failed |

## Result

11 December 2026, on the scenario B raw workbook: **36 of 36 probes behaved as expected.**

## Adding a probe

When a guard is added or changed, add a probe that breaks exactly what it is for, with the expected exit code and the name of the check or obligation that must appear. A guarantee that no probe tests should be written as "not verified".
