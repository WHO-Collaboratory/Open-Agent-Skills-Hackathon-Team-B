---
name: severity-estimation
description: >-
  Language-agnostic, spec-driven single source of truth for clinical severity estimation
  from processed outbreak surveillance data in any tabular or container format. Estimates
  the full severity pyramid (CFR, IFR, CHR, IHR, HFR, non-hospitalized CFR),
  right-truncation-adjusted clinical progression delays and LOS, IPW Aalen-Johansen
  competing risks, U-shaped age severity GAMs, multivariable clinical risk factors, and
  death reconciliation, adjusting for right-truncation and MCAR outcome blanking,
  implemented in the user's chosen language. Use when asked for severity estimates, CFR,
  IFR, hospitalization rates, hospital mortality, length of stay, or clinical risk factors.
  Do not use for multi-week forecasting (use forecasting), Rt (use rt-estimation), or
  causal vaccine effectiveness (use intervention-effectiveness).
license: MIT
---

# Clinical Severity Estimation (`severity-estimation`)

**Single Source of Truth:** Estimates the full clinical severity pyramid (**IFR → IHR → CHR → CFR → HFR → non-hospitalized CFR**), right-truncation-adjusted clinical progression delays, continuous age-severity curves, and multivariable clinical risk factors from processed surveillance data in **any tabular or container format**. **This skill ships zero language-locked scripts** — you generate, execute, and verify the severity pipeline in the user's chosen language from the bundled specifications.

- **Clean domain boundary:** Causal vaccine effectiveness (including Hospitalized TND VE) is strictly delegated to **`intervention-effectiveness`**. Reproduction number ($R_t$) estimation belongs to **`rt-estimation`**. Multi-week projections belong to **`forecasting`** (which consumes this skill's `outputs/severity_handoff.json`).

## Session Setup & Workflow Selection (First-Invocation Intake)

Before writing or running any severity code:
1. **Check for an active session profile**: Inspect conversation context and `outputs/00_modeling_session.json`. If active (`"persist_for_session": true`), display a 1-line summary (language, compute, time budget, implementation style), allow per-skill overrides, and skip re-asking. Pre-fill any answers already stated in the prompt.
2. **If unset, ask these 5 questions in one concise exchange** (check locally installed runtimes read-only if helpful; never install anything without consent):
   - **Language**: Which programming language should scripts be written in? (e.g., Python, R, Julia, or other — never force a default.)
   - **Compute available**: `laptop` (<=4 cores / <=16 GB RAM), `workstation` (8–32 cores), `hpc` (cluster), or `gpu`?
   - **Time budget**: `rapid` (<15 min), `standard` (15–60 min), or `deep` (>1 hr / publication-grade)?
   - **Implementation style**: `from_scratch` (minimal/standard libraries), `existing_packages` (established packages in your language), or `hybrid`?
   - **Session persistence**: Save these choices to `outputs/00_modeling_session.json` for this session/project so all subsequent modelling skills inherit them automatically?
3. **Recommend a tailored severity workflow & confirm**:
   - `rapid` / `laptop` or `from_scratch`: Interval-censored RT delay MLEs (Gamma/Weibull/Lognormal) + 1,000-draw joint bootstrap + IPW Aalen–Johansen competing risks + penalized spline age GAMs (`k = 8`) + multivariable risk-factor GLMs.
   - `existing_packages` / `hybrid`: R (`mgcv`, `survival`, `numDeriv`), Python (`scipy`, `statsmodels`, `pygam`, `lifelines`), Julia (`Distributions.jl`, `Survival.jl`, `Optim.jl`, `GLM.jl`).
   - `deep`: Add full Bayesian hierarchical age-severity splines or subgroup competing-risks sensitivity if requested.
4. **Persist & implement**: Write `outputs/00_modeling_session.json` (`schema_version`, `language`, `compute`, `cpu_cores`, `time_budget`, `implementation_style`, `preferred_packages`, `persist_for_session`, `confirmed_on`, `overrides`) if opted in. Generate relative-path, seeded analysis and `S1–S12` verification scripts under `scripts/severity_estimation/` (never inside `.agents/skills/`).

## Inputs & Upstream Handoffs
- **Format-agnostic surveillance data**: Any `.csv`, `.tsv`, `.parquet`, `.feather`, `.json`, `.xlsx`/`.xls`, `.sqlite`, `.duckdb`, `.rds`, `.dta`/`.sav`, `.zip`, or mixed-format directory containing `linelist` (and optional `alerts`, `contacts`, `serosurvey`, `population`, `facilities`) per [references/data-ingestion-spec.md](references/data-ingestion-spec.md).
- **Optional upstream & assay inputs**:
  - Upstream `outputs/parameter_estimates.csv` from `forecasting` to anchor city-wide infection ascertainment $\rho$.
  - Documented serosurvey assay sensitivity (`sero_se`) and specificity (`sero_sp`) for Rogan–Gladen adjustment. **Never invent assay Se/Sp defaults** — when omitted, only crude seropositivity is logged and flagged `Requires-Human-Review`.
  - Explicit `cutoff_date` and random `seed`.

## Spec-Driven Execution Workflow
1. Complete **Session Setup** and confirm the workflow.
2. Read [references/data-ingestion-spec.md](references/data-ingestion-spec.md), [references/implementation_blueprint.md](references/implementation_blueprint.md), [references/verification-gates.md](references/verification-gates.md), and [assets/report_template.md](assets/report_template.md).
3. Write modular, relative-path, seeded severity-estimation and `S1–S12` verification scripts in the user's chosen language into the project workspace.
4. Run the analysis script to produce all 11 CSVs, `outputs/severity_handoff.json`, 3 300-DPI PNGs, `modeling_assumptions.md`, and `severity_report_<cutoff>.md`.
5. Run the `S1–S12` verification script (fixing script bugs until `0 FAIL`), and optionally run **`modeling-audit`** (`M1–M12`) and **`human-review-report`** (`HUMAN_REVIEW.md`).

## Outputs & Downstream Handoff
- `outputs/severity_handoff.json`: Machine-readable handoff (overall & age-stratified CHR/CFR + Gamma clinical delay `shape`/`rate` parameters across all 5 intervals) consumed directly by **`forecasting`**.
- `outputs/severity_pyramid_summary.csv`, `outputs/severity_by_age.csv`, `outputs/clinical_progression_delays.csv`, `outputs/severity_stratified_risk_factors.csv`, `outputs/ifr_ihr_sensitivity.csv`, `outputs/non_case_and_suspected_deaths_reconciliation.csv`, `outputs/severity_benchmarks.csv`, `outputs/data_capabilities.csv`, `outputs/modeling_choices.csv`, `outputs/modeling_assumptions.csv`, `outputs/run_metadata.csv`.
- `figures/` (300 DPI PNG): `fig1_severity_methods_and_pyramid.png`, `fig2_age_severity_curves.png`, `fig3_clinical_delays_and_risk_factors.png`.
- `severity_report_<cutoff>.md`, `modeling_assumptions.md`, `verification_summary.csv`.

## Success Criteria (12 Objective Gates: `S1–S12`)
Full exact thresholds in [references/verification-gates.md](references/verification-gates.md):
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
- [ ] **MCAR outcome & date blanking (`origin: Analyst choice`)**: Blanked outcomes among resolved cases assumed MCAR; IPW Aalen–Johansen excludes blanked-outcome resolved cases and weights resolved cases by `1 / ((1 - p_blank_out) * (1 - p_blank_dt))` (`handling: Propagate`).
- [ ] **Hospitalization column choice (`origin: Data-dictated`)**: Hospitalization defined by `!is_na(hospital)` rather than blanked `date_admission` (`handling: Sensitivity`).
- [ ] **Right-truncated clinical delays (`origin: Analyst choice`)**: Stationary Gamma, Weibull, and Lognormal interval-censored MLEs cross-checked; non-parametric competing-risks CIF agrees within `<= 1.0 pp` (`handling: Sensitivity`).
- [ ] **Length-of-stay proxy (`origin: Analyst choice`)**: Clinical `date_outcome` used as discharge proxy; flagged `Requires-Human-Review` against physical hospital logs (`handling: Limitation`).
- [ ] **Case classification separation (`origin: Data-dictated`)**: `"Not a case"` background deaths excluded from outbreak CFR and reconciled separately (`handling: Sensitivity`).
- [ ] **Ascertainment $\rho$ & fatal capture (`origin: Literature/External`)**: IFR/IHR uncertainty propagated via 2,000-draw logit-normal MC + 10-row 2D $(\rho, c_{\text{fatal}})$ sensitivity grid (`handling: Propagate`).
- [ ] **Serosurvey assay Se/Sp provenance (`origin: Literature/External`)**: Rogan–Gladen applied ONLY when `sero_se` and `sero_sp` are explicitly supplied — zero invented defaults (`handling: Sensitivity`).
- [ ] **Age-severity functional form (`origin: Analyst choice`)**: Continuous `k = 8` REML GAM benchmarked against linear-age GLM (`handling: Sensitivity`).

## Limitations and Human Review
- If outcome blanking is differential (e.g., deaths blanked more or less often than recoveries), blanking-adjusted CFR will be biased.
- Physical hospital bed-days may differ from clinical `date_outcome`-derived LOS; verify against hospital discharge registers.
- Always present IFR and IHR alongside the 2D ascertainment sensitivity table (`ifr_ihr_sensitivity.csv`) and review `modeling_assumptions.md` before release.
