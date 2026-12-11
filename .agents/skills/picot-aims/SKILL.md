---
name: picot-aims
description: Reads an outbreak scenario briefing, extracts the requirements for the data pipeline, and defines one or more analysis aims in PICOT form (Population, Intervention, Comparison, Outcome, Time), step by step. Formalises them in Z3 and writes formalized_aim.md only if the Z3 check passes. Use when asked to extract requirements from a briefing, define aims, objectives or research questions, write PICOT aims, or formalise the aims of an outbreak analysis.
---

# Briefing to formalised PICOT aims

## Inputs
- Required: the briefing, a markdown or text file describing the situation,
  the data and the tasks (supplied by the user or workspace, e.g. `README.md`).
- Required: the data workbook (`.xlsx`) the briefing points to, for its
  `data_dictionary` sheet (or its sheet header rows if no `data_dictionary`
  sheet is present). Use the file the briefing says your domain may use.
- Optional: a domain or task to restrict the aims to. Without one, cover
  every domain in the briefing's task list.

## Tools and resources
- Python 3 with `z3-solver` and `openpyxl`, for the check only. Install if
  missing (only with user permission): `python -m pip install z3-solver openpyxl`
  (on Windows try `python`, then `py`, then `python3`).
- **Pipeline pathway (`outputs/00_pipeline/settings.json`):** if `z3_pathway` is
  `"skip_z3"` (for example, in an R-only environment where Python/`z3-solver`
  cannot be installed), write `outputs/01_aims/aims.json` and
  `formalized_aim.md` directly and log `Z3 formal verification skipped` under
  **Decisions** and **Caveats** in the handover report and `Wiki-Guide.md`.
- `scripts/check_aims.py` in this skill's folder: the Z3 check. Do not edit it.
- `references/aims_schema.md` in this skill's folder: the exact format of
  `aims.json` and the rules the check applies. Read it before step 4.

## Instructions

Work through the steps in order. After each step, tell the user in two or
three lines what it produced before going on. Do not stop for approval
unless the briefing contradicts itself.

1. **Read the briefing with line numbers.** Find the parts on the situation,
   the data, prior information and the tasks. Note the dates the briefing
   gives: the earliest date of the event (`study_start`) and the last day
   the data covers (`data_end`).
2. **Extract the pipeline requirements.** List each thing the data pipeline
   must take in, do, produce, respect or reproduce, one per requirement,
   with its type: `input`, `process`, `output`, `constraint`,
   `validation_target` (a number the result must match) or `context`
   (a fact that anchors dates or scope). Copy for each the exact words from
   the briefing and the line numbers they are on. Do not add requirements
   the briefing does not state. A rule about which file a domain may use is
   a `constraint` with `allowed_input` and `applies_to_domains`, using the
   domain names exactly as the briefing writes them.
3. **Draft the aims.** One aim per distinct question a task asks; a task
   with several verbs ("estimate ..., project ..., assess ...") gives
   several aims. Give each a type: `data_management`, `descriptive`,
   `analytic` or `predictive`. A requirement that no aim serves goes in
   `out_of_scope`, with the reason.
4. **Write PICOT for each aim.**
   - P: who or what is counted, and where. O: what is measured, with its
     measure (count, proportion, rate, delay, ratio, reproduction number).
     T: start and end date of the observed window, plus `horizon_end` for a
     projection.
   - I and C: the intervention or exposure, and what it is compared with.
     For data management, I is the processing and C is the reference it is
     checked against (for example the briefing's totals). Where I or C does
     not apply, mark it not applicable and say why.
   - Map P, O and, where they use data, I and C to the sheets and columns of
     the data dictionary. Use only names that are in it.
5. **Write `outputs/01_aims/aims.json`** in the format of
   `references/aims_schema.md`.
6. **Run the Z3 check** from the project root:
   ```
   python .agents/skills/picot-aims/scripts/check_aims.py --aims outputs/01_aims/aims.json --briefing <briefing> --workbook <workbook> --outdir outputs/01_aims
   ```
   (`<briefing>` and `<workbook>` are the files from Inputs.)
   - PASS (exit 0): the script has written `outputs/01_aims/formalized_aim.md`,
     `aims.smt2` and `z3_report.json`. Go to step 7.
   - FAIL (exit 1): it lists every broken rule. Fix `aims.json` where it
     misstates the briefing or the data (wrong quote, wrong lines, a column
     that does not exist, a date outside the data) and run again. Never make
     it pass by deleting a requirement, moving one to `out_of_scope` without
     a real reason, or editing the script. After three failed runs, stop and
     report the broken rules.
   - Exit 2: `aims.json` is malformed; fix the format and run again.
7. **Log decisions and caveats to the handover document and wiki.**
   - Append a concise, PII-free entry to `outputs/00_pipeline/transformation_log.md` (creating the folder if needed) and ensure `outputs/00_pipeline/pipeline_summary.md` (the handover report) carries forward this step's **decisions** (confirmed aims, scope boundaries, out-of-scope reasons, and `validation_target` figures) and **caveats** (briefing ambiguities, assumptions not checkable by Z3, and items requiring human sign-off).
   - If `Documentation/Wiki-Guide.md` exists, add a concise, PII-free subsection (newest first) under `## Data management pipeline & handover log` with the UTC timestamp, `picot-aims` Z3 status, key **Decisions**, **Caveats**, and link to `outputs/01_aims/formalized_aim.md`. If `Documentation/Wiki-Guide.md` is absent, skip and say so.
8. **Report.** Give the user the aims in a short list (id, type, one line
   each), the number of requirements, the Z3 result, and the files written.
   Do not write `formalized_aim.md` by hand: it is generated from the
   checked `aims.json` so the two cannot differ.

## Outputs
All in `outputs/01_aims/`:
- `aims.json`: requirements, aims and PICOT, the formal structure.
- `aims.smt2`: the same as a Z3 formalisation (SMT-LIB text).
- `z3_report.json`: PASS or FAIL, number of rules, broken rules.
- `formalized_aim.md`: only when the check passes. Each aim's PICOT table
  with data mapping, the requirements with briefing line numbers, what is
  out of scope, and the rules checked.

## Success criteria
- `z3_report.json` says PASS and `formalized_aim.md` exists.
- Every task verb in the briefing's task list is an aim or is in
  `out_of_scope` with a reason.
- Every number the briefing gives to check results against (record counts,
  deaths) is a `validation_target` requirement.
- Every column in the PICOT tables exists in the data dictionary.
- The rule on which data file each domain may use is a constraint, and
  every aim obeys it.

## Limitations and human review
- Z3 checks that the aims are complete, traceable and consistent in dates,
  data and scope. It does not check that they are the right questions, or
  that a method can answer them.
- The aims are drafted by the agent from the briefing. A person must confirm
  the list of aims, the comparators chosen and the out-of-scope reasons
  before the analyses are built on them.
- The quote check matches words, not meaning: a requirement can quote the
  briefing correctly and still paraphrase it wrongly.


## Assumptions Checklist
Record all PICOT formalisation assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) alongside `formalized_aim.md` and verify:
- [ ] **Briefing authoritativeness (`origin: Literature/External`)**: Scenario briefing text is authoritative and internally consistent; any contradiction is flagged for the user (`handling: Limitation`).
- [ ] **Time-window alignment (`origin: Data-dictated`)**: `study_start` and `data_end` match the actual data extract cut-off and surveillance scope (`handling: Sensitivity`).
- [ ] **Data dictionary completeness (`origin: Data-dictated`)**: Dictionary accurately reflects all available columns and tables; out-of-scope aims cite explicit missing fields (`handling: Limitation`).
- [ ] **Input-file domain boundaries (`origin: Operational`)**: `allowed_input` constraints (raw vs processed workbook by domain) accurately reflect governance rules (`handling: Sensitivity`).
