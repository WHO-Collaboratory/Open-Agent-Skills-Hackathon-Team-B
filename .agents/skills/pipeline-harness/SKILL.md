---
name: pipeline-harness
description: The pipeline's one folder layout and its gate. Starts a run (input snapshot, manifest), says where each stage reads and writes, and after each stage checks contract, independent validator, privacy, integrity and Z3 obligations. Use to start, gate, check or verify a pipeline run.
---

# Pipeline harness: one file system, one gate

Every stage of the Team B pipeline, in all four domains, reads from and writes to the folders
in `references/layout.yaml`, and passes the same gate before a later stage may use its
outputs. The gate decides independently of the stage: it never trusts what a stage says
about itself. Adapted from AJ's `epi-pipeline` harness (albertjanvanhoek/Hackathon).

## Inputs
- Required: the project root (the folder with `data-scenario-B/` and `.agents/skills/`).
- Required for `gate`: the stage's outputs in its folder.
- Optional: settings for `init` (`--set key=value`, JSON values allowed).

## Tools and resources
- Python 3 with `pyyaml`, `z3-solver`, `openpyxl`
  (`python -m pip install pyyaml z3-solver openpyxl`). `rdflib`, `pyshacl`, `owlrl` for the
  semantic sets (skill `semantic-check`).
- `references/layout.yaml`: the folders, what each stage may read, privacy policy, checkpoints.
- `references/contracts.yaml`: per stage the outputs, its own formal report, its validator
  and its Z3 obligations; the obligations every stage shares.
- `references/TOOL_POLICY.md`: what agents may and may not do. **Read it.**
- `references/roles.yaml`: what a column can mean (`onset_date`, `person_link`, `count`, ...). The
  mapping gives every column a role; the published dataset's `schema.json` carries them; later
  skills find their columns by role. Nothing in the harness names a scenario's files or columns.
- `scripts/harness.py`: `init`, `paths`, `gate`, `skip`, `set`, `status`, `verify`, `layout`.
- `scripts/approve.py`: for a **person** at a terminal. Agents never run it.
- `scripts/validators/`: one independent validator per Domain 1 stage, `aggregate` for
  Domains 2-4, `package` for the RO-Crate.
- `scripts/lint_skills.py`, `scripts/migrate_paths.py`: find and fix paths outside the layout.
- `assets/guardrails/`: Claude Code hook and settings that enforce the tool policy.
- `tests/run_probes.py`: fault probes; each breaks the pipeline in one way and checks the
  gate refuses it for the right reason.

Do not edit the references, the scripts or the validators to make a gate pass.

In the commands below `H` is `python .agents/skills/pipeline-harness/scripts/harness.py`,
run from the project root (`python3` on macOS and Linux).

## Instructions
1. **Start a run** once, after the user has confirmed the settings:
   `H init --set raw_dir=<folder of the raw export> --set processed_dir=<folder, if any> --set briefing=<file> --set language=R`.
   The folders default to `layout.yaml`'s `defaults` (this scenario's `data-scenario-B/...`); for
   another scenario, set them. Both folders become read-only for the run. It snapshots every input file
   (sha256), records the git commit, package versions and a digest of every skill, and
   builds salted fingerprints of identifying values (names, ids) for the privacy check.
   If a run exists it refuses: show `H status` and ask the user.
2. **Check the layout**: `H layout`. It must print `PROVED`. Anything else is a team issue:
   stop and report it.
3. **Before running a stage**, ask where it goes: `H paths <stage>` (for stages filled by
   several skills: `H paths <stage> --skill <name>`). Write only to `write_to`; read only
   what it lists. Never write under `data-scenario-B/`.
4. **After the stage's skill has finished**, gate it: `H gate <stage>`. The gate runs, in
   order: layout (no stray writes), contract (outputs present, columns), the stage's own
   formal report, the independent validator, the privacy scan, integrity (inputs and
   upstream outputs unchanged, upstream checkpoints approved), the Z3 obligations, and the
   semantic shapes where the contract lists a set.
   - exit 0 `PASSED`: continue.
   - exit 2 `AWAITING_APPROVAL`: a checkpoint. Tell the user what to review and that **they**
     approve with `python .agents/skills/pipeline-harness/scripts/approve.py <stage> --by "Name"`
     in their own terminal. Do not continue until `H status` shows it approved.
   - exit 1 `FAILED`: read what failed (on screen, and in
     `outputs/00_pipeline/validation/<stage>.json` and `formal/<stage>.json`). Fix the
     stage by following its skill again. After three failures, stop and report.
   - exit 3: an input or an earlier stage's outputs changed. Stop and tell the user which.
5. **Skip** an optional stage only with the user's reason: `H skip <stage> --reason "..."`.
   **Domains 2 to 4** in an end-to-end run (`H set analysis_input=export`): after a skill has run,
   record what it read: `H inputs <stage> --skill <name> --dataset outputs/12_export/published/<table>.csv --records <table>=<rows it loaded>`.
   The gate then checks that the dataset is the published one, unchanged, and that the skill used
   its record count: no second de-duplication. (Case-definition filters applied later in the
   analysis are not counted here.)
6. **At the end**, `H verify`: the log chain is intact, every gated folder is unchanged,
   every checkpoint is approved for its current outputs, every formal result passed.
7. **Report** with `H status`, quoting gate results, never values from the data.

## Outputs
In `outputs/00_pipeline/` (the only folder the harness writes):
- `settings.json`, `input_manifest.json`, `tree_snapshot.json`, `manifest.json`,
  `pii_fingerprints.json` (salted hashes; never published).
- `stages/<stage>.json`: status, outputs with sha256, digest, upstream digests, components on.
- `validation/<stage>.json`: every check, every fact, the details behind a failure.
- `formal/<stage>.smt2`, `formal/<stage>.json`: the obligations in SMT-LIB and Z3's answers.
- `semantic/<set>.*`: knowledge graph, SHACL report and result (skill `semantic-check`).
- `approvals/<stage>.json`: who approved which digest, when (written by `approve.py`).
- `log.jsonl`: init, gates, skips, settings and approvals, each entry hash-chained.

## Success criteria
- `H layout` prints `PROVED` and `H verify` prints `OK`.
- Every stage that ran has status passed or approved; optional ones not run are skipped with a reason.
- No file was written under `data-scenario-B/`, and none outside `outputs/`, the scratch
  folders and the declared external paths (`no_stray_writes` holds at every gate).
- `python .agents/skills/pipeline-harness/tests/run_probes.py` reports every probe behaving as expected.

## Limitations and human review
- The gate proves the stated obligations over facts the validators extract. A validator
  checks what it is written to check; a pass is not proof that a cleaning rule was right.
- Validators for Domains 2-4 check form and privacy only; analysis-specific recomputation is
  the domain skills' own (and `modeling-audit`'s) job.
- The privacy scan finds identifying values that appear verbatim (after trimming and case
  folding). It will not find a name that was misspelt or abbreviated on the way. Numeric
  identifiers are matched only in identifier-like CSV columns.
- `approve.py` is a practical barrier, not authentication. The hook is a speed bump. For real
  data, run the agent with OS-level read-only access to inputs and the harness.
