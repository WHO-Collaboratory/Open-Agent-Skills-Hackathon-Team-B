---
name: semantic-check
description: OWL 2 RL + SHACL checks of the pipeline's metadata, beside Z3: data dictionary, PICOT aims, run provenance and the RO-Crate. Called by the pipeline gate; use directly to check meaning and links of metadata.
---

# Semantic checks: the meaning and links of the metadata

Z3 checks values and counts. This layer checks what the metadata means and how it links:
that every column is defined, that a categorical column names its code list, that every
aim's population and outcome point at real columns, that every published file traces back
to the raw data, that every checkpoint was approved for exactly what was gated. Each layer
covers what the other cannot see. Adapted from AJ's `epi-pipeline` semantic layer (v0.3).

## Inputs
- Required: a project with a pipeline run (`outputs/00_pipeline/`).
- Per set, the files it reads (never written by the stage under check):

| Set | Gate of stage | Reads |
|---|---|---|
| `aims` | `aims` | `outputs/01_aims/aims.json`, the workbook's data dictionary |
| `dictionary` | `mapping` | `outputs/03_mapping/*.json`, `outputs/02_extract/*/data_dictionary.csv` |
| `run` | (any time) | `outputs/00_pipeline/` stage records, gate results, approvals, input manifest |
| `crate` | `package` | `outputs/90_package/crate/ro-crate-metadata.json` plus set `run` |

## Tools and resources
- Python 3 with `rdflib`, `pyshacl`, `owlrl` (`python -m pip install rdflib pyshacl owlrl`),
  and the `pipeline-harness` skill next to this one.
- `ontology/tb.ttl`: the small OWL 2 RL ontology. It reuses schema.org, PROV-O and Dublin
  Core, and adds a term only where none fits.
- `shapes/<set>.ttl`: SHACL shapes. Each targeted node shape is one named check.
- `context/ro-crate-1.2-subset.jsonld`: the RO-Crate terms needed, so no network is used.
- `scripts/kg.py` (builds the knowledge graph), `scripts/check.py` (runs a set).

## Instructions
1. Normally the gate runs this for you (`harness.py gate aims|mapping|package`). To run a set
   yourself: `python .agents/skills/semantic-check/scripts/check.py <set> --project .`
2. Read the result per check. A failed shape lists the nodes and the message; the node names
   say which table, column, aim, stage or file (`urn:teamb:var/linelist/sex`, ...).
3. Fix the **source** (the mapping config, `aims.json`, the stage), not the shapes or the
   ontology. A shape that has no focus nodes fails, unless it states why that is correct.
4. Report which checks failed and what each means in plain words.

## Outputs
In `outputs/00_pipeline/semantic/` (or `--out`):
- `<set>.kg.nt`: the knowledge graph as sorted N-Triples (deterministic, diffable).
- `<set>.report.ttl`: the SHACL validation report.
- `<set>.json`: per check its focus nodes, violations, pass or fail; engine versions; the
  number of triples asserted and inferred.

## Success criteria
- `graph_consistent` passes: no node in two classes declared disjoint, nothing in `owl:Nothing`.
- Every targeted shape passes with at least one focus node, or is vacuous with a stated reason.
- Exit code 0.

## Limitations and human review
- OWL 2 RL derives what follows (a categorical column, a table's columns, transitive
  lineage); it does not notice what is missing. SHACL does that, and only for what the
  shapes ask.
- The shapes check that a description exists, not that it is right. A person reads the
  data dictionary at the mapping checkpoint.
- The namespace `https://w3id.org/teamb-pipeline#` is not registered yet.
