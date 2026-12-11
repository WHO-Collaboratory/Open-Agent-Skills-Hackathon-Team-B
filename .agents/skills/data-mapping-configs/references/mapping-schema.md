# Mapping Config Schema, version 1.1

Version 1.1 (11 December 2026) adds the optional column fields `semantic_role` and `links_to`. A 1.0 config is still valid; the pipeline's gate asks for roles at the `mapping` checkpoint.

Every extracted dataset gets one mapping configuration file in `outputs/03_mapping/` (the pipeline layout: `pipeline-harness/references/layout.yaml`).

## Location and format

- **Folder:** `outputs/03_mapping/` (relative to the project root)
- **File name:** `<dataset_name>.json` (default) or `<dataset_name>.yaml` if the user explicitly requests YAML and `PyYAML` is installed.
- **Dataset name:** lowercase `snake_case`, derived from the CSV filename without `.csv` (for example `linelist.csv` -> `outputs/03_mapping/linelist.json`).
- **Consolidated index (optional but recommended):** `outputs/03_mapping/_reference_datasets.json` (and/or `_mapping_summary.md`) summarising all suggested and linked reference datasets across the extract.
- **Privacy rule:** Config files must **never** contain personal data (names, record IDs, or sample row values from PII columns). Store only column names, structural metadata, non-PII domain descriptions, and schema decisions.

## Top-level fields

| Field | Type | Required | Description |
|---|---|---|---|
| `schema_version` | string | yes | `"1.0"` |
| `dataset_name` | string | yes | Normalised lowercase `snake_case` dataset identifier |
| `source_file` | string | yes | Relative path (forward slashes) to the extracted CSV, e.g. `outputs/02_extract/outbreak_data_2026-04-29/linelist.csv` |
| `dataset_role` | string | yes | One of `transactional`, `reference`, `metadata` |
| `description` | string | no | Short plain-language description of the dataset (e.g. from `data_dictionary.csv` or the user) |
| `created_at` | string | yes | UTC ISO-8601 timestamp (`YYYY-MM-DDTHH:MM:SSZ`) |
| `updated_at` | string | yes | UTC ISO-8601 timestamp (`YYYY-MM-DDTHH:MM:SSZ`) |
| `naming_convention` | string | yes | `"lowercase_snake_case"` |
| `columns` | array of objects | yes | Ordered list of column mappings, preserving source CSV column order |
| `reference_datasets` | array of objects | yes | Reference datasets required or suggested for validating, enriching, or standardising columns in this dataset |
| `decisions` | array of objects | yes | Record of ambiguities resolved with the user |

## Column mapping entry (`columns[]`)

| Field | Type | Required | Description |
|---|---|---|---|
| `source_column` | string | yes | Exact column header as stored in the extracted CSV |
| `target_column` | string | yes | Normalised lowercase `snake_case` name matching `^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$`. Must be unique within the dataset. |
| `inferred_type` | string | yes | One of `string`, `integer`, `float`, `date`, `datetime`, `boolean`, `categorical`, `identifier`, `unknown` |
| `nullable` | boolean | yes | Whether empty values were observed or expected |
| `contains_pii` | boolean | yes | `true` for names, personal identifiers, contact details, or other personal data |
| `status` | string | yes | `confirmed` (user-approved or unambiguous), `auto_proposed` (initial draft), or `needs_review` (ambiguous — must be resolved with user before downstream use) |
| `confidence` | string | yes | `high`, `medium`, or `low` |
| `reference_dataset` | string or null | no | Target reference lookup if applicable, e.g. `facilities.hospital` or `areas.ward` |
| `notes` | string | no | Rationale for the mapping (e.g. abbreviation expanded, data dictionary description, observed formatting quirks) |
| `semantic_role` | string | yes for the pipeline (optional for a standalone mapping) | What the column **means**, from the role list in `pipeline-harness/references/roles.yaml` (`record_id`, `person_name`, `person_link`, `classification`, `onset_date`, `report_date`, `area_l2`, `count`, ... or `other`). The published dataset's `schema.json` carries it, so later skills find "the onset date" by role, whatever the scenario calls it. Confirmed by a person at the `mapping` checkpoint |
| `links_to` | string | for `person_link` columns, and any column that refers to a row of another table | `<dataset>.<target_column>` of the column it refers to, e.g. `linelist.case_name` for a contact table's `from`. The gate checks that every declared link still joins after pseudonymisation |

## Reference dataset suggestion entry (`reference_datasets[]`)

| Field | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes | Short `snake_case` name of the reference dataset, e.g. `admin_boundaries`, `facilities`, `sex_code_list` |
| `category` | string | yes | One of `geographic`, `facility`, `demographic`, `code_list`, `epidemiological`, `metadata`, `other` |
| `availability` | string | yes | `present_in_workspace` (file already exists in repo/extract) or `missing_recommended` (needs to be created or sourced) |
| `existing_source` | string or null | no | Relative path to existing reference file if `present_in_workspace`, else `null` |
| `linked_columns` | array of strings | yes | Target column names in this dataset that depend on this reference dataset |
| `reason` | string | yes | Concrete observation from the extracted CSV explaining why this reference dataset is needed |
| `suggested_fields` | array of strings | no | Expected key/value columns the reference dataset should provide |

## Decision record entry (`decisions[]`)

| Field | Type | Required | Description |
|---|---|---|---|
| `decided_at` | string | yes | UTC ISO-8601 timestamp |
| `topic` | string | yes | Column name or dataset-level topic (e.g. `column:from`, `dataset_role`) |
| `ambiguity` | string | yes | What was unclear or had multiple interpretations |
| `decision` | string | yes | What the user chose |

## Example config (`outputs/03_mapping/example.json`)

```json
{
  "schema_version": "1.0",
  "dataset_name": "example_patients",
  "source_file": "outputs/02_extract/extract_2026-04-29/example_patients.csv",
  "dataset_role": "transactional",
  "description": "Patient registration records.",
  "created_at": "2026-12-10T15:30:00Z",
  "updated_at": "2026-12-10T15:30:00Z",
  "naming_convention": "lowercase_snake_case",
  "columns": [
    {
      "source_column": "fname",
      "target_column": "first_name",
      "inferred_type": "string",
      "nullable": false,
      "contains_pii": true,
      "status": "confirmed",
      "confidence": "high",
      "reference_dataset": null,
      "notes": "Expanded abbreviation 'fname' after user confirmation."
    },
    {
      "source_column": "dname",
      "target_column": "district_name",
      "inferred_type": "categorical",
      "nullable": false,
      "contains_pii": false,
      "status": "confirmed",
      "confidence": "high",
      "reference_dataset": "admin_boundaries.district_name",
      "notes": "Expanded abbreviation 'dname' after user confirmation."
    }
  ],
  "reference_datasets": [
    {
      "name": "admin_boundaries",
      "category": "geographic",
      "availability": "missing_recommended",
      "existing_source": null,
      "linked_columns": ["district_name"],
      "reason": "Geographic column 'district_name' requires an authoritative administrative unit list for spelling validation and spatial joins.",
      "suggested_fields": ["district_code", "district_name", "region_name", "population"]
    }
  ],
  "decisions": [
    {
      "decided_at": "2026-12-10T15:30:00Z",
      "topic": "column:dname",
      "ambiguity": "'dname' could mean district_name, department_name, or doctor_name.",
      "decision": "Map 'dname' to 'district_name'."
    }
  ]
}
```
