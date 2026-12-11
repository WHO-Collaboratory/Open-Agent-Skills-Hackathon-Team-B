# Formalized aims: Scenario B: pandemic influenza A(H5N12) in Kirmi City

Briefing: `README.md`. Data extract up to 2026-04-28; study period from 2026-03-06.

**Z3 check: PASS.** 442 rules hold together (Z3 5.5.0). Checked file: `runs/scenario-b-analysis/run-20261211-0854/01_data_management/01_aims/aims.json` (sha256 `ba7fa34d69d55337`). Full formalisation: `aims.smt2`.

## Aims

### A1. Clean, deduplicate and validate the raw line list and supporting sheets so that record and death totals reproduce the briefing.

Domain: 1. Data management. Type: data_management. Input: `data-scenario-B/raw/outbreak_data_2026-04-29.xlsx`.

| | Element | Specification | Data |
|---|---|---|---|
| P | Population | All validated alert records in the raw line list of Kirmi City, extract of 29 April 2026 | `linelist.id`; `linelist.ward`; `linelist.health_zone` |
| I | Intervention / exposure | Z3-verified data-quality checks, date flagging, date cleaning, value cleaning and deduplication of the raw workbook | `linelist.date_onset`; `linelist.date_reporting` |
| C | Comparison | Briefing totals: 51,673 records (8,642 confirmed, 41,103 not a case, 1,928 suspected) and 122 deaths among non-ruled-out alerts; ward and health-zone names in areas.geojson and health_zones.geojson |  |
| O | Outcome | Number of records by case_type and deaths among confirmed/suspected after cleaning, and their difference from the briefing (measure: count) | `linelist.case_type`; `linelist.outcome` |
| T | Time | From earliest onset to data cut-off [2026-03-06 to 2026-04-28] |  |

Requirements served: R2, R3, R4, R8, R10, R12, R13, R14, R15, R17

### A2. Keep a complete changelog of every cleaning action and a log of unresolved issues across all sheets, including vaccination fields.

Domain: 1. Data management. Type: data_management. Input: `data-scenario-B/raw/outbreak_data_2026-04-29.xlsx`.

| | Element | Specification | Data |
|---|---|---|---|
| P | Population | All cells of all data sheets of the raw workbook | `linelist.vaccination_status`; `contacts.date_vaccination`; `vaccinations.doses` |
| I | Intervention / exposure | Each change made by the cleaning pipeline, logged at cell level |  |
| C | Comparison | The raw value of each changed cell, and the processed workbook as an external reference |  |
| O | Outcome | Number and proportion of cells changed, by rule, and number of unresolved issues (measure: count) | `linelist.vaccination_status`; `linelist.date_vaccination` |
| T | Time | Whole extract [2026-03-06 to 2026-04-28] |  |

Requirements served: R7, R10, R12, R18

### A3. Describe confirmed and suspected cases over time by date of symptom onset.

Domain: 2. Descriptive epidemiology. Type: descriptive. Input: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`.

| | Element | Specification | Data |
|---|---|---|---|
| P | Population | Confirmed and suspected cases in Kirmi City | `linelist.case_type` Confirmed case or Suspected case |
| I | Intervention / exposure | Not applicable: Descriptive time trend, no exposure compared |  |
| C | Comparison | Not applicable: No comparison group for the epidemic curve |  |
| O | Outcome | Daily and weekly case counts by onset date (measure: count) | `linelist.date_onset` |
| T | Time | Onset of earliest case to data cut-off [2026-03-06 to 2026-04-28] |  |

Requirements served: R1, R11, R19

### A4. Describe cases by place: cumulative incidence by ward and health zone.

Domain: 2. Descriptive epidemiology. Type: descriptive. Input: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`.

| | Element | Specification | Data |
|---|---|---|---|
| P | Population | Confirmed and suspected cases resident in the 30 wards | `linelist.ward`; `linelist.health_zone` |
| I | Intervention / exposure | Not applicable: Descriptive geography |  |
| C | Comparison | Not applicable: No comparator |  |
| O | Outcome | Cases per 100,000 population by ward and health zone (measure: rate) | `population.population`; `linelist.case_type` |
| T | Time | Whole observed period [2026-03-06 to 2026-04-28] |  |

Requirements served: R5, R11, R14, R15, R19

### A5. Describe cases by person: age group and sex, with age-specific rates.

Domain: 2. Descriptive epidemiology. Type: descriptive. Input: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`.

| | Element | Specification | Data |
|---|---|---|---|
| P | Population | Confirmed and suspected cases | `linelist.age`; `linelist.sex` |
| I | Intervention / exposure | Not applicable: Descriptive |  |
| C | Comparison | Not applicable: No comparator |  |
| O | Outcome | Cases per 100,000 by age group and sex distribution (measure: rate) | `population.age_group`; `population.population` |
| T | Time | Whole observed period [2026-03-06 to 2026-04-28] |  |

Requirements served: R11, R19

### A6. Evaluate timeliness of surveillance: delays from onset to reporting and to testing.

Domain: 2. Descriptive epidemiology. Type: descriptive. Input: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`.

| | Element | Specification | Data |
|---|---|---|---|
| P | Population | All validated alerts with onset and reporting dates | `linelist.date_onset` |
| I | Intervention / exposure | Not applicable: Performance description |  |
| C | Comparison | Not applicable: No comparator |  |
| O | Outcome | Onset-to-reporting and reporting-to-test delays (median, IQR) by week and ward (measure: delay) | `linelist.date_reporting`; `linelist.date_test` |
| T | Time | Whole observed period [2026-03-06 to 2026-04-28] |  |

Requirements served: R11, R16, R20

### A7. Evaluate completeness of detection: proportion of alerts investigated and validated by ward, proportion tested, and infections missed by surveillance from the serosurvey.

Domain: 2. Descriptive epidemiology. Type: descriptive. Input: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`.

| | Element | Specification | Data |
|---|---|---|---|
| P | Population | Alerts by ward and date of alert; seroprevalence among traced contacts | `alerts.alerts`; `serosurvey.result` |
| I | Intervention / exposure | Not applicable: Performance description |  |
| C | Comparison | Not applicable: No comparator |  |
| O | Outcome | Proportion of alerts investigated and validated; proportion of seropositive contacts who were notified cases (measure: proportion) | `alerts.investigated`; `alerts.validated`; `contacts.was_case` |
| T | Time | Whole observed period [2026-03-06 to 2026-04-28] |  |

Requirements served: R9, R11, R20, R25

### A8. Estimate the level of transmission as the time-varying reproduction number.

Domain: 3. Infectious disease modelling. Type: descriptive. Input: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`.

| | Element | Specification | Data |
|---|---|---|---|
| P | Population | Confirmed and suspected cases, and case-contact pairs for the serial interval | `linelist.date_onset`; `contacts.date_last_contact` |
| I | Intervention / exposure | Not applicable: Estimation of transmission, not an exposure contrast |  |
| C | Comparison | Not applicable: No comparator |  |
| O | Outcome | Time-varying reproduction number Rt with credible interval (measure: reproduction number) | `linelist.date_onset` |
| T | Time | Whole observed period, right-truncated at cut-off [2026-03-06 to 2026-04-28] |  |

Requirements served: R11, R16, R21

### A9. Estimate severity: case fatality and hospitalisation ratios among confirmed cases, corrected for delay to outcome.

Domain: 3. Infectious disease modelling. Type: descriptive. Input: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`.

| | Element | Specification | Data |
|---|---|---|---|
| P | Population | Confirmed (and suspected) cases | `linelist.case_type`; `linelist.age` |
| I | Intervention / exposure | Not applicable: Severity estimation |  |
| C | Comparison | Not applicable: No comparator |  |
| O | Outcome | Delay-adjusted case fatality ratio and hospitalisation ratio (measure: ratio) | `linelist.outcome`; `linelist.date_outcome`; `linelist.date_admission` |
| T | Time | Whole observed period [2026-03-06 to 2026-04-28] |  |

Requirements served: R4, R11, R16, R21

### A10. Project cases, admissions and bed occupancy over the four weeks after the cut-off.

Domain: 3. Infectious disease modelling. Type: predictive. Input: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`.

| | Element | Specification | Data |
|---|---|---|---|
| P | Population | Kirmi City cases and hospital admissions | `linelist.date_onset`; `facilities.beds` |
| I | Intervention / exposure | Not applicable: Projection under current conditions |  |
| C | Comparison | Not applicable: No scenario comparison required |  |
| O | Outcome | Projected daily cases and admissions with prediction intervals (measure: count) | `linelist.date_admission` |
| T | Time | Fit to observed period, project four weeks [2026-03-06 to 2026-04-28; projected to 2026-05-26] |  |

Requirements served: R11, R22

### A11. Assess whether reactive vaccination reduced infection or transmission.

Domain: 3. Infectious disease modelling. Type: analytic. Input: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`.

| | Element | Specification | Data |
|---|---|---|---|
| P | Population | Residents of wards with notified cases, cases and their contacts | `linelist.ward`; `contacts.was_case` |
| I | Intervention / exposure | Reactive vaccination from 24 March 2026 (from 2026-03-24) | `vaccinations.doses`; `linelist.vaccination_status`; `contacts.date_vaccination` |
| C | Comparison | Unvaccinated people / the period before vaccination | `linelist.date_vaccination` |
| O | Outcome | Vaccine effectiveness against confirmed disease (1 - odds ratio, test-negative design) and change in Rt (measure: ratio) | `linelist.case_type` |
| T | Time | Observed period, with pre-campaign time [2026-03-06 to 2026-04-28] |  |

Requirements served: R6, R7, R11, R23

### A12. Communicate key indicators (cases, deaths, Rt, projections, vaccination) in a situation report for decision-makers.

Domain: 4. Reporting and visualisation. Type: descriptive. Input: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`.

| | Element | Specification | Data |
|---|---|---|---|
| P | Population | Decision-makers' view of the Kirmi City outbreak | `linelist.case_type`; `vaccinations.date` |
| I | Intervention / exposure | Not applicable: Communication output |  |
| C | Comparison | Not applicable: No comparator |  |
| O | Outcome | Headline counts of cases and deaths, by ward, in a sitrep (measure: count) | `linelist.outcome`; `linelist.ward` |
| T | Time | Data up to cut-off [2026-03-06 to 2026-04-28] |  |

Requirements served: R11, R12, R24

## Pipeline requirements

| ID | Type | Requirement | Briefing lines |
|---|---|---|---|
| R1 | context | The event starts with the earliest known symptom onset on 6 March 2026 in Dabel. | 61–62 |
| R2 | context | The extract was taken on 29 April 2026 and covers validated alerts up to the end of 28 April 2026. | 77–78 |
| R3 | validation_target | After cleaning, the line list must hold 51,673 records: 8,642 confirmed, 41,103 not a case and 1,928 suspected. | 78–80 |
| R4 | validation_target | There are 122 deaths among confirmed or suspected records. | 80–80 |
| R5 | context | The population at risk is Kirmi City, 858,000 people in 30 wards. | 59–59 |
| R6 | context | The intervention is a reactive vaccination campaign from 24 March 2026 in wards with notified cases. | 64–65 |
| R7 | input | Vaccination data are in the line list, the contacts sheet and the vaccinations sheet. | 65–66 |
| R8 | context | Case classification: tested positive = Confirmed case, tested negative = Not a case, untested = Suspected case. | 73–75 |
| R9 | context | Investigation of alerts is incomplete and varies by ward. | 70–71 |
| R10 | constraint | Only Domain 1 (Data management) uses the raw workbook, which must be cleaned. | 87–89 |
| R11 | constraint | Domains 2 to 4 use the processed workbook. | 90–92 |
| R12 | constraint | Names must be handled as real personal data (no disclosure in outputs). | 94–95 |
| R13 | process | Every file must be checked before analysis. | 95–96 |
| R14 | input | Ward boundaries with population, area and health zone are in areas.geojson. | 98–99 |
| R15 | input | Health-zone boundaries with population and area are in health_zones.geojson. | 101–102 |
| R16 | constraint | Delays are estimated from the data; any literature value must be sourced. | 106–108 |
| R17 | process | Domain 1 processes and stores the data so downstream analyses can depend on it. | 118–118 |
| R18 | output | Domain 1 keeps a record of what was changed and what could not be resolved. | 118–118 |
| R19 | output | Describe the outbreak by time, place and person. | 119–119 |
| R20 | output | Evaluate surveillance performance, including timeliness and completeness of detection and reporting. | 119–119 |
| R21 | output | Estimate the level of transmission and the severity of the disease. | 120–120 |
| R22 | output | Project the expected trajectory over the coming weeks. | 120–120 |
| R23 | output | Assess whether the vaccination intervention is working. | 120–120 |
| R24 | output | Communicate findings in formats that support decision-makers. | 121–121 |
| R25 | context | Alerts under-ascertain infections and include other illnesses. | 69–70 |

## Rules checked

| Rule | Times checked | Meaning |
|---|---|---|
| `study_start_before_data_end` | 1 | context.study_start is on or before context.data_end |
| `ids_unique` | 2 | requirement ids are unique and there is at least one requirement |
| `type_valid` | 37 | type is one of ['input', 'process', 'output', 'constraint', 'validation_target', 'context'] |
| `statement_present` | 37 | has a statement |
| `quote_in_briefing` | 25 | source.quote appears word for word in the briefing |
| `quote_on_cited_lines` | 25 | source.lines cover the quoted text |
| `allowed_input_exists` | 2 | allowed_input data-scenario-B/raw/outbreak_data_2026-04-29.xlsx exists in the project |
| `P_present` | 12 | Population is stated |
| `O_present` | 12 | Outcome is stated |
| `T_present` | 12 | Time is stated |
| `I_stated_if_applicable` | 12 | I, when applicable, is stated |
| `C_stated_if_applicable` | 12 | C, when applicable, is stated |
| `I_required_for_analytic_or_dm` | 12 | analytic and data-management aims name an intervention/exposure (I) |
| `C_required_when_I` | 12 | an intervention/exposure needs a comparator (C), except in predictive aims |
| `O_measure_named` | 12 | Outcome names its measure (count, proportion, rate, delay, ratio, R, ...) |
| `T_dates_iso` | 12 | T.start and T.end are ISO dates (YYYY-MM-DD) |
| `T_start_before_end` | 12 | T.start <= T.end |
| `T_within_data` | 12 | the observed window lies between context.study_start and context.data_end |
| `T_horizon_iff_predictive` | 12 | a projection horizon is given if and only if the aim is predictive |
| `T_horizon_after_data` | 12 | a projection horizon lies after context.data_end |
| `P_has_data` | 12 | P names at least one sheet/column it is computed from |
| `P_ref_exists` | 24 | P data reference linelist.id exists in the data dictionary |
| `I_ref_exists` | 5 | I data reference linelist.date_onset exists in the data dictionary |
| `O_has_data` | 12 | O names at least one sheet/column it is computed from |
| `O_ref_exists` | 22 | O data reference linelist.case_type exists in the data dictionary |
| `input_exists` | 12 | input_file exists in the project |
| `input_obeys_R10` | 2 | input_file is data-scenario-B/raw/outbreak_data_2026-04-29.xlsx, as R10 requires for its domain |
| `traces_to_requirement` | 12 | lists at least one requirement, and only ones that exist |
| `I_na_has_reason` | 9 | I marked not applicable must give a reason |
| `C_na_has_reason` | 9 | C marked not applicable must give a reason |
| `input_obeys_R11` | 10 | input_file is data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx, as R11 requires for its domain |
| `I_start_inside_T` | 1 | the intervention starts inside the window, with time before it to compare |
| `C_ref_exists` | 1 | C data reference linelist.date_vaccination exists in the data dictionary |
| `covered_or_out_of_scope` | 25 | is served by at least one aim, or listed in out_of_scope with a reason |
| `no_identical_picot` | 1 | no two aims have identical PICOT |
