# Column Naming Conventions and Ambiguity Rules

## 1. Normalisation convention: lowercase `snake_case`

Every `target_column` must follow strict lowercase `snake_case`:

- Regex: `^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$`
- Lowercase ASCII letters, digits, and single underscores only.
- Start with a letter (prefix leading digits only after confirming with the user, e.g. `2026_cases` -> `cases_2026`).
- Split `camelCase`, `PascalCase`, hyphens, spaces, dots, and slashes into underscore-separated words:
  - `FirstName` -> `first_name`
  - `Date-of-Birth` -> `date_of_birth`
  - `health zone` -> `health_zone`
  - `caseType` -> `case_type`
- Strip leading/trailing whitespace and punctuation; collapse consecutive underscores.
- No duplicate `target_column` names within the same dataset.

## 2. Common abbreviation expansions

These are **proposals**, not silent overrides. Always verify against any accompanying `data_dictionary.csv`, and if an abbreviation has more than one plausible meaning in context, **ask the user**.

| Source pattern | Common expansion | Possible ambiguity to check |
|---|---|---|
| `fname`, `f_name` | `first_name` | Could be `father_name`, `facility_name`, or `file_name` |
| `lname`, `l_name`, `sname` | `last_name` / `surname` | `sname` could be `site_name`, `school_name`, or `surname` |
| `dname`, `dist` | `district_name` / `district` | `dname` could be `department_name`, `doctor_name`, `disease_name` |
| `dob` | `date_of_birth` | Usually unambiguous in person-level tables |
| `dod` | `date_of_death` | Could be `date_of_discharge` |
| `adm_dt`, `dt_adm` | `date_admission` | Align date prefix/suffix style (`date_*` vs `*_date`) across the pipeline |
| `ons_dt`, `dt_onset` | `date_onset` | Align with sibling datasets |
| `rep_dt`, `dt_rep` | `date_reporting` | Could be `date_report_received` vs `date_reported` |
| `vax`, `vacc`, `vac_stat` | `vaccination_status` | Could be boolean vs categorical status |
| `hosp`, `fac`, `hf` | `hospital` / `facility` / `health_facility` | Check whether name or code |
| `hz`, `hzone` | `health_zone` | Check local administrative hierarchy terminology |
| `lat`, `lon`, `lng`, `long` | `latitude`, `longitude` | Usually unambiguous for coordinate pairs |
| `pop` | `population` | Usually unambiguous in demographic tables |
| `num`, `cnt`, `n` | (ambiguous) | Always ask what is being counted |

## 3. Mandatory ambiguity triggers (ALWAYS ask the user)

Never silently guess when **any** of the following occurs. Stop, present the options clearly, and wait for the user's decision:

1. **Multi-meaning or opaque abbreviations:** Short codes or abbreviations not defined in a data dictionary (e.g. `fname`, `dname`, `cat`, `grp`, `src`, `dest`, `val`, `flag`, `code`, `x1`).
2. **Overly generic column names:** Names like `id`, `date`, `name`, `type`, `status`, `result`, `from`, `to`, `value`, `count`, or a column sharing the exact same name as the table (e.g. `alerts` in `alerts.csv`, `population` in `population.csv`). Ask whether to keep the short name (`id`, `date`, `from`, `to`) or make it explicit (`alert_id`, `date_vaccination`, `naming_case_name`, `contact_name`).
3. **Context-dependent or misleading semantics:** When the same column name means something different across tables — for example, `ward` meaning *ward of residence of the case* in `linelist.csv` vs *ward of residence of the naming case (not the contact)* in `contacts.csv` and `serosurvey.csv`, or `age`/`sex` in `serosurvey.csv` vs `contact_age`/`contact_sex` in `contacts.csv`. Ask whether to keep consistent column names or disambiguate them (e.g. `naming_case_ward`).
4. **Naming style alignment across tables:** When one dataset uses `date_onset` (`date_<event>`) and another uses `onset_date` (`<event>_date`), or `case_name` vs `from` vs `named_by` for the same entity. Ask whether to harmonise names across datasets or preserve each sheet's terminology.
5. **Post-normalisation collisions:** Two source columns normalise to the same `target_column` (e.g. `Ward` and `ward`, or `Date` and `date_`).
6. **Non-data / metadata / reference sheets:** When an extract contains sheets such as `data_dictionary.csv`, `readme.csv`, or reference tables (`facilities.csv`, `population.csv`, `mobility.csv`), ask whether metadata sheets should be skipped or mapped, and confirm `dataset_role` (`transactional` vs `reference` vs `metadata`).
7. **Multiple extract subfolders or existing config drift:**
   - If `outputs/02_extract/` has multiple dated folders, ask which extract to map.
   - If a config already exists in `outputs/03_mapping/` and the new CSV has added, removed, or renamed columns, show the diff and ask how to update the config before overwriting.
8. **Unclear file format or folder layout:** Default to JSON in `outputs/03_mapping/<dataset_name>.json`. If the user asks for YAML without `PyYAML` installed, or if multiple workbooks contain sheets with the same name (e.g. two workbooks both have `linelist.csv`), ask how to namespace the files.
9. **Uncertain PII status:** If a column might contain personal data (e.g. free-text notes, partial identifiers, phone numbers, addresses), ask the user to confirm `contains_pii`.

## 4. How to ask the user

Batch related ambiguities together instead of asking one micro-question per turn:

- Group questions by dataset (plus a "Cross-dataset conventions" section if applicable).
- For every ambiguity, provide:
  1. **Dataset & source column** (plus its `data_dictionary` description if available — never quote PII cell values).
  2. **Why it is ambiguous**.
  3. **Concrete numbered options**, marking one `(Recommended)` when a sensible default exists.
- Wait for the user's answers before finalising `status: "confirmed"` in the config files.
- Record every decision in the config's `decisions` list (and in `Documentation/Project/Decision-Log.md` if the project keeps a decision log and the user agrees).
