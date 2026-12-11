---
name: full-pipeline
description: Runs the whole Team B pipeline, Domain 1 to 4, in the shared folder layout, gating every stage (contract, validator, privacy, integrity, Z3, SHACL) and ending with a FAIR RO-Crate. Use for an end-to-end run, not for one domain.
---

# Full pipeline: raw data to report to FAIR package

Chains the four domains of the briefing so that every analysis depends on data that passed
Domain 1's gates, every output lands in its registered folder, and the run ends as one
RO-Crate. This skill holds no analysis: each stage is done by following its own skill; the
`pipeline-harness` gate decides after each stage whether the next may use its outputs.

## Inputs
- Required: the scenario folder `data-scenario-B/` (read-only) and the briefing (`README.md`).
- Optional: which Domain 2-4 stages to run (default: all whose skills are installed); an
  existing run in `outputs/` to continue.

## Tools and resources
- `../pipeline-harness/` (read its `SKILL.md` and `references/TOOL_POLICY.md` first),
  `../semantic-check/`, `../fair-package/`, `../data-management-pipeline/`, and the stage skills
  named in `../pipeline-harness/references/layout.yaml`.
- `H` = `python .agents/skills/pipeline-harness/scripts/harness.py` from the project root.

## Stages after Domain 1

| Stage | Folder (`outputs/…`) | Skills (one subfolder each) |
|---|---|---|
| `descriptive` | `20_descriptive/` | `B2_epi_descriptive-epi` (it calls the other B2 skills) |
| `delays` | `30_delays/` | `delay-distribution` |
| `nowcast` | `31_nowcast/` | `nowcasting` |
| `rt` | `32_rt/` | `rt-estimation` |
| `forecast` | `33_forecast/` | `forecasting`, `transmission-modelling` |
| `forecast_eval` | `34_forecast_eval/` | `forecast-evaluation` |
| `severity` | `35_severity/` | `severity-estimation` |
| `intervention` | `36_intervention/` | `intervention-effectiveness` |
| `uncertainty` | `37_uncertainty/` | `uncertainty-analysis` |
| `modeling_audit` | `39_modeling_audit/` | `modeling-audit` |
| `reports` | `40_reports/` | `teamb4-sitrep` (checkpoint) |
| `review` | `41_review/` | `human-review-report` |
| `wiki` | `42_wiki/` | `wiki-publisher` (also writes `Documentation/`, declared) |
| `package` | `90_package/` | `fair-package` |

## Instructions
1. **Agree the run** with the user in one exchange: which stages, which skills where a stage
   has several, the settings Domain 1 needs, and the analysis input:
   - `analysis_input: export` (default for an end-to-end run): Domains 2-4 read
     `outputs/12_export/published/`, the dataset Domain 1 published and gated, with its
     `schema.json` saying what each column means;
   - `analysis_input: processed` (a scenario's standalone mode, where the organisers supply a
     processed version): they read the run's `processed_dir`.
   Record it with `H set analysis_input=export` after `init`. For a new scenario, `init` also
   needs the input folders: `--set raw_dir=... --set processed_dir=... --set briefing=...`.
2. **Domain 1**: follow `../data-management-pipeline/SKILL.md` from its step 0. It starts the
   run (`H init`), gates every step and stops at its checkpoints for a person. Continue only
   when `H status` shows `export` passed (or the user chose `processed`).
3. **Each later stage, in the order of the table**:
   1. `H paths <stage> --skill <skill> --mkdir`. Use `write_to` as the skill's output folder
      (`--output-dir`, `--out-dir` or the skill's equivalent), **overriding the skill's own
      default** (the folders the skills name by default are outside the layout).
      Give it the input from step 1 and the upstream folders `paths` lists. Point a skill at the
      published folder or one of its files; find columns through `schema.json` roles. For
      `rt-estimation`, first run its `scripts/prepare_rt_inputs.py`.
   2. Follow the stage's skill as written. Do not de-duplicate the published data again:
      Domain 1 did that once. Then record what the skill read:
      `H inputs <stage> --skill <skill> --dataset <file it read> --records <table>=<rows loaded>`.
   3. `H gate <stage> --skill <skill>`. Exit 0: next. Exit 2 (`reports`): a person reviews the
      report and approves in their own terminal; wait. Exit 1: fix by following the skill
      again, at most three times, then stop and report. Exit 3: stop.
   4. A stage the user left out: nothing to do (Domains 2-4 stages are gated only if present).
4. **Audit before reporting**: `modeling_audit` runs after the modelling stages and before
   `reports`; its findings go into the report's caveats.
5. **Package**: ask the person for the `fair` settings (title, description, licence IRI,
   creators, keywords) and the row-level policy; `H set 'fair={...}'`; follow
   `../fair-package/SKILL.md`; gate `package`.
6. **Close**: `H verify` must print OK. Show `H status`, the report's location, the crate's
   location, and every open item a person still has to decide.

## Outputs
- Every stage's outputs in its folder under `outputs/` (see the table and
  `../data-management-pipeline/SKILL.md` for Domain 1).
- `outputs/00_pipeline/`: the harness's records of every stage, approvals and the log.
- `outputs/90_package/crate/`: the RO-Crate of the whole run.

## Success criteria
- `H layout` PROVED at the start; `H verify` OK at the end.
- Every stage that ran is passed or approved; no folder outside the layout under `outputs/`
  (`no_stray_writes` held at every gate).
- No identifying value in any Domain 2-4 output (`no_identifying_values` held at every gate).
- The crate's gate passed and `formal/verify_formal.py` reproduces every Z3 answer.

## Limitations and human review
- Domain 2-4 gates check form, privacy, layout and lineage, not the statistics; those are the
  domain skills' checks and `modeling-audit`'s. A person reads the report at its checkpoint.
- Long runs: modelling stages can take a long time. Gate and record each before starting the
  next, so a stop loses nothing.
