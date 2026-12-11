# Data-quality profile: `data-scenario-B/raw/outbreak_data_2026-04-29.xlsx`

Data up to 2026-04-28; study period from 2026-03-06. Nothing in the data has been changed.

**Z3 check: PASS.** 2551 rules hold (Z3 5.5.0): every column is checked on every dimension that applies to it or marked not applicable, the rules do not contradict each other, and no finding shows identifying values. Checked: `dq_checks.json` (sha256 `de80e83081e60648`); formalisation in `dq_checks.smt2`.

**315 checks, 72 problems present.**

## By dimension

| Dimension | Checks | Present | Absent | Not applicable |
|---|---|---|---|---|
| D01 Structure | 8 | 0 | 8 | 0 |
| D02 Representation | 84 | 13 | 71 | 0 |
| D03 Validity | 53 | 1 | 52 | 0 |
| D04 Completeness | 60 | 18 | 42 | 0 |
| D05 Dependent completeness | 13 | 4 | 9 | 0 |
| D06 Uniqueness | 17 | 3 | 14 | 0 |
| D07 Within-record consistency | 19 | 6 | 13 | 1 |
| D08 Cross-sheet consistency | 20 | 4 | 16 | 0 |
| D09 Plausibility | 20 | 9 | 11 | 2 |
| D10 Timeliness and truncation | 6 | 1 | 5 | 3 |
| D11 Agreement with the briefing | 8 | 6 | 2 | 0 |
| D12 Personal data | 7 | 7 | 0 | 0 |

## Columns against dimensions

Rows affected per column. `0` checked and clean; `n/a` marked not applicable; `·` does not apply to this kind of column.

**linelist**

| Column | Kind | D02 Representation | D03 Validity | D04 Completeness | D09 Plausibility | D12 Personal data |
|---|---|---|---|---|---|---|
| id | id | **1,195** | · | **3,734** | · | **49,223** |
| case_name | name | **4** | · | **2,901** | · | **50,056** |
| case_type | category | **1,474** | 0 | 0 | · | · |
| sex | category | **38,021** | 0 | **3,020** | · | · |
| age | number | **1,507** | 0 | **2,912** | 0 | · |
| health_zone | category | 0 | 0 | 0 | · | · |
| ward | category | **769** | **191** | 0 | · | · |
| date_onset | date | 0 | 0 | **2,829** | **13** | · |
| date_reporting | date | 0 | 0 | **3,009** | **5** | · |
| date_test | date | 0 | 0 | **1,972** | **8** | · |
| date_admission | date | 0 | 0 | **50,848** | 0 | · |
| hospital | category | 0 | 0 | **50,719** | · | · |
| outcome | category | **1,373** | 0 | **11,214** | · | · |
| date_outcome | date | 0 | 0 | **11,193** | 0 | · |
| date_first_contact | date | 0 | 0 | **52,039** | 0 | · |
| date_last_contact | date | 0 | 0 | **52,028** | 0 | · |
| vaccination_status | category | 0 | 0 | **4,275** | · | · |
| date_vaccination | date | 0 | 0 | **44,631** | 0 | · |

**contacts**

| Column | Kind | D02 Representation | D03 Validity | D04 Completeness | D09 Plausibility | D12 Personal data |
|---|---|---|---|---|---|---|
| from | name | 0 | · | 0 | · | **6,354** |
| health_zone | category | 0 | 0 | 0 | · | · |
| ward | category | 0 | 0 | 0 | · | · |
| to | name | **2** | · | 0 | · | **6,354** |
| contact_age | number | 0 | 0 | 0 | 0 | · |
| contact_sex | category | 0 | 0 | 0 | · | · |
| date_first_contact | date | 0 | 0 | 0 | 0 | · |
| date_last_contact | date | 0 | 0 | **459** | 0 | · |
| was_case | flag | · | 0 | 0 | · | · |
| status | category | 0 | 0 | **167** | · | · |
| date_vaccination | date | 0 | 0 | **5,000** | 0 | · |

**vaccinations**

| Column | Kind | D02 Representation | D03 Validity | D04 Completeness | D09 Plausibility | D12 Personal data |
|---|---|---|---|---|---|---|
| date | date | 0 | 0 | 0 | 0 | · |
| health_zone | category | 0 | 0 | 0 | · | · |
| ward | category | 0 | 0 | 0 | · | · |
| doses | count | 0 | 0 | 0 | **11** | · |

**serosurvey**

| Column | Kind | D02 Representation | D03 Validity | D04 Completeness | D09 Plausibility | D12 Personal data |
|---|---|---|---|---|---|---|
| participant_id | id | 0 | · | 0 | · | **542** |
| contact_name | name | **1** | · | 0 | · | **542** |
| named_by | name | 0 | · | 0 | · | **542** |
| health_zone | category | 0 | 0 | 0 | · | · |
| ward | category | 0 | 0 | 0 | · | · |
| date_sampled | date | 0 | 0 | 0 | n/a | · |
| age | number | 0 | 0 | 0 | 0 | · |
| sex | category | 0 | 0 | 0 | · | · |
| result | category | 0 | 0 | 0 | · | · |

**alerts**

| Column | Kind | D02 Representation | D03 Validity | D04 Completeness | D09 Plausibility | D12 Personal data |
|---|---|---|---|---|---|---|
| date | date | 0 | 0 | 0 | n/a | · |
| health_zone | category | 0 | 0 | 0 | · | · |
| ward | category | 0 | 0 | 0 | · | · |
| alerts | count | 0 | 0 | 0 | **7** | · |
| investigated | count | 0 | 0 | 0 | **10** | · |
| validated | count | 0 | 0 | 0 | **26** | · |

**facilities**

| Column | Kind | D02 Representation | D03 Validity | D04 Completeness | D09 Plausibility | D12 Personal data |
|---|---|---|---|---|---|---|
| hospital | category | 0 | 0 | 0 | · | · |
| ward | category | 0 | 0 | 0 | · | · |
| type | category | 0 | 0 | 0 | · | · |
| beds | count | 0 | 0 | 0 | **1** | · |
| longitude | coordinate | 0 | 0 | 0 | · | · |
| latitude | coordinate | 0 | 0 | 0 | · | · |

**population**

| Column | Kind | D02 Representation | D03 Validity | D04 Completeness | D09 Plausibility | D12 Personal data |
|---|---|---|---|---|---|---|
| ward | category | 0 | 0 | 0 | · | · |
| age_group | category | 0 | 0 | 0 | · | · |
| population | count | 0 | 0 | 0 | **6** | · |

**mobility**

| Column | Kind | D02 Representation | D03 Validity | D04 Completeness | D09 Plausibility | D12 Personal data |
|---|---|---|---|---|---|---|
| origin | category | 0 | 0 | 0 | · | · |
| destination | category | 0 | 0 | 0 | · | · |
| share_of_contacts | share | · | 0 | 0 | **42** | · |

## Sheets against sheet-level dimensions

| Sheet | D01 Structure | D05 Dependent completeness | D06 Uniqueness | D07 Within-record consistency | D08 Cross-sheet consistency | D10 Timeliness and truncation | D11 Agreement with the briefing |
|---|---|---|---|---|---|---|---|
| linelist | 0 of 1 | **4 of 6** | **3 of 3** | **6 of 10** | **1 of 3** | **1 of 2** | **5 of 7** |
| contacts | 0 of 1 | 0 of 1 | 0 of 2 | 0 of 3 | **1 of 3** | 0 of 1 | · |
| vaccinations | 0 of 1 | 0 of 1 | 0 of 2 | 0 of 1 | 0 of 2 | 0 of 1 | · |
| serosurvey | 0 of 1 | 0 of 1 | 0 of 2 | 0 of 1 | **1 of 4** | 0 of 1 | · |
| alerts | 0 of 1 | 0 of 1 | 0 of 2 | 0 of 2 | **1 of 3** | 0 of 1 | · |
| facilities | 0 of 1 | 0 of 1 | 0 of 2 | 0 of 1 | 0 of 1 | n/a | · |
| population | 0 of 1 | 0 of 1 | 0 of 2 | n/a | 0 of 2 | n/a | **1 of 1** |
| mobility | 0 of 1 | 0 of 1 | 0 of 2 | 0 of 1 | 0 of 2 | n/a | · |

Cells give how many of the sheet's checks found a problem.

## Problems found

### C012: One spelling per label (case, spaces, abbreviations, translations)

D02 Representation · `linelist` · sex · severity high

**37,791** of 52,957 (71.36%).

'male' also written 'M' (5992); 'm' (5961); 'Male' (5893); 'MALE' (67); 'Masculin' (60); 'Man' (56) | 'female' also written 'F' (6528); 'f' (6447); 'Female' (6251); 'FEMALE' (73); 'female ' (65); 'Woman' (64)

Excel rows, first few: 2, 3, 5, 7, 8, 9, 11, 13, 14, 16, 17, 19, 20, 21, 23

### C025:age: Numeric field holds only a number (no units or words)

D02 Representation · `linelist` · age · severity high

**1,507** of 52,957 (2.85%).

forms: N ans (391); N yrs (379); N years (372); Ny (365)

Excel rows, first few: 14, 15, 63, 67, 91, 95, 141, 160, 276, 332, 335, 380, 407, 432, 491

### C011: One spelling per label (case, spaces, abbreviations, translations)

D02 Representation · `linelist` · case_type · severity high

**1,417** of 52,957 (2.68%).

'Confirmed case' also written 'conf' (56); 'Conf.' (52); 'confirmed ' (50); 'CONFIRMED' (46); 'lab confirmed' (45) | 'Suspected case' also written 'susp' (9); 'suspect' (9); 'Suspect' (8); 'suspected ' (7); 'SUSPECTED' (3) | 'Not a case' also written 'not a case' (252); 'negative' (235); 'discarded' (234); 'NOT A CASE' (219); 'Not case' (192)

Excel rows, first few: 45, 127, 192, 204, 237, 263, 264, 281, 288, 384, 435, 477, 619, 662, 684

### C016: One spelling per label (case, spaces, abbreviations, translations)

D02 Representation · `linelist` · outcome · severity high

**1,181** of 52,957 (2.23%).

'recovered' also written 'RECOVERED' (217); 'Discharged' (199); 'recov' (192); 'recovered ' (192); 'discharged' (187); 'alive' (183) | 'died' also written 'Deceased' (2); 'dead' (1); 'Dead' (1)

Excel rows, first few: 73, 78, 141, 165, 234, 251, 252, 313, 322, 348, 359, 382, 397, 435, 507

### C014: One spelling per label (case, spaces, abbreviations, translations)

D02 Representation · `linelist` · ward · severity high

**570** of 52,957 (1.08%).

'Barko' also written 'BARKO' (108); 'Barko ' (107); 'barko' (88) | 'Tabar' also written 'Tabar ' (92); 'tabar' (92); 'TABAR' (83)

Excel rows, first few: 329, 621, 704, 1155, 1180, 1214, 1239, 1742, 1755, 1876, 2098, 2180, 2653, 2828, 2987

### C091: Ward is one of the 30 wards of areas.geojson (spelling variants accepted)

D03 Validity · `linelist` · ward · severity high

**191** of 52,957 (0.36%).

'Bakro' (104) -> nearest 'Barko'; 'Taabr' (87) -> nearest 'Tabar'

Excel rows, first few: 551, 556, 655, 1028, 2157, 2616, 2821, 2901, 3435, 4400, 4462, 4506, 4553, 5099, 5184

### C163: Near-duplicate records: similar name, same ward and onset date, no conflicting fields

D06 Uniqueness · `linelist` · case_name;ward;date_onset · severity high

**1,218** of 52,957 (2.3%).

609 candidate pairs (453 with identical names, 156 with similar names); similarity 0.89 to 1

Excel rows, first few: 47, 84, 259, 272, 462, 664, 703, 712, 823, 985, 1111, 1126, 1223, 1270, 1412

### C162: One alert id per record (normalised: prefix, decimals, padding)

D06 Uniqueness · `linelist` · id · severity high

**996** of 52,957 (1.88%).

498 keys used more than once; 44 of them with conflicting values in other columns

Excel rows, first few: 47, 84, 259, 664, 703, 712, 742, 823, 1050, 1111, 1223, 1270, 1412, 1417, 1554

### C154: Exact duplicate rows

D06 Uniqueness · `linelist` · whole sheet · severity high

**407** of 52,957 (0.77%).

407 repeated rows

Excel rows, first few: 712, 4972, 8680, 9276, 10455, 10755, 12381, 12562, 13828, 14861, 15683, 15990, 16618, 16840, 17626

### C173: date_reporting on or before date_test

D07 Within-record consistency · `linelist` · date_reporting;date_test · severity high

**595** of 52,957 (1.12%).

days out of order: median -6, range -9 to -2

Excel rows, first few: 107, 234, 296, 353, 385, 390, 411, 416, 426, 448, 469, 477, 497, 502, 519

### C171: date_onset on or before date_reporting

D07 Within-record consistency · `linelist` · date_onset;date_reporting · severity high

**468** of 52,957 (0.88%).

days out of order: median -5, range -20 to -1

Excel rows, first few: 53, 88, 146, 150, 436, 481, 723, 894, 992, 1233, 1245, 1467, 1489, 1582, 1704

### C180: Ward lies in the recorded health zone (areas.geojson)

D07 Within-record consistency · `linelist` · ward;health_zone · severity high

**191** of 52,957 (0.36%).

pairs: Bakro / Mita (104); Taabr / Ostan (87)

Excel rows, first few: 551, 556, 655, 1028, 2157, 2616, 2821, 2901, 3435, 4400, 4462, 4506, 4553, 5099, 5184

### C175: date_onset on or before date_outcome

D07 Within-record consistency · `linelist` · date_onset;date_outcome · severity high

**96** of 52,957 (0.18%).

days out of order: median -4, range -16 to -1

Excel rows, first few: 146, 481, 589, 1704, 1856, 1934, 3186, 3205, 3275, 4392, 4439, 5699, 10091, 10542, 11528

### C174: date_onset on or before date_admission

D07 Within-record consistency · `linelist` · date_onset;date_admission · severity high

**15** of 52,957 (0.03%).

days out of order: median -3, range -11 to -1

Excel rows, first few: 53, 1704, 1856, 3361, 5913, 6096, 7672, 9201, 13950, 24165, 24761, 27979, 34078, 41609, 44774

### C172: date_onset on or before date_test

D07 Within-record consistency · `linelist` · date_onset;date_test · severity high

**7** of 52,957 (0.01%).

days out of order: median -6, range -9 to -3

Excel rows, first few: 992, 1245, 14616, 14793, 14908, 14926, 46782

### C190: Ward found in areas.geojson (exact spelling)

D08 Cross-sheet consistency · `linelist` · ward · severity high

**761** of 52,957 (1.44%).

8 distinct values not found

Excel rows, first few: 329, 551, 556, 621, 655, 704, 1028, 1155, 1180, 1214, 1239, 1742, 1755, 1876, 2098

### C238: Not a case vs briefing 41,103

D11 Agreement with the briefing · `linelist` · case_type · severity high

**1,030** of 41,103 (2.51%).

not a case: data 42133, expected 41103, difference +1030

### C236: Records in the line list vs briefing 51,673

D11 Agreement with the briefing · `linelist` · whole sheet · severity high

**1,284** of 51,673 (2.48%).

line-list records: data 52957, expected 51673, difference +1284

### C237: Confirmed cases vs briefing 8,642

D11 Agreement with the briefing · `linelist` · case_type · severity high

**210** of 8,642 (2.43%).

confirmed: data 8852, expected 8642, difference +210

### C239: Suspected cases vs briefing 1,928

D11 Agreement with the briefing · `linelist` · case_type · severity high

**44** of 1,928 (2.28%).

suspected: data 1972, expected 1928, difference +44

### C245:from: Column identifies people (values never shown)

D12 Personal data · `contacts` · from · severity high

**6,354** of 6,354 (100%).

values not shown: identifies people

Excel rows, first few: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16

### C245:to: Column identifies people (values never shown)

D12 Personal data · `contacts` · to · severity high

**6,354** of 6,354 (100%).

values not shown: identifies people

Excel rows, first few: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16

### C246:participant_id: Column identifies people (values never shown)

D12 Personal data · `serosurvey` · participant_id · severity high

**542** of 542 (100%).

values not shown: identifies people

Excel rows, first few: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16

### C246:contact_name: Column identifies people (values never shown)

D12 Personal data · `serosurvey` · contact_name · severity high

**542** of 542 (100%).

values not shown: identifies people

Excel rows, first few: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16

### C246:named_by: Column identifies people (values never shown)

D12 Personal data · `serosurvey` · named_by · severity high

**542** of 542 (100%).

values not shown: identifies people

Excel rows, first few: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16

### C244:case_name: Column identifies people (values never shown)

D12 Personal data · `linelist` · case_name · severity high

**50,056** of 52,957 (94.52%).

values not shown: identifies people

Excel rows, first few: 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17

### C244:id: Column identifies people (values never shown)

D12 Personal data · `linelist` · id · severity high

**49,223** of 52,957 (92.95%).

values not shown: identifies people

Excel rows, first few: 2, 3, 4, 7, 8, 11, 12, 14, 15, 16, 17, 18, 19, 20, 21

### C009:id: Identifier written in one format (shape only, values never shown)

D02 Representation · `linelist` · id · severity medium

**1,195** of 52,957 (2.26%).

patterns: 9 (48028); 0 then digits (padded) (307); 9  (with spaces) (306); 9.9 (298); a-9 (284)

Excel rows, first few: 46, 74, 104, 128, 131, 140, 212, 283, 352, 400, 422, 429, 498, 556, 666

### C133:date_first_contact: Cell is blank or a placeholder

D04 Completeness · `linelist` · date_first_contact · severity medium

**52,039** of 52,957 (98.27%).

52039 blank, 0 placeholder

Excel rows, first few: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16

### C133:date_last_contact: Cell is blank or a placeholder

D04 Completeness · `linelist` · date_last_contact · severity medium

**52,028** of 52,957 (98.25%).

52028 blank, 0 placeholder

Excel rows, first few: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16

### C133:date_admission: Cell is blank or a placeholder

D04 Completeness · `linelist` · date_admission · severity medium

**50,848** of 52,957 (96.02%).

50848 blank, 0 placeholder

Excel rows, first few: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16

### C133:hospital: Cell is blank or a placeholder

D04 Completeness · `linelist` · hospital · severity medium

**50,719** of 52,957 (95.77%).

50719 blank, 0 placeholder

Excel rows, first few: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 15, 16, 18

### C133:date_vaccination: Cell is blank or a placeholder

D04 Completeness · `linelist` · date_vaccination · severity medium

**44,631** of 52,957 (84.28%).

44631 blank, 0 placeholder

Excel rows, first few: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16

### C134:date_vaccination: Cell is blank or a placeholder

D04 Completeness · `contacts` · date_vaccination · severity medium

**5,000** of 6,354 (78.69%).

5000 blank, 0 placeholder

Excel rows, first few: 2, 4, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18, 19, 21

### C133:outcome: Cell is blank or a placeholder

D04 Completeness · `linelist` · outcome · severity medium

**11,214** of 52,957 (21.18%).

11214 blank, 0 placeholder

Excel rows, first few: 6, 15, 124, 133, 135, 199, 223, 229, 238, 308, 320, 363, 373, 399, 405

### C133:date_outcome: Cell is blank or a placeholder

D04 Completeness · `linelist` · date_outcome · severity medium

**11,193** of 52,957 (21.14%).

11193 blank, 0 placeholder

Excel rows, first few: 10, 53, 65, 80, 86, 102, 121, 153, 224, 229, 255, 269, 279, 284, 288

### C133:vaccination_status: Cell is blank or a placeholder

D04 Completeness · `linelist` · vaccination_status · severity medium

**4,275** of 52,957 (8.07%).

4275 blank, 0 placeholder

Excel rows, first few: 40, 69, 71, 81, 97, 110, 137, 139, 141, 159, 168, 169, 172, 173, 180

### C134:date_last_contact: Cell is blank or a placeholder

D04 Completeness · `contacts` · date_last_contact · severity medium

**459** of 6,354 (7.22%).

459 blank, 0 placeholder

Excel rows, first few: 3, 16, 56, 57, 58, 90, 91, 102, 103, 110, 112, 113, 118, 130, 159

### C133:id: Cell is blank or a placeholder

D04 Completeness · `linelist` · id · severity medium

**3,734** of 52,957 (7.05%).

values not shown: the column identifies people

Excel rows, first few: 5, 6, 9, 10, 13, 63, 97, 119, 124, 125, 133, 136, 137, 138, 145

### C133:sex: Cell is blank or a placeholder

D04 Completeness · `linelist` · sex · severity medium

**3,020** of 52,957 (5.7%).

3020 blank, 0 placeholder

Excel rows, first few: 78, 83, 91, 123, 151, 194, 204, 215, 226, 263, 266, 310, 330, 334, 339

### C133:date_reporting: Cell is blank or a placeholder

D04 Completeness · `linelist` · date_reporting · severity medium

**3,009** of 52,957 (5.68%).

3009 blank, 0 placeholder

Excel rows, first few: 4, 16, 34, 49, 51, 52, 82, 108, 203, 209, 242, 261, 278, 285, 289

### C133:age: Cell is blank or a placeholder

D04 Completeness · `linelist` · age · severity medium

**2,912** of 52,957 (5.5%).

2912 blank, 0 placeholder

Excel rows, first few: 27, 29, 30, 45, 76, 90, 147, 148, 149, 183, 188, 206, 207, 236, 241

### C133:case_name: Cell is blank or a placeholder

D04 Completeness · `linelist` · case_name · severity medium

**2,901** of 52,957 (5.48%).

values not shown: the column identifies people

Excel rows, first few: 2, 25, 45, 61, 89, 109, 113, 120, 122, 125, 127, 197, 203, 218, 269

### C133:date_onset: Cell is blank or a placeholder

D04 Completeness · `linelist` · date_onset · severity medium

**2,829** of 52,957 (5.34%).

2829 blank, 0 placeholder

Excel rows, first few: 26, 73, 116, 119, 121, 124, 141, 183, 204, 226, 234, 256, 305, 309, 342

### C133:date_test: Cell is blank or a placeholder

D04 Completeness · `linelist` · date_test · severity medium

**1,972** of 52,957 (3.72%).

1972 blank, 0 placeholder

Excel rows, first few: 744, 1304, 1359, 1748, 2706, 2813, 2824, 2900, 2917, 3033, 3122, 3217, 3285, 3328, 3380

### C134:status: Cell is blank or a placeholder

D04 Completeness · `contacts` · status · severity medium

**167** of 6,354 (2.63%).

0 blank, 167 placeholder (unknown (167))

Excel rows, first few: 39, 74, 158, 167, 172, 226, 241, 243, 281, 499, 519, 588, 601, 620, 667

### C142: Outcome date without outcome

D05 Dependent completeness · `linelist` · date_outcome;outcome · severity medium

**2,262** of 52,957 (4.27%).

values of the filled field: 2026-04-25 (71); 2026-04-28 (66); 2026-04-19 (64); 2026-04-20 (64); 2026-04-22 (64)

Excel rows, first few: 6, 15, 124, 133, 135, 199, 223, 238, 308, 363, 373, 399, 413, 425, 431

### C141: Outcome recorded without outcome date

D05 Dependent completeness · `linelist` · outcome;date_outcome · severity medium

**2,241** of 52,957 (4.23%).

values of the filled field: recovered (2164); alive (13); recovered  (13); discharged (12); died (11)

Excel rows, first few: 10, 53, 65, 80, 86, 102, 121, 153, 224, 255, 269, 279, 284, 288, 295

### C143: Hospital recorded without admission date

D05 Dependent completeness · `linelist` · hospital;date_admission · severity medium

**129** of 52,957 (0.24%).

values of the filled field: Ilvelko Hospital (37); Dabel Hospital (15); Mimo Hospital (11); Lira Hospital (10); Kopolko Hospital (6)

Excel rows, first few: 13, 23, 104, 308, 449, 514, 559, 771, 920, 1115, 1146, 1236, 1668, 1772, 1817

### C208: Validated alerts (sum) match the line-list record count of the briefing

D08 Cross-sheet consistency · `alerts` · validated · severity medium

**12,509** of 51,673 (24.21%).

sum of validated alerts vs 51,673 line-list records: data 64182, expected 51673, difference +12509

### C205: Naming case found among line-list names (values never shown)

D08 Cross-sheet consistency · `contacts` · from · severity medium

**567** of 6,354 (8.92%).

401 distinct values not found

Excel rows, first few: 4, 18, 35, 50, 67, 70, 79, 92, 98, 117, 121, 127, 128, 129, 130

### C206: Naming case found among line-list names (values never shown)

D08 Cross-sheet consistency · `serosurvey` · named_by · severity medium

**46** of 542 (8.49%).

34 distinct values not found

Excel rows, first few: 2, 8, 10, 24, 46, 55, 61, 67, 77, 86, 95, 98, 103, 107, 114

### C230: Onset-to-reporting delay over 14 days (reporting lag)

D10 Timeliness and truncation · `linelist` · date_onset;date_reporting · severity medium

**1,181** of 52,957 (2.23%).

delay median 4, 90th pct 10, 99th pct 17 days; 1181 over 14

Excel rows, first few: 38, 50, 80, 107, 115, 125, 197, 222, 264, 286, 296, 353, 362, 385, 390

### C242: Distinct ward spellings vs briefing 30 wards

D11 Agreement with the briefing · `linelist` · ward · severity medium

**8** of 30 (26.67%).

distinct ward values: data 38, expected 30, difference +8

### C243: Census population vs briefing 858,000

D11 Agreement with the briefing · `population` · population · severity medium

**100** of 858,000 (0.01%).

population sheet total: data 857900, expected 858000, difference -100

### C019: No leading or trailing spaces

D02 Representation · `linelist` · sex · severity low

**230** of 52,957 (0.43%).

'female ' (65); 'F ' (59); 'M ' (53); 'male ' (53)

Excel rows, first few: 163, 623, 1475, 1636, 1818, 2239, 2279, 3027, 3106, 3239, 3583, 3765, 4272, 4997, 5018

### C021: No leading or trailing spaces

D02 Representation · `linelist` · ward · severity low

**199** of 52,957 (0.38%).

'Barko ' (107); 'Tabar ' (92)

Excel rows, first few: 621, 1214, 1239, 1755, 2828, 2987, 3305, 4086, 5103, 5206, 5236, 5410, 5851, 6193, 6485

### C023: No leading or trailing spaces

D02 Representation · `linelist` · outcome · severity low

**192** of 52,957 (0.36%).

'recovered ' (192)

Excel rows, first few: 78, 165, 252, 313, 359, 397, 1044, 1172, 2206, 2670, 3089, 3324, 3835, 4089, 4180

### C046: Name written consistently: no extra spaces, not all lower/upper case (values never shown)

D02 Representation · `serosurvey` · contact_name · severity low

**1** of 542 (0.18%).

values not shown; 1 with extra spaces, 0 all lower or upper case

Excel rows, first few: 84

### C018: No leading or trailing spaces

D02 Representation · `linelist` · case_type · severity low

**57** of 52,957 (0.11%).

'confirmed ' (50); 'suspected ' (7)

Excel rows, first few: 127, 619, 828, 830, 1235, 1540, 1594, 1828, 1990, 2123, 2211, 2527, 2600, 2730, 2756

### C028: Name written consistently: no extra spaces, not all lower/upper case (values never shown)

D02 Representation · `contacts` · to · severity low

**2** of 6,354 (0.03%).

values not shown; 2 with extra spaces, 0 all lower or upper case

Excel rows, first few: 698, 2153

### C010: Name written consistently: no extra spaces, not all lower/upper case (values never shown)

D02 Representation · `linelist` · case_name · severity low

**4** of 52,957 (0.01%).

values not shown; 4 with extra spaces, 0 all lower or upper case

Excel rows, first few: 13674, 18530, 35141, 51598

### C145: First contact date without last contact date

D05 Dependent completeness · `linelist` · date_first_contact;date_last_contact · severity low

**49** of 52,957 (0.09%).

values of the filled field: 2026-04-21 (7); 2026-04-18 (4); 2026-04-08 (3); 2026-04-15 (3); 2026-04-16 (3)

Excel rows, first few: 256, 322, 416, 767, 786, 1545, 1806, 2490, 2677, 2793, 3124, 3354, 3434, 4583, 4691

### C218: Value beyond 3 IQR of the quartiles

D09 Plausibility · `population` · population · severity low

**6** of 120 (5%).

outside -15935.75 to 25084.25: 31722 (1); 32392 (1); 33918 (1); 38798 (1); 42580 (1); 51181 (1)

Excel rows, first few: 8, 28, 36, 60, 88, 108

### C219: Share beyond 3 IQR (self-mixing shares expected to be high)

D09 Plausibility · `mobility` · share_of_contacts · severity low

**42** of 900 (4.67%).

outside -0.03 to 0.04: 0.7691 (30); 0.0472 (2); 0.0459 (1); 0.0502 (1); 0.0517 (1); 0.0521 (1)

Excel rows, first few: 2, 33, 63, 64, 95, 98, 126, 128, 153, 157, 188, 219, 243, 250, 281

### C217: Value beyond 3 IQR of the quartiles

D09 Plausibility · `facilities` · beds · severity low

**1** of 30 (3.33%).

outside -51.5 to 88.5: 242 (1)

Excel rows, first few: 3

### C216: Value beyond 3 IQR of the quartiles

D09 Plausibility · `alerts` · validated · severity low

**26** of 1,740 (1.49%).

outside -102 to 164: 212 (3); 168 (2); 169 (2); 175 (2); 170 (1); 187 (1)

Excel rows, first few: 1480, 1504, 1510, 1534, 1540, 1564, 1570, 1594, 1600, 1624, 1630, 1632, 1654, 1660, 1662

### C212: Value beyond 3 IQR of the quartiles

D09 Plausibility · `vaccinations` · doses · severity low

**11** of 1,080 (1.02%).

outside -453.75 to 689: 720 (1); 762 (1); 779 (1); 786 (1); 790 (1); 797 (1)

Excel rows, first few: 4, 10, 12, 40, 42, 70, 72, 100, 102, 130, 160

### C215: Value beyond 3 IQR of the quartiles

D09 Plausibility · `alerts` · investigated · severity low

**10** of 1,740 (0.57%).

outside -176.75 to 287: 293 (1); 299 (1); 302 (1); 306 (1); 313 (1); 318 (1)

Excel rows, first few: 1510, 1540, 1570, 1600, 1630, 1660, 1684, 1690, 1714, 1720

### C214: Value beyond 3 IQR of the quartiles

D09 Plausibility · `alerts` · alerts · severity low

**7** of 1,740 (0.4%).

outside -186 to 304: 313 (1); 318 (1); 324 (1); 341 (1); 380 (1); 382 (1)

Excel rows, first few: 1540, 1600, 1630, 1660, 1690, 1714, 1720

### C221: Delay date_onset -> date_test over 30 days

D09 Plausibility · `linelist` · date_onset;date_test · severity low

**8** of 52,957 (0.02%).

delay median 5, 90th pct 11, 99th pct 18 days; 8 over 30

Excel rows, first few: 20299, 20374, 23782, 28165, 34158, 51598, 51710, 51770

### C220: Delay date_onset -> date_reporting over 30 days

D09 Plausibility · `linelist` · date_onset;date_reporting · severity low

**5** of 52,957 (0.01%).

delay median 4, 90th pct 10, 99th pct 17 days; 5 over 30

Excel rows, first few: 20299, 28165, 34158, 51598, 51710

## Questions to settle before cleaning

- **C011.** Is 'discarded' the same as 'Not a case' (ruled out after a negative test)? 'negative' is taken as tested negative = Not a case per the briefing.
- **C016.** Are 'discharged' and 'alive' the same as 'recovered'? The data dictionary describes date_outcome as date of death or recovery, so only two outcomes are expected.
- **C091.** Wards not found after normalising (e.g. letter swaps) are typos of a real ward? Fix to nearest ward only when one ward is clearly nearest.
- **C163.** Are candidate near-duplicate pairs the same person? (agent default: merge only non-conflicting copies, sharing a normalised id or name+place, via the dq-data-clean staged rules)
- **C208.** Validated alerts by date of alert include alerts validated after the extract? The difference is expected to reflect reporting lag, not an error.

## Not applicable

| Dimension | Sheet | Column | Reason |
|---|---|---|---|
| D07 | population | (sheet) | One count per ward and age group; no two fields of one record can disagree (the ward-level total is compared with areas.geojson under D08). |
| D09 | alerts | date | Fixed daily grid (one row per ward per day); no second date to form a delay, every day is expected. |
| D09 | serosurvey | date_sampled | No contact date in the sheet to form the 2-4 week sampling delay; range is checked under D03/D10. |
| D10 | facilities | (sheet) | Reference sheet without dates; timeliness does not apply. |
| D10 | population | (sheet) | Reference sheet without dates; timeliness does not apply. |
| D10 | mobility | (sheet) | Reference sheet without dates; timeliness does not apply. |
