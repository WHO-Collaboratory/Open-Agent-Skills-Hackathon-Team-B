---
name: data-mapping-configs
description: Second step of the Domain 1 data management pipeline. Reads extracted CSV datasets (e.g. from outputs/02_extract/<workbook>/), profiles their columns without exposing PII, asks the user to resolve every naming or semantic ambiguity, suggests required reference datasets based on observations in the data, and creates or edits per-dataset JSON/YAML column-mapping configs (normalised to lowercase snake_case, e.g. fname -> first_name, dname -> district_name) in outputs/03_mapping/ (the pipeline layout). Use when asked to create column mappings, normalise CSV headers, generate schema/mapping configs, suggest reference datasets from extracted CSVs, or edit/validate files in outputs/03_mapping/.
---

# Data mapping configs

Turn extracted CSV files into validated, human-confirmed per-dataset column mapping configs in `outputs/03_mapping/`, normalising every column to lowercase `snake_case`, documenting required reference datasets, and recording every ambiguity decision explicitly.

## Inputs
- **Required:** An extracted CSV folder (default: the latest workbook subfolder under `outputs/02_extract/`, or a user-specified path such as `raw/<filename_subfolder>/`) — or an existing config in `outputs/03_mapping/` when editing.
- **Optional:** Config format (`json` default; `yaml` if requested and `PyYAML` is installed); raw data folder for discovering sibling reference files such as GeoJSON boundaries (default: auto-detected parent of `extracted_files/`); specific dataset(s) to create or edit.

## Tools and resources
- [scripts/manage_mappings.py](scripts/manage_mappings.py): Standard-library Python 3 CLI for inspecting CSVs, creating new configs, editing existing configs (CLI flags or `--interactive`), diffing against new extracts, building the consolidated reference index, and validating `outputs/03_mapping/`.
- [references/mapping-schema.md](references/mapping-schema.md): Schema contract for `outputs/03_mapping/<dataset>.json` (and YAML equivalent).
- [references/naming-and-ambiguity-rules.md](references/naming-and-ambiguity-rules.md): Lowercase `snake_case` conventions, common abbreviation expansions, and mandatory user-question triggers.
- [references/reference-dataset-guide.md](references/reference-dataset-guide.md): How to identify existing and missing reference datasets from CSV observations.
- [references/wiki-rules.md](references/wiki-rules.md): How to log mapping runs in `Documentation/Wiki-Guide.md`.

## Instructions

1. **Locate the project root and extracted CSVs.**
   - Work from the project root using relative paths everywhere.
   - Locate extracted CSV folders (typically `outputs/02_extract/<workbook>/`, or the folder the user specified).
   - If multiple extract subfolders exist and the user did not specify one, **stop and ask** which subfolder to map.
   - Check if `outputs/03_mapping/` already contains configs. If a config already exists for a CSV, run `python3 .agents/skills/data-mapping-configs/scripts/manage_mappings.py diff <config> <csv>` to detect schema drift before changing anything.

2. **Inspect the extracted CSVs using the bundled script.**
   - Run:
     ```bash
     python3 .agents/skills/data-mapping-configs/scripts/manage_mappings.py inspect <extracted_csv_folder> --json
     ```
   - Read [references/naming-and-ambiguity-rules.md](references/naming-and-ambiguity-rules.md) and [references/reference-dataset-guide.md](references/reference-dataset-guide.md) to review all script-detected flags and catch any additional domain-specific ambiguities or reference needs.
   - **Privacy rule:** Never display or save cell values from personal-data columns (names, record IDs, contact details). Only report column names, row/null/distinct counts, and data-dictionary definitions.

3. **ALWAYS ask the user for decisions on dealing with ambiguity.**
   - **Never silently guess.** Whenever *any* ambiguity exists — ambiguous abbreviations (`fname`, `dname`, `hosp`, `vax`), generic headers (`id`, `date`, `type`, `status`, `from`, `to`, `result`), columns matching the dataset name (`alerts.alerts`), context-dependent semantics (`contacts.ward` referring to the naming case's ward), cross-dataset naming inconsistencies (`age`/`sex` vs `contact_age`/`contact_sex`, `case_name` vs `from` vs `named_by`), target-name collisions, metadata sheets (`data_dictionary.csv`), existing-config drift, or uncertain PII flags — **stop and ask the user**.
   - Batch all ambiguities into a clear, numbered list grouped by dataset (plus a cross-dataset section). For each item, state the source column, why it is ambiguous, and numbered options with one `(Recommended)` choice.
   - **Wait for the user's explicit answers** before writing final `confirmed` mappings. If the user wants a draft first — or if `outputs/00_pipeline/settings.json` sets `decision_mode: "batch_in_handover"` — write recommended defaults with ambiguous columns left marked `status: "needs_review"` and log every assumed choice in `outputs/00_pipeline/pipeline_summary.md` (*Pending human sign-off*) and `Documentation/Wiki-Guide.md`.

4. **Suggest reference datasets based on observations in the extracted datasets.**
   - Present a structured summary of reference datasets required for downstream cleaning, validation, and analysis, split clearly into:
     1. **Present in workspace (`present_in_workspace`):** reference CSVs already in the extract (e.g. `facilities.csv`, `population.csv`, `mobility.csv`, `data_dictionary.csv`) and sibling files in the raw folder (e.g. `areas.geojson`, `health_zones.geojson`), stating which columns validate against each.
     2. **Missing / recommended (`missing_recommended`):** reference tables or code lists that should be created or sourced based on observed data patterns (e.g. canonical code-list/alias tables for messy categoricals like `sex`, `case_type`, `outcome`, or geographic typo aliases when whitespace/casing variants were observed, plus entity-linkage rules when sheets join only on person names).
   - Ask the user to confirm which suggested reference datasets to keep, link to specific columns (`reference_dataset`), or drop.
   - **Roles and links (pipeline mode).** Give every column a `semantic_role` from `../pipeline-harness/references/roles.yaml` (what the column means: `record_id`, `person_name`, `person_link`, `classification`, `onset_date`, `area_l2`, `count`, ... or `other` when none fits), and every column that refers to a row of another table a `links_to` (`<dataset>.<target_column>`, e.g. a contact table's `from` → `linelist.case_name`). Propose them from the data dictionary and the values; show them to the user with the other decisions. They become the published dataset's `schema.json`, which is how later skills find their columns in any scenario.

5. **Create or edit the config files in `outputs/03_mapping/`.**
   - Use `manage_mappings.py` so every file adheres to [references/mapping-schema.md](references/mapping-schema.md), enforces lowercase `snake_case`, rejects duplicate targets, and writes atomically:
     - **Create from CSV:**
       ```bash
       python3 .agents/skills/data-mapping-configs/scripts/manage_mappings.py create \
         --from-csv <path/to/dataset.csv> \
         --output-dir outputs/03_mapping \
         --map raw_col=target_col \
         --ref raw_col=ref_dataset.ref_col \
         --decision "column:raw_col|why ambiguous|user decision"
       ```
     - **Create from scratch or interactively:**
       ```bash
       python3 .agents/skills/data-mapping-configs/scripts/manage_mappings.py create \
         --dataset my_dataset --columns "fname:first_name,dname:district_name"
       # or interactive mode:
       python3 .agents/skills/data-mapping-configs/scripts/manage_mappings.py create --from-csv <csv> --interactive
       ```
     - **Edit an existing config:**
       ```bash
       python3 .agents/skills/data-mapping-configs/scripts/manage_mappings.py edit outputs/03_mapping/<dataset>.json \
         --set-target raw_col=new_target \
         --set-ref raw_col=ref_dataset.ref_col \
         --record-decision "column:raw_col|why ambiguous|user decision"
       # or interactive mode:
       python3 .agents/skills/data-mapping-configs/scripts/manage_mappings.py edit outputs/03_mapping/<dataset>.json --interactive
       ```
   - Build the consolidated reference index across all configs:
     ```bash
     python3 .agents/skills/data-mapping-configs/scripts/manage_mappings.py build-ref-index --dir outputs/03_mapping
     ```

6. **Validate all mapping configs.**
   - Run:
     ```bash
     python3 .agents/skills/data-mapping-configs/scripts/manage_mappings.py validate outputs/03_mapping --check-sources
     ```
   - Use `--strict` to verify zero columns remain in `needs_review` once the user has resolved all ambiguities. Fix any errors before reporting back.

7. **Update the handover document and the project wiki (decisions and caveats).**
   - Append a concise, PII-free entry to `outputs/00_pipeline/transformation_log.md` and ensure the handover report (`outputs/00_pipeline/pipeline_summary.md`) records all confirmed data mappings (`outputs/03_mapping/<dataset>.json`), the reference dataset index (`outputs/03_mapping/_reference_datasets.json`), user ambiguity **decisions**, and **caveats** (any remaining `needs_review` items, missing recommended reference tables/code lists, and fragile name-based join warnings).
   - If `Documentation/Wiki-Guide.md` exists, follow [references/wiki-rules.md](references/wiki-rules.md) to add a concise run entry at the top of `## Data mapping log` including explicit **Decisions** and **Caveats** bullets (counts, dataset names, column names, and schema decisions only — never personal data).
   - If important cross-dataset naming or reference-data decisions were made, offer to record them in `Documentation/Project/Decision-Log.md`.

8. **Report to the user**, concisely:
   - Config files created or updated in `outputs/03_mapping/` (with column counts and `confirmed` vs `needs_review` counts).
   - Decisions recorded from user answers.
   - Consolidated reference dataset recommendations (present vs missing/recommended).
   - Exact `manage_mappings.py` commands the user can run to inspect, edit, add, or validate configs later.

## Outputs
- `outputs/03_mapping/<dataset_name>.json` (or `.yaml`): one validated mapping config per mapped dataset, containing `columns`, `reference_datasets`, and `decisions` — consumed downstream by `dq-dimensions`, `dq-data-clean`, `deduplicate-records`, `pii-redaction`, `data-validation`, and `export-data`.
- `outputs/03_mapping/_reference_datasets.json`: consolidated index of present and recommended reference datasets across all mapped datasets (also informs Step 6 linked-data checks).
- Optional log entry in `Documentation/Wiki-Guide.md` under `## Data mapping log`.

## Success criteria
- Every mapped dataset has a valid config in `outputs/03_mapping/` where 100% of `target_column` names match lowercase `snake_case` (`^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$`) with no duplicates.
- Every ambiguity encountered was explicitly presented to the user, and every resolved choice is recorded in `decisions` (or flagged `needs_review` if still pending).
- Reference datasets are suggested based on concrete observations from the extracted CSVs, distinguishing files already in the workspace from missing recommended reference tables/code lists.
- `manage_mappings.py validate outputs/03_mapping --check-sources` passes with zero errors.
- No personal data or raw PII cell values appear in any config, reference index, wiki entry, or report.

## Limitations and human review
- **Mapping is not cleaning.** This skill defines target column names, types, PII flags, and required reference lookups; downstream cleaning skills apply the actual value standardisation and deduplication.
- **YAML requires PyYAML.** JSON is the zero-dependency default (and valid YAML 1.2). Install `pyyaml` only with user agreement if YAML output is required.
- **Heuristics are not infallible.** Abbreviation expansion, type inference, PII flags, and reference suggestions are starting proposals — a person must review every ambiguity, confirm domain semantics (especially across joined tables), and verify PII flags before configs are used downstream.


## Assumptions Checklist
Record all mapping assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `outputs/03_mapping/` `decisions[]` and verify:
- [ ] **Abbreviated header semantics (`origin: Data-dictated`)**: Every ambiguous column (e.g. `ward` = case vs contact residence) resolved with the user rather than guessed (`handling: Limitation`).
- [ ] **Identifier semantics (`origin: Data-dictated`)**: `id` and code columns classified explicitly as `opaque_string` (preserving leading zeros) vs `numeric` (`handling: Sensitivity`).
- [ ] **PII vs quasi-identifier classification (`origin: Operational`)**: All direct PII fields marked `contains_pii: true` and quasi-identifiers (age, sex, ward, dates) documented (`handling: Bias-Analysis`).
- [ ] **Table role & reference authority (`origin: Data-dictated`)**: Each table classified accurately as `transactional`, `reference`, or `metadata`, with authoritative reference sources confirmed (`handling: Limitation`).
