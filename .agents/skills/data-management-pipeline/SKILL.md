---
name: data-management-pipeline
description: Runs the data management skills in order on a raw dataset, from
  aims and data dictionary through cleaning, deduplication, PII pseudonymisation,
  and validation to export, in the pipeline's fixed folders (outputs/00_pipeline/
  to outputs/12_export/), with a gate after every step (contract, independent
  validator, Z3, privacy, integrity), configurable decision sign-off modes,
  optional R/Python and skip-Z3 technology pathways, and a consolidated handover
  report and wiki log. Use when the user asks to clean or prepare a whole dataset
  for analysis, or to run the data management pipeline. Not for a single step
  such as finding duplicates or exporting files.
---

# Data management pipeline

Coordinates the data management skills so that a raw dataset becomes a validated,
analysis-ready handover package with a complete, PII-free transformation
decisions log. This skill contains no cleaning logic of its own: each step is
carried out by following that step's own skill. After each step, the
`pipeline-harness` gate decides, independently of the step, whether its outputs
may be used.

## Inputs

- Required: the raw dataset (a workbook or a set of files, plus companion
  boundary files such as `*.geojson`), in `data-scenario-B/raw/`. That folder
  is read-only: no step writes in it.
- Optional:
  - A briefing or description of what the data is for (default `README.md`).
  - An existing data dictionary (or a `data_dictionary` sheet in the workbook).
  - Settings from an earlier run (`outputs/00_pipeline/settings.json`).

## Tools and resources

- The step skills, each in its own folder next to this one
  (`../{skill-name}/SKILL.md`). Read a step's skill when you reach that step,
  not before.
- `../pipeline-harness/`: the folder layout (`references/layout.yaml`), the
  stage contracts (`references/contracts.yaml`) and the gate
  (`scripts/harness.py`). Read `../pipeline-harness/SKILL.md` before step 0.
- [references/dependency-map.md](references/dependency-map.md): full two-track
  DAG, hard vs soft dependency matrix, failure traps, `clean_data` ↔ `pii`
  privacy lock, and single-language / `skip_z3` fallback pathways. **Read
  before step 0.**
- **Runtime prerequisites & optional pathways (check up front during step 2, never install without user permission):**
  - Python 3 with `pyyaml`, `z3-solver` and `openpyxl` for the harness gate and Z3 checks; `rdflib`, `pyshacl` and `owlrl` for semantic checks.
  - **Preferred language (`language`: `R`, `Python`, or `both`):** language-agnostic skills (`data-extraction-skill`, `deduplicate-records`, `pii-redaction`, `export-data`) always use the user's preferred language.
  - **Formal Z3 pathway (`z3_pathway`: `enabled` or `skip_z3`):**
    - `enabled` (default when Python 3 + `z3-solver` + `openpyxl` are available, or installed with user permission): runs full Z3 formal verification across `picot-aims`, `dq-dimensions`, `dq-date-flags`, `dq-date-clean`, `dq-data-clean`, and the `pipeline-harness` gate.
    - `skip_z3`: if the user prefers R (or cannot install Python / `z3-solver`), skip the Z3 solver proofs cleanly rather than hard-failing on technology choice, execute the equivalent non-imputing, immutable steps in the user's chosen language per [references/dependency-map.md](references/dependency-map.md), and log `Z3 formal verification: SKIPPED by technology choice` prominently under **Decisions** and **Caveats** in `outputs/00_pipeline/pipeline_summary.md` and `Documentation/Wiki-Guide.md`.
  - **Secondary runtime (`R` for `dq-dimensions` when user chose `Python`, or `Python` when user chose `R`):** check availability up front; ask permission to install missing packages **or** take the single-language fallback in [references/dependency-map.md](references/dependency-map.md) so the pipeline never fails solely due to missing secondary-language tooling.

Below, `H` stands for `python .agents/skills/pipeline-harness/scripts/harness.py`
(on Windows `python`, on macOS and Linux `python3`), run from the project root.

## Steps

| # | Step | Skill | Stage and folder (`outputs/…`) | Changes data? | Optional | Checkpoint |
|---|---|---|---|---|---|---|
| 0 | Start the run | `pipeline-harness` | `pipeline` · `00_pipeline/` | No | No | |
| 1 | Aims and requirements | `picot-aims` | `aims` · `01_aims/` | No | No | yes |
| 2 | One CSV per sheet | `data-extraction-skill` | `extract` · `02_extract/` | No | No | |
| 3 | Data dictionary, column mappings & reference suggestions | `data-mapping-configs` | `mapping` · `03_mapping/` | No | No | yes |
| 4 | Data-quality profile (12 dimensions) | `dq-dimensions` | `quality` · `04_quality/` | No | No | |
| 5 | Date audit, flags only | `dq-date-flags` | `date_flags` · `05_date_flags/` | No | No | |
| 6 | Date cleaning | `dq-date-clean` | `clean_dates` · `06_clean_dates/` | New files | No | |
| 7 | Cleaning of all other values | `dq-data-clean` | `clean_data` · `07_clean_data/` | New files | No | yes |
| 8 | Deduplication | `deduplicate-records` | `dedup` · `08_dedup/` | New files | No | |
| 9 | Personal data: pseudonymisation & vault | `pii-redaction` | `pii` · `09_pii/` | New files | Yes | yes |
| 10 | Linked data (cross-table relational linkage check) | Handled via `pii-redaction` (`PER-` tokens) + `data-mapping-configs` (`_reference_datasets.json`), verified in `validation` | `linked` · `10_linked/` | No | Yes | |
| 11 | Validation and readiness gate | `data-validation` | `validation` · `11_validation/` | No | No | yes |
| 12 | Publish the dataset (`publish_dataset.py`), then any extra formats | `export-data` | `export` · `12_export/` | New files | No | |

`12_export/published/` is what Domains 2 to 4 read when the whole pipeline runs: one table per
mapping config, plain column names, duplicates removed once, identifiers pseudonymised so links
still join, and `schema.json` saying what every column means (its role). At step 3, make sure
every column gets a `semantic_role` and every link a `links_to`: the gate of step 3 requires them. A step
never writes outside its folder, and never changes an earlier step's folder.

### Key boundary rules (no duplicated or broken work)
- **No duplicated deduplication or premature PII conflicts in step 7 (`dq-data-clean`):** Inside the pipeline, align `clean_data` with steps 8–9 (`deduplicate-records` and `pii-redaction`) per [references/dependency-map.md](references/dependency-map.md): omit `deduplicate_staged` when step 8 owns deduplication; follow the `pipeline-harness` privacy contract (`pii: forbidden` on `07_clean_data/` requires `drop_identifying_columns: true` unless the team runs deferred pipeline mode `drop_identifying_columns: false` + `pii_deferred_to: "pii-redaction"` for raw-name fuzzy deduplication in `08_dedup/` followed by `09_pii/`). Lock step 9 (`pii`) up front in `settings.json` so raw PII never leaks unexpectedly into `11_validation/` or `12_export/`.
- **Non-destructive PII redaction (step 9):** Copy step 8's deduplicated CSVs plus unchanged reference sheets and `data_dictionary.csv` into `outputs/09_pii/`, keep pipeline provenance columns (`row_id`, `record_uid`, `source_excel_rows`, `n_source_rows`) unredacted, and run `pii-redaction` on `outputs/09_pii/`.
- **How step 10 (`linked`) is satisfied:** `pii-redaction` assigns identical keyed HMAC-SHA256 `PER-` tokens to matching names across every CSV in `outputs/09_pii/` (`linelist`, `contacts`, `serosurvey`), preserving person-level joins without exposing PII, while `outputs/03_mapping/_reference_datasets.json` declares reference/spatial keys (`ward`, `health_zone`, `hospital`). Step 10 checks that these cross-file link columns and reference lookups are aligned (or records `H skip linked` with rationale when satisfied directly by `09_pii` + `11_validation`).

## Instructions

1. **Look for an earlier run.** If `outputs/00_pipeline/manifest.json`
   exists, run `H status`, show the user the table, and ask whether to
   continue from the first stage that has not passed, or start again (then
   the user moves `outputs/` away; never delete it yourself). Do not repeat
   a passed step unless asked.

2. **Agree the settings, decision sign-off mode, and language/Z3 pathway** in
   one short exchange before any step runs. Ask only for what the user has not
   already said:
   - where the raw data (and any companion GeoJSON/reference files) is, and
     whether there is a briefing;
   - **preferred programming language:** `R`, `Python`, or `both`;
   - **decision sign-off mode (`decision_mode`):**
     - `interactive_signoff` — pause and ask the user to sign off on every
       ambiguity, mapping choice, cleaning policy, and checkpoint
       question-by-question as the pipeline runs; **or**
     - `batch_in_handover` — proceed using each step's documented conservative,
       non-imputing defaults without pausing on individual questions, and
       collect **every** decision, default assumption, and caveat into the
       handover report (`outputs/00_pipeline/pipeline_summary.md`, marked
       *Pending human sign-off*) and `Documentation/Wiki-Guide.md` for
       consolidated review at the end (still honouring harness checkpoints
       where `approve.py` is required);
   - **output format or formats** for step 12: CSV, Excel workbook, Parquet,
     or another;
   - **which optional steps to include** (`pii`, `linked` — lock step 9 `pii`
     up front so step 7's PII mode matches);
   - **whether row-level data may go into a FAIR package later**
     (`row_level_data`: `reference_only`, the default, or `include`).

   **Check runtimes up front** (`R` + `readxl`/`stringdist`/`jsonlite`,
   Python 3 + `pyyaml`/`z3-solver`/`openpyxl`) and resolve any technology gap
   *before* step 0:
   - If the user chose `R` and Python / `z3-solver` is missing, explicitly ask:
     *(a)* grant permission to install Python `z3-solver` (and `openpyxl`/`pyyaml`)
     to run the Z3 formal proofs and harness gate, **or** *(b)* set
     `z3_pathway: "skip_z3"` to skip Z3 proofs altogether and stay in native R
     (recording the skipped proofs as a decision and caveat).
   - If the user chose `Python` and R (`readxl`/`stringdist`/`jsonlite`) is
     missing, explicitly ask: *(a)* grant permission to install the R packages
     for `dq-dimensions`, **or** *(b)* run the pure-Python fallback pathway in
     [references/dependency-map.md](references/dependency-map.md) (with Z3
     enabled if `z3-solver` is present, or `skip_z3` if not).

   Repeat the full settings back and wait for the user to confirm them.

3. **Start the run** (step 0):
   `H init --set language=R --set z3_pathway=enabled --set decision_mode=interactive_signoff --set formats='["csv"]' --set optional_steps='["pii"]'`
   (with the confirmed values; add `--set confirmed_on=<date>` and
   `--set allow_secondary_runtime_install=true|false`). This writes
   `outputs/00_pipeline/`: `settings.json`, a checksum of every input file, a
   run manifest (git commit, package versions, a digest of every skill), the
   fingerprints the privacy check uses (salted hashes, never values) and the
   start of the hash-chained log. When `z3_pathway == "enabled"`, run
   `H layout`; it must say PROVED. Start `outputs/00_pipeline/transformation_log.md`
   with the confirmed settings, language/Z3 pathway, decision mode, and raw
   input checksums as its first entry.

4. **Run the steps in the order of the table.** For each step:
   - Tell the user in one line which step is starting.
   - When the harness is active, run `H paths <stage>`. It prints the folder to
     write to and the folders and files the step may read. Use exactly those,
     even where the step's own skill names a default.
   - Read that step's skill (`../<skill-name>/SKILL.md`) and follow it as
     written. Do not shorten it, and do not do the step's work in any other
     way.
   - Honour `settings.json#z3_pathway` and `settings.json#decision_mode`:
     - in `interactive_signoff` mode: let every step skill's own questions and
       stops reach the user; never answer them on the user's behalf;
     - in `batch_in_handover` mode: apply conservative, non-imputing,
       non-destructive defaults (keeping conflicting records unmerged in review
       files, keeping `needs_review` flags visible, never modifying raw data),
       and log every assumed default and unresolved ambiguity in
       `transformation_log.md` and `pipeline_summary.md` as **Pending human
       sign-off**.
   - Then **gate the step** (when harness/Z3 is enabled): `H gate <stage>`.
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
   - Confirm that a structured, PII-free entry was appended to
     `outputs/00_pipeline/transformation_log.md` (and that the step's wiki log
     entry was added to `Documentation/Wiki-Guide.md` if present): step number
     & skill, gate status (`PASSED`, `APPROVED`, `SKIPPED`, or `STOPPED`),
     inputs & outputs, **Decisions** (user choices, policy settings, mappings,
     overrides), **Caveats** (residual limitations, unresolved items,
     assumptions, warnings, or `Z3 skipped`), rows/cells affected, and links
     to the step's detailed report/logs.

5. **If a step's skill is not installed**, say so, and ask the user whether
   to skip the step (optional steps only) or stop the pipeline. Record the
   answer in the log. Never improvise a missing step.

6. **If a step fails or stops**, do not continue to later steps. Report what
   stopped it and what is needed to continue, and record it in the log.

7. **Close** after step 12 (`transformation_log.md`, handover report
   `pipeline_summary.md`, and `Documentation/Wiki-Guide.md`):
   - When the harness is active, `H verify` must say OK: the log chain is
     intact, no passed folder has changed since its gate, every checkpoint is
     approved for its current outputs.
   - Verify `outputs/00_pipeline/transformation_log.md` has one complete,
     PII-free entry for every step (0 through 12) containing that step's
     **Decisions** and **Caveats**, plus links to every step's audit log.
   - Write `outputs/00_pipeline/pipeline_summary.md` (the closing handover
     report) and show it to the user with explicit sections for:
     - **Pipeline status:** table of all steps with their gate status (from `H status`) and Z3 / `readiness_gate` outcome;
     - **Data mappings from the upstream `data-mapping-configs` skill (step 3):** list every confirmed mapping config in `outputs/03_mapping/<dataset>.json` (noting source → normalised lowercase `snake_case` target column renames, types, confirmed PII flags, and recorded ambiguity decisions) plus the consolidated reference dataset index (`outputs/03_mapping/_reference_datasets.json`, separating workspace reference files from recommended code lists/aliases);
     - **Key decisions:** consolidated list of every user decision, policy choice, language/Z3 pathway, mapping resolution, and override across steps 0–12 (marked *Pending human sign-off* if `decision_mode == "batch_in_handover"`);
     - **Caveats and unresolved items:** consolidated list of every residual limitation, data-quality caveat (random blanking, cleared/unverified heap-day dates, fragile name-based joins, occupancy uncertainty, quasi-identifier re-identification risk, CSV/Excel format caveats, or skipped Z3 proofs), and unresolved review item left for human adjudication;
     - **What changed:** cell edits, duplicate merges, blanks recovered, and PII columns pseudonymised, taken strictly from step outputs;
     - **Handover artifacts:** paths to the published dataset (`outputs/12_export/`), the data mappings (`outputs/03_mapping/`), the PII vault & key reminder (if step 9 ran), and `outputs/00_pipeline/transformation_log.md`.
   - **Update `Documentation/Wiki-Guide.md`:** if `Documentation/Wiki-Guide.md`
     exists, insert a concise, PII-free closing subsection (newest first) under
     `## Data management pipeline & handover log` summarising the run timestamp,
     step statuses, applied data mappings (`outputs/03_mapping/`), key
     **Decisions**, key **Caveats**, and relative links to
     `outputs/00_pipeline/pipeline_summary.md` and
     `outputs/00_pipeline/transformation_log.md` (never paste names, tokens,
     record IDs, or vault keys). Also remind the user to add major team-level
     decisions to `Documentation/Project/Decision-Log.md`.
   - Offer the FAIR package (`fair-package` skill) and the full pipeline
     (`full-pipeline` skill) as next steps.

**Personal data.** Do not print names or identifiers in the chat, the log or
the summary. The gate fails a step whose outputs contain an identifying value
from the raw data, except where the layout allows it (`02_extract`, `08_dedup`).

**Source files.** No step may modify the raw data, or an earlier step's
outputs. The gate detects both (exit 3).

## Outputs

In `outputs/00_pipeline/` (written by the harness unless noted):

- `settings.json`: the confirmed settings (`language`, `z3_pathway`, `decision_mode`, `formats`, `optional_steps`, `row_level_data`, etc.).
- `input_manifest.json`, `tree_snapshot.json`, `manifest.json`: what went in.
- `stages/<stage>.json`, `validation/<stage>.json`, `formal/<stage>.smt2|.json`,
  `semantic/`: the gate's record of each step.
- `approvals/<stage>.json`: a person's approval of each checkpoint.
- `log.jsonl`: every init, gate, skip and approval, hash-chained.
- `transformation_log.md` (this skill): chronological, PII-free transformation
  and decision record covering every step (0–12) with **Decisions**, **Caveats**,
  counts, and links to step reports.
- `pipeline_summary.md` (this skill): closing executive handover report,
  including gate statuses, applied data mappings (`outputs/03_mapping/*.json`
  and `_reference_datasets.json` from `data-mapping-configs`), consolidated
  **Key decisions**, consolidated **Caveats and unresolved items**, change
  counts, and final output paths.

Each step writes its own outputs to its own numbered folder, as the table says.

## Success criteria

- The settings file exists, and the user confirmed the settings (including
  `language`, `z3_pathway`, and `decision_mode`) before any step ran.
- Every step in the table has a gate status (`PASSED`, `APPROVED`, or `SKIPPED`
  with a reason) and has **Decisions** and **Caveats** recorded in
  `transformation_log.md`, carried into `pipeline_summary.md`, and logged in
  `Documentation/Wiki-Guide.md` (if present). When the harness/Z3 pathway is
  enabled, `H verify` says OK; when `z3_pathway == "skip_z3"`, skipped Z3 proofs
  are prominently logged as a decision and caveat.
- Every decision matches `settings.json#decision_mode`: signed off interactively
  before execution (`interactive_signoff`), or collected and marked *Pending
  human sign-off* in `pipeline_summary.md` (`batch_in_handover`).
- No step that changes data ran before the mapping checkpoint was approved,
  and each step read only what `H paths` allowed.
- The raw data is unchanged (the gate proves `inputs_unchanged` at every step).
- Zero personal data appears in `transformation_log.md`, `pipeline_summary.md`,
  `Documentation/Wiki-Guide.md`, or chat output.

## Limitations and human review

- The gate checks what its validators and obligations state
  (`pipeline-harness/references/contracts.yaml`). A pass does not show that
  a cleaning rule was the right rule; a person decides that at the checkpoints.
- The order of steps is fixed. A dataset that needs a different order must be
  run step by step with the individual skills, gated one by one.
- `approve.py` needs a person at a terminal. It is a practical barrier, not
  authentication: the name is not verified.
- When `z3_pathway == "skip_z3"` or a single-language fallback is used (e.g.,
  pure R without Python/`z3-solver`, or pure Python without R), formal SMT/Z3
  proofs are skipped; deterministic checks and human review of
  `pipeline_summary.md` and `outputs/11_validation/data_quality_report.md`
  carry the verification burden.
- When `decision_mode == "batch_in_handover"`, conservative defaults are applied
  automatically, but every auto-applied decision and caveat remains **Pending
  human sign-off** until a person reviews and approves `pipeline_summary.md`
  before releasing `outputs/12_export/` to downstream domains.
- A person must read the unresolved items in the summary before the data is
  used.


## Assumptions Checklist
Record all pipeline assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `transformation_log.md` or `assumptions_checklist.md` and verify:
- [ ] **Step ordering & contract fidelity (`origin: Analyst choice`)**: Fixed step sequence is valid for this dataset and each step's output contract matches the next step's expected inputs (`handling: Sensitivity`).
- [ ] **Pipeline track consistency (`origin: Analyst choice`)**: Modular CSV pipeline (`deduplicate-records` + `pii-redaction`) and Z3 workbook cleaning pipeline (`dq-data-clean`) are not mixed incompatibly (`handling: Limitation`).
- [ ] **Raw-file immutability (`origin: Operational`)**: Raw source exports are never mutated in place (`handling: Sensitivity`).
- [ ] **Human gate approvals (`origin: Operational`)**: Every dictionary ambiguity, PII decision, and validation readiness gate was explicitly confirmed by a person (`handling: Limitation`).
