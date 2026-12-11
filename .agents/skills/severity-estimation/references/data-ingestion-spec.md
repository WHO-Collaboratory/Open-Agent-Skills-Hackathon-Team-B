# Format-Agnostic Data Ingestion & Deduplication Specification (`severity-estimation`)

Implement this contract in the user's chosen language so `severity-estimation` ingests any tabular or container surveillance export without hardcoding filenames, formats, or column spellings.

---

## 1. Supported Formats & Auto-Discovery

- **Tabular formats**: `.csv`, `.tsv`, `.txt`, `.csv.gz`/`.tsv.gz`/`.txt.gz`, `.parquet`/`.pq`, `.feather`/`.ipc`, `.json`, `.ndjson`/`.jsonl`, `.rds`, `.dta`, `.sav`/`.zsav`, `.sas7bdat`.
- **Container formats**: `.xlsx`/`.xls`/`.xlsm`, `.sqlite`/`.sqlite3`/`.db` (tables & views excluding `sqlite_%`), `.duckdb` (read-only), `.zip` (extract to temp dir and recurse, ignoring `__MACOSX` and dotfiles), `.rdata`/`.rda`.
- **Override syntax**: `<filepath>` or `<filepath>::<table_or_sheet>`.
- **Auto-discovery priority** (when input path is omitted): first existing directory with `>= 1` candidate in order `processed`, `*/processed`, `data`, `data/processed`, `inputs` (depth 1), fallback `.` (depth 2). Ignore dotfiles and `(^|/)(\.git|\.agents|\.claude|Documentation|outputs|figures|runs|node_modules|forecast_|severity_)`. Sort paths alphabetically.
- **Single-file input rule**: Tabular file -> enumerate it plus sibling files at depth 0; container file -> enumerate only tables inside that container.

---

## 2. Three-Pass Table Role Matching

Required role: `linelist` (abort if `< 20` confirmed deaths). Optional roles: `alerts`, `contacts`, `serosurvey`, `population`, `facilities`.

1. **Pass 1**: Explicit per-table overrides.
2. **Pass 2 (Name regexes on lowercased table/sheet name or file stem)**:
   - `linelist`: `(linelist|line[_-]?list|cases|case[_-]?list|patients|surveillance)`
   - `alerts`: `(alert|syndromic|signal)`
   - `contacts`: `(contact|tracing|pairs)`
   - `serosurvey`: `(sero|antibody|serology)`
   - `facilities`: `(facilit|hospital|clinic|beds|capacity)`
   - `population`: `(pop|demograph|census|denominat)`
3. **Pass 3 (Column-signature fallback on first 5 rows)**:
   - `linelist`: (`date_onset` OR `onset_date`) AND (`case_type` OR `case_status` OR `outcome`)
   - `alerts`: `date` AND (`alerts` OR `n_alerts`) AND (`validated` OR `investigated`)
   - `contacts`: (`from`+`to` OR `contact_name`+`named_by`) AND `was_case`
   - `serosurvey`: `date_sampled` AND (`result` OR `seropositive`)
   - `facilities`: (`beds` OR `outbreak_beds` OR `capacity`) AND (`hospital` OR `facility`)
   - `population`: `population` AND (`ward` OR `age_group`) AND NOT `date`

**Privacy invariant**: Log only `(role, source_label, extension, nrow, ncol)` — never cell values or names.

---

## 3. Cross-Format Normalization & Cutoff Detection

1. **String & NA hygiene**: Trim whitespace; map `{"", "NA", "NaN", "null", "NULL", "None"}` to missing before any `!is_na(hospital)` or deduplication check.
2. **Column alias map**: `date_onset <- onset_date|symptom_onset_date|dt_onset`; `date_reporting <- report_date|reporting_date|dt_report`; `date_admission <- admission_date|hosp_date|dt_admission`; `date_outcome <- outcome_date|dt_outcome`; `date_test <- test_date|dt_test`; `date_vaccination <- vaccination_date|vacc_date|dt_vaccination`; `case_type <- case_status|classification`.
3. **Date parsing**: Native Date/POSIX -> `YYYY-MM-DD`; numeric in `(20000, 80000)` -> Excel serial origin `1899-12-30`; string -> ISO `YYYY-MM-DD`, fallback `%d/%m/%Y`, fallback `substr(1, 10)`.
4. **Boolean & category normalization**:
   - `contacts$was_case`: numeric `x != 0`; string `{"true","t","1","yes","y"}` -> `TRUE`, `{"false","f","0","no","n"}` -> `FALSE`.
   - `case_type`: if absent/all-missing, set `"Confirmed case"` (`has_case_type = FALSE`); else regex `^confirm` -> `"Confirmed case"`, `^suspect|^probab` -> `"Suspected case"`, `^not|negat|ruled` -> `"Not a case"`.
   - `sex`: `{"f","female"}` -> `"f"`, `{"m","male"}` -> `"m"`, else missing.
5. **Cutoff priority**: user-supplied `cutoff` -> `max(alerts$date)` -> `max(date_reporting, date_outcome, date_onset)`.
6. **Referral hospital & alert rate**: First row of `facilities` with `tolower(type) == "referral"` sets `ref_hosp_name` and `ref_ward_name`. `city_inv_rate = sum(alerts$investigated) / sum(alerts$alerts)` if available and `denom > 0`, else fallback `0.90`.

---

## 4. Capability Profiling & Staged 7-Key Deduplication

### Capability Thresholds
- `has_age`: `age` has `>= 20` numeric non-missing values.
- `has_sex`, `has_health_zone`, `has_ward`: `>= 2` unique non-missing values.
- `has_hospital`, `has_date_admission`: `>= 10` non-missing values.
- `has_vacc`: `vaccination_status` & `date_vaccination` present, `>= 1` non-missing `date_vaccination`, `has_hospital`, `has_case_type`, and `>= 20` `"Not a case"` rows.
- `n_regions`: unique `ward` if `has_ward`, else unique `health_zone` if `has_health_zone`, else `1`.
- `model_tier_selected`: `"Full Clinical Severity Suite"` (`has_age && has_hospital && has_vacc`), `"Core CFR + Hospitalization Severity"` (`has_hospital`), else `"Minimal CFR-Only Severity"`.

### Staged 7-Key Union-Find Deduplication (With Compatibility Guard)
Record `n_exact_dedup = nrow(unique(ll_raw))` (when `id` or `case_name` exists, else `n_raw`). Merge rows `(i, j)` **only** when they share **`>= 6` mutually non-missing columns** AND have **0 conflicting values** across all mutually non-missing columns, blocking on these 7 complete-case keysets:
1. `(id)`
2. `(case_name, ward)`
3. `(ward, case_type, age, sex, date_onset, date_reporting)`
4. `(ward, case_type, age, sex, date_onset, date_test)`
5. `(ward, case_type, age, date_reporting, date_test, date_outcome)`
6. `(ward, case_type, sex, date_onset, date_test, date_outcome)`
7. `(ward, case_type, age, sex, date_reporting, date_test)`

Leave singleton clusters untouched; collapse multi-row clusters column-wise via first non-missing value.

### Standard & Fine Age Bands
- **Standard (4 census groups)**: `0-4` (`[0, 4]`), `5-14` (`[5, 14]`), `15-64` (`[15, 64]`), `65+` (`>= 65`), plus `Unknown`.
- **Fine (9 bands)**: `1-2`, `3-4`, `5-9`, `10-14`, `15-29`, `30-49`, `50-64`, `65-74`, `75+` (breaks `(0, 2, 4, 9, 14, 29, 49, 64, 74, 100]` — note age `< 1` / infants if present should be included in `0-2` or documented explicitly).
