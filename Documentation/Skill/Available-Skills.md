# Available Skills

> [!NOTE]
> **Status:** Live inventory auto-synced from `.agents/skills/` on **2026-12-11** by `wiki-publisher`.

[[_TOC_]]

## Two-Layer Skill Architecture

Analytical skills stay standalone and repo-agnostic (each with its own 12-criterion verification gate). The `modeling-audit` meta-skill certifies integrity (`M1–M12`), and the separate `wiki-publisher` skill publishes and formally registers all analytical outputs, assumptions registers, and skills into this living wiki.

::: mermaid
flowchart LR
  subgraph Analytical["Canonical Domain 3 & QA Skills Layer"]
    N["nowcasting<br/>(12/12 criteria)"]
    RT["rt-estimation<br/>(single source of Rt)"]
    F["forecasting<br/>(12/12 criteria)"]
    S["severity-estimation<br/>(12/12 criteria)"]
    IE["intervention-effectiveness<br/>(Track A VE + Track B NPIs)"]
    M["modeling-audit (M1-M12)<br/>+ human-review-report"]
  end
  subgraph Publishing["Wiki Publishing & Registration Layer"]
    W["wiki-publisher<br/>(publish_to_wiki.mjs + check_wiki.mjs)"]
  end
  subgraph Wiki["Living Wiki (Documentation/)"]
    A["Analyses/ + .attachments/"]
    C["Skill/Available-Skills.md"]
    R["_tools/wiki_registry.json"]
  end
  N --> RT
  RT --> IE
  N --> F
  RT --> F
  S --> F
  IE --> F
  F --> M
  S --> M
  IE --> M
  M --> W
  W --> A
  W --> C
  W --> R
:::

## Project Analytical & Publishing Skills

| Skill | Purpose | Bundled Scripts | References & Templates |
|---|---|---|---|
| `B2_epi_case-counts` | Schema-agnostic calculation of suspected, confirmed, and ruled-out case counts, the proportion of tested alerts/cases confirmed (positivity overall, by area, and by onset week),... | — | — |
| `B2_epi_cfr_skill` | Estimates crude and delay-adjusted case fatality ratios (CFR) from an outbreak line list, overall and stratified by age and sex, with 95% confidence intervals. Crude CFR is repo... | — | — |
| `B2_epi_descriptive-epi` | Orchestrates Domain 2 descriptive epidemiology across any outbreak dataset: single-pass schema discovery, data-quality profiling, and deduplication; delegates to the six canonic... | — | — |
| `B2_epi_epi-curve` | Generate epidemiological curves (epicurves) from outbreak line-list data, preferring science-reviewed RECON and Epiverse R packages (such as incidence2, incidence, linelist, gra... | — | — |
| `B2_epi_onset-to-outcome` | Describes the time from symptom onset to outcome (death and recovery) among confirmed cases, with pending cases right-censored at the extract date, death and recovery as competi... | `onset_to_outcome.R` | — |
| `b2-attack-rate` | Schema-agnostic calculation of overall, stratified (geographic, demographic, or exposure-cohort), age-standardized, and secondary attack rates with 95% confidence intervals and ... | — | — |
| `b2-time-to-clinical-presentation` | Single canonical Domain 2 skill for care-pathway delays and outbreak timeliness: time from symptom onset to clinical presentation, hospital admission, surveillance reporting, an... | — | — |
| `data-extraction-skill` | First step of the data pipeline. Identifies and validates the format of a raw data file, then extracts every sheet of an Excel workbook into its own CSV file under outputs/02_ex... | — | `extraction-spec.md`, `language-notes.md`, `wiki-rules.md` |
| `data-management-pipeline` | Runs the data management skills in order on a raw dataset, from aims and data dictionary through cleaning, deduplication, PII pseudonymisation, and validation to export, in the ... | — | `dependency-map.md` |
| `data-mapping-configs` | Second step of the Domain 1 data management pipeline. Reads extracted CSV datasets (e.g. from outputs/02_extract/<workbook>/), profiles their columns without exposing PII, asks ... | `manage_mappings.py` | `mapping-schema.md`, `naming-and-ambiguity-rules.md`, `reference-dataset-guide.md`, `wiki-rules.md` |
| `data-validation` | Perform comprehensive, read-only epidemiological dataset validation and data quality assessment across multi-sheet workbooks, tabular CSV/Parquet folders, and spatial boundaries... | — | — |
| `deduplicate-records` | Finds and removes duplicate records in tabular data (CSV or Excel), including near-duplicates that differ only by blanks, identifier formatting or small spelling differences, an... | — | — |
| `delay-distribution` | Estimates epidemiological delay distributions (incubation period, serial interval, onset-to-event) from linelist data with double interval censoring, right truncation, right cen... | — | `01-scope-and-audit.md`, `02-specification-and-scaling.md`, `03-verify-canonical.md`, `04-fit-and-diagnose.md`, `05-report-and-handoff.md`, `bias-decision-tree.md`, `charniga-checklist.md`, `downstream-handoff.md`, `modelling-pitfalls.md`, `fixtures` |
| `dq-data-clean` | Dataset-agnostic full data-cleaning skill that cleans all remaining non-date quality issues (whitespace, placeholders, category synonyms, invalid-value typos, unit-suffixed numb... | `check_data_clean.py`, `run_data_clean.py`, `xlsx_reader.py` | `cleaning_actions.md`, `cleaning_plan_schema.md` |
| `dq-date-clean` | Dataset-agnostic date cleaning skill that creates labeled cleaned date columns (<col>__clean) alongside unmodified raw values (<col>__raw) and documents every cell change and it... | `check_date_clean.py`, `run_date_clean.py`, `xlsx_reader.py` | `cleaning_actions.md`, `cleaning_plan_schema.md` |
| `dq-date-flags` | Dataset-agnostic date audit and anomaly flagging across any outbreak workbook in flag-only mode without modifying raw date values. Auto-discovers date columns, detects format/lo... | `check_date_flags.py`, `date_overview.py`, `run_date_flags.py`, `xlsx_reader.py` | `date_flag_taxonomy.md`, `date_rules_schema.md` |
| `dq-dimensions` | Before any data cleaning, lists every way an outbreak dataset could be wrong (12 dimensions, from spelling variants and invalid values to duplicates, date order, cross-sheet tot... | `check_dq.py`, `dq_helpers.R`, `dq_overview.R`, `dq_run.R` | `checks_schema.md`, `dimensions.md` |
| `epiaware-packages` | Routes users and agents to the right EpiAware Julia package, live stable documentation, and per-package extension gotchas without mirroring API tables. Use when a user opts into... | — | `censored-distributions.md`, `composable-recurrences.md`, `composable-turing-id-models.md`, `composed-distributions.md`, `convolved-distributions.md`, `distributions-inference.md`, `lowered-distributions.md`, `modified-distributions.md`, `reparameterised-distributions.md`, `scoring-rules.md` |
| `export-data` | Exports cleaned tabular data in the format or formats the user picks (CSV, Excel workbook, Parquet or another on request), with consistent types, dates and blanks, then reads ev... | `publish_dataset.py` | — |
| `fair-package` | Packages a gated pipeline run as an RO-Crate 1.2 (Process Run Crate) with data, data dictionary, research materials, provenance per stage and approval, and the Z3 formalisation.... | `package.py`, `verify_formal.py` | — |
| `forecast-evaluation` | Guides method- and tool-neutral probabilistic forecast and nowcast evaluation from vintage scoping and multi-scale visual criticism through canonical verification, multivariate ... | — | `01-scope-and-audit.md`, `02-visual-criticism.md`, `03-verify-canonical.md`, `04-score-and-compare.md`, `05-report-and-handoff.md`, `evaluation-checklist.md`, `scoring-guide.md`, `visualisation-checklist.md`, `fixtures` |
| `forecasting` | Single source of truth for calibrated multi-week outbreak forecasting and conditional scenario projections from processed surveillance data in any tabular or container format (C... | `check_forecast.R`, `load_surveillance_data.R`, `run_forecast.R` | `implementation_blueprint.md`, `report_template.md` |
| `full-pipeline` | Runs the whole Team B pipeline, Domain 1 to 4, in the shared folder layout, gating every stage (contract, validator, privacy, integrity, Z3, SHACL) and ending with a FAIR RO-Cra... | — | — |
| `human-review-report` | General, method-independent human assessment of any quantitative result - descriptive statistics and proportions, regression and associations (risk factors, vaccine effectivenes... | — | `crude_checks.md`, `diagnostics.md`, `evaluation_questions.md` |
| `intervention-effectiveness` | Single source of truth for evaluating whether an outbreak vaccination campaign or non-pharmaceutical/policy intervention (NPI) is working. Separates individual protection (Track... | `check_intervention.R` | `npi_methods.md`, `parameters.md` |
| `modeling-audit` | Automated 12-gate code, artifact, and report integrity auditor (M1-M12) for epidemiological modeling pipelines (nowcasting, rt-estimation, severity-estimation, intervention-effe... | `audit_modeling.mjs` | `leakage_and_honesty_checklist.md`, `audit_report_template.md` |
| `nowcasting` | Single source of truth for real-time epidemiological nowcasting from right-truncated reporting triangles (correcting reporting delays, pending lab tests, and MCAR date blanking)... | `check_nowcast.R`, `load_surveillance_data.R`, `run_nowcast.R` | `01-scope-and-audit.md`, `02-specification-and-scaling.md`, `03-verify-canonical.md`, `04-fit-and-diagnose.md`, `05-report-and-handoff.md`, `handoff-contracts.md`, `implementation_blueprint.md`, `nowcasting-checklist.md`, `nowcasting-pitfalls.md`, `fixtures`, `report_template.md` |
| `picot-aims` | Reads an outbreak scenario briefing, extracts the requirements for the data pipeline, and defines one or more analysis aims in PICOT form (Population, Intervention, Comparison, ... | `check_aims.py` | `aims_schema.md` |
| `pii-redaction` | Pipeline Step 5 (and cross-file link token generation for Step 6). Scans a folder of CSV datasets (in pipeline mode, deduplicated tables staged in outputs/09_pii/; standalone, e... | — | `language-notes.md`, `pii-spec.md`, `wiki-rules.md` |
| `pipeline-harness` | The pipeline's one folder layout and its gate. Starts a run (input snapshot, manifest), says where each stage reads and writes, and after each stage checks contract, independent... | `__pycache__`, `approve.py`, `harness.py`, `lint_skills.py`, `migrate_paths.py`, `pipeline_lib.py`, `validators` | `TOOL_POLICY.md`, `contracts.yaml`, `layout.yaml`, `roles.yaml`, `guardrails` |
| `rt-estimation` | Single source of truth for reproduction number estimation (R0, time-varying instantaneous Rt, case reproduction number Rc, growth rate, and doubling time) from outbreak case dat... | `check_ascertainment.R`, `estimate_rt.R`, `fit_delay.R`, `gp_renewal.R`, `prepare_rt_inputs.py`, `python`, `rt_lib.R`, `tests`, `validate.R` | `01-scope-and-audit.md`, `02-specification.md`, `03-verify-canonical.md`, `04-fit-and-diagnose.md`, `05-report-and-handoff.md`, `delay-handoff-contract.md`, `delays.md`, `gostic-best-practices.md`, `methods.md`, `porting.md`, `rt-checklist.md`, `uncertainty.md`, `fixtures` |
| `semantic-check` | OWL 2 RL + SHACL checks of the pipeline's metadata, beside Z3: data dictionary, PICOT aims, run provenance and the RO-Crate. Called by the pipeline gate; use directly to check m... | `check.py`, `kg.py` | — |
| `severity-estimation` | Single source of truth for clinical severity estimation from processed outbreak surveillance data in any tabular or container format (CSV, TSV, Parquet, Feather, JSON, Excel, SQ... | `check_severity.R`, `load_surveillance_data.R`, `run_severity.R` | `implementation_blueprint.md`, `report_template.md` |
| `teamb4-sitrep` | Write outbreak reports as one self-contained HTML page with tabs, bringing together line-list counts and the outputs of any other analyses already run (data quality, descriptive... | `build_actions.py`, `build_interactive.py`, `build_report.py`, `check_numbers.py`, `check_report.py`, `compute_indicators.py`, `data_brief.py`, `draft_don.py`, `embed.py`, `epi_indicators.py`, `fill_template.py`, `inspect_data.py`, `make_figures.py`, `md_to_html.py`, `prepare_data.py`, `render_risks.py`, `suggest_risks.py`, `unified.py` | `composing.md`, `default_gaps.json`, `disease_library.json`, `epi-indicators.md`, `mapping-format.md`, `pillars.json`, `pitfalls.md`, `placeholders.md`, `products`, `risk-method.md`, `scales.json`, `schema.json`, `workflows.md`, `don-template.md`, `don.css`, `eis-template.md`, `interactive-template.html`, `report-starter.html`, `report-template.html`, `report.css`, `rra-template.md`, `sitrep-static-template.md`, `tabs.css`, `tabs.js` |
| `transmission-modelling` | Orchestrates end-to-end Domain 3 outbreak modelling by chaining the consolidated, non-overlapping canonical skills: delay-distribution, nowcasting, rt-estimation, severity-estim... | — | — |
| `uncertainty-analysis` | General, method-independent handling of uncertainty for any quantitative analysis - descriptive statistics and proportions, regression and association (risk factors, vaccine eff... | `bias_analysis.R`, `combine_models.R`, `examples`, `params_from_ci.R`, `pool_imputations.R`, `sensitivity.R`, `tests`, `uncert_lib.R` | `analysis_types.md`, `propagation.md`, `reporting.md`, `sensitivity.md`, `sources.md` |
| `wiki-publisher` | Dump and publish outputs from any outbreak analytical skill (forecast, clinical severity, SitRep, spatial, or future domain skills) into an Azure DevOps-style markdown living wi... | `check_wiki.mjs`, `publish_to_wiki.mjs` | `wiki_conventions_and_traps.md`, `section_hub_template.md` |

## Published Wiki Outputs

- [Clinical Severity](../Analyses/Clinical-Severity.md)
- [Modeling Assumptions Register](../Analyses/Modeling-Assumptions-Register.md)
- [Modeling Integrity Audit](../Analyses/Modeling-Integrity-Audit.md)
- [Outbreak Forecast](../Analyses/Outbreak-Forecast.md)
- [Outbreak Nowcast](../Analyses/Outbreak-Nowcast.md)

## Provided Harness & Template Skills

| Skill | Purpose | Bundled Scripts | References & Templates |
|---|---|---|---|
| `ai-hackathon-testing` | Silently structures how workshop participants test the agent skill they are building during the AI hackathon. Runs either a no-skill baseline (before the skill exists) or the sk... | — | — |
| `skill-template` | Starter structure for authoring a new hackathon agent skill. Use when creating a new skill in .agents/skills/ and you need a consistent layout for inputs, instructions, outputs,... | — | — |

## Publishing & Registering Any New Skill Output in the Wiki

After any analytical skill finishes and passes its verification script (and `modeling-audit`), publish and formally register everything via `wiki-publisher`:

```bash
node .agents/skills/wiki-publisher/scripts/publish_to_wiki.mjs \
  --mode analysis \
  --wiki-root Documentation \
  --section Analyses \
  --page My-New-Analysis \
  --source-dir outputs/my_analysis \
  --skill my-skill-name

node .agents/skills/wiki-publisher/scripts/publish_to_wiki.mjs \
  --mode register \
  --wiki-root Documentation \
  --skills-dir .agents/skills

node .agents/skills/wiki-publisher/scripts/check_wiki.mjs \
  --wiki-root Documentation \
  --managed-sections Analyses \
  --skills-dir .agents/skills
```
