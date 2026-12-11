# Date overview: `data-scenario-B/raw/outbreak_data_2026-04-29.xlsx`

Read-only reconnaissance of date storage, format consistency, ranges, blanks, pairwise order, and daily/day-of-month spikes. No personal identifiers are read or shown. No data was modified.

## Sheet `linelist` (52,957 rows)

| Column | Excel date | ISO text | Non-ISO | Ambiguous | Unparseable | Blank | Placeholder | Min date | Max date |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `date_onset` | 0 | 50,128 | 0 | 0 | 0 | 2,829 | 0 | 2026-03-02 | 2026-04-28 |
| `date_reporting` | 0 | 49,948 | 0 | 0 | 0 | 3,009 | 0 | 2026-03-02 | 2026-04-28 |
| `date_test` | 0 | 50,985 | 0 | 0 | 0 | 1,972 | 0 | 2026-03-02 | 2026-04-28 |
| `date_admission` | 0 | 2,109 | 0 | 0 | 0 | 50,848 | 0 | 2026-03-03 | 2026-04-28 |
| `date_outcome` | 0 | 41,764 | 0 | 0 | 0 | 11,193 | 0 | 2026-03-03 | 2026-04-28 |
| `date_first_contact` | 0 | 918 | 0 | 0 | 0 | 52,039 | 0 | 2026-03-11 | 2026-04-26 |
| `date_last_contact` | 0 | 929 | 0 | 0 | 0 | 52,028 | 0 | 2026-03-16 | 2026-04-28 |
| `date_vaccination` | 8,326 | 0 | 0 | 0 | 0 | 44,631 | 0 | 2026-03-24 | 2026-04-28 |

### Pairwise date comparisons (`col_a` vs `col_b`)

| `col_a` | `col_b` | Both present | `a < b` | `a == b` | `a > b` | Median `(b - a)` days | Range `(b - a)` |
|---|---|---:|---:|---:|---:|---:|---|
| `date_onset` | `date_reporting` | 47,280 | 46,145 | 667 | 468 | 4 | -20 to 41 |
| `date_onset` | `date_test` | 48,262 | 47,847 | 408 | 7 | 5 | -9 to 41 |
| `date_onset` | `date_admission` | 1,995 | 1,930 | 50 | 15 | 2 | -11 to 6 |
| `date_onset` | `date_outcome` | 39,540 | 39,367 | 77 | 96 | 8 | -16 to 49 |
| `date_onset` | `date_first_contact` | 860 | 0 | 0 | 860 | -6 | -21 to -1 |
| `date_onset` | `date_last_contact` | 873 | 371 | 168 | 334 | 0 | -14 to 7 |
| `date_onset` | `date_vaccination` | 7,884 | 5,042 | 176 | 2,666 | 8 | -33 to 57 |
| `date_reporting` | `date_test` | 48,081 | 31,183 | 16,303 | 595 | 1 | -9 to 22 |
| `date_reporting` | `date_admission` | 1,995 | 294 | 300 | 1,401 | -2 | -21 to 5 |
| `date_reporting` | `date_outcome` | 39,393 | 27,222 | 2,718 | 9,453 | 3 | -38 to 48 |
| `date_reporting` | `date_first_contact` | 865 | 0 | 0 | 865 | -10 | -28 to -2 |
| `date_reporting` | `date_last_contact` | 875 | 54 | 63 | 758 | -4 | -20 to 3 |
| `date_reporting` | `date_vaccination` | 7,828 | 4,267 | 126 | 3,435 | 3 | -35 to 55 |
| `date_test` | `date_admission` | 1,955 | 155 | 189 | 1,611 | -3 | -22 to 4 |
| `date_test` | `date_outcome` | 41,305 | 25,860 | 3,114 | 12,331 | 2 | -38 to 47 |
| `date_test` | `date_first_contact` | 827 | 0 | 0 | 827 | -10 | -28 to -2 |
| `date_test` | `date_last_contact` | 845 | 31 | 35 | 779 | -5 | -20 to 3 |
| `date_test` | `date_vaccination` | 8,022 | 4,401 | 150 | 3,471 | 3 | -35 to 55 |
| `date_admission` | `date_outcome` | 1,291 | 1,259 | 32 | 0 | 5 | 0 to 37 |
| `date_admission` | `date_first_contact` | 147 | 0 | 0 | 147 | -7 | -15 to -2 |
| `date_admission` | `date_last_contact` | 146 | 20 | 19 | 107 | -2 | -9 to 3 |
| `date_admission` | `date_vaccination` | 280 | 88 | 5 | 187 | -7 | -34 to 52 |
| `date_outcome` | `date_first_contact` | 459 | 0 | 0 | 459 | -12 | -30 to -3 |
| `date_outcome` | `date_last_contact` | 472 | 11 | 15 | 446 | -7 | -25 to 3 |
| `date_outcome` | `date_vaccination` | 6,615 | 3,665 | 148 | 2,802 | 4 | -35 to 54 |
| `date_first_contact` | `date_last_contact` | 869 | 867 | 2 | 0 | 6 | 0 to 13 |
| `date_first_contact` | `date_vaccination` | 122 | 43 | 3 | 76 | -3 | -29 to 17 |
| `date_last_contact` | `date_vaccination` | 125 | 21 | 4 | 100 | -8 | -34 to 8 |

### Candidate daily-count spikes (potential batch-entry heaping)

| Column | Date | Count | Local 7d median | Ratio | Excess rows |
|---|---|---:|---:|---:|---:|
| `date_reporting` | 2026-04-16 | 1,647 | 1,081.5 | 1.52x | +565.5 |
| `date_admission` | 2026-04-23 | 118 | 82.0 | 1.44x | +36.0 |
| `date_last_contact` | 2026-04-18 | 71 | 48.0 | 1.48x | +23.0 |

### Candidate day-of-month heaping (1st / 15th preference)

| Column | Day of month | Count | Median day-of-month count | Ratio |
|---|---:|---:|---:|---:|
| `date_first_contact` | 15 | 55 | 28.0 | 1.96x |

## Sheet `contacts` (6,354 rows)

| Column | Excel date | ISO text | Non-ISO | Ambiguous | Unparseable | Blank | Placeholder | Min date | Max date |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `date_first_contact` | 6,354 | 0 | 0 | 0 | 0 | 0 | 0 | 2026-03-06 | 2026-04-27 |
| `date_last_contact` | 5,895 | 0 | 0 | 0 | 0 | 459 | 0 | 2026-03-08 | 2026-04-28 |
| `date_vaccination` | 1,354 | 0 | 0 | 0 | 0 | 5,000 | 0 | 2026-03-24 | 2026-04-28 |

### Pairwise date comparisons (`col_a` vs `col_b`)

| `col_a` | `col_b` | Both present | `a < b` | `a == b` | `a > b` | Median `(b - a)` days | Range `(b - a)` |
|---|---|---:|---:|---:|---:|---:|---|
| `date_first_contact` | `date_last_contact` | 5,895 | 5,873 | 22 | 0 | 6 | 0 to 17 |
| `date_first_contact` | `date_vaccination` | 1,354 | 477 | 39 | 838 | -4 | -33 to 33 |
| `date_last_contact` | `date_vaccination` | 1,257 | 264 | 27 | 966 | -10 | -34 to 29 |

### Candidate daily-count spikes (potential batch-entry heaping)

| Column | Date | Count | Local 7d median | Ratio | Excess rows |
|---|---|---:|---:|---:|---:|
| `date_first_contact` | 2026-03-30 | 69 | 44.0 | 1.57x | +25.0 |
| `date_first_contact` | 2026-04-20 | 445 | 307.0 | 1.45x | +138.0 |
| `date_vaccination` | 2026-03-29 | 64 | 41.5 | 1.54x | +22.5 |

### Candidate day-of-month heaping (1st / 15th preference)

| Column | Day of month | Count | Median day-of-month count | Ratio |
|---|---:|---:|---:|---:|
| `date_first_contact` | 15 | 361 | 185.0 | 1.95x |

## Sheet `vaccinations` (1,080 rows)

| Column | Excel date | ISO text | Non-ISO | Ambiguous | Unparseable | Blank | Placeholder | Min date | Max date |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `date` | 1,080 | 0 | 0 | 0 | 0 | 0 | 0 | 2026-03-24 | 2026-04-28 |

## Sheet `serosurvey` (542 rows)

| Column | Excel date | ISO text | Non-ISO | Ambiguous | Unparseable | Blank | Placeholder | Min date | Max date |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `date_sampled` | 542 | 0 | 0 | 0 | 0 | 0 | 0 | 2026-03-25 | 2026-04-28 |

### Candidate daily-count spikes (potential batch-entry heaping)

| Column | Date | Count | Local 7d median | Ratio | Excess rows |
|---|---|---:|---:|---:|---:|
| `date_sampled` | 2026-04-24 | 53 | 27.0 | 1.96x | +26.0 |
| `date_sampled` | 2026-04-28 | 93 | 52.0 | 1.79x | +41.0 |
| `date_sampled` | 2026-04-25 | 52 | 32.0 | 1.62x | +20.0 |
| `date_sampled` | 2026-04-26 | 60 | 37.0 | 1.62x | +23.0 |

## Sheet `alerts` (1,740 rows)

| Column | Excel date | ISO text | Non-ISO | Ambiguous | Unparseable | Blank | Placeholder | Min date | Max date |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `date` | 1,740 | 0 | 0 | 0 | 0 | 0 | 0 | 2026-03-02 | 2026-04-28 |

