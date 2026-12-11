# Data Layout

The one file system of the pipeline: where every stage writes, what it may read, and which folders nothing may touch. Status: **Proposed** (P20 in the [Decision Log](../Project/Decision-Log.md)), 11 December 2026. The authority is `.agents/skills/pipeline-harness/references/layout.yaml`; this page explains it.

[[_TOC_]]

## Rules

1. **Inputs are read-only.** Nothing is written under the run's input folders (`raw_dir`, `processed_dir`; for scenario B `data-scenario-B/raw/` and `data-scenario-B/processed/`): no extracted CSVs, no redacted copies, no logs. The gate detects any new or changed file there (`no_stray_writes`, `inputs_unchanged`). The folders are run settings (`harness.py init --set raw_dir=...`), so the layout names no scenario's files ([Published Dataset](Published-Dataset.md#scenario-agnostic-inputs)).
2. **Every write goes under `outputs/`**, into the folder of the stage that wrote it. `outputs/` is git-ignored. The only declared write outside it is `wiki-publisher` publishing aggregates to `Documentation/`.
3. **A stage never changes an earlier stage's folder.** It writes new files in its own. The gate detects a change to any folder that already passed (`upstream_unchanged`, exit 3).
4. **A stage reads only what the layout lists for it.** `harness.py paths <stage>` prints the list.
5. **Domains 2 to 4 read published data.** In an end-to-end run that is `outputs/12_export/published/`, described by its `schema.json`; standalone, as the briefing allows, the organisers' `data-scenario-B/processed/`. Never the raw workbook, never a Domain 1 intermediate folder. They write aggregates only.
6. **One folder per stage; one subfolder per skill** where several skills fill the same stage (`outputs/33_forecast/forecasting/`, `outputs/33_forecast/transmission-modelling/`), so they cannot overwrite each other.
7. **Scratch is allowed and never read as data**: `scripts/` (scripts an agent writes from a specification), `runs/` (test worktrees), `.claude/`, `.venv/`.

## The folders

| Folder (`outputs/…`) | Stage | Skill(s) | Reads | Row-level | Personal data | Checkpoint |
|---|---|---|---|---|---|---|
| `00_pipeline/` | pipeline | `pipeline-harness` (and the pipeline skills' logs) | | no | forbidden | |
| `01_aims/` | aims | `picot-aims` | briefing, raw workbook | no | forbidden | ✋ |
| `02_extract/` | extract | `data-extraction-skill` | raw workbook, raw boundaries | yes | allowed | |
| `03_mapping/` | mapping | `data-mapping-configs` | extract | no | forbidden | ✋ |
| `04_quality/` | quality | `dq-dimensions` | raw workbook and boundaries, briefing, aims, mapping | no | forbidden | |
| `05_date_flags/` | date_flags | `dq-date-flags` | raw workbook, aims, quality | yes | forbidden | |
| `06_clean_dates/` | clean_dates | `dq-date-clean` | raw workbook, quality, date_flags | yes | forbidden | |
| `07_clean_data/` | clean_data | `dq-data-clean` | raw workbook, aims, mapping, quality, clean_dates | yes | forbidden | ✋ |
| `08_dedup/` | dedup | `deduplicate-records` | extract, mapping, clean_data | yes | allowed | |
| `09_pii/` | pii (optional) | `pii-redaction` | extract, mapping, dedup | yes | pseudonymised | ✋ |
| `10_linked/` | linked (optional) | to be named | mapping, pii, dedup | yes | pseudonymised | |
| `11_validation/` | validation | `data-validation` | raw workbook and boundaries, aims, mapping, dedup, pii, linked | no | forbidden | ✋ |
| `12_export/` | export: **the published dataset** | `export-data` | mapping, dedup, pii, linked, validation | yes | pseudonymised | |
| `20_descriptive/` | descriptive | the B2 skills | export or processed, aims | no | forbidden | |
| `30_delays/` | delays | `delay-distribution` | export or processed, aims | no | forbidden | |
| `31_nowcast/` | nowcast | `nowcasting` | export or processed, delays | no | forbidden | |
| `32_rt/` | rt | `rt-estimation` | export or processed, delays, nowcast | no | forbidden | |
| `33_forecast/` | forecast | `forecasting`, `transmission-modelling` | export or processed, delays, nowcast, rt | no | forbidden | |
| `34_forecast_eval/` | forecast_eval | `forecast-evaluation` | export or processed, nowcast, forecast | no | forbidden | |
| `35_severity/` | severity | `severity-estimation` | export or processed, delays | no | forbidden | |
| `36_intervention/` | intervention | `intervention-effectiveness` | export or processed, aims | no | forbidden | |
| `37_uncertainty/` | uncertainty | `uncertainty-analysis` | the analysis stages | no | forbidden | |
| `39_modeling_audit/` | modeling_audit | `modeling-audit` | the analysis stages | no | forbidden | |
| `40_reports/` | reports | `teamb4-sitrep` | export or processed, the analysis stages | no | forbidden | ✋ |
| `41_review/` | review | `human-review-report` | the analysis stages, reports | no | forbidden | |
| `42_wiki/` | wiki | `wiki-publisher` (also writes `Documentation/`) | the analysis stages, reports, review | no | forbidden | |
| `90_package/` | package | `fair-package` | everything | no | forbidden | |

"Personal data" is what the privacy scan enforces on the folder: *allowed* (not scanned), *pseudonymised* and *forbidden* (no identifying value from the raw data may appear). The numbering leaves gaps (13 to 19, 21 to 29, 38, 43 onwards) for stages to come.

## How a skill finds its folder

A skill should not hard-code a path. It asks:

```bash
python .agents/skills/pipeline-harness/scripts/harness.py paths clean_data
python .agents/skills/pipeline-harness/scripts/harness.py paths forecast --skill transmission-modelling --mkdir
```

The answer is JSON with `write_to`, the stage folders and input files it may read, its privacy policy and whether it is a checkpoint. `data-management-pipeline` and `full-pipeline` call it before every step and pass the folder to the step's skill, overriding a skill's own default.

## What moved

`migrate_paths.py` rewrote every legacy path listed in `layout.yaml`, in one pass, in the Domain 1 skills (120 lines in 28 files; no logic changed). Extraction, PII redaction and the mapping configs also changed *where* they write, which needed edits by hand.

| Before | Now | Skill |
|---|---|---|
| `data-scenario-B/raw/extracted_files/` | `outputs/02_extract/` | `data-extraction-skill` (`--output-root outputs/02_extract`) |
| `file_mappings/` | `outputs/03_mapping/` | `data-mapping-configs` |
| `outputs/02_quality/` | `outputs/04_quality/` | `dq-dimensions` |
| `outputs/03_dates/` | `outputs/05_date_flags/` | `dq-date-flags` |
| `outputs/04_clean_dates/` | `outputs/06_clean_dates/` | `dq-date-clean` |
| `outputs/05_clean_data/` | `outputs/07_clean_data/` | `dq-data-clean` |
| `outputs/04_deduplication/`, `outputs/06_deduplication/` | `outputs/08_dedup/` | `deduplicate-records` (and the skills that read it) |
| redaction in place; `outputs/07_pii_redacted/` | `outputs/09_pii/` (copies) | `pii-redaction` |
| `outputs/08_validation/`, `validation_outputs/` | `outputs/11_validation/` | `data-validation` |
| `outputs/08_export/` | `outputs/12_export/` | `export-data` |
| `outputs/nowcast/`, `nowcast_realtime/` | `outputs/31_nowcast/<skill>/` | Domain 3 (by the pipeline skill; defaults still to change) |
| `outputs/forecast/`, `forecast_4weeks/`, `outputs/transmission-modelling/` | `outputs/33_forecast/<skill>/` | Domain 3 (as above) |
| `outputs/severity/`, `severity_estimates/` | `outputs/35_severity/` | Domain 3 (as above) |
| `outputs/intervention_effectiveness/`, `outputs/vaccine-effectiveness/` | `outputs/36_intervention/` | Domain 3 (as above) |
| `outputs/sitrep/` | `outputs/40_reports/` | Domain 4 (as above) |

> [!NOTE]
> `data-scenario-B/raw/extracted_files/`, the first extraction with files redacted in place, was removed from the repository in PR #26. Whether to remove it from the history too is open question T14.

## Checking the layout

```bash
python .agents/skills/pipeline-harness/scripts/harness.py layout          # Z3: the layout is well formed
python .agents/skills/pipeline-harness/scripts/lint_skills.py             # skills that use paths outside the layout
python .agents/skills/pipeline-harness/scripts/migrate_paths.py           # dry run: what would move
```

`harness.py layout` proves, with Z3: one folder per stage and one stage per folder; every read names a stage or an input; every read points to an earlier stage, and an execution order exists; Domains 2 to 4 read only published data; no Domain 2 to 4 stage writes row-level data; no declared write lies under a read-only root; exactly one stage publishes; every Domain 1 stage has a contract. `lint_skills.py` fails on a Domain 1 or pipeline skill that still names a legacy path or another stage's folder, and warns about the rest. When this page was written it reported no errors, and 120 warnings: almost all are Domain 2 to 4 skills that still write outside their registered folder (open question T17).

## Changing the layout

A team decision, by pull request: edit `layout.yaml` (and `contracts.yaml` if a stage is added), run `harness.py layout` and `run_probes.py`, add the old path to the stage's `legacy` list, run `migrate_paths.py --apply` on the skills concerned, and update this page.
