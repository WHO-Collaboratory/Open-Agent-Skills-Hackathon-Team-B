# Verification Gates (`S1–S12`), Output Schemas & Plot Specifications (`severity-estimation`)

Implement a standalone verification script in the user's chosen language that validates all outputs against the 12 objective gates below, writes `<output_dir>/verification_summary.csv` (`id,criterion,status,detail`), and exits `0` iff `0 FAIL` (`SKIP` is non-failing). Read capability flags (`has_age`, `has_hospital`, `has_date_admission`, `has_vacc`, `has_case_type`; default `TRUE`) from `outputs/data_capabilities.csv`.

---

## 1. Exact 12 Pass/Fail Gates (`S1–S12`)

| Gate | Criterion | Exact PASS Condition | SKIP Condition |
|---|---|---|---|
| **S1** | Required artifacts present | All 11 CSVs exist & `size > 10 B`; `outputs/severity_handoff.json` exists & `size > 50 B`; `modeling_assumptions.md` exists & `size > 200 B`; 3 PNGs exist & `size > 1000 B`. | None |
| **S2** | Zero PII leakage | Zero CSV header hits in `{case_name, from, to, contact_name, named_by, id}` across all 11 CSVs; report must not match `\b(case_name|contact_name|named_by)\b`. When raw/processed input is available: sample up to 200 unique strings (`len >= 5`) from first 300 rows of `linelist$case_name`, `contacts$from`, `contacts$to` -> zero literal substring hits across CSVs, `modeling_assumptions.md`, and report. | None |
| **S3** | Severity pyramid ordering & CIs | Primary rows (`is_primary == TRUE`) in `severity_pyramid_summary.csv` include `IFR` & `CFR` (+ `IHR`, `CHR`, `HFR`, `Non-hosp CFR` if `has_hospital`); all applicable have `lo95_pct <= estimate_pct <= hi95_pct`; ordering satisfies `IFR <= CFR`, and (if `has_hospital`) `IHR <= CHR`, `HFR > CFR`, `CFR > Non-hosp CFR`. | None |
| **S4** | Naive downward bias & blanking audit | `>= 2` `CFR` rows match `BIASED NAIVE` (case-insensitive) and are strictly `< primary CFR`; `run_metadata.csv` has finite `p_blank_out_pct >= 0` and finite `merged_rows`. | None |
| **S5** | Cross-estimator convergence | `|primary_CFR - AJ_IPW_CFR| <= 1.0` pp (matching `Aalen-Johansen (IPW`); both `Weibull` and `Lognormal` CFR rows exist with finite `estimate_pct`. | None |
| **S6** | Clinical progression delays | Required intervals = 5 if `has_date_admission` else 2 (`Onset -> Death`, `Onset -> Recovery`); all present across 3 families (`nrow >= 3 * n_req_intervals`), all `mean_days` finite, and best-AIC `Onset -> Death` `mean_days >` best-AIC `Onset -> Recovery` `mean_days`. | None |
| **S7** | Age-specific severity & GAM convergence | `Standard*` rows cover `{0-4, 5-14, 15-64, 65+}`, `>= 5` `Fine*` rows, finite `cfr_04`, `cfr_15`, `cfr_65` with `cfr_65 > cfr_15`; `run_metadata.csv` has `gam_cfr_converged == TRUE` and (if `has_hospital`) `gam_chr_converged == TRUE`. | `!has_age` |
| **S8** | Death reconciliation | In `non_case_and_suspected_deaths_reconciliation.csv`: section `"Confirmed deaths by hospitalization status"` has exact `nrow == 2` (if `has_hospital`) or `1` (else) and `sum(deaths) == meta$deaths_confirmed`; if `has_case_type`, `"Confirmed case"` present in `"All deduplicated deaths by case_type"`. | None |
| **S9** | IFR/IHR sensitivity & clean VE boundary | `ifr_ihr_sensitivity.csv` has `>= 10` rows with finite `ifr_pct` (and finite `ihr_pct` if `has_hospital`); `severity_stratified_risk_factors.csv` includes `"Age group"` in `dimension` if `has_age` and contains **zero** rows matching `"TND"` (case-insensitive) in `dimension`. | None |
| **S10** | Visuals & report hygiene | All 3 PNGs `> 40,000 B`; report exists, zero `{{...}}` placeholders, `len > 500`. | None |
| **S11** | Naive-vs-calibrated benchmarks | `severity_benchmarks.csv` contains rows matching `"CFR vs Naive All-Confirmed"`, `"CFR vs Naive Resolved-Only"`, `"Onset->Death Delay vs Naive"`, `"Staged 7-Key Dedup"` (+ `"HFR vs Naive All-Admitted"` if `has_hospital`; + `"CHR vs Naive date_admission"` if `has_hospital && has_date_admission`), with `calibrated_est > naive_baseline` for CFR1, CFR2, Delay, HFR, CHR and `calibrated_est <= naive_baseline` for Dedup. | None |
| **S12** | Non-linear U-shaped age GAM skill | From `run_metadata.csv`: finite `delta_aic_cfr_gam_vs_linear < -2`, and (if `has_hospital`) finite `delta_aic_chr_gam_vs_linear < -10`. | `!has_age` |

---

## 2. Exact Output Schemas (`<output_dir>/outputs/`)

1. **`data_capabilities.csv`** (1 row): `n_regions, has_age, has_sex, has_health_zone, has_hospital, has_date_admission, has_vacc, has_alerts, has_contacts, has_serosurvey, has_facilities, has_case_type, model_tier_selected, parsimony_rationale`.
2. **`clinical_progression_delays.csv`** (3 families × intervals): `interval, family, n, mean_days, mean_lo95, mean_hi95, sd_days, median_days, q90_days, q95_days, aic, best_aic`.
3. **`severity_pyramid_summary.csv`**: `metric` (`IFR, IHR, CHR, CFR, HFR, Non-hosp CFR`), `method`, `is_primary`, `estimate_pct`, `lo95_pct`, `hi95_pct`, `numerator`, `denominator`, `notes`.
4. **`ifr_ihr_sensitivity.csv`** (`>= 10` rows): `ascertainment_scenario, rho_pct, death_capture_assumption, ifr_pct, ifr_lo95_pct, ifr_hi95_pct, ihr_pct, ihr_lo95_pct, ihr_hi95_pct`.
5. **`severity_by_age.csv`**: `age_scheme, age_group, n_confirmed_onset, hospitalized, deaths_obs, eff_denom_death, chr_pct, chr_lo95_pct, chr_hi95_pct, cfr_pct, cfr_lo95_pct, cfr_hi95_pct, hfr_pct, hfr_lo95_pct, hfr_hi95_pct, ihr_pct, ihr_lo95_pct, ihr_hi95_pct, ifr_pct, ifr_lo95_pct, ifr_hi95_pct`.
6. **`severity_stratified_risk_factors.csv`**: `dimension, level, n_confirmed_onset, chr_pct, cfr_pct, hfr_pct, adj_chr_or, adj_chr_lo95, adj_chr_hi95, adj_chr_p, adj_cfr_rr, adj_cfr_lo95, adj_cfr_hi95, adj_cfr_p, notes`.
7. **`non_case_and_suspected_deaths_reconciliation.csv`**: `section` (`"All deduplicated deaths by case_type"`, `"Confirmed deaths by hospitalization status"`, `"Confirmed deaths by health zone"`), `group, deaths, hospitalized_deaths, non_hospitalized_deaths, median_age, median_onset_to_report, median_onset_to_death, notes`.
8. **`severity_benchmarks.csv`**: `benchmark, unit, calibrated_est, naive_baseline, diff_cal_minus_naive, naive_rel_bias_pct, naive_outside_cal_ci, notes`.
9. **`modeling_choices.csv`** (`MC01–MC07`): `choice_id, category, decision, rationale, alternatives_considered, evidence_type, sensitivity_tested`.
10. **`modeling_assumptions.csv`** (unified 12-col schema, `S01–S12`) + `<output_dir>/modeling_assumptions.md`.
11. **`run_metadata.csv`** (1 row): `input_file, cutoff_date, raw_rows, exact_dedup_rows, merged_rows, dedup_rows, confirmed, suspected, not_a_case, deaths_confirmed, deaths_suspected, deaths_not_a_case, deaths_total_all, p_blank_out_pct, p_blank_dt_pct, cfr_primary_pct, cfr_aj_ipw_pct, cfr_estimator_spread_pp, chr_primary_pct, hfr_primary_pct, ifr_primary_pct, ihr_primary_pct, rho_source, rho_med_pct, sero_rg_applied, delta_aic_chr_gam_vs_linear, delta_aic_cfr_gam_vs_linear, gam_chr_converged, gam_cfr_converged, runtime_sec`.
12. **`severity_handoff.json`** (consumed by `forecasting`):
    ```json
    {
      "skill": "severity-estimation",
      "cutoff_date": "YYYY-MM-DD",
      "overall": {
        "cfr_pct": 0.0, "cfr_lo95_pct": 0.0, "cfr_hi95_pct": 0.0,
        "chr_pct": 0.0, "chr_lo95_pct": 0.0, "chr_hi95_pct": 0.0,
        "hfr_pct": 0.0, "ifr_pct": 0.0, "ihr_pct": 0.0
      },
      "by_age_standard": [{"age_group": "0-4", "chr": 0.0, "cfr": 0.0}],
      "delays_gamma": {
        "onset_to_admission": {"shape": 0.0, "rate": 0.0, "mean_days": 0.0, "sd_days": 0.0},
        "onset_to_death":     {"shape": 0.0, "rate": 0.0, "mean_days": 0.0, "sd_days": 0.0},
        "onset_to_recovery":  {"shape": 0.0, "rate": 0.0, "mean_days": 0.0, "sd_days": 0.0},
        "admission_to_death": {"shape": 0.0, "rate": 0.0, "mean_days": 0.0, "sd_days": 0.0},
        "admission_to_recovery": {"shape": 0.0, "rate": 0.0, "mean_days": 0.0, "sd_days": 0.0}
      }
    }
    ```
    Note: `by_age_standard` stores `chr` and `cfr` as **proportions in `[0, 1]`**; for Gamma fits parameterised as `(log shape, log scale)`, export `shape = exp(par[1])` and `rate = 1 / exp(par[2])` (or `null` when an interval is unavailable).
13. **`<output_dir>/verification_summary.csv`**: `id, criterion, status, detail`.

---

## 3. Plot Specifications (`<output_dir>/figures/`, 300 DPI PNG, each `> 40 KB`)

1. **`fig1_severity_methods_and_pyramid.png`** (`10.2 × 8.4 in`, 2×1): Panel A = horizontal forest plot of all CFR methods with dotted primary reference line; Panel B = dual-axis IPW Aalen–Johansen CIF curves (`days <= 25`, Death CIF + 95% ribbon on left axis, Recovery CIF scaled on right axis).
2. **`fig2_age_severity_curves.png`** (`10 × 8.0 in`, 2×1 if `has_age`, else single CFR summary bar chart): Panel A = continuous CHR spline + 95% ribbon + fine-band points/error bars; Panel B = continuous CFR spline + 95% ribbon + fine-band points/error bars.
3. **`fig3_clinical_delays_and_risk_factors.png`** (`11.2 × 9.2 in`, 2×2): Panel A (top-left) = Gamma PDF densities on `0.1..30` d for Onset→Recovery, Onset→Death (+ Onset→Admission); Panel B (top-right) = log10 forest plot of adjusted CHR ORs & CFR RRs; Panel C (bottom full-width) = continuous IFR & IHR curves across `rho = 15%..60%` with shaded `[rho_lo, rho_hi]`, dashed `rho_med`, and optional serosurvey ceiling line.
