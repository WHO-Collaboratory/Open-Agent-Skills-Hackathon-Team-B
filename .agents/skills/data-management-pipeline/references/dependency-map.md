# Domain 1 Pipeline Dependency Map & Technology Pathways

This reference documents every hard dependency, soft dependency, failure trap, and language/verification pathway across the 12 Domain 1 skills orchestrated by `data-management-pipeline`.

## 1. Execution Graph (Two Upstream Tracks Converging at Steps 3c–4)

```text
Raw .xlsx (+ briefing, GeoJSONs)
 ├── Track A (CSV & Schema):
 │     [1] data-extraction-skill ──(HARD)──▶ [2] data-mapping-configs ──(file_mappings/)──┐
 │                                                                                         │
 └── Track B (Profiling & Cleaning — reads raw .xlsx read-only):                           │
       [0] picot-aims (SOFT: aims.json)                                                    │
             │ (soft)                                                                      │
             ▼                                                                             │
       [2b] dq-dimensions ──(HARD*)──┬────────────────────────────────┐                    │
             │ (soft)                ▼                                ▼                    │
             ▼               [3b] dq-date-clean ──(HARD* if dates)──▶ [3c] dq-data-clean ◀─┤ (soft)
       [3a] dq-date-flags ──(HARD*)──┘                                 │                   │
                                                                       ▼ (cleaned CSVs)    │
                                                                  [4] deduplicate-records ◀┤ (soft)
                                                                       │ (deduped CSVs)    │
                                                                       ▼                   │
                                                                  [5/6] pii-redaction ◀────┤ (soft)
                                                                       │ (staged redacted) │
                                                                       ▼                   │
                                                                  [7] data-validation ◀────┤ (soft)
                                                                       │ (readiness_gate)  │
                                                                       ▼                   │
                                                                  [8] export-data ◀────────┘ (soft)
                                                                       │
                                                                       ▼
                                             [9/10] transformation_log.md + pipeline_summary.md + Wiki-Guide.md
```

*\*In the default `z3_pathway: "enabled"` mode, these arrows are enforced programmatically and in Z3 (`PREREQ.*`). In `z3_pathway: "skip_z3"`, the same logical order (profile → flag dates → clean dates → clean non-dates) still applies in the user's chosen language without invoking `z3-solver`.*

---

## 2. Skill-by-Skill Dependency Matrix

| Step | Skill | Hard Dependencies | Soft / Optional Dependencies | Default Runtime | Single-Language Fallback (`skip_z3` / missing secondary runtime) |
|---|---|---|---|---|---|
| **0** | `picot-aims` | Raw `.xlsx` + briefing | — | Python 3 + `z3-solver`, `openpyxl` | Write `aims.json` + `formalized_aim.md` directly (log Z3 skipped as caveat). |
| **1** | `data-extraction-skill` | Raw `.xlsx` | `settings.json` (`language`) | R (`readxl`) **or** Python (`openpyxl`) | Native in either R or Python. |
| **2** | `data-mapping-configs` | **Step 1** extracted CSVs | Sibling GeoJSONs, `data_dictionary.csv` | Python 3 stdlib (PyYAML only for YAML) | If Python is unavailable in an R-only environment, write equivalent schema-conformant JSON configs in R (`jsonlite`) following `references/mapping-schema.md`. |
| **2b** | `dq-dimensions` | Raw `.xlsx` + briefing | **Step 0** (`aims.json`), **Step 2** (`file_mappings/`), GeoJSONs | **R** (`readxl`, `stringdist`, `jsonlite`) + Python (`z3-solver`, `openpyxl`) | **R-only (`skip_z3`):** run `dq_overview.R` & `dq_run.R` in R and summarise `dq_profile.md` without `check_dq.py`. **Python-only (no R):** run equivalent 12-dimension profiling in Python producing `dq_checks.json` & `dq_findings.csv`, then verify with `check_dq.py` (if Z3 enabled) or summarise directly (`skip_z3`). |
| **3a** | `dq-date-flags` | Raw `.xlsx` + `study_start`/`data_end` | **Step 2b** (`dq_checks.json`), **Step 0** (`aims.json`) | Python 3 + `z3-solver` | **R-only (`skip_z3`):** implement flag-only date audit in R using `references/date_flag_taxonomy.md` & `date_rules_schema.md` (zero raw edits, SHA-256 check). **Python (`skip_z3`):** run `date_overview.py` + `run_date_flags.py` without `check_date_flags.py`. |
| **3b** | `dq-date-clean` | **Step 2b** + **Step 3a** completed on the **same raw workbook** (Z3 PASS if `z3_pathway: "enabled"`) | User policy answers (`decision_mode`) | Python 3 + `z3-solver` | **R-only (`skip_z3`):** clean dates into `<col>__clean` alongside `<col>__raw` + `date_change_log.csv` in R (zero raw edits, zero imputation). **Python (`skip_z3`):** run `run_date_clean.py` without `check_date_clean.py` (using deterministic checks). |
| **3c** | `dq-data-clean` | **Step 2b** + **Step 3b** (if date columns exist) on the **same raw workbook** (Z3 PASS if `z3_pathway: "enabled"`) | **Step 0** (`aims.json`), **Step 2** (`file_mappings/`), GeoJSONs | Python 3 + `z3-solver` | **R-only (`skip_z3`):** clean non-date values + merge `<col>__clean` into `outputs/05_clean_data/cleaned_<sheet>.csv` + `data_change_log.csv` in R (pipeline mode: no dedup, keep IDs/names for Steps 4–5). **Python (`skip_z3`):** run `run_data_clean.py` (or deterministic checks) without `check_data_clean.py`. |
| **4** | `deduplicate-records` | **Step 3c** (`outputs/05_clean_data/cleaned_<sheet>.csv` with identifying columns retained) | **Step 2** (`file_mappings/`), **Step 0** (`aims.json`), `settings.json` | R **or** Python 3 | Native in either R or Python. |
| **5 & 6** | `pii-redaction` | **Step 4** deduplicated CSVs staged in `outputs/07_pii_redacted/` *(or Step 1 standalone)* | **Step 2** (`file_mappings/`), `settings.json`, `data_dictionary.csv` | R **or** Python 3 with crypto libs | Native in either R or Python. |
| **7** | `data-validation` | Output folder from **Step 5** *(or Step 4 if Step 5 skipped)* | **Step 2** (`file_mappings/`), **Step 0** (`aims.json`), GeoJSONs, raw `.xlsx` | Python 3 (`openpyxl`; `shapely` optional) | **R-only:** implement the read-only validation checks and `readiness_gate` (`validation_summary.json`, `validation_issues.csv`, `data_quality_report.md`) in R using `data-validation/SKILL.md` rules. |
| **8** | `export-data` | Validated tables from **Step 5/4** + `settings.json` (`formats`) | **Step 7** (`readiness_gate`), **Step 2** (`file_mappings/`), `data_dictionary.csv`, GeoJSONs | R **or** Python 3 | Native in either R or Python. |

---

## 3. Critical Failure Traps & Guards

1. **Same-Workbook SHA-256 Lock (`2b → 3a → 3b → 3c`):** Under `z3_pathway: "enabled"`, `dq-dimensions`, `dq-date-flags`, `dq-date-clean`, and `dq-data-clean` prove in Z3 (`PREREQ.*_same_workbook`) that they audited the exact same raw `.xlsx`. Never swap in a newer dated workbook mid-pipeline without restarting from Step 2b.
2. **Conditional Privacy Lock (`Step 3c` ↔ `Step 5`):**
   - When Step 5 (`pii-redaction`) is **enabled** in `settings.json`, Step 3c (`dq-data-clean`) runs in **pipeline mode** (`drop_identifying_columns: false`, `pii_deferred_to: "pii-redaction"`) so Step 4 has raw IDs/names for fuzzy deduplication and Step 5 can pseudonymise and vault them.
   - If Step 5 is **disabled** in `settings.json`, the user must explicitly choose up front between: (a) running Step 3c with `drop_identifying_columns: true` + `link_key_groups` (accepting that Step 4 runs without raw IDs/names), or (b) exporting with PII intact and recording an explicit PII warning in `export_manifest.md` and `pipeline_summary.md`. Never silently skip Step 5 after Step 3c deferred PII!
3. **Ordering Lock (`Step 4` MUST precede `Step 5`):** `pii-redaction` produces exact-match HMAC-SHA256 `PER-` tokens; misspelt names receive different tokens. Fuzzy deduplication (Step 4) must always finish before tokenisation (Step 5).
4. **Technology-Stack Lock Prevention (`language` + `z3_pathway`):**
   - Never let a missing secondary runtime (e.g., missing Python/`z3-solver` when the user chose R, or missing R/`readxl` when the user chose Python) crash the pipeline mid-way.
   - Check both runtimes up front during Step 2 of `data-management-pipeline`. Ask permission to install missing packages **or** switch explicitly to `z3_pathway: "skip_z3"` / single-language fallback and record that choice in `settings.json`, `transformation_log.md`, `pipeline_summary.md`, and `Documentation/Wiki-Guide.md`.
5. **Decision Sign-Off Mode (`decision_mode`):**
   - `interactive_signoff`: pause at every ambiguity and confirmation gate so the user signs off question-by-question.
   - `batch_in_handover`: apply conservative, non-imputing, non-destructive defaults automatically without pausing on every micro-question, and collect **every** assumed default, unresolved ambiguity, and caveat into the **Key decisions** and **Caveats and unresolved items** sections of `outputs/00_pipeline/pipeline_summary.md` (marked `Status: Pending human sign-off`) so the user can review and approve everything together at handover. Even in `batch_in_handover` mode, never modify raw data, never impute blanks, never auto-merge conflicting records, and never install packages without explicit permission.
