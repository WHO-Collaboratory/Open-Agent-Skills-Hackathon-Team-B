# Data brief

Read this before writing the narrative. It is the only source of figures for the report.

**To cite a figure, write its placeholder, never the number.** The build script puts the figure in. A placeholder that is not in this brief stops the build. Tables marked *read only* have no placeholders: describe what they show in words (rising, falling, highest, lowest) and let the report's charts and tables carry the numbers.

## Dates and counts

- `{{cut_off}}` = 28 April 2026 (data are complete to the end of this day)
- `{{period}}` = 22 to 28 April 2026 (the reporting period)
- `{{previous_period}}` = 15 to 21 April 2026 (the comparison period)
- `{{param:period_days}}` = 7
- `{{param:provisional_onset_days}}` = 7
- `{{param:follow_up_days}}` = 14
- `{{param:investigation_target_pct}}` = 90%
- `{{meta:rows_read}}` = 52,957
- `{{meta:duplicate_rows_removed}}` = 1,285
- `{{meta:records_after_deduplication}}` = 51,672
- `{{meta:population}}` = 857,900
- `{{meta:wards}}` = 30
- `{{meta:health_zones}}` = 5
- `{{meta:confirmed_without_onset_date}}` = 464
- Counts by date of onset are incomplete from 22 April 2026: reports are still arriving.
- Counts by date of reporting are incomplete from 27 April 2026: tests are still pending.
- Vaccination began on 24 March 2026.

## Indicators

### Cases

- `{{C1}}` = **8,640**: Confirmed cases, cumulative
  - Definition: Records classified as Confirmed case (tested positive), after removing duplicate records.
- `{{C2}}` = **4,376**: Confirmed cases, period (provisional)
  - `{{C2.trend}}` = up 87% (change on the previous period, with its direction: use this in a sentence); `{{C2.change}}` = 87% (size only, direction: up); `{{C2.previous}}` = 2,338
  - Definition: Confirmed cases with a reporting date in the period.
  - Caveat: 494 confirmed cases have no reporting date and are not counted in any period.
  - Caveat: Cases reported in the last days of the period and still awaiting a test are not yet included.
- `{{C3}}` = **1,928**: Suspected cases awaiting test
  - Definition: Records classified as Suspected case: validated alerts not yet tested.
  - Caveat: These are recent reports awaiting a test result, not a backlog.
- `{{C4}}` = **41,104**: Ruled out
  - Definition: Records classified as Not a case (tested negative).
  - Caveat: Other illnesses that met the alert definition. Context only.
- `{{C5}}` = **1,007**: Cumulative incidence per 100,000
  - `{{C5.numerator}}` = 8,640; `{{C5.denominator}}` = 857,900
  - Definition: Confirmed cases divided by population, times 100,000.
- `{{C6}}` = **510**: Period incidence per 100,000
  - `{{C6.numerator}}` = 4,376; `{{C6.denominator}}` = 857,900
  - Definition: Confirmed cases reported in the period divided by population, times 100,000.
- `{{C7}}` = **30**: Wards with confirmed cases
  - `{{C7.denominator}}` = 30; `{{C7.period_value}}` = 30
  - Definition: Wards with at least one confirmed case.
- `{{C9}}` = **6.2**: Doubling time of confirmed cases, days
  - `{{C9.days}}` = 6.2 days (the value with its unit)
  - Calculated over 6 to 19 April 2026.
  - Definition: ln 2 divided by the slope of log daily confirmed cases by onset date, over a 14-day window that ends before the incomplete period.
  - Caveat: Descriptive. Not a reproduction number.

### Person

- `{{P3}}` = **13**: Median age of confirmed cases, years
  - `{{P3.q1}}` = 6; `{{P3.q3}}` = 30
  - Definition: Median age of confirmed cases with age recorded.

### Severity and hospital capacity

- `{{S1}}` = **120**: Deaths, cumulative
  - Definition: Deaths among confirmed and suspected cases.
  - Caveat: 116 confirmed and 4 suspected.
- `{{S2}}` = **69**: Deaths, period
  - `{{S2.trend}}` = up 130% (change on the previous period, with its direction: use this in a sentence); `{{S2.change}}` = 130% (size only, direction: up); `{{S2.previous}}` = 30
  - Definition: Deaths among confirmed and suspected cases with a date of death in the period.
  - Caveat: 8 deaths have no date and are not counted in any period.
- `{{S3}}` = **1,474**: Hospital admissions, cumulative
  - Definition: Confirmed and suspected cases with a hospital recorded.
- `{{S4}}` = **617**: Hospital admissions, period
  - `{{S4.trend}}` = up 34% (change on the previous period, with its direction: use this in a sentence); `{{S4.change}}` = 34% (size only, direction: up); `{{S4.previous}}` = 461
  - Definition: Admissions among confirmed and suspected cases with an admission date in the period.
  - Caveat: 82 admissions have no date and are not counted in any period.
- `{{S5}}` = **15%**: Share of confirmed cases admitted
  - `{{S5.numerator}}` = 1,314; `{{S5.denominator}}` = 8,640
  - Definition: Confirmed cases with a hospital recorded, divided by confirmed cases.
- `{{S6}}` = **1.3%**: Fatality among all confirmed cases
  - `{{S6.numerator}}` = 116; `{{S6.denominator}}` = 8,640
  - Definition: Deaths among confirmed cases divided by all confirmed cases.
  - Caveat: Understates fatality: 44% of confirmed cases have no outcome recorded yet.
- `{{S7}}` = **2.4%**: Fatality among confirmed cases with a known outcome
  - `{{S7.numerator}}` = 116; `{{S7.denominator}}` = 4,870
  - Definition: Deaths among confirmed cases divided by confirmed cases with an outcome recorded.
  - Caveat: Biased by the timing of outcomes. Read together with the all-confirmed figure.
- `{{S8}}` = **773**: Estimated patients in hospital (provisional)
  - Definition: Records with a hospital recorded and no outcome or outcome date, any classification.
  - Caveat: Rough estimate from the line list: patients with a hospital recorded and no outcome. Check against bed returns.
- `{{S9}}` = **92%**: Estimated use of outbreak beds (provisional)
  - `{{S9.numerator}}` = 773; `{{S9.denominator}}` = 840
  - Definition: Estimated patients in hospital divided by outbreak beds.
  - Caveat: Rough estimate from the line list: patients with a hospital recorded and no outcome. Check against bed returns.

### Surveillance and laboratory

- `{{V1}}` = **118,543**: Alerts raised, cumulative
  - Definition: All alerts raised by the surveillance system.
  - Caveat: Includes other illnesses with similar symptoms.
- `{{V1p}}` = **23,030**: Alerts raised, period
  - `{{V1p.trend}}` = up 36% (change on the previous period, with its direction: use this in a sentence); `{{V1p.change}}` = 36% (size only, direction: up); `{{V1p.previous}}` = 16,907
  - Definition: Alerts raised in the period.
  - Caveat: Includes other illnesses with similar symptoms.
- `{{V2}}` = **93%**: Alerts investigated
  - `{{V2.numerator}}` = 110,704; `{{V2.denominator}}` = 118,543
  - Definition: Investigated alerts divided by alerts raised.
- `{{V3}}` = **58%**: Investigated alerts validated
  - `{{V3.numerator}}` = 64,182; `{{V3.denominator}}` = 110,704
  - Definition: Validated alerts divided by investigated alerts.
  - Caveat: Rises as true cases make up more of the alerts.
- `{{V4c}}` = **64,182**: Validated alerts, cumulative
  - Definition: Alerts that passed validation.
- `{{V4}}` = **15,847**: Validated alerts, period
  - `{{V4.trend}}` = up 56% (change on the previous period, with its direction: use this in a sentence); `{{V4.change}}` = 56% (size only, direction: up); `{{V4.previous}}` = 10,156
  - Definition: Validated alerts in the period.
  - Caveat: The timeliest signal: alerts are counted on the day they are raised.
- `{{V5}}` = **14**: Wards investigating under 90% of alerts
  - `{{V5.denominator}}` = 30; `{{V5.wards}}` = Dateri, Dukir, Feka, Feumlo, Koli, Lilo, Marte, Mimo, Nosmi, Ostsa, Pollitor, Torve, Velbelfe and Zenmisa
  - Definition: Wards where investigated alerts divided by alerts raised is under 90%.
  - Caveat: 90% is our threshold; no official target was given.
- `{{V6}}` = **49,744**: Tests done
  - Definition: Records with a test date.
- `{{V7}}` = **17%**: Test positivity, cumulative
  - `{{V7.numerator}}` = 8,640; `{{V7.denominator}}` = 49,744
  - Definition: Confirmed divided by confirmed plus ruled out.
- `{{V7p}}` = **47%**: Test positivity, period
  - `{{V7p.numerator}}` = 5,114; `{{V7p.denominator}}` = 10,812
  - Definition: Confirmed divided by all tests with a test date in the period.
- `{{V9}}` = **4**: Onset to reporting, median days
  - `{{V9.days}}` = 4 days (the value with its unit); `{{V9.q1}}` = 2; `{{V9.q3}}` = 5
  - Definition: Median days from symptom onset to reporting, confirmed cases.
  - Caveat: Shorter than the truth for recent cases, because slow reports have not arrived yet.
- `{{V10}}` = **1**: Reporting to test, median days
  - `{{V10.days}}` = 1 day (the value with its unit); `{{V10.q1}}` = 0; `{{V10.q3}}` = 2
  - Definition: Median days from reporting to test, all tested records.

### Vaccination

- `{{X1}}` = **154,440**: Vaccine doses given, cumulative
  - Definition: Sum of doses in the vaccination register.
- `{{X2}}` = **30,030**: Vaccine doses given, period
  - `{{X2.trend}}` = no change (change on the previous period, with its direction: use this in a sentence); `{{X2.change}}` = 0.0% (size only, direction: no change); `{{X2.previous}}` = 30,030
  - Definition: Doses given in the period.
- `{{X2d}}` = **4,290**: Vaccine doses per day
  - Definition: Mean doses per day since the campaign began.
- `{{X3}}` = **18%**: Vaccination coverage
  - `{{X3.numerator}}` = 154,440; `{{X3.denominator}}` = 857,900
  - Definition: Doses given divided by total population.
  - Caveat: Assumes one dose per person and the whole population eligible.
- `{{X6}}` = **164**: Days to cover the whole population at the current rate
  - `{{X6.days}}` = 164 days (the value with its unit)
  - Definition: Population not yet vaccinated divided by mean daily doses.
  - Caveat: Illustrative. Assumes supply does not change.
- `{{X4}}` = **10%**: Vaccination coverage by ward, lowest and highest
  - `{{X4.lowest.ward}}` = Nosmi; `{{X4.lowest.value}}` = 10%; `{{X4.highest.ward}}` = Dabel; `{{X4.highest.value}}` = 23%
  - Definition: Lowest and highest ward coverage.
- `{{X5}}` = **1**: Wards with high incidence and low coverage
  - `{{X5.wards}}` = Nosmi
  - Definition: Wards in the top third for cumulative incidence and the bottom third for vaccination coverage.
  - Caveat: The thresholds are ours.

### Contact tracing

- `{{T1}}` = **6,354**: Contacts listed
  - Definition: Contacts recorded by the contact-tracing team.
- `{{T2}}` = **0.74**: Contacts listed per confirmed case
  - `{{T2.numerator}}` = 6,354; `{{T2.denominator}}` = 8,640
  - Definition: Contacts listed divided by confirmed cases.
- `{{T3}}` = **4,139**: Contacts under active follow-up
  - Definition: Contacts with status under follow-up whose last contact was within 14 days of the cut-off.
  - Caveat: 14 days is our choice. The register shows 4,980 as under follow-up because it does not close follow-up.
- `{{T4}}` = **9.8%**: Contacts lost to follow-up
  - `{{T4.numerator}}` = 625; `{{T4.denominator}}` = 6,354
  - Definition: Contacts with status lost to follow-up divided by contacts listed.
- `{{T5}}` = **9.2%**: Contacts who became cases
  - `{{T5.numerator}}` = 582; `{{T5.denominator}}` = 6,354
  - Definition: Contacts later notified as cases divided by contacts listed.
  - Caveat: Understates infection among contacts.

### Context: survey of contacts

- `{{K1}}` = **27%**: Contacts with antibodies
  - `{{K1.numerator}}` = 145; `{{K1.denominator}}` = 542
  - Definition: Serosurvey participants testing positive divided by participants.
  - Caveat: Contacts of cases only; not a city-wide figure. Not adjusted for test accuracy.
- `{{K2}}` = **61%**: Antibody-positive contacts never notified as cases
  - `{{K2.numerator}}` = 88; `{{K2.denominator}}` = 145
  - Definition: Antibody-positive participants not recorded as cases, divided by antibody-positive participants.
  - Caveat: Contacts of cases only; not a city-wide figure.

## Tables you can cite

Cite a cell as `{{table:row.column}}`, with the row name exactly as shown and the column name from the heading. Examples are under each table.

### Health zones (`zone:`)

| health zone | population | confirmed | rate_per_100k | confirmed_period | confirmed_previous | suspected | admissions | deaths | investigation_rate_pct | doses | coverage_pct | contacts |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Lifelo | 184,300 | 2,613 | 1,418 | 1,125 | 705 | 441 | 445 | 47 | 89% | 34,655 | 19% | 1,820 |
| Mita | 184,700 | 2,312 | 1,252 | 1,146 | 662 | 446 | 390 | 22 | 99% | 37,778 | 21% | 1,697 |
| Ostan | 185,800 | 1,066 | 574 | 607 | 280 | 350 | 188 | 13 | 90% | 27,718 | 15% | 796 |
| Renna | 134,800 | 1,272 | 944 | 741 | 327 | 332 | 227 | 17 | 96% | 24,192 | 18% | 997 |
| Renren | 168,300 | 1,377 | 818 | 757 | 364 | 359 | 224 | 21 | 94% | 30,097 | 18% | 1,044 |

Example: `{{zone:Lifelo.rate_per_100k}}`

### Wards (`ward:`), most confirmed cases first

| ward | health zone | population | confirmed | rate_per_100k | confirmed_period | confirmed_previous | deaths | investigation_rate_pct | coverage_pct |
|---|---|---|---|---|---|---|---|---|---|
| Dabel | Lifelo | 53,100 | 1,575 | 2,966 | 594 | 433 | 26 | 95% | 23% |
| Ilvelko | Mita | 83,900 | 1,411 | 1,682 | 685 | 393 | 12 | 100% | 23% |
| Kopolko | Renren | 63,600 | 763 | 1,200 | 427 | 183 | 10 | 100% | 23% |
| Ostsa | Lifelo | 38,800 | 552 | 1,423 | 266 | 141 | 12 | 85% | 23% |
| Lira | Renna | 52,000 | 504 | 969 | 284 | 135 | 6 | 95% | 21% |
| Feostfe | Ostan | 55,600 | 400 | 719 | 221 | 99 | 5 | 95% | 16% |
| Vakir | Renna | 34,700 | 324 | 934 | 178 | 84 | 6 | 98% | 18% |
| Barko | Mita | 30,400 | 317 | 1,043 | 176 | 85 | 3 | 100% | 23% |
| Anrentor | Mita | 39,400 | 297 | 754 | 143 | 85 | 5 | 100% | 16% |
| Veil | Ostan | 33,700 | 228 | 677 | 140 | 57 | 5 | 90% | 12% |
| Umanve | Renren | 30,200 | 227 | 752 | 122 | 68 | 4 | 94% | 15% |
| Sakari | Mita | 15,400 | 219 | 1,422 | 102 | 78 | 1 | 100% | 23% |
| Mimo | Lifelo | 69,800 | 215 | 308 | 129 | 54 | 1 | 87% | 14% |
| Lilo | Lifelo | 13,900 | 184 | 1,324 | 97 | 51 | 7 | 87% | 21% |
| Renlo | Renna | 9,900 | 164 | 1,657 | 103 | 37 | 2 | 100% | 16% |
| Dukir | Renren | 32,500 | 149 | 458 | 77 | 49 | 3 | 90% | 18% |
| Velbelfe | Ostan | 28,900 | 138 | 478 | 75 | 48 | 0 | 83% | 16% |
| Tabar | Ostan | 31,700 | 132 | 416 | 83 | 21 | 1 | 94% | 20% |
| Feumlo | Ostan | 24,600 | 119 | 484 | 64 | 36 | 2 | 84% | 11% |
| Sanos | Renna | 24,500 | 119 | 486 | 80 | 27 | 0 | 96% | 16% |
| Marte | Renren | 19,800 | 110 | 556 | 70 | 27 | 3 | 85% | 15% |
| Nosmi | Renna | 6,000 | 101 | 1,683 | 55 | 31 | 3 | 88% | 10% |
| Pollitor | Renren | 11,600 | 65 | 560 | 26 | 17 | 1 | 88% | 13% |
| Zenmisa | Renren | 10,600 | 63 | 594 | 35 | 20 | 0 | 89% | 11% |
| Nosbelli | Renna | 7,700 | 60 | 779 | 41 | 13 | 0 | 96% | 13% |
| Dateri | Ostan | 11,300 | 49 | 434 | 24 | 19 | 0 | 82% | 11% |
| Koli | Mita | 6,800 | 44 | 647 | 26 | 14 | 1 | 89% | 13% |
| Torve | Lifelo | 7,400 | 44 | 595 | 30 | 10 | 0 | 87% | 13% |
| Feka | Lifelo | 1,300 | 43 | 3,308 | 9 | 16 | 1 | 83% | 16% |
| Vami | Mita | 8,800 | 24 | 273 | 14 | 7 | 0 | 90% | 15% |

Example: `{{ward:Dabel.confirmed}}`. Other columns that can be cited: suspected, admissions, alerts, investigated, validated, doses, contacts.
Rates in wards with small populations move a long way on a few cases; say so if you single one out.

### Age groups (`age:`), confirmed cases

| age group | confirmed | population | rate_per_100k | admitted | admitted_pct | deaths |
|---|---|---|---|---|---|---|
| 0-4 | 1,527 | 87,253 | 1,750 | 380 | 25% | 39 |
| 5-14 | 2,974 | 189,635 | 1,568 | 312 | 11% | 32 |
| 15-64 | 3,294 | 523,342 | 629 | 429 | 13% | 27 |
| 65+ | 389 | 57,670 | 675 | 123 | 32% | 9 |
| Unknown | 456 | n/a | n/a | 70 | n/a | 9 |

Example: `{{age:0-4.rate_per_100k}}`. Do not cite a cell shown as n/a.

### Sex (`sex:`), confirmed cases

| sex | confirmed |
|---|---|
| Female | 4,249 |
| Male | 3,897 |
| Unknown | 494 |

Example: `{{sex:Female.confirmed}}`

### Hospitals (`hospital:`), estimated from the line list

| group | hospitals | beds | estimated_patients | use_pct |
|---|---|---|---|---|
| Referral hospital | 1 | 242 | 269 | 111% |
| All other hospitals | 29 | 598 | 504 | 84% |
| All hospitals | 30 | 840 | 773 | 92% |

Example: `{{hospital:Referral hospital.use_pct}}`. These are estimates, not bed returns; say so wherever they are cited.

## Read only: week by week

Weeks start on Monday. A part week has fewer than seven days of data and cannot be compared with a full week. Weeks marked incomplete will rise as reports and test results arrive: **never describe them as a fall**.

| week starting | confirmed by onset | confirmed by reporting | awaiting test by reporting | validated alerts | admissions | deaths | vaccine doses | tests positive | notes |
|---|---|---|---|---|---|---|---|---|---|
| 2 Mar | 3 | 0 | 0 | 5,634 | 0 | 0 | 0 | 0.0% |  |
| 9 Mar | 20 | 8 | 0 | 5,569 | 2 | 0 | 0 | 0.2% |  |
| 16 Mar | 42 | 23 | 0 | 5,518 | 8 | 0 | 0 | 0.4% |  |
| 23 Mar | 160 | 57 | 0 | 5,821 | 17 | 1 | 25,740 | 1.1% |  |
| 30 Mar | 500 | 231 | 0 | 6,121 | 59 | 2 | 30,030 | 4.2% |  |
| 6 Apr | 1,380 | 744 | 0 | 7,212 | 144 | 8 | 30,030 | 12% |  |
| 13 Apr | 2,929 | 1,862 | 0 | 9,109 | 379 | 23 | 30,030 | 26% |  |
| 20 Apr | 3,082 | 4,175 | 0 | 13,837 | 670 | 53 | 30,030 | 44% | onset counts incomplete |
| 27 Apr | 60 | 1,046 | 1,825 | 5,361 | 113 | 25 | 8,580 | 58% | part week, 2 days; onset counts incomplete; reporting counts incomplete |

## Read only: from alert to confirmed case

| stage | cumulative | this period |
|---|---|---|
| Alerts raised | 118,543 | 23,030 |
| Investigated | 110,704 | 21,546 |
| Validated | 64,182 | 15,847 |
| In the line list | 51,672 | 10,791 |
| Tested | 49,744 | 10,812 |
| Confirmed | 8,640 | 4,376 |

## Read only: contacts by status in the register

| status | contacts |
|---|---|
| case | 582 |
| lost_to_followup | 625 |
| under_followup | 4,980 |
| unknown | 167 |

## Model estimates supplied

None. Do not give a reproduction number, a projection or a vaccine effect.
