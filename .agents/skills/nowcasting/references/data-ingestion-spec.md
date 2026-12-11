# Format-Agnostic Data Ingestion & Deduplication Specification (`nowcasting`)

Implement this contract in the user's chosen language so `nowcasting` accepts any tabular or container surveillance export without hardcoding filenames, formats, or column spellings.

---

## 1. Supported Formats & Auto-Discovery

- **Tabular formats**: `.csv`, `.tsv`, `.txt`, `.csv.gz`/`.tsv.gz`/`.txt.gz`, `.parquet`/`.pq`, `.feather`/`.ipc`, `.json`, `.ndjson`/`.jsonl`, `.rds`, `.dta`, `.sav`/`.zsav`, `.sas7bdat`.
- **Container formats** (enumerate all inner tables/sheets): `.xlsx`/`.xls`/`.xlsm`, `.sqlite`/`.sqlite3`/`.db` (`SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%'`), `.duckdb` (read-only), `.zip` (extract to temp dir and recurse, ignoring `__MACOSX` and dotfiles), `.rdata`/`.rda` (all data frames in isolated env).
- **Explicit table override syntax**: `<filepath>` or `<filepath>::<table_or_sheet>`.
- **Auto-discovery priority** (when input path is omitted):
  1. First existing directory containing >= 1 supported candidate in order: `processed`, `*/processed`, `data`, `data/processed`, `inputs` (max depth 1).
  2. Fallback: project root `.` (max depth 2). Fail loudly if none found.
- **Ignored directories/files**: dotfiles and paths matching `(^|/)(\.git|\.agents|\.claude|Documentation|outputs|figures|runs|node_modules|forecast_|severity_)`. Sort discovered paths alphabetically.
- **Single-file input rule**: If a single tabular file is passed, enumerate it plus sibling tabular files in the same directory (depth 0, deduplicated by normalized path). If a container is passed, enumerate only tables inside that container.
- **Parquet/Feather fallback**: Use native language reader (`arrow`/`pyarrow`/`polars`/`duckdb`/`Arrow.jl`); fail loudly with an actionable install hint if unavailable (never install without user consent).

---

## 2. Three-Pass Table Role Matching

Required role for `nowcasting`: `linelist` (must contain `date_onset` and `date_reporting`; abort if `< 30` confirmed cases). Optional role: `alerts`.

1. **Pass 1 (Explicit overrides)**: Bind any user-supplied per-table paths (`linelist`, `alerts`), verifying files exist.
2. **Pass 2 (Name matching)**: Lowercase sheet/table name (or filename stem stripping `\.(csv|tsv|txt)(\.gz)?$|\.[^.]+$`) and match PCRE regexes in priority order:
   - `linelist`: `(linelist|line[_-]?list|cases|case[_-]?list|patients|surveillance)`
   - `alerts`: `(alert|syndromic|signal)`
3. **Pass 3 (Column-signature fallback)**: For remaining unmatched roles, peek at the first 5 rows, lowercase headers, and match:
   - `linelist`: (`date_onset` OR `onset_date`) AND (`case_type` OR `case_status` OR `outcome`)
   - `alerts`: `date` AND (`alerts` OR `n_alerts`) AND (`validated` OR `investigated`)

**Privacy invariant**: Discovery logs print only `(role, source_label, extension, nrow, ncol)` — never cell values or personal identifiers.

---

## 3. Cross-Format Normalization Hygiene

Apply to every loaded table before any analysis:
1. **Whitespace & missing-string hygiene**: Convert categorical/factor columns to strings, trim leading/trailing whitespace, and convert `{"", "NA", "NaN", "null", "NULL", "None"}` to true missing (`NA`/`null`/`NaN`).
2. **Canonical column alias mapping** (applied when canonical name is absent; first match wins):
   - `date_onset` <- `onset_date`, `symptom_onset_date`, `dt_onset`
   - `date_reporting` <- `report_date`, `reporting_date`, `dt_report`
   - `date_admission` <- `admission_date`, `hosp_date`, `dt_admission`
   - `date_outcome` <- `outcome_date`, `dt_outcome`
   - `date_test` <- `test_date`, `dt_test`
   - `date_vaccination` <- `vaccination_date`, `vacc_date`, `dt_vaccination`
   - `case_type` <- `case_status`, `classification`
3. **Safe date parsing** (all `^date_` columns plus `date` and `date_sampled`):
   - Native date/timestamp -> calendar date `YYYY-MM-DD`.
   - Numeric in `(20000, 80000)` -> Excel serial date with origin `1899-12-30`.
   - String -> try ISO `YYYY-MM-DD`, fallback `%d/%m/%Y`, fallback first 10 chars `substr(x, 1, 10)` as ISO date.
4. **Cutoff censoring**: Filter `linelist` to `is_na(date_reporting) | date_reporting <= T_cutoff` (where default `T_cutoff = max(date_reporting)`).

---

## 4. Staged 7-Key Union-Find Deduplication (Nowcasting Variant)

Runs whenever `id` or `case_name` is present in `linelist` and `n_raw > 1`:
1. Initialize path-compressed union-find over rows `1..n_raw`.
2. For each of the 7 keysets below (intersected with present columns; skip if `< 2` columns remain unless the single column is `id`), group rows sharing identical non-missing, non-empty composite keys and union all rows in each group:
   1. `(id)`
   2. `(case_name, date_onset, ward)`
   3. `(case_name, date_reporting, ward)`
   4. `(case_name, age, sex, ward)`
   5. `(case_name, date_onset, age)`
   6. `(case_name, date_reporting, age)`
   7. `(case_name, sex, date_onset)`
3. Split singletons (`cluster_size == 1`, kept untouched for speed) from multi-row clusters (`cluster_size > 1`), collapsing multi-row clusters column-wise via **first non-missing (and non-empty string) value**. Record `raw_rows`, `dedup_rows`, and `merged_rows = raw_rows - dedup_rows`.

---

## 5. Capability Profiling & Case Filtering

- **Case classification** (when `case_type` has non-missing values): case-insensitive regex `^Confirmed`, `^Suspected`, `^Not a case`. If `case_type` is absent, treat all rows as confirmed.
- **Spatial capability**: `region_col = "health_zone"` if `>= 2` unique non-missing values, else `"ward"` if `>= 2`, else `"none"` (`n_regions = 1`).
- **Age capability**: `has_age = TRUE` iff `age` exists with `>= 20` non-missing values.
- **Date blanking audit** (on confirmed cases):
  - `p_blank_onset = mean(is_na(date_onset))`
  - `p_blank_rep = mean(is_na(date_reporting))`
  - `p_both_dates = mean(!is_na(date_onset) & !is_na(date_reporting))`
  - `f_blank_base = 1 / max(0.5, p_both_dates)` (capped at `2.0x`)
  - `has_blanking = (p_blank_onset > 0.005 || p_blank_rep > 0.005)`
- **Model tier selection**:
  - `n_regions > 1`: `"Tier 2: Multi-Method Reporting-Triangle Nowcast (NB-GAM + Chain-Ladder + <n> regions)"`
  - `n_regions == 1`: `"Tier 1: Aggregate Multi-Method Reporting-Triangle Nowcast (NB-GAM + Chain-Ladder)"`
