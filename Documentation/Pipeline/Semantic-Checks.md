# Semantic Checks

The OWL 2 RL and SHACL layer beside Z3. Status: **Proposed** (P24 in the [Decision Log](../Project/Decision-Log.md)), 11 December 2026. Skill: `semantic-check`. Adapted from v0.3 of AJ's `epi-pipeline`.

[[_TOC_]]

## Why a second formal layer

Z3 is good at values and counts: these rows add up, this date lies in that window, these rules can hold together. It does not know what a column *is*, or whether a published file traces back to the raw data through the stages that made it. That is a question about the meaning and links of the metadata, which is what ontologies (OWL) and shape constraints (SHACL) are for. Each layer sees things the other cannot, and the gate runs both.

## How it works

1. **A knowledge graph is built from upstream files**, never by the stage under check: the mapping configs and data dictionary, `aims.json`, the gate's stage records and approvals, or the RO-Crate.
2. **It is closed under OWL 2 RL** with a small ontology (`ontology/tb.ttl`) that reuses schema.org, PROV-O and Dublin Core and adds a term only where none fits. Inference does three jobs:
   - it **classifies**: a column declared `categorical` becomes a `CategoricalVariable`; a column flagged as personal data becomes a `PersonalDataVariable`; a column with role `person_link` becomes a `PersonLinkVariable`, which must then declare its target;
   - it **closes relations**: a table's columns (inverse of "column of"); lineage, which is transitive;
   - it **exposes contradictions**: a stage run, a gate run and an approval are declared disjoint, as are the five PICOT elements.
3. **`graph_consistent`** checks the closed graph: nothing in `owl:Nothing`, no node in two disjoint classes. As with Z3's `facts_consistent`, an inconsistent graph would make every other check meaningless.
4. **SHACL shapes** validate the closed graph. Each targeted shape is one named check. A shape with no focus nodes **fails**, unless it carries a stated reason why that is correct (for example: a run that has not reached the export publishes nothing).

## The sets

| Set | Run by the gate of | Shapes |
|---|---|---|
| `aims` | `aims` | `aim_picot_complete` (exactly one P, I, C, O and T; serves a requirement), `picot_element_stated` (stated, or not applicable with a reason), `population_bound_to_data`, `outcome_bound_to_data` (bound to columns the data dictionary defines), `requirement_traced` (quote and line numbers), `requirement_served` (by an aim, or out of scope with a reason) |
| `dictionary` | `mapping` | `table_has_variables`, `variable_defined` (description, one type, says whether it is personal data), `categorical_has_domain` (a reference list or code list), `variable_has_role` (a `semantic_role` from `roles.yaml`) |
| `published` | `export` | `published_column_has_role` (exactly one known role), `role_fits_type` (a SHACL-SPARQL rule: the declared type fits the role), `person_link_declared` (a person link names its target), `link_targets_identity` (a link points to a person or record column of a published table), `published_table_has_record_key` |
| `run` | on request | `stage_outputs_verified` (every output checked by a gate whose validator and Z3 passed), `lineage_reaches_raw_data` (every published output depends, through the stages, on the raw workbook), `checkpoints_approved` (approved for exactly the outputs gated) |
| `crate` | `package` | the `run` shapes, plus `root_dataset_fair` (name, description, date, licence IRI, creator, keywords), `data_entity_integrity` (sha256, size, media type, description for every file), `table_columns_defined`, `stages_published` (a CreateAction per stage), `actions_complete` |

The data dictionary's own table is left out of set `dictionary`: it describes the others and is not itself data.

## What only this layer catches

Probe `semantic_categorical_without_domain` removes the code list from one categorical column of a mapping config. Every Z3 obligation of the mapping stage still holds (every column is mapped, typed and flagged); the gate fails on `categorical_has_domain` alone. Probe `aims_outcome_unbound` removes the outcome's columns from an aim: `picot-aims`' own Z3 check fails, and so does `outcome_bound_to_data`, independently.

## Running it

The gate runs it. By hand, from the project root:

```bash
python .agents/skills/semantic-check/scripts/check.py dictionary
python .agents/skills/semantic-check/scripts/check.py run
```

Results in `outputs/00_pipeline/semantic/`: `<set>.kg.nt` (the knowledge graph as sorted N-Triples, so two runs can be compared line by line), `<set>.report.ttl` (the SHACL report) and `<set>.json` (per check: focus nodes, violations, passed). Needs `rdflib`, `pyshacl` and `owlrl`.

## Limits

- OWL 2 RL derives what follows; it does not notice what is missing. That is SHACL's job, and only for what a shape asks.
- A shape checks that a description exists, not that it is right.
- The namespace `https://w3id.org/teamb-pipeline#` is not registered yet.
