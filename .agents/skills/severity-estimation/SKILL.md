---
name: severity-estimation
description: >-
  Single source of truth for clinical severity estimation from processed outbreak
  surveillance data in any tabular or container format (CSV, TSV, Parquet, Feather, JSON,
  Excel, SQLite, DuckDB, RDS, Stata/SPSS, ZIP, or mixed-format folders). Estimates the full
  severity pyramid (CFR, IFR, CHR, IHR, HFR, non-hospitalized CFR), right-truncation-adjusted
  clinical progression delays and LOS, IPW Aalen-Johansen competing risks, U-shaped age
  severity GAMs, multivariable clinical risk factors, and death reconciliation, adjusting
  for right-truncation and MCAR outcome blanking. Use when asked for severity estimates,
  CFR, IFR, hospitalization rates, hospital mortality, length of stay, or clinical risk
  factors. Do not use for multi-week forecasting (use forecasting), Rt (use rt-estimation),
  or causal vaccine effectiveness (use intervention-effectiveness).
---

# Clinical Severity Estimation (`severity-estimation`)

**Single Source of Truth:** Estimates the full clinical severity pyramid (**IFR → IHR → CHR → CFR → HFR → non-hospitalized CFR**), right-truncation-adjusted clinical progression delays, continuous age-severity curves, and multivariable clinical risk factors from processed surveillance data in **any tabular or container format**.

- **Clean domain boundary:** Causal vaccine effectiveness (including Hospitalized TND VE) is strictly delegated to **`intervention-effectiveness`**. Reproduction number ($R_t$) estimation belongs to **`rt-estimation`**. Multi-week projections belong to **`forecasting`** (which consumes this skill's `outputs/severity_handoff.json`).

## Inputs & CLI Options
- **Format-agnostic surveillance data** (`--input <file_or_dir>`, or explicit per-table flags `--linelist`, `--alerts`, `--contacts`, `--serosurvey`, `--population`, `--facilities`):
  - Accepts `.csv`, `.tsv`, `.parquet`, `.feather`, `.json`, `.xlsx`/`.xls`, `.sqlite`, `.duckdb`, `.rds`, `.dta`/`.sav`, `.zip`, or mixed-format directories via `scripts/load_surveillance_data.R`.
- **Optional upstream & assay flags**:
  - `--ascertainment-file <path>`: Upstream `parameter_estimates.csv` from `forecasting` to anchor city-wide infection ascertainment $\rho$.
  - `--sero-se <0..1>` and `--sero-sp <0..1>`: Documented serosurvey assay sensitivity and specificity for Rogan–Gladen adjustment. **Never invent assay Se/Sp defaults** — when omitted, only crude seropositivity is logged and flagged `Requires-Human-Review`.
  - `--cutoff YYYY-MM-DD`, `--seed <int>`, `--output-dir <dir>` (default `outputs/severity`).

## Execution & Verification (Check → Implement → Verify)
See [references/implementation_blueprint.md](references/implementation_blueprint.md) for all estimator equations and missingness/truncation traps, and [assets/report_template.md](assets/report_template.md) for the narrative template.

```bash
Rscript .agents/skills/severity-estimation/scripts/run_severity.R \
  --input <file_or_dir> \
  --output-dir outputs/severity \
  [--sero-se <Se> --sero-sp <Sp>] \
  [--ascertainment-file outputs/forecast/outputs/parameter_estimates.csv]

Rscript .agents/skills/severity-estimation/scripts/check_severity.R \
  --input <file_or_dir> \
  --output-dir outputs/severity \
  --report outputs/severity/severity_report_<cutoff>.md

# Optional meta-audit & human review
node .agents/skills/modeling-audit/scripts/audit_modeling.mjs \
  --task severity \
  --output-dir outputs/severity \
  --scripts .agents/skills/severity-estimation/scripts/run_severity.R \
  --report outputs/severity/severity_report_<cutoff>.md
```

## Outputs & Downstream Handoff
- `outputs/severity_handoff.json`: Machine-readable handoff (overall & age-stratified CHR/CFR + Gamma clinical delay parameters) consumed directly by **`forecasting --severity-file`**.
- `outputs/severity_pyramid_summary.csv`, `outputs/severity_by_age.csv`, `outputs/clinical_progression_delays.csv`, `outputs/severity_stratified_risk_factors.csv`, `outputs/ifr_ihr_sensitivity.csv`, `outputs/non_case_and_suspected_deaths_reconciliation.csv`, `outputs/severity_benchmarks.csv`, `outputs/data_capabilities.csv`, `outputs/modeling_choices.csv`, `outputs/modeling_assumptions.csv`, `outputs/run_metadata.csv`.
- `figures/` (300 DPI PNG): `fig1_severity_methods_and_pyramid.png`, `fig2_age_severity_curves.png`, `fig3_clinical_delays_and_risk_factors.png`.
- `severity_report_<cutoff>.md`, `modeling_assumptions.md`, `verification_summary.csv`.

## Success Criteria (12 Objective Gates: `S1–S12`)
1. **S1**: All 11 CSVs, `outputs/severity_handoff.json`, `modeling_assumptions.md`, and 3 PNGs present and non-empty.
2. **S2**: Zero PII column or token leakage across all exported files.
3. **S3**: Full severity pyramid with valid ordered 95% CIs and internal ordering (`IFR <= CFR < HFR`, `Non-hosp CFR < CFR`, `IHR <= CHR`).
4. **S4**: Naive downward bias & MCAR outcome-blanking audit documented (`naive < primary CFR`).
5. **S5**: Cross-estimator convergence (`|Gamma CFR - IPW Aalen-Johansen CFR| <= 1.0 pp`; Weibull & Lognormal finite).
6. **S6**: All applicable right-truncated clinical progression delays fitted across 3 families (Gamma, Weibull, Lognormal) with `Onset->Death > Onset->Recovery`.
7. **S7**: Age-specific severity (standard + fine bands) and continuous REML GAM convergence (`SKIP [N/A]` if age absent).
8. **S8**: Clean death reconciliation separating Confirmed, Suspected, and `"Not a case"` deaths with exact sum conservation.
9. **S9**: 2D IFR/IHR sensitivity grid (`>= 10` rows) and multivariable clinical risk factors complete (zero embedded TND VE).
10. **S10**: Visual artifacts `> 40 KB` and report free of unresolved `{{...}}` placeholders.
11. **S11**: Naive-vs-calibrated bias audit complete in `severity_benchmarks.csv`.
12. **S12**: Non-linear U-shaped age GAM strictly beats naive linear-age GLM (`dAIC_CFR < -2`, `dAIC_CHR < -10` when hospital present; `SKIP [N/A]` if age absent).

## Assumptions Checklist
Every run MUST emit `outputs/modeling_assumptions.csv` and `modeling_assumptions.md` using the unified 12-column register (`assumption_id, domain, origin, assumption, value_or_spec, basis, alternatives_considered, handling, sensitivity_or_check, impact_if_violated, reviewer_check, status`) and verify every item below:
- [ ] **Deduplication (`origin: Data-dictated`)**: Staged 7-key union-find deduplication applied before denominators and benchmarked against exact `unique()` (`handling: Sensitivity`).
- [ ] **MCAR outcome & date blanking (`origin: Analyst choice`)**: Blanked outcomes among resolved cases assumed MCAR; IPW Aalen–Johansen excludes blanked-outcome resolved cases to prevent risk-set inflation (`handling: Propagate`).
- [ ] **Hospitalization column choice (`origin: Data-dictated`)**: Hospitalization defined by `!is.na(hospital)` rather than blanked `date_admission` (`handling: Sensitivity`).
- [ ] **Right-truncated clinical delays (`origin: Analyst choice`)**: Stationary Gamma, Weibull, and Lognormal MLEs cross-checked; non-parametric competing-risks CIF agrees within `<= 1.0 pp` (`handling: Sensitivity`).
- [ ] **Length-of-stay proxy (`origin: Analyst choice`)**: Clinical `date_outcome` used as discharge proxy; flagged `Requires-Human-Review` against physical hospital logs (`handling: Limitation`).
- [ ] **Case classification separation (`origin: Data-dictated`)**: `"Not a case"` background deaths excluded from outbreak CFR and reconciled separately (`handling: Sensitivity`).
- [ ] **Ascertainment $\rho$ & fatal capture (`origin: Literature/External`)**: IFR/IHR uncertainty propagated via 2,000-draw MC + 2D $(\rho, c_{\text{fatal}})$ sensitivity grid (`handling: Propagate`).
- [ ] **Serosurvey assay Se/Sp provenance (`origin: Literature/External`)**: Rogan–Gladen applied ONLY when `--sero-se` and `--sero-sp` are explicitly supplied — zero invented defaults (`handling: Sensitivity`).
- [ ] **Age-severity functional form (`origin: Analyst choice`)**: Continuous REML GAM benchmarked against linear-age GLM (`handling: Sensitivity`).

## Limitations and Human Review
- If outcome blanking is differential (e.g., deaths blanked more or less often than recoveries), blanking-adjusted CFR will be biased.
- Physical hospital bed-days may differ from clinical `date_outcome`-derived LOS; verify against hospital discharge registers.
- Always present IFR and IHR alongside the 2D ascertainment sensitivity table (`ifr_ihr_sensitivity.csv`) and review `modeling_assumptions.md` before release.
