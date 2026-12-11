---
name: data-management-pipeline
description: Runs the data management skills in order on a raw dataset, from
  aims and data dictionary through cleaning, deduplication and validation to
  export, in the pipeline's fixed folders, with a gate after every step
  (contract, independent validator, Z3, privacy, integrity) and a person's
  approval at each checkpoint. Agrees the settings with the user first, and
  ends with a summary of what was changed and what is unresolved. Use when
  the user asks to clean or prepare a whole dataset for analysis, or to run
  the data management pipeline. Not for a single step such as finding
  duplicates or exporting files.
---

# Data management pipeline

Coordinates the data management skills so that a raw dataset becomes one
that analyses can depend on, with a record of what was done. This skill
contains no cleaning logic of its own: each step is carried out by following
that step's own skill. After each step, the `pipeline-harness` gate decides,
independently of the step, whether its outputs may be used.

## Inputs

- Required: the raw dataset (a workbook or a set of files), in
  `data-scenario-B/raw/`. That folder is read-only: no step writes in it.
- Optional:
  - A briefing or description of what the data is for (default `README.md`).
  - Settings from an earlier run (`outputs/00_pipeline/settings.json`).

## Tools and resources

- The step skills, each in its own folder next to this one
  (`../{skill-name}/SKILL.md`). Read a step's skill when you reach that step,
  not before.
- `../pipeline-harness/`: the folder layout (`references/layout.yaml`), the
  stage contracts (`references/contracts.yaml`) and the gate
  (`scripts/harness.py`). Read `../pipeline-harness/SKILL.md` before step 0.
- Python 3 with `pyyaml`, `z3-solver` and `openpyxl` for the gate;
  `rdflib`, `pyshacl` and `owlrl` for the semantic checks. A step skill asks
  before installing what it needs.

Below, `H` stands for `python .agents/skills/pipeline-harness/scripts/harness.py`
(on Windows `python`, on macOS and Linux `python3`), run from the project root.

## Steps

| # | Step | Skill | Stage and folder (`outputs/…`) | Changes data? | Optional | Checkpoint |
|---|---|---|---|---|---|---|
| 0 | Start the run | `pipeline-harness` | `pipeline` · `00_pipeline/` | No | No | |
| 1 | Aims and requirements | `picot-aims` | `aims` · `01_aims/` | No | No | yes |
| 2 | One CSV per sheet | `data-extraction-skill` | `extract` · `02_extract/` | No | No | |
| 3 | Data dictionary and value mappings | `data-mapping-configs` | `mapping` · `03_mapping/` | No | No | yes |
| 4 | Data-quality profile (12 dimensions) | `dq-dimensions` | `quality` · `04_quality/` | No | No | |
| 5 | Date audit, flags only | `dq-date-flags` | `date_flags` · `05_date_flags/` | No | No | |
| 6 | Date cleaning | `dq-date-clean` | `clean_dates` · `06_clean_dates/` | New files | No | |
| 7 | Cleaning of all other values | `dq-data-clean` | `clean_data` · `07_clean_data/` | New files | No | yes |
| 8 | Deduplication | `deduplicate-records` | `dedup` · `08_dedup/` | New files | No | |
| 9 | Personal data: pseudonymisation | `pii-redaction` | `pii` · `09_pii/` | New files | Yes | yes |
| 10 | Linked data | to be named | `linked` · `10_linked/` | No | Yes | |
| 11 | Validation and readiness | `data-validation` | `validation` · `11_validation/` | No | No | yes |
| 12 | Export (the published dataset) | `export-data` | `export` · `12_export/` | New files | No | |

`12_export/` is what Domains 2 to 4 read when the whole pipeline runs. A step
never writes outside its folder, and never changes an earlier step's folder.

## Instructions

1. **Look for an earlier run.** If `outputs/00_pipeline/manifest.json`
   exists, run `H status`, show the user the table, and ask whether to
   continue from the first stage that has not passed, or start again (then
   the user moves `outputs/` away; never delete it yourself). Do not repeat
   a passed step unless asked.

2. **Agree the settings** in one short exchange before any step runs. Ask
   only for what the user has not already said:
   - where the raw data is, and whether there is a briefing;
   - the programming language: R or Python;
   - the output format or formats: CSV, Excel workbook, Parquet, or another;
   - which optional steps to include (see the table);
   - whether row-level data may go into a FAIR package later
     (`row_level_data`: `reference_only`, the default, or `include`).

   Repeat the settings back and wait for the user to confirm them.

3. **Start the run** (step 0):
   `H init --set language=R --set formats='["csv"]' --set optional_steps='["pii"]'`
   (with the confirmed values; add `--set confirmed_on=<date>`). This writes
   `outputs/00_pipeline/`: the settings, a checksum of every input file, a
   run manifest (git commit, package versions, a digest of every skill), the
   fingerprints the privacy check uses (salted hashes, never values) and the
   start of the hash-chained log. Then run `H layout`; it must say PROVED.

4. **Start the transformation log** at
   `outputs/00_pipeline/transformation_log.md` with the settings as its
   first entry.

5. **Run the steps in the order of the table.** For each step:
   - Tell the user in one line which step is starting.
   - Run `H paths <stage>`. It prints the folder to write to and the folders
     and files the step may read. Use exactly those, even where the step's
     own skill names a default.
   - Read that step's skill and follow it as written. Do not shorten it, and
     do not do the step's work in any other way.
   - Let the step skill's own questions and stops reach the user. Do not
     answer them on the user's behalf.
   - Then **gate the step**: `H gate <stage>`.
     - exit 0, `PASSED`: go on.
     - exit 2, `AWAITING_APPROVAL` (a checkpoint): stop. Tell the user what to
       review (the readable report of the step, the questions it raised), and
       that a person approves by running, in their own terminal,
       `python .agents/skills/pipeline-harness/scripts/approve.py <stage> --by "Name"`.
       **Never run `approve.py` yourself**, and never type or suggest the
       confirmation for them. Continue only when `H status` shows the stage
       approved.
     - exit 1, `FAILED`: read the failed checks and Z3 obligations it prints
       (also in `outputs/00_pipeline/validation/<stage>.json` and
       `formal/<stage>.json`). Fix the step by following its skill again: its
       inputs, its rules, its plan. Never edit the gate's validators,
       `layout.yaml`, `contracts.yaml` or another step's folder to make it pass.
       After three failed gates, stop and report.
     - exit 3, integrity failure: an input or an earlier step's outputs
       changed. Stop and tell the user which files; do not continue.
   - For an optional step the user left out: `H skip <stage> --reason "<their reason>"`.
   - Add an entry to the transformation log: step, gate status, what it
     decided or changed in one to three lines, rows affected, its output
     folder.

6. **If a step's skill is not installed**, say so, and ask the user whether
   to skip the step (optional steps only) or stop the pipeline. Record the
   answer in the log. Never improvise a missing step.

7. **If a step fails or stops**, do not continue to later steps. Report what
   stopped it and what is needed to continue, and record it in the log.

8. **Close** after step 12:
   - `H verify` must say OK: the log chain is intact, no passed folder has
     changed since its gate, every checkpoint is approved for its current
     outputs.
   - Write `outputs/00_pipeline/pipeline_summary.md` and show it to the user:
     a table of the steps with their gate status (from `H status`); what was
     changed, with counts, taken from the step outputs; what could not be
     resolved and is left for a person; where the published dataset
     (`outputs/12_export/`) and the transformation log are.
   - Offer the FAIR package (`fair-package` skill) and the full pipeline
     (`full-pipeline` skill) as next steps.

**Personal data.** Do not print names or identifiers in the chat, the log or
the summary. The gate fails a step whose outputs contain an identifying value
from the raw data, except where the layout allows it (`02_extract`, `08_dedup`).

**Source files.** No step may modify the raw data, or an earlier step's
outputs. The gate detects both (exit 3).

## Outputs

In `outputs/00_pipeline/` (written by the harness unless noted):

- `settings.json`: the confirmed settings.
- `input_manifest.json`, `tree_snapshot.json`, `manifest.json`: what went in.
- `stages/<stage>.json`, `validation/<stage>.json`, `formal/<stage>.smt2|.json`,
  `semantic/`: the gate's record of each step.
- `approvals/<stage>.json`: a person's approval of each checkpoint.
- `log.jsonl`: every init, gate, skip and approval, hash-chained.
- `transformation_log.md` (this skill): one entry per step, in order.
- `pipeline_summary.md` (this skill): the closing summary.

Each step writes its own outputs to its own numbered folder, as the table says.

## Success criteria

- The settings file exists, and the user confirmed the settings before any
  step ran.
- Every step in the table has a gate status: passed, approved, or skipped
  with a reason. `H verify` says OK.
- No step that changes data ran before the mapping checkpoint was approved,
  and each step read only what `H paths` allowed.
- The raw data is unchanged (the gate proves `inputs_unchanged` at every step).
- The summary names the final files and lists what is unresolved.

## Limitations and human review

- The gate checks what its validators and obligations state
  (`pipeline-harness/references/contracts.yaml`). A pass does not show that
  a cleaning rule was the right rule; a person decides that at the checkpoints.
- The order of steps is fixed. A dataset that needs a different order must be
  run step by step with the individual skills, gated one by one.
- `approve.py` needs a person at a terminal. It is a practical barrier, not
  authentication: the name is not verified.
- A person must read the unresolved items in the summary before the data is
  used.


## Assumptions Checklist
Record all pipeline assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `transformation_log.md` or `assumptions_checklist.md` and verify:
- [ ] **Step ordering & contract fidelity (`origin: Analyst choice`)**: Fixed step sequence is valid for this dataset and each step's output contract matches the next step's expected inputs (`handling: Sensitivity`).
- [ ] **Pipeline track consistency (`origin: Analyst choice`)**: Modular CSV pipeline (`deduplicate-records` + `pii-redaction`) and Z3 workbook cleaning pipeline (`dq-data-clean`) are not mixed incompatibly (`handling: Limitation`).
- [ ] **Raw-file immutability (`origin: Operational`)**: Raw source exports are never mutated in place (`handling: Sensitivity`).
- [ ] **Human gate approvals (`origin: Operational`)**: Every dictionary ambiguity, PII decision, and validation readiness gate was explicitly confirmed by a person (`handling: Limitation`).
