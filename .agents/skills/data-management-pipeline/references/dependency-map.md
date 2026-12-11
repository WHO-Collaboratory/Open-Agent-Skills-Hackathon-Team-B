# Domain 1 Pipeline Dependency Map & Technology Pathways

This reference documents every hard dependency, soft dependency, failure trap, and language/verification pathway across the Domain 1 skills orchestrated by `data-management-pipeline`, aligned with `pipeline-harness/references/layout.yaml` (`outputs/00_pipeline/` through `outputs/12_export/`).

## 1. Execution Graph (Two Upstream Tracks Converging at Stages `clean_data`–`dedup`)

```text
Raw .xlsx (+ briefing, GeoJSONs) [read-only: data-scenario-B/raw/]
 ├── Track A (CSV & Schema):
 │     [2] data-extraction-skill (02_extract) ──(HARD)──▶ [3] data-mapping-configs (03_mapping) ──┐
 │                                                                                                 │
 └── Track B (Profiling & Cleaning — reads raw .xlsx read-only):                                   │
       [1] picot-aims (01_aims; SOFT)                                                              │
             │ (soft)                                                                              │
             ▼                                                                                     │
       [4] dq-dimensions (04_quality) ──(HARD*)──┬──────────────────────────────────────┐          │
             │ (soft)                            ▼                                      ▼          │
             ▼                  [6] dq-date-clean (06_clean_dates) ──(HARD* if dates)──▶ [7] dq-data-clean (07_clean_data) ◀─┤
       [5] dq-date-flags (05_date_flags) ──(HARD*)──┘                                   │          │
                                                                                        ▼          │
                                                                            [8] deduplicate-records (08_dedup) ◀────────────┤
                                                                                        │          │
                                                                                        ▼          │
                                                                            [9/10] pii-redaction (09_pii / 10_linked) ◀─────┤
                                                                                        │          │
                                                                                        ▼          │
                                                                            [11] data-validation (11_validation) ◀──────────┤
                                                                                        │          │
                                                                                        ▼          │
                                                                            [12] export-data (12_export) ◀──────────────────┘
                                                                                        │
                                                                                        ▼
                                            [00_pipeline] transformation_log.md + pipeline_summary.md + Wiki-Guide.md
```

*\*Under `z3_pathway: "enabled"`, these arrows are enforced programmatically and in Z3 (`PREREQ.*`) plus `pipeline-harness` stage gates (`H gate <stage>`). Under `z3_pathway: "skip_z3"`, the same logical order (`quality` → `date_flags` → `clean_dates` → `clean_data`) still applies in the user's chosen language without invoking `z3-solver`.*

---

## 2. Skill-by-Skill Dependency Matrix

| Step | Stage & Folder (`outputs/…`) | Skill | Hard Dependencies | Soft / Optional Dependencies | Default Runtime | Single-Language Fallback (`skip_z3` / missing secondary runtime) |
|---|---|---|---|---|---|---|
| **0** | `pipeline` · `00_pipeline/` | `pipeline-harness` / `data-management-pipeline` | Raw inputs + confirmed `settings.json` | — | Python 3 (`pyyaml`, `z3-solver`, `openpyxl`) | If Python/Z3 unavailable (`skip_z3`), record `settings.json` & `transformation_log.md` in chosen language and log skipped harness/Z3 checks as a caveat. |
| **1** | `aims` · `01_aims/` | `picot-aims` | Raw `.xlsx` + briefing | — | Python 3 + `z3-solver`, `openpyxl` | Write `aims.json` + `formalized_aim.md` directly (log Z3 skipped as caveat). |
| **2** | `extract` · `02_extract/` | `data-extraction-skill` | Raw `.xlsx` | `settings.json` (`language`) | R (`readxl`) **or** Python (`openpyxl`) | Native in either R or Python. |
| **3** | `mapping` · `03_mapping/` | `data-mapping-configs` | **Step 2** (`outputs/02_extract/`) | Sibling GeoJSONs, `data_dictionary.csv` | Python 3 stdlib (PyYAML only for YAML) | In an R-only environment, write equivalent schema-conformant JSON configs in R (`jsonlite`) following `references/mapping-schema.md`. |
| **4** | `quality` · `04_quality/` | `dq-dimensions` | Raw `.xlsx` + briefing | **Step 1** (`01_aims`), **Step 3** (`03_mapping`), GeoJSONs | **R** (`readxl`, `stringdist`, `jsonlite`) + Python (`z3-solver`, `openpyxl`) | **R-only (`skip_z3`):** run `dq_overview.R` & `dq_run.R` in R and summarise `dq_profile.md` without `check_dq.py`. **Python-only (no R):** run equivalent 12-dimension profiling in Python producing `dq_checks.json` & `dq_findings.csv`, then verify with `check_dq.py` (if Z3 enabled) or summarise directly (`skip_z3`). |
| **5** | `date_flags` · `05_date_flags/` | `dq-date-flags` | Raw `.xlsx` + `study_start`/`data_end` | **Step 4** (`04_quality`), **Step 1** (`01_aims`) | Python 3 + `z3-solver` | **R-only (`skip_z3`):** implement flag-only date audit in R using `references/date_flag_taxonomy.md` & `date_rules_schema.md` (zero raw edits, SHA-256 check). **Python (`skip_z3`):** run `date_overview.py` + `run_date_flags.py` without `check_date_flags.py`. |
| **6** | `clean_dates` · `06_clean_dates/` | `dq-date-clean` | **Step 4** (`04_quality`) + **Step 5** (`05_date_flags`) on the **same raw workbook** (Z3 PASS if `z3_pathway: "enabled"`) | User policy answers (`decision_mode`) | Python 3 + `z3-solver` | **R-only (`skip_z3`):** clean dates into `<col>__clean` alongside `<col>__raw` + `date_change_log.csv` in R (zero raw edits, zero imputation). **Python (`skip_z3`):** run `run_date_clean.py` without `check_date_clean.py`. |
| **7** | `clean_data` · `07_clean_data/` | `dq-data-clean` | **Step 4** (`04_quality`) + **Step 6** (`06_clean_dates`, if date columns exist) on the **same raw workbook** (Z3 PASS if `z3_pathway: "enabled"`) | **Step 1** (`01_aims`), **Step 3** (`03_mapping`), GeoJSONs | Python 3 + `z3-solver` | **R-only (`skip_z3`):** clean non-date values + merge `<col>__clean` into `outputs/07_clean_data/cleaned_<sheet>.csv` + `data_change_log.csv` in R. **Python (`skip_z3`):** run `run_data_clean.py` without `check_data_clean.py`. |
| **8** | `dedup` · `08_dedup/` | `deduplicate-records` | **Step 7** (`outputs/07_clean_data/`) *(or `outputs/02_extract/` when deduplicating raw-ID/name tables)* | **Step 3** (`outputs/03_mapping/`), `settings.json` | R **or** Python 3 | Native in either R or Python. |
| **9 & 10** | `pii` · `09_pii/` & `linked` · `10_linked/` | `pii-redaction` *(cross-file `PER-` tokens satisfy `linked`)* | **Step 8** deduplicated CSVs copied into `outputs/09_pii/` *(or Step 2 `outputs/02_extract/` standalone)* | **Step 3** (`outputs/03_mapping/` `contains_pii` & `_reference_datasets.json`), `settings.json`, `data_dictionary.csv` | R **or** Python 3 with crypto libs | Native in either R or Python. |
| **11** | `validation` · `11_validation/` | `data-validation` | Output folder from **Step 9** (`outputs/09_pii/`) *(or Step 8 `outputs/08_dedup/` if Step 9 skipped)* | **Step 3** (`outputs/03_mapping/`), **Step 1** (`01_aims`), GeoJSONs, raw `.xlsx` | Python 3 (`openpyxl`; `shapely` optional) | **R-only:** implement the read-only validation checks and `readiness_gate` (`validation_summary.json`, `validation_issues.csv`, `data_quality_report.md`) in R using `data-validation/SKILL.md` rules. |
| **12** | `export` · `12_export/` | `export-data` | Validated tables from **Step 9/8** + `settings.json` (`formats`) | **Step 11** (`outputs/11_validation/validation_summary.json`), **Step 3** (`outputs/03_mapping/`), `data_dictionary.csv`, GeoJSONs | R **or** Python 3 | Native in either R or Python. |

---

## 3. Critical Failure Traps & Guards

1. **Same-Workbook SHA-256 Lock (`04_quality → 05_date_flags → 06_clean_dates → 07_clean_data`):** Under `z3_pathway: "enabled"`, `dq-dimensions`, `dq-date-flags`, `dq-date-clean`, and `dq-data-clean` prove in Z3 (`PREREQ.*_same_workbook`) that they audited the exact same raw `.xlsx`. Never swap in a newer dated workbook mid-pipeline without restarting from Step 4.
2. **Conditional Privacy Lock (`07_clean_data` ↔ `09_pii`):**
   - `pipeline-harness/references/layout.yaml` sets `pii: forbidden` on `07_clean_data/` (satisfied by `drop_identifying_columns: true`) and `pii: allowed` on `08_dedup/` (which reads `02_extract`, `03_mapping`, `07_clean_data`).
   - If running deferred-PII pipeline mode (`drop_identifying_columns: false`, `pii_deferred_to: "pii-redaction"` in `dq-data-clean`) so raw IDs/names pass directly into `08_dedup/` and `09_pii/`, Step 9 (`pii-redaction`) MUST be enabled in `settings.json` (never silently skipped), and note that `H gate clean_data` enforces `layout.yaml`'s `pii` policy.
3. **Ordering Lock (`08_dedup` MUST precede `09_pii`):** `pii-redaction` produces exact-match HMAC-SHA256 `PER-` tokens; misspelt names receive different tokens. Fuzzy deduplication (`08_dedup`) must always finish before tokenisation (`09_pii`).
4. **Technology-Stack Lock Prevention (`language` + `z3_pathway`):**
   - Never let a missing secondary runtime (e.g., missing Python/`z3-solver` when the user chose R, or missing R/`readxl` when the user chose Python) crash the pipeline mid-way.
   - Check both runtimes up front during Step 2 of `data-management-pipeline`. Ask permission to install missing packages **or** switch explicitly to `z3_pathway: "skip_z3"` / single-language fallback and record that choice in `settings.json`, `transformation_log.md`, `pipeline_summary.md`, and `Documentation/Wiki-Guide.md`.
5. **Decision Sign-Off Mode (`decision_mode`):**
   - `interactive_signoff`: pause at every ambiguity and checkpoint so the user signs off question-by-question.
   - `batch_in_handover`: apply conservative, non-imputing, non-destructive defaults automatically without pausing on every micro-question, and collect **every** assumed default, unresolved ambiguity, and caveat into the **Key decisions** and **Caveats and unresolved items** sections of `outputs/00_pipeline/pipeline_summary.md` (marked *Pending human sign-off*) so the user can review and approve everything together at handover. Even in `batch_in_handover` mode, never modify raw data, never impute blanks, never auto-merge conflicting records, and never install packages without explicit permission.
