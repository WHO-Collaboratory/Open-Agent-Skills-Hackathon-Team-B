# Pipeline and Assurance

How the four domains run as one pipeline that later steps can depend on: one folder layout for every skill, one gate after every stage, a person's approval at the checkpoints, and a FAIR package at the end. Status: **Proposed** (P20 to P30 in the [Decision Log](Project/Decision-Log.md)). Written 11 December 2026; published dataset, roles and scenario-agnostic inputs added the same day after the integration graph. The skills exist and pass their fault probes. The pipeline has not yet run end to end on agent-made outputs of every stage.

> [!NOTE]
> Like [Data Management](Data-Management.md), this section describes methods and files only. It quotes no figures from the data.

| Page | Use it for |
|---|---|
| [Approaches](Pipeline/Approaches.md) | **Start here.** Every approach we use to make outputs trustworthy, in one place: what it guarantees, what it does not, and which skill does it |
| [Gap Analysis](Pipeline/Gap-Analysis.md) | What the pipeline lacked compared with AJ's `epi-pipeline` suite, what we added, what we found broken, and what is not ported yet |
| [Data Layout](Pipeline/Data-Layout.md) | The one file system: which stage writes where, what it may read, and how the old paths were moved |
| [Stage Gate](Pipeline/Stage-Gate.md) | What `harness.py gate` checks after every stage, the Z3 obligations, exit codes, records and approvals |
| [Published Dataset](Pipeline/Published-Dataset.md) | The one dataset Domain 1 hands on, its `schema.json` and column roles, one denominator for Domains 2 to 4, and how the pipeline stays scenario-agnostic |
| [Semantic Checks](Pipeline/Semantic-Checks.md) | The OWL 2 RL and SHACL layer beside Z3 |
| [FAIR Package](Pipeline/FAIR-Package.md) | The RO-Crate the run ends with |
| [Guardrails](Pipeline/Guardrails.md) | What an agent may and may not do, and which protection holds against what |
| [Fault Probes](Pipeline/Fault-Probes.md) | How we test that each guard catches what it is for |

## The pipeline in one picture

::: mermaid
graph TD
  B[Briefing] --> A1
  R[(data-scenario-B/raw<br/>read-only)] --> D1
  subgraph D1[Domain 1: data management, outputs/01 to 12]
    A1[01 aims ✋] --> X2[02 extract] --> M3[03 mapping ✋] --> Q4[04 quality] --> F5[05 date flags]
    F5 --> C6[06 clean dates] --> C7[07 clean data ✋] --> U8[08 dedup] --> P9[09 PII ✋]
    P9 --> V11[11 validation ✋] --> E12[12 export: published dataset + schema.json]
  end
  E12 --> D2[Domain 2: 20 descriptive]
  E12 --> D3[Domain 3: 30 to 39 delays, nowcast, Rt, forecast, severity, vaccine, uncertainty, audit]
  D2 --> D4[Domain 4: 40 reports ✋, 41 review, 42 wiki]
  D3 --> D4
  D4 --> K[90 package: RO-Crate]
  G{{gate after every stage:<br/>layout · contract · validator · privacy · integrity · Z3 · SHACL}}
:::

✋ marks a checkpoint: the gate passes the stage, then a person approves it in their own terminal before any later stage may pass. Each box is a folder under `outputs/`; its number is its place in the pipeline.

## The new skills

| Skill | What it does |
|---|---|
| `pipeline-harness` | The folder layout (`layout.yaml`), the stage contracts (`contracts.yaml`), the gate (`harness.py`), independent validators, approvals, the hash-chained log, lint and path migration, the agent guardrails, and the fault probes |
| `semantic-check` | OWL 2 RL ontology, knowledge graphs and SHACL shapes for the aims, the data dictionary, the run's provenance and the RO-Crate |
| `fair-package` | Builds the RO-Crate 1.2 of a run and the script that re-checks its Z3 results |
| `full-pipeline` | Runs Domains 1 to 4 and the package in the layout, gating every stage |

`data-management-pipeline` was rewritten to start a run, ask the harness for each step's folders, gate each step and stop at the checkpoints. Eight Domain 1 skills had their output paths moved to the layout (see [Data Layout](Pipeline/Data-Layout.md#what-moved)).

## Quick start

From the project root (`python3` on macOS and Linux):

```bash
python -m pip install pyyaml z3-solver openpyxl rdflib pyshacl owlrl
python .agents/skills/pipeline-harness/scripts/harness.py layout          # must say PROVED
# a run on another scenario names its folders: harness.py init --set raw_dir=... --set processed_dir=... --set briefing=...
python .agents/skills/pipeline-harness/tests/run_probes.py                # every probe as expected
```

Then ask the assistant to "run the full pipeline" (`full-pipeline`) or "run the data management pipeline" (`data-management-pipeline`). Approving a checkpoint is a person's step, in their own terminal:

```bash
python .agents/skills/pipeline-harness/scripts/approve.py <stage> --by "Your Name"
```
