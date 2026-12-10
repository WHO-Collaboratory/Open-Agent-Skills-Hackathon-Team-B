# Dimensions of what can be wrong with outbreak data

Twelve dimensions. Each is a question to ask of the data before anything is
changed. Every column, or every sheet for the sheet-level dimensions, is
checked on every dimension that applies to it, or marked not applicable with
a reason. The codes (D01 to D12) and the column kinds are used in
`dq_checks.json` and checked by `scripts/check_dq.py`.

## Column kinds

Give every column in the data dictionary one kind.

| Kind | What it holds | Examples |
|---|---|---|
| `id` | an identifier of a record or person | alert id, participant id |
| `name` | a person's name | case name, contact name |
| `category` | one of a fixed set of labels | sex, case classification, outcome, ward |
| `number` | a measured or counted quantity per record | age, beds |
| `count` | an aggregate count in a summary table | alerts, doses, population |
| `share` | a proportion or share between 0 and 1 | share of contacts |
| `date` | a calendar date | onset, reporting, test, vaccination |
| `flag` | yes/no | was_case |
| `coordinate` | longitude or latitude | facility location |
| `text` | free text | descriptions, comments |

## Column-level dimensions

Check these for every column of the kinds listed.

### D02 Representation
*Is the same value always written the same way?*
- Spelling, case and spacing variants of one label ("Male", "male ", "M", "m.").
- Translations or synonyms of one label ("Feminin", "Woman").
- Units or words inside a number ("10 ans", "12 yrs", "4y").
- Several formats in one column: ids with prefixes, decimals, padding zeros;
  dates as text in one row and as date cells in another.
- Leading or trailing spaces.

- Typing errors in names and ids: a letter replaced or two characters
  swapped. Look for them where the right value is visible: between copies of
  the same record (`dq_dup_disagree`) and against another sheet that lists
  the same people (`dq_near_miss`, D08). **Required** for every `id` and
  `name` column, or not applicable with a reason.

Kinds: id, name, category, number, count, date, coordinate.
Helpers: `dq_variants`, `dq_formats`, `dq_whitespace`, `dq_not_numeric`, `dq_bad_date`, `dq_dup_disagree`.

### D03 Validity
*Is each value allowed?*
- A label outside the allowed set (after spelling is accounted for, a ward
  that does not exist is still invalid).
- A number outside its possible range (negative age, age above 110,
  share above 1, negative count).
- A date that cannot exist or lies outside the study period or after the
  data extract.

Kinds: category, number, count, share, date, flag, coordinate.
Helpers: `dq_not_in`, `dq_range`, `dq_date_range`.

### D04 Completeness
*Is the value there?*
- Blank cells, cells with only spaces, placeholder values ("NA", "unknown",
  "-", "999").
- Report blanks per column, whether or not they are expected.

Kinds: all.
Helpers: `dq_missing`.

### D09 Plausibility
*Is the value possible but unlikely?*
- Extreme values (an age of 90 in a child cohort, 40 days from onset to
  report).
- Heaping on round numbers (ages ending in 0 or 5).
- Sudden jumps in a count from one day to the next.
- **Heaping on one date**: far more records on one day than on the days
  around it, from batch entry or a default date filled in for many records
  (`dq_spike`; for a summary table, weight by its count column). **Required**
  for every `date` column, or not applicable with a reason.

Kinds: number, count, share, date (as delays between two dates).
Helpers: `dq_outlier`, `dq_range` with a plausible rather than possible range, `dq_spike`.

### D12 Personal data
*Does the column identify a person?*
- Names, ids that link to a person, exact dates of birth, addresses.
- Report which columns identify people. Never copy their values into any
  output.

Kinds: id, name (and any other column that identifies a person).
Helpers: `dq_identifying`.

## Sheet-level dimensions

Check these once per sheet (D11 once per workbook).

### D01 Structure
*Does the sheet look as the data dictionary says?*
- Missing or extra sheets and columns, renamed columns, header rows that are
  not on the first line, merged cells, totals rows inside the data.
- Column stored with the wrong type (dates as text, numbers as text).

Helpers: `dq_structure`.

### D05 Dependent completeness
*When one field is filled in, is the field that must go with it filled in too?*
- An outcome without an outcome date, a hospital without an admission date,
  a vaccination date for someone recorded as unvaccinated, a test date for a
  record still classed as untested.

Helpers: `dq_requires`.

### D06 Uniqueness
*Is each record in the data once?*
- Exact duplicate rows.
- Near duplicates: the same person entered twice, with a misspelt name, a
  missing id, or blanks in different cells. Search in stages
  (`dq_near_dup`): first rows sharing an id, then a name and place, then
  place and date, then combinations of several fields, so that a copy whose
  id or name is blank or misspelt is still found. Compare values after
  removing differences of writing (case, spacing, synonyms, units). **Required**
  for every sheet that holds people, or not applicable with a reason.
- One id shared by different people.

Helpers: `dq_dup_exact`, `dq_dup_key`, `dq_near_dup`.

### D07 Within-record consistency
*Do the fields of one record agree with each other?*
- Dates out of their natural order: report before onset, test before
  report, outcome before onset, last contact before first contact.
- Classification that disagrees with other fields (a confirmed case with no
  test date; a death with outcome "recovered").
- A place that disagrees with its parent (a ward in the wrong health zone).

Helpers: `dq_date_order`, `dq_requires`, `dq_lookup` on a pair of columns.

### D08 Cross-sheet consistency
*Do sheets that describe the same things agree?*
- Names, wards or hospitals in one sheet that cannot be found in the sheet
  or file that lists them (contacts naming cases not in the line list,
  hospitals not in the facility list, wards not in the map).
- Totals that should match (alerts validated against line-list records,
  doses given against people recorded as vaccinated, population by ward
  against the map file).

- Names on one sheet that are one letter away from a name on the sheet that
  should list them (`dq_near_miss`, compared within the same ward where both
  sheets have one).

Helpers: `dq_lookup`, `dq_total`, `dq_near_miss`.

### D10 Timeliness and truncation
*Does the data cover the period it claims to, and how late does it arrive?*
- Records dated after the extract.
- The last days of a series under-counted because reports are still coming in.
- Long or changing delays between event and report.

Helpers: `dq_date_range`, `dq_delay` (summary of a delay between two dates).

### D11 Agreement with the briefing
*Does the data match what the briefing says about it?* (once per workbook)
- Record counts, case counts by classification, deaths, population, number
  of areas, earliest date: compare each figure the briefing gives with the
  data as it is now, before cleaning, and say how far apart they are.

Helpers: `dq_total`.
