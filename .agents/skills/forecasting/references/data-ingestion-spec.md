# Format-Agnostic Data Ingestion, Capability Profiling & Tier Selection (`forecasting`)

Implement this contract in the user's chosen language so `forecasting` accepts any tabular or container surveillance export and selects the simplest justified model tier without fabricating unobserved dimensions.

---

## 1. Supported Formats, Auto-Discovery & Three-Pass Role Matching

- **Tabular formats**: `.csv`, `.tsv`, `.txt`, `.csv.gz`/`.tsv.gz`/`.txt.gz`, `.parquet`/`.pq`, `.feather`/`.ipc`, `.json`, `.ndjson`/`.jsonl`, `.rds`, `.dta`, `.sav`/`.zsav`, `.sas7bdat`.
- **Container formats**: `.xlsx`/`.xls`/`.xlsm`, `.sqlite`/`.sqlite3`/`.db` (excluding `sqlite_%`), `.duckdb` (read-only), `.zip` (extract to temp dir, ignore `__MACOSX` and dotfiles), `.rdata`/`.rda`.
- **Override syntax**: `<filepath>` or `<filepath>::<table_or_sheet>`.
- **Auto-discovery priority**: first existing directory with `>= 1` candidate in order `processed`, `*/processed`, `data`, `data/processed`, `inputs` (depth 1), fallback `.` (depth 2). Ignore dotfiles and `(^|/)(\.git|\.agents|\.claude|Documentation|outputs|figures|runs|node_modules|forecast_|severity_)`. Sort paths alphabetically.
- **3-pass table matching** (Pass 1 explicit overrides -> Pass 2 lowercased name regex -> Pass 3 column-signature fallback on first 5 rows):
  - `linelist`: `(linelist|line[_-]?list|cases|case[_-]?list|patients|surveillance)` | (`date_onset` OR `onset_date`) AND (`case_type` OR `case_status` OR `outcome`)
  - `alerts`: `(alert|syndromic|signal)` | `date` AND (`alerts` OR `n_alerts`) AND (`validated` OR `investigated`)
  - `vaccinations`: `(vacc|immuniz|doses|campaign)` | `date` AND (`doses` OR `n_doses` OR `vaccinated`)
  - `contacts`: `(contact|tracing|pairs)` | (`from`+`to` OR `contact_name`+`named_by`) AND `was_case`
  - `serosurvey`: `(sero|antibody|serology)` | `date_sampled` AND (`result` OR `seropositive`)
  - `facilities`: `(facilit|hospital|clinic|beds|capacity)` | (`beds` OR `outbreak_beds` OR `capacity`) AND (`hospital` OR `facility`)
  - `population`: `(pop|demograph|census|denominat)` | `population` AND (`ward` OR `age_group`) AND NOT `date`
  - `mobility`: `(mobil|commut|od[_-]?matrix|travel|movement|flow)` | (`origin` AND `destination`) AND (`share_of_contacts` OR `weight` OR `flow` OR `trips`)
- **Hard stops**: Abort if neither `alerts` nor `linelist` exists, if `< 14` observed days exist (`Tn < 14`), or (in Tier 2) if `< 20` confirmed cases exist.

---

## 2. Normalization, Age-Group Parsing & Deduplication

1. **String & NA hygiene**: Trim whitespace; convert `{"", "NA", "NaN", "null", "NULL", "None"}` to missing.
2. **Column aliases**: `date_onset <- onset_date|symptom_onset_date|dt_onset`; `date_reporting <- report_date|reporting_date|dt_report`; `date_admission <- admission_date|hosp_date|dt_admission`; `date_outcome <- outcome_date|dt_outcome`; `date_test <- test_date|dt_test`; `date_vaccination <- vaccination_date|vacc_date|dt_vaccination`; `case_type <- case_status|classification`.
3. **Safe date & boolean parsing**: Native Date/POSIX -> `YYYY-MM-DD`; numeric `(20000, 80000)` -> Excel serial origin `1899-12-30`; strings -> ISO `YYYY-MM-DD`, fallback `%d/%m/%Y`, fallback `substr(1, 10)`. Booleans: numeric `x != 0`, strings `true/t/1/yes/y` vs `false/f/0/no/n`.
4. **Dynamic age-group parsing**: Sort `population$age_group` labels by leading integer; parse closed intervals `^[0-9]+\s*[-–]\s*[0-9]+$` (`lo <= age <= hi`) and open intervals `^[0-9]+\+$` (`age >= lo`). Never hardcode 4 fixed bins.
5. **Staged 7-key union-find deduplication** (Tier 2): Merge rows `(i, j)` iff they share `>= 6` mutually non-missing columns and `0` conflicting values, blocking on `(id)`, `(case_name, ward)`, and the 5 six-column subsets `(ward, case_type, age, sex, date_onset, date_reporting)`, `(ward, case_type, age, sex, date_onset, date_test)`, `(ward, case_type, age, date_reporting, date_test, date_outcome)`, `(ward, case_type, sex, date_onset, date_test, date_outcome)`, `(ward, case_type, age, sex, date_reporting, date_test)`. Keep singleton clusters untouched; collapse multi-row clusters via first non-missing value.

---

## 3. Capability Profiling, Tier Decision Tree & Horizon Regimes

### Capability Flags (`outputs/data_capabilities.csv`)
- `has_ll`, `has_al`, `has_pop`, `has_ct`, `has_sero`, `has_fac`, `has_mob`: table exists & `nrow > 0`.
- `has_vacc`: `vaccinations` non-empty, `doses` present, `sum(doses) > 0`.
- `has_age`: `linelist` has `age` (`>= 20` numeric non-missing) or `age_group` (`>= 2` unique) AND `population` has `>= 2` unique `age_group` labels. `n_age_groups = length(pop_age_labels)` if `has_age` else `1`.
- `has_hosp`: `linelist$hospital` has `>= 1` non-missing value; `has_out`: `linelist$outcome` has `>= 1` non-missing value.
- `n_regions`: unique non-missing `ward` count in priority order `population -> alerts -> linelist -> 1`.

### Top-Down Model Tier Decision Tree
1. Explicit user tier override (`tier0 | tier1a | tier1b | tier2`).
2. `scope == "aggregate"` -> **`Tier 0: Single-Region Renewal`**.
3. `n_regions > 1 && n_age_groups > 1 && has_al && has_ll && has_pop` -> **`Tier 2: Modular Spatial-Age SEIR(V) (W regions x A ages)`**.
4. `n_regions > 1 && has_al && has_pop` -> **`Tier 1A: Multi-Region Spatial-Only SEIR (W regions x 1 age)`**.
5. `n_age_groups > 1 && has_ll && has_pop` -> **`Tier 1B: Single-Region Age-Structured SEIR (1 region x A ages)`**.
6. Otherwise -> **`Tier 0: Single-Region Renewal`**.

### Horizon Regime Labeling (`forecast_regime`)
Default forecast horizon `28` days (valid `[7, 90]`):
- `date <= cutoff_date`: `"Observed"`
- `1 <= date - cutoff_date <= 14`: `"Operational Forecast (Days 1-14)"`
- `date - cutoff_date >= 15`: `"Conditional Scenario (Days 15+)"`
