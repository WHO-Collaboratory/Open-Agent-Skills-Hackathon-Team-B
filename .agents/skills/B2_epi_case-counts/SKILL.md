---
name: B2_epi_case-counts
description: >-
  Schema-agnostic calculation of suspected, confirmed, and ruled-out case
  counts, the proportion of tested alerts/cases confirmed (positivity overall,
  by area, and by onset week), surveillance alert funnel metrics, and raw death
  counts by classification. Writes aggregate CSVs and a concise report. Use when
  asked for case counts, suspected versus confirmed, test confirmation
  proportion, or alert-funnel reconciliation.
---

# Case Counts & Surveillance Funnel

Single canonical Domain 2 skill for case classification counts, tested confirmation proportion (positivity by area and onset week), surveillance alert-funnel reconciliation, and raw death counts by classification. This establishes the shared descriptive denominator for later Domain 2 analyses. Case fatality ratio estimation belongs to `B2_epi_cfr_skill` (and full severity pyramid / IFR to Domain 3 `severity-estimation`).

## Inputs

- **Case dataset (schema-agnostic):** Line list in `.csv`, `.tsv`, `.xlsx`, `.parquet`, `.duckdb`, `.sqlite`, or `.rds`.
  - **Pipeline / orchestrated mode:** Read Domain 1's deduplicated, PII-pseudonymised export (`outputs/12_export/`) or the deduplicated case source + `schema_mapping.json` prepared by `B2_epi_descriptive-epi`. **Do not re-deduplicate** already-deduplicated inputs—log the upstream source and counts.
  - **Standalone mode:** Read the cleaned/processed dataset (never raw uncleaned exports unless cleaning is explicitly requested) and run a single auditable 3-stage deduplication in memory (exact rows → duplicate non-null `record_id` keeping most complete → null-ID near-duplicates), logging raw vs. unique counts.
- **Mapped columns** (from `schema_mapping.json` or auto-discovered): `case_status` (confirmed, probable/suspected, excluded/non-case), `outcome`, `onset_date`, `test_date` (or `lab_result`), `geo_parent`, `geo_unit`.
- **Optional surveillance funnel table** (`alerts` / `surveillance_funnel`): `date`, `geo_parent`, `geo_unit`, `alerts_count`, `investigated_count`, `validated_count`.
- **Parameters:** Extract / cutoff date ($T_{\text{cutoff}}$ from metadata or max event date), `--output-dir` / pipeline `write_to` (overriding default), and small-cell flag threshold (default `< 5` cases or `< 30` tested).
- **Privacy rule:** Never copy personal names or raw record IDs into any output file.

## Tools and resources

- **R** (`dplyr`, `readr`, `readxl`, `duckdb`) or **Python** (`pandas`, `duckdb`, `scipy.stats`, `openpyxl`). Counts and proportions are arithmetic—do not fit a regression or transmission model.

## Instructions

1. **Resolve schema and deduplication basis**
   - Load `schema_mapping.json` (and `dedup_summary.csv`) from `B2_epi_descriptive-epi` when present, or discover columns and bucket unique `case_status` values into **Confirmed**, **Probable / Suspected**, and **Excluded / Non-case** in standalone mode.
   - State explicitly what each classification means in the dataset (e.g., Confirmed = tested positive, Not a case = tested negative / ruled out, Suspected = awaiting test / clinically compatible).
   - If running standalone on an undeduplicated file, deduplicate once in memory and report both raw row counts and deduplicated unique-person counts; if reading an already-deduplicated upstream source, report its counts directly without re-deduplicating.

2. **Compute overall and stratified case counts & tested confirmation proportion**
   - Count unique persons by classification (`confirmed`, `suspected`, `not_a_case`, plus any unexpected/missing classification named and counted separately).
   - Among records with a test result (`test_date` non-null or valid lab result; i.e., `confirmed + not_a_case`), compute:
     $$\text{proportion\_confirmed} = \frac{\text{confirmed}}{\text{confirmed} + \text{not\_a\_case}}$$
     with a **Wilson score 95% confidence interval** (standard across Domain 2; report exact Clopper-Pearson as an optional sensitivity check when `confirmed == 0`).
   - Keep untested `Suspected` cases **out** of the tested denominator and report their count alongside it.
   - Repeat counts and confirmation proportion across:
     - `overall`
     - each `geo_parent` and `geo_unit` (with an explicit `Unknown` row for missing geography)
     - each ISO week of `onset_date` (with an explicit `missing_onset` row for missing onset dates)
   - Flag strata with `< 5` confirmed cases or `< 30` tested records (`small_cell_flag`).

3. **Reconcile surveillance alert funnel (if `alerts` / `surveillance_funnel` table exists)**
   - Compute overall and area-level (`geo_parent`, `geo_unit`) totals of `alerts`, `investigated`, and `validated`, plus `investigation_rate = investigated / alerts` and `validation_rate = validated / investigated` with Wilson 95% CIs.
   - Compare total validated alerts against the line-list count and explain why they need not match exactly (e.g., alerts are aggregated by alert date while the line list tracks investigated individuals and deduplicates repeat entries).
   - Save area-level funnel metrics to `alerts_summary.csv` so `b2-attack-rate` can reuse them directly without recomputing surveillance completeness.

4. **Count raw deaths by classification (no CFR)**
   - Count `confirmed_deaths`, `suspected_deaths`, and `not_a_case_deaths` (where `outcome` indicates death). Do **not** estimate a case fatality ratio here—delegate descriptive CFR to `B2_epi_cfr_skill` and IFR/full severity modeling to Domain 3 (`severity-estimation`).

## Outputs

Honor any caller-supplied `--output-dir` / pipeline `write_to` path. Default standalone output folder: `outputs/20_descriptive/B2_epi_case-counts/`.
- `case_counts.csv` with columns:
  `stratum_type`, `stratum`, `confirmed`, `suspected`, `not_a_case`, `other_or_missing`, `tested`, `proportion_confirmed`, `proportion_low`, `proportion_high`, `confirmed_deaths`, `suspected_deaths`, `not_a_case_deaths`, `small_cell_flag`.
  Proportions are decimals in `[0, 1]` (not percentages); use blank cells (not `"NA"`) when undefined.
- `alerts_summary.csv` *(if surveillance funnel / alerts table is present)* with overall, `geo_parent`, and `geo_unit` totals, `investigation_rate`, `validation_rate`, and Wilson 95% CIs.
- `case_counts.md` with case definitions, deduplication basis, overall and key stratified counts, alerts reconciliation, small-cell caveats, and assumptions register.

## Success criteria

- Within each `stratum_type`, `confirmed + suspected + not_a_case + other_or_missing` sums exactly to the deduplicated line-list total (including explicit `Unknown` / `missing_onset` rows).
- `proportion_confirmed` uses only tested records (excluding untested suspected cases), and `0 <= proportion_low <= proportion_confirmed <= proportion_high <= 1`.
- Small cells (`< 5` cases or `< 30` tested) are flagged; zero PII or raw record IDs appear in any output file.
- If `alerts` exists, `alerts_summary.csv` is written and reconciled with the line list.

## Limitations and human review

- Confirmation proportion among tested alerts reflects both transmission intensity and testing/triage criteria; it is not a population attack rate (`b2-attack-rate`) or a lab turnaround measure (`b2-time-to-clinical-presentation`).
- A human reviewer should verify that `not_a_case` / ruled-out records are excluded from all downstream disease numerators and review any unexpected classification labels.

## Assumptions Checklist
Record all case-count assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `case_counts.md` and verify:
- [ ] **Case-status & test mapping (`origin: Data-dictated`)**: `Confirmed` = test positive, `Not a case` = test negative, `Suspected` = awaiting test, and `test_date`/lab result accurately flags tested records (`handling: Sensitivity`).
- [ ] **Pending-test denominator bias (`origin: Data-dictated`)**: Excluding pending suspected cases from the tested confirmation denominator assumes pending specimens have similar positivity (`handling: Sensitivity`).
- [ ] **Alerts vs. line-list alignment (`origin: Data-dictated`)**: Alerts table counts by alert date while line list counts deduplicated individuals; differences are explained rather than forced to match (`handling: Limitation`).
- [ ] **Deduplication basis (`origin: Data-dictated`)**: Counts reflect deduplicated unique individuals (reusing upstream deduplication when orchestrated) rather than raw rows (`handling: Sensitivity`).
