# Date Audit & Flagging Report: `data-scenario-B/raw/outbreak_data_2026-04-29.xlsx`

Policy: **`flag_only`** — **0 raw date cells modified**; raw workbook SHA-256 unchanged (`648dac3f2b646f39`). Study period from 2026-03-06; data up to 2026-04-28.

**Z3 check: PASS.** 636 rules hold (Z3 5.5.0): flag-only immutability, column and order-rule coverage, joint temporal consistency (ranges, orders, delays, allowed inversions, and swap soundness), exact row-level flag accounting, and zero personal data leakage. Checked: `date_rules.json` (sha256 `9caaf320166986f6`); formalisation in `date_rules.smt2`.

**114 date rules evaluated, 25 flagged, 1 statistical heap day(s) detected.**

## Summary by rule family

| Family | Rules | Flagged | Clean |
|---|---:|---:|---:|
| `format` | 49 | 0 | 49 |
| `range` | 14 | 0 | 14 |
| `completeness` | 14 | 10 | 4 |
| `dependent_completeness` | 8 | 5 | 3 |
| `order` | 9 | 5 | 4 |
| `delay_plausibility` | 8 | 2 | 6 |
| `heaping` | 10 | 1 | 9 |
| `delay_timeliness_truncation` | 2 | 2 | 0 |

## Diagnostic root-cause breakdown (advisory only — no dates modified)

### Sheet `alerts` (1,740 rows -> `date_flags_alerts.csv`)

| Diagnostic class | Rows | Share |
|---|---:|---:|
| `clean` | 1,740 | 100.00% |

### Sheet `contacts` (6,354 rows -> `date_flags_contacts.csv`)

| Diagnostic class | Rows | Share |
|---|---:|---:|
| `clean` | 5,895 | 92.78% |
| `delay_or_completeness_only` | 459 | 7.22% |

### Sheet `linelist` (52,957 rows -> `date_flags_linelist.csv`)

| Diagnostic class | Rows | Share |
|---|---:|---:|
| `clean` | 40,334 | 76.16% |
| `delay_or_completeness_only` | 10,512 | 19.85% |
| `on_heap_day_unverified` | 1,043 | 1.97% |
| `likely_batch_entry_heap` | 604 | 1.14% |
| `swap_consistent` | 457 | 0.86% |
| `swap_ambiguous` | 7 | 0.01% |

### Sheet `serosurvey` (542 rows -> `date_flags_serosurvey.csv`)

| Diagnostic class | Rows | Share |
|---|---:|---:|
| `clean` | 542 | 100.00% |

### Sheet `vaccinations` (1,080 rows -> `date_flags_vaccinations.csv`)

| Diagnostic class | Rows | Share |
|---|---:|---:|
| `clean` | 1,080 | 100.00% |

## Statistically detected date heaping (candidate batch-entry dates)

| Rule | Sheet | Column | Date | Count | Local median | Ratio | Excess rows | Rows with order conflict |
|---|---|---|---|---:|---:|---:|---:|---:|
| `HEP_LL_REPORTING` | `linelist` | `date_reporting` | 2026-04-16 | 1,647 | 1,081.5 | 1.52x | +565.5 | 604 |

## Flagged rules

### `ORD_LL_REPORTING_TEST` (order · D07 · `linelist` · date_reporting;date_test · severity high)

**595** of 52,957 rows (1.12%).

date_test must not precede date_reporting | days out of order: median -6, range -9 to -2

First Excel rows flagged: 107, 234, 296, 353, 385, 390, 411, 416, 426, 448, 469, 477, 497, 502, 519

### `ORD_LL_ONSET_REPORTING` (order · D07 · `linelist` · date_onset;date_reporting · severity high)

**468** of 52,957 rows (0.88%).

date_reporting must not precede date_onset | days out of order: median -5, range -20 to -1

First Excel rows flagged: 53, 88, 146, 150, 436, 481, 723, 894, 992, 1233, 1245, 1467, 1489, 1582, 1704

### `ORD_LL_ONSET_OUTCOME` (order · D07 · `linelist` · date_onset;date_outcome · severity high)

**96** of 52,957 rows (0.18%).

date_outcome must not precede date_onset | days out of order: median -4, range -16 to -1

First Excel rows flagged: 146, 481, 589, 1704, 1856, 1934, 3186, 3205, 3275, 4392, 4439, 5699, 10091, 10542, 11528

### `ORD_LL_ONSET_ADMISSION` (order · D07 · `linelist` · date_onset;date_admission · severity high)

**15** of 52,957 rows (0.03%).

date_admission must not precede date_onset | days out of order: median -3, range -11 to -1

First Excel rows flagged: 53, 1704, 1856, 3361, 5913, 6096, 7672, 9201, 13950, 24165, 24761, 27979, 34078, 41609, 44774

### `ORD_LL_ONSET_TEST` (order · D07 · `linelist` · date_onset;date_test · severity high)

**7** of 52,957 rows (0.01%).

date_test must not precede date_onset | days out of order: median -6, range -9 to -3

First Excel rows flagged: 992, 1245, 14616, 14793, 14908, 14926, 46782

### `MIS_LINELIST_DATE_REPORTING` (completeness · D04 · `linelist` · date_reporting · severity medium)

**3,009** of 52,957 rows (5.68%).

3009 blank, 0 placeholder (allow_blank=false)

First Excel rows flagged: 4, 16, 34, 49, 51, 52, 82, 108, 203, 209, 242, 261, 278, 285, 289

### `MIS_LINELIST_DATE_ONSET` (completeness · D04 · `linelist` · date_onset · severity medium)

**2,829** of 52,957 rows (5.34%).

2829 blank, 0 placeholder (allow_blank=false)

First Excel rows flagged: 26, 73, 116, 119, 121, 124, 141, 183, 204, 226, 234, 256, 305, 309, 342

### `DEP_LL_DATE_OUTCOME_OUTCOME` (dependent_completeness · D05 · `linelist` · date_outcome;outcome · severity medium)

**2,262** of 52,957 rows (4.27%).

An outcome date needs the outcome it dates

First Excel rows flagged: 6, 15, 124, 133, 135, 199, 223, 238, 308, 363, 373, 399, 413, 425, 431

### `DEP_LL_OUTCOME_DATE_OUTCOME` (dependent_completeness · D05 · `linelist` · outcome;date_outcome · severity medium)

**2,241** of 52,957 rows (4.23%).

An outcome (death or recovery) needs its date

First Excel rows flagged: 10, 53, 65, 80, 86, 102, 121, 153, 224, 255, 269, 279, 284, 288, 295

### `HEP_LL_REPORTING` (heaping · D09 · `linelist` · date_reporting · severity medium)

**1,647** of 52,957 rows (3.11%).

1 heap day(s) detected: 2026-04-16 (n=1647, med=1081.5, 1.523x)

First Excel rows flagged: 107, 222, 234, 286, 296, 353, 385, 390, 411, 416, 426, 448, 469, 477, 497

### `DEP_LL_HOSPITAL_DATE_ADMISSION` (dependent_completeness · D05 · `linelist` · hospital;date_admission · severity medium)

**129** of 52,957 rows (0.24%).

A hospital needs its admission date

First Excel rows flagged: 13, 23, 104, 308, 449, 514, 559, 771, 920, 1115, 1146, 1236, 1668, 1772, 1817

### `DLY_LL_ONSET_TEST_30` (delay_plausibility · D09 · `linelist` · date_onset;date_test · severity medium)

**8** of 52,957 rows (0.02%).

Delay from date_onset to date_test exceeds 30 days | valid delay median 5, p90 11, p99 18, max 41 days

First Excel rows flagged: 20299, 20374, 23782, 28165, 34158, 51598, 51710, 51770

### `DLY_LL_ONSET_REPORTING_30` (delay_plausibility · D09 · `linelist` · date_onset;date_reporting · severity medium)

**5** of 52,957 rows (0.01%).

Delay from date_onset to date_reporting exceeds 30 days | valid delay median 4, p90 10, p99 17, max 41 days

First Excel rows flagged: 20299, 28165, 34158, 51598, 51710

### `MIS_LINELIST_DATE_FIRST_CONTACT` (completeness · D04 · `linelist` · date_first_contact · severity low)

**52,039** of 52,957 rows (98.27%).

52039 blank, 0 placeholder (allow_blank=true)

First Excel rows flagged: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16

### `MIS_LINELIST_DATE_LAST_CONTACT` (completeness · D04 · `linelist` · date_last_contact · severity low)

**52,028** of 52,957 rows (98.25%).

52028 blank, 0 placeholder (allow_blank=true)

First Excel rows flagged: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16

### `MIS_LINELIST_DATE_ADMISSION` (completeness · D04 · `linelist` · date_admission · severity low)

**50,848** of 52,957 rows (96.02%).

50848 blank, 0 placeholder (allow_blank=true)

First Excel rows flagged: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16

### `MIS_LINELIST_DATE_VACCINATION` (completeness · D04 · `linelist` · date_vaccination · severity low)

**44,631** of 52,957 rows (84.28%).

44631 blank, 0 placeholder (allow_blank=true)

First Excel rows flagged: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16

### `MIS_LINELIST_DATE_OUTCOME` (completeness · D04 · `linelist` · date_outcome · severity low)

**11,193** of 52,957 rows (21.14%).

11193 blank, 0 placeholder (allow_blank=true)

First Excel rows flagged: 10, 53, 65, 80, 86, 102, 121, 153, 224, 229, 255, 269, 279, 284, 288

### `MIS_CONTACTS_DATE_VACCINATION` (completeness · D04 · `contacts` · date_vaccination · severity low)

**5,000** of 6,354 rows (78.69%).

5000 blank, 0 placeholder (allow_blank=true)

First Excel rows flagged: 2, 4, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18, 19, 21

### `MIS_LINELIST_DATE_TEST` (completeness · D04 · `linelist` · date_test · severity low)

**1,972** of 52,957 rows (3.72%).

1972 blank, 0 placeholder (allow_blank=true)

First Excel rows flagged: 744, 1304, 1359, 1748, 2706, 2813, 2824, 2900, 2917, 3033, 3122, 3217, 3285, 3328, 3380

### `DLY_LL_ONSET_REPORTING_14` (delay_timeliness_truncation · D10 · `linelist` · date_onset;date_reporting · severity low)

**1,181** of 52,957 rows (2.23%).

Delay from date_onset to date_reporting exceeds 14 days | valid delay median 4, p90 10, p99 17, max 41 days

First Excel rows flagged: 38, 50, 80, 107, 115, 125, 197, 222, 264, 286, 296, 353, 362, 385, 390

### `DEP_CT_DATE_FIRST_CONTACT_DATE_LAST_CONTACT` (dependent_completeness · D05 · `contacts` · date_first_contact;date_last_contact · severity low)

**459** of 6,354 rows (7.22%).

A contact period needs its end

First Excel rows flagged: 3, 16, 56, 57, 58, 90, 91, 102, 103, 110, 112, 113, 118, 130, 159

### `MIS_CONTACTS_DATE_LAST_CONTACT` (completeness · D04 · `contacts` · date_last_contact · severity low)

**459** of 6,354 rows (7.22%).

459 blank, 0 placeholder (allow_blank=true)

First Excel rows flagged: 3, 16, 56, 57, 58, 90, 91, 102, 103, 110, 112, 113, 118, 130, 159

### `DLY_LL_REPORTING_TEST_7` (delay_timeliness_truncation · D10 · `linelist` · date_reporting;date_test · severity low)

**150** of 52,957 rows (0.28%).

Delay from date_reporting to date_test exceeds 7 days | valid delay median 1, p90 2, p99 2, max 22 days

First Excel rows flagged: 53, 436, 481, 1728, 1856, 2037, 3005, 3275, 3742, 4208, 4439, 5699, 10091, 10542, 11528

### `DEP_LL_DATE_FIRST_CONTACT_DATE_LAST_CONTACT` (dependent_completeness · D05 · `linelist` · date_first_contact;date_last_contact · severity low)

**49** of 52,957 rows (0.09%).

A contact period needs its end

First Excel rows flagged: 256, 322, 416, 767, 786, 1545, 1806, 2490, 2677, 2793, 3124, 3354, 3434, 4583, 4691

## Epidemiologically plausible inversions (intentionally NOT flagged)

| Sheet | Plausible inversion | Reason |
|---|---|---|
| `linelist` | `date_onset < date_last_contact` | Contact with the source case can continue after the case's own symptom onset (household exposure). |
| `linelist` | `date_outcome < date_reporting` | Mild alerts can recover before they are investigated and entered in the line list. |
| `linelist` | `date_admission < date_reporting` | Hospital admission often precedes investigation/entry of the alert. |
| `linelist` | `date_outcome < date_test` | Alerts (most are other illnesses) can recover before their sample is tested. |
| `linelist` | `date_onset < date_vaccination` | vaccination_status is 'at any time before the extract': doses after illness onset are expected. |
| `contacts` | `date_last_contact < date_vaccination` | Reactive vaccination of contacts happens after exposure. |

## Decisions needed before any date modification

- **`DEP_CT_DATE_FIRST_CONTACT_DATE_LAST_CONTACT`** (459 rows): Is a blank last-contact date an ongoing exposure (still under follow-up)?
- **`ORD_LL_REPORTING_TEST`** (595 rows): Briefing: investigated alerts are validated, then tested; is a test before the investigation/entry date ever genuine?

## Not applicable

| Scope | Sheet | Column | Reason |
|---|---|---|---|
| `heaping` | `vaccinations` | `date` | Fixed daily summary grid (one row per ward per day); daily counts are constant by design. |
| `heaping` | `alerts` | `date` | Fixed daily summary grid (one row per ward per day); daily counts are constant by design. |
| `heaping` | `serosurvey` | `date_sampled` | Scheduled survey bleeds (2-4 weeks after last contact, before the extract): clustering of sampling days is by design. |
| `heaping` | `contacts` | `date_vaccination` | Campaign vaccination days are operational bursts limited by daily vaccine supply, not individual event dates. |

