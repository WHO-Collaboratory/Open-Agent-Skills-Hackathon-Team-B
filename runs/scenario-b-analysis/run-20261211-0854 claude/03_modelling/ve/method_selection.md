# Method selection - vaccine effectiveness and campaign impact (Scenario B)

Data: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx` (processed version preferred over raw).
Extract 2026-04-29, cut-off 2026-04-28. Campaign start 2026-03-24 (first date with doses > 0, matches the briefing).
Script: `../scripts_3b/01_ve_analysis.R`. All results are **provisional** pending reviewer answers (`questions_for_review.md`).

## Data inventory

| Role | Table / columns | Linkage | Rows | Gaps |
|---|---|---|---|---|
| R1 Tested line list | `linelist`: case_type, date_onset, date_test, ward, health_zone, age, sex | n/a | 52,957 raw -> 51,672 after union-find de-duplication (briefing 51,673; 0.002% off; 2.4% rows removed) | 1,928 suspected (untested) excluded; ~5-6% random cell blanking |
| R2 Individual vaccination | `linelist`: vaccination_status + date_vaccination | same row | 8,326 vaccinated (all dated), 40,356 unvaccinated, 4,275 status missing (no date) -> "unknown" | 65.9% of "vaccinated" tested records were vaccinated **after** onset -> unvaccinated at onset |
| R3 Aggregate doses | `vaccinations`: date, ward, doses | ward name | 1,080 ward-days, 154,440 doses, all 30 wards, 2026-03-24 to 2026-04-28 | doses assumed = people (1-dose schedule) |
| R4 Population | `population`: ward x 4 age groups | ward name | 857,900 residents | - |
| R5 Exposed cohort | `contacts`: date_first/last_contact, date_vaccination, was_case, status | n/a | 6,354 contacts | 792 lost to follow-up / unknown status |
| R6 Serosurvey | `serosurvey` linked to `contacts` on (contact name, naming case) | unique name pairs, in memory only | 542 participants, 100% linked | Se 87.3% / Sp 98.9% from data dictionary |
| R7 Severe outcomes | `linelist`: hospital, outcome | same row | 1,239 admitted confirmed (hospital field), 116 confirmed deaths | date_admission blanked for many admitted cases |
| R8 Case-contact pairs | `contacts` (was_case) x `linelist` onset, unique names only | in memory only | 184 pairs with both onsets (infector onset <= cut-off - 16 d) | non-unique names dropped |

Controls vs register: test-negatives vaccinated >= 0 days before onset 9.7% vs register coverage for the same ward-dates 9.6% -> controls look representative of the population; doses ~ people is reasonable.

## Eligibility (`method_eligibility.csv`)

| ID | Method | Observed | Threshold | Decision | Reason | Implication |
|---|---|---|---|---|---|---|
| M1 | Test-negative design | 203 protected records in ward x week strata with a case and a control | 50 | **Main** | 203 >= 50 protected | Main VE estimate; ward x ISO-week FE + age group + sex |
| M2 | Contact cohort | 5 protected contacts with complete follow-up | 30 | Exploratory only | 5 < 30 (most contacts were exposed before or within 14 d of vaccination) | Uninformative CI; likely eligible only after several more weeks of campaign |
| M3 | Screening (Farrington) | 58 protected cases | 20 | Run | 58 >= 20 | Shares cases with M1 (not independent); sensitive to coverage errors |
| M4 | Serosurvey VE vs infection | 0 participants protected before exposure | 20 | Not run (descriptive only) | 0 < 20: all 108 vaccinated participants were vaccinated < 14 d before or after first exposure | Crude seropositivity by status reported; cannot measure protection |
| M5 | Severity given illness | 8 admissions among protected cases | 10 | Exploratory | 8 < 10 | Reported, labelled exploratory |
| M6 | Area regression (Rt vs lagged coverage) | 0 complete ward-weeks with 14-d-lagged coverage > 10% | 20 | Exploratory only | 0 < 20: protected coverage was < 10% in every complete ward-week before the completeness cut-off | Estimable in ~2-3 weeks (14-d-lagged ward coverage already 10-16% in 11 wards at cut-off) |
| M7 | Early vs late start wards | 30 wards (15/15 split at first dose 2026-03-30) | always if M6 not eligible | Run (descriptive) | M6 not eligible | Confounded: early wards were chosen because they had cases |
| M8 | Serial interval | 184 pairs | 30 | Run | 184 >= 30 | Gamma mean 2.90 d (SD 1.52); used for Rt |

**Main estimate:** M1 (highest-priority eligible method). M2 was not used because it had too few protected contacts; M3 is reported as a supporting estimate.

Other checks (step 5): test positivity among unvaccinated by ward-week ranged 0-66%, confirming strong area x time confounding; all 203 protected records fall in informative ward x week strata, so the finest stratification was used. Methods disagree by > 25 points (main M1 27.6% vs lag-18 / skill estimates 49-55%) -> question for review Q1.
