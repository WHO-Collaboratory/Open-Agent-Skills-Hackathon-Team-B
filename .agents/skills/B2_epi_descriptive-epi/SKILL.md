---
name: B2_epi_descriptive-epi
description: >-
  Orchestrates the Group B2 descriptive-epidemiology skills: case counts,
  epidemic curve, demographics, attack rates, geography, case fatality,
  delays, laboratory indicators, vaccination coverage, and contact follow-up.
  Writes an index of CSV outputs and a short descriptive analysis. Use when
  asked to run descriptive epidemiology, orchestrate the descriptive skills,
  or produce the Group B2 descriptive analysis.
---

# Descriptive epidemiology

Run the topic skills in order, then write one descriptive analysis that a
decision-maker can read. Do not replace a topic skill with a shorter
version. Read that skill's `SKILL.md` and follow it.

The case fatality skill is `.agents/skills/B2_epi_cfr_skill/SKILL.md`.
Do not rewrite it. Its CSVs stay in `outputs/case-fatality/`.

## Board topics

Group B2, descriptive epidemiology. Each post-it is transcribed here.
Uncertain short lines are marked as a best reading.

Cross-cutting, not separate analyses:

- Decisions: data-driven decision maker; confidence (best reading).
- How to do it; software (best reading).
- To-do list; suggestions.
- Explain the dimensions of what was done.
- Timeliness.
- Missing incomplete data.
- Data-quality note, best reading: duplicate data, missing data, small
  numbers, representativeness.

Cases and deaths:

- Cases: suspected, confirmed.
- Epidemic curve, best reading of the small lines: by date of onset or
  date of reporting, and the delay among cases.
- Test results: proportion confirmed.
- Demographic profile.
- Symptom onset, time to death.
- CFR.
- Attack rates, with "real-time" written on the note.
- Incubation period, exposure to symptoms.
- Time to clinical presentation.

Laboratory:

- Positivity rate.
- Time between sampling and laboratory confirmation.
- Laboratory test turnaround.

Vaccination:

- Vaccination coverage.

Geography:

- Geographic spread.
- Contact, under geography.
- Geographic distribution.

Contact tracing:

- Contact tracing only; transmission trees.
- Lost contacts.

Synthesis:

- Descriptive analysis.

A printed team sheet is pinned above the notes. It lists groups for data
management, descriptive epidemiology, modelling, and reporting. The names
are too small to copy and are not used.

## Inputs

- **Processed outbreak data (schema-agnostic discovery):** Inspect available processed files under the workspace data directory (e.g., `data-scenario-B/processed/` when present, or any user-specified dataset in `.xlsx`, `.duckdb`, `.sqlite`, `.csv`, `.tsv`, `.parquet`, `.json`, or `.rds`, plus optional spatial boundaries in `.geojson`, `.gpkg`, or `.shp`). Never use uncleaned raw exports unless cleaning is explicitly requested and documented first.
- **Extract / cutoff date ($T_{\text{cutoff}}$):** Read from dataset metadata/data dictionary or user prompt (e.g., `28 April 2026` for Scenario B); if unstated, infer from the maximum event date across surveillance tables and log how it was determined.
- **Privacy rule:** Never copy personal names or direct PII into any output file.

## Tools and resources

Topic skills, in this order:

| Order | Skill folder | Board note |
|---|---|---|
| 0 | `B2_epi_confirmed-count` | Cases confirmed: distinct people; de-duplicated line list for every later skill |
| 1 | `B2_epi_case-counts` | Cases suspected and confirmed; proportion confirmed |
| 2 | `B2_epi_epi-curve` | Epidemic curve and reporting delay |
| 3 | `B2_epi_demographic-profile` | Demographic profile |
| 4 | `B2_epi_attack-rates` | Real-time attack rates |
| 5 | `B2_epi_geographic-spread` | Spread, distribution, contacts by place |
| 6 | `B2_epi_cfr_skill` | CFR, and onset-to-death used inside it |
| 7 | `B2_epi_time-to-death` | Symptom onset to death, reusing the CFR delay file |
| 8 | `B2_epi_incubation-period` | Exposure to symptoms |
| 9 | `B2_epi_time-to-clinical` | Time to clinical presentation |
| 10 | `B2_epi_lab-positivity` | Positivity rate |
| 11 | `B2_epi_lab-turnaround` | Sampling to confirmation, and turnaround |
| 12 | `B2_epi_vaccination-coverage` | Vaccination coverage |
| 13 | `B2_epi_transmission-trees` | Transmission trees |
| 14 | `B2_epi_lost-contacts` | Lost contacts |
| 15 | `B2_epi_onset-to-outcome` | Symptom onset to outcome (death and recovery as competing outcomes) |

## Instructions

0. **Discover schema, map semantic roles, and run pre-flight validation (`outputs/descriptive-epi/schema_mapping.json`)**
   - Inspect all available processed files, database tables, workbook sheets, spatial layers, and any embedded data dictionary or README.
   - Classify each discovered source into a **semantic role**: `cases` (line list or aggregated counts), `denominators` (population), `contacts`, `serosurvey`, `surveillance_funnel` (alerts), `vaccinations`, `facilities`, `mobility`, `geography`, or `metadata`.
   - Map source columns to canonical semantic roles and save `outputs/descriptive-epi/schema_mapping.json`:
     - Identifiers & PII keys: `record_id`, `person_key` (flagged as PII—used only for deduplication/linkage and never exported)
     - Classification & outcomes: `case_status`, `outcome`
     - Geography & demographics: `geo_unit`, `geo_parent`, `age` (plus `age_unit` if ages may be in months/days) or `age_band`, `sex`
     - Timelines: `onset_date`, `visit_date`, `admission_date`, `sample_date`, `report_date`, `test_date`, `outcome_date`, `first_exposure_date`, `last_exposure_date`, `vaccination_date`
     - Denominators, interventions & contacts: `pop_count`, `vax_doses`, `contact_from`, `contact_to`, `contact_age`, `contact_sex`, `contact_outcome`, `followup_status`, `sero_result`, `alerts_count`, `investigated_count`, `validated_count`
   - **Standardize labels, align keys & parse denominators dynamically:**
     - Inspect all unique values of `case_status` (case-insensitive, trimmed) and bucket them into **Confirmed**, **Probable / Suspected**, and **Excluded / Non-case**; pause and confirm with the user if any table, column, or status label is ambiguous.
     - Harmonize join keys (whitespace, casing, accents, punctuation, code vs. name) across `cases`, `denominators`, and `geography`; cross-check population totals between tabular denominators and spatial boundaries and log any discrepancies.
     - Parse exact age-band boundaries from `denominators` (converting `age_unit` months/days to years if needed) and enforce the **denominator-driven stratification rule**: only compute stratified rates where matching denominators exist (never fabricate a 50/50 sex split when sex-specific population is absent).
   - **Pre-flight stop checks & skill gating:**
     - Stop and alert the user if the input appears to be an uncleaned raw export with conflicting encodings/corrupt dates, if `case_status` cannot separate non-cases from cases, if `> 10%` of cases fail to match denominator geographic keys after normalization, or if impossible values (`AR > 100%`, negative ages) occur.
     - Record all absent semantic fields (`schema_gaps`, e.g., missing sampling date, missing outpatient visit date, missing sex-specific population, missing contact residence, missing assay $Se$/$Sp$) in `schema_mapping.json` so downstream skills never silently substitute unlabelled proxies and every gap feeds directly into the final to-do list.
     - Determine which topic skills are eligible to run given the discovered schema; mark skills whose required semantic tables/columns are absent as `skipped` (with missing fields noted) in `index.csv` rather than failing or inventing proxies.

1. Write `outputs/descriptive-epi/data_quality.csv` before the topic skills (without dropping rows).
   One row per check using the mapped canonical columns: line-list rows, counts of every raw `case_status` value, missing `record_id`, duplicate non-missing `record_id`, missing `onset_date`, missing `report_date`, missing `age`, missing `sex`, missing `geo_unit`, negative date intervals (`report_date < onset_date`, `admission_date < onset_date`, `test_date < onset_date`), impossible ages (`< 0`), and unmatched geographic keys against `denominators`. These are the missing-data, duplicate-data, and timeline-integrity notes. Do not drop rows here; order 0 and each topic skill apply and log their own exclusions.
2. Run `B2_epi_confirmed-count` (order 0) first. It writes
   `outputs/descriptive-epi/B2_epi_confirmed-count/linelist_deduplicated.xlsx`, the line list
   with duplicate records of the same person removed and names dropped. Every later skill
   that reads the line list reads that file instead (alongside `schema_mapping.json`), so all
   denominators count people, not rows. The exception is `B2_epi_transmission-trees`, which
   matches contacts to cases by name and keeps the processed sheet; it must say that duplicates
   were not removed. If order 0 fails or is skipped, the later skills read the processed sheet
   and the index says so.
3. For each eligible skill in the table, read `.agents/skills/<folder>/SKILL.md` and
   do that analysis using the discovered `schema_mapping.json`. `B2_epi_cfr_skill` writes to
   `outputs/case-fatality/`. Every other skill writes under `outputs/descriptive-epi/<folder>/`.
4. If a skill cannot be finished, write the error (`failed`) or missing-schema reason (`skipped`)
   in `index.csv` and continue with the next skill. Do not invent the missing numbers.
5. After the topic skills, write the descriptive analysis. Explain what was
   done, in this order: schema & data provenance (citing `schema_mapping.json` and
   `data_quality.csv`), who is counted (the de-duplicated confirmed count from
   `B2_epi_confirmed-count/confirmed_count.csv` and its difference from the official total),
   when cases occurred, who they are, where they are, how severe confirmed disease has been,
   how long the measured delays are, what the laboratory and vaccination figures say,
   and what contact tracing shows. For each figure, name the CSV it came
   from. This is the "explain the dimensions of what was done" note.
6. End with a to-do list populated directly from `schema_gaps` and skipped/failed skills:
   analyses that were not possible, or that a person still needs to check, including any
   best-reading definition that rested on a missing date or denominator (e.g., sampling date,
   outpatient visit date, sex-specific population, contact residence).
7. Timeliness in the synthesis is the onset-to-report summary from the
   epidemic-curve skill, not a new calculation.
8. Do not claim vaccine effectiveness, a reproduction number, or an
   infection fatality ratio. Those are outside this orchestration.

## Outputs

- `outputs/descriptive-epi/schema_mapping.json` (discovered tables/files, inferred cutoff date, canonical column and `case_status` mappings, age bins, denominator parity checks, and `schema_gaps`)
- `outputs/descriptive-epi/data_quality.csv`
- `outputs/descriptive-epi/index.csv` with columns `order`, `skill`,
  `board_note`, `csv_paths`, `status` (`done`, `skipped`, or `failed`), `notes`
- `outputs/descriptive-epi/descriptive_analysis.md`
- The CSV datasets required by each topic skill

## Success criteria

- `schema_mapping.json` and `data_quality.csv` exist before topic skills run and document every mapped table, column, `case_status` bucket, inferred cutoff date, and `schema_gaps` entry without undocumented proxies.
- `index.csv` has one row per skill in the table, including order 0, with valid status (`done`, `skipped`, or `failed`).
- Confirmed counts quoted anywhere in the analysis equal `confirmed_unique`.
- Every `done` row points to a CSV that exists and has a header.
- The narrative quotes those CSVs and contains the to-do list reconciled with `schema_gaps`.
- No personal names appear in `outputs/descriptive-epi/`.

## Limitations and human review

- The synthesis is descriptive. It does not say whether vaccination or any
  other intervention worked.
- Several board notes depend on dates the extract does not contain. Those
  must stay on the to-do list rather than be filled with a proxy that is
  not labelled.
- A person should check the data-quality counts and the sign of crude
  versus delay-adjusted case fatality before using the briefing.


## Assumptions Checklist
Record all descriptive-orchestration assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `schema_mapping.json` / summary report and verify:
- [ ] **Processed input & cut-off accuracy (`origin: Data-dictated`)**: Input dataset is cleaned/processed and `T_cutoff` matches the true surveillance extract date (`handling: Sensitivity`).
- [ ] **Consistent deduplicated denominators (`origin: Data-dictated`)**: All component modules use the identical deduplicated unique-person denominator (except name-linked transmission trees where noted) (`handling: Sensitivity`).
- [ ] **Denominator-driven stratification (`origin: Data-dictated`)**: Population denominators are never fabricated (e.g., no assumed 50/50 sex split when sex denominators are absent) (`handling: Limitation`).
- [ ] **No silent proxy dates (`origin: Analyst choice`)**: Missing onset dates are never silently replaced with reporting dates without explicit labelling (`handling: Sensitivity`).
- [ ] **Descriptive scope boundary (`origin: Operational`)**: Purely descriptive analysis; Rt (`rt-estimation`), causal VE (`intervention-effectiveness`), and delay-adjusted IFR (`severity-estimation`) are explicitly delegated to Domain 3 (`handling: Limitation`).
