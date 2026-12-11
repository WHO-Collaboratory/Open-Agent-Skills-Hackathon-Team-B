# Formal Checks

How the Domain 1 skills check their own output files with Z3 before they write the readable version. Status: **Proposed** (P9 in the [Decision Log](../Project/Decision-Log.md)). Written 10 December 2026; required checks added the same day.

[[_TOC_]]

## The pattern

Each skill first writes a structured file (JSON). A bundled script then checks it. Only if the check passes does the script write the readable file.

::: mermaid
graph TD
  A[Agent writes the structured file<br/>aims.json or dq_checks.json + findings]
  B[Check script<br/>every value becomes a fact<br/>every rule becomes a named statement]
  C{Z3: can all rules hold<br/>together with these facts?}
  D[Readable file written<br/>formalized_aim.md or dq_profile.md<br/>plus .smt2 and report]
  E[Broken rules listed<br/>no readable file]
  A --> B --> C
  C -->|yes| D
  C -->|no| E
  E -->|agent fixes the structured file<br/>at most three tries| A
:::

Two consequences:

- **The readable file cannot disagree with what was checked**, because it is generated from the checked file and from nothing else.
- **A missing readable file means a failed check.** An old one is deleted when a check fails, so a stale file is never mistaken for a pass.

The agent may fix the structured file where it misstates the briefing or the data. It may not make the check pass by deleting a requirement, by adding a "not applicable" reason that is not true, or by editing the script.

## What a pass guarantees

### `picot-aims`

| Rule | In words |
|---|---|
| Traceable | Every requirement quotes the briefing word for word, on the lines it cites |
| Complete | Every requirement is served by at least one aim, or listed as out of scope with a reason |
| PICOT | Population, outcome and time are always stated; intervention and comparison are stated or marked not applicable with a reason; analytic aims have both |
| Time | Every window lies within the data; an intervention starts inside its window with time before it; only projections look past the end of the data |
| Data | Every column an aim names exists in the data dictionary |
| Inputs | Each aim uses the data file its domain is allowed to use |

### `dq-dimensions`

| Rule | In words |
|---|---|
| Coverage | Every column is checked on every dimension that applies to its kind, and every sheet on every sheet-level dimension, or the gap is marked not applicable with a reason |
| Required checks | Every date column is checked for days with far more records than the days around them (batch entry, default dates); every name and id column for typing errors, between copies of the same record or against another sheet listing the same people; every sheet of people for duplicates in stages, so that a copy with a blank or misspelt id or name is still found. Each, or a reason why it does not apply |
| Parameters | Settings of those checks are in sensible bounds, and a check that looks inside duplicate groups uses exactly the groups the duplicate check reports |
| References | Every column read from another sheet exists |
| Consistent | Allowed ranges on one column overlap; allowed-value lists on one column share a value; no allowed date lies after the data extract; the date ranges and date orders of a sheet can all hold for one record at once |
| Findings | Every check has exactly one finding, and its status agrees with its count |
| Privacy | No finding shows a value from a column that identifies people |

## What Z3 does here, plainly

Z3 is a solver that decides whether a set of logical statements can all be true at once, and if they cannot, says which of them conflict.

- **Most rules are yes/no facts** that the script works out itself, such as "this quote appears in the briefing". Z3 holds them in one formal file; it adds bookkeeping, not insight.
- **Some rules are solved.** Date ranges and date orders are written with unknowns. Z3 decides whether one record could satisfy all of them, and if not, names the rules that conflict. Example: "reporting is on or after 20 April", "testing is on or before 10 April" and "testing is not before reporting" each look fine alone; Z3 shows that together they rule out every record.
- **The `.smt2` file** is the whole formalisation in SMT-LIB, the standard text format such solvers read. Any SMT solver can check it again, and it can travel with the outputs as part of their metadata.

What a pass does **not** guarantee:

- that the aims are the right questions, or that a method can answer them;
- that a quote is paraphrased correctly in the requirement built on it;
- that the data has no problems of a kind the checks do not look for.

A person still reviews the aims, the choices behind the checks (allowed values, synonyms), and the questions in the profile.

## Running the checks

From the project root, after the skill has written its structured file:

```bash
python .agents/skills/picot-aims/scripts/check_aims.py --aims outputs/01_aims/aims.json --briefing README.md --workbook data-scenario-B/raw/outbreak_data_2026-04-29.xlsx --outdir outputs/01_aims

python .agents/skills/dq-dimensions/scripts/check_dq.py --checks outputs/04_quality/dq_checks.json --findings outputs/04_quality/dq_findings.csv --custom outputs/04_quality/dq_custom.R
```

| Exit code | Meaning |
|---|---|
| 0 | Pass: readable file, `.smt2` and report written |
| 1 | Rules broken: listed on screen and in the report; no readable file |
| 2 | The structured file could not be read |

Needs Python 3 with `z3-solver` and `openpyxl` (`python -m pip install z3-solver openpyxl`).

## Using the pattern in other domains

The SitRep design already has a step of the same shape: `check_report.py` verifies the finished report against `indicators.json` ([Skill Design](../Skill/Skill-Design.md#instruction-steps)). The pattern generalises:

1. Write the structured result first; generate anything readable from it.
2. Write each rule as a named statement, so a failure names the rule.
3. Write the readable output only on a pass.

Whether other domains adopt it inside their skills is still [open question T10](../Project/Open-Questions.md).

## From one skill to the whole pipeline

Since 11 December 2026 the same three ideas also run **between** skills, for every stage of every domain: the [Stage Gate](../Pipeline/Stage-Gate.md) writes the facts its independent validators recompute as one SMT-LIB file per stage, with obligations named in `contracts.yaml` and a vacuity guard first, and writes the stage record only from what was checked. It requires each skill's own report on this page to say PASS (`own_formal_check_passed`). The two levels answer different questions: the skill's check asks whether its own files are complete and consistent; the gate asks whether they agree with the raw data and with earlier stages, whether anything changed afterwards, and whether a person approved them. See [Approaches](../Pipeline/Approaches.md).
