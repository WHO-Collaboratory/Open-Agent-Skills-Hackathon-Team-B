---
name: intervention-effectiveness
description: >-
  Single source of truth for evaluating whether an outbreak vaccination campaign or
  non-pharmaceutical/policy intervention (NPI) is working. Separates individual protection
  (Track A: TND against illness, Hospitalized TND against severe disease, exact
  Mantel-Haenszel cross-check, contact/register cohort, Farrington screening, serosurvey
  VE, conditional severity given illness, days 0-6 negative-control check) from population
  transmission impact (Track A M6/M7 and Track B NPIs: interrupted time series, before/after
  Rc, staggered difference-in-differences, mobility mediation) by consuming upstream
  rt-estimation draws rather than recomputing Rt inline. Use when asked to evaluate vaccine
  effectiveness, campaign impact, or NPI/intervention effectiveness.
---

# Intervention & Vaccine Effectiveness (`intervention-effectiveness`)

**Single Source of Truth:** Evaluates whether an outbreak intervention is working across **two clean tracks**, always separating **individual protection** from **population transmission impact**:
- **Track A — Vaccination Effectiveness & Campaign Impact** (individual VE against illness, hospitalized disease, infection, and conditional severity *given illness*, plus campaign impact on $R_t$ and direct cases averted).
- **Track B — Non-Pharmaceutical & Policy Interventions (NPIs)** (school/workplace closures, gathering bans, mobility restrictions, quarantine/isolation, ring prophylaxis — see [references/npi_methods.md](references/npi_methods.md)).

**Strict Delegation Rules (Zero Duplication):**
- **NEVER estimate $R_t$ inline** (no embedded Cori or EpiNow2). For Track A (`M6`/`M7`) and Track B (`NPI-1`..`NPI-3`), **consume `rt_posterior.csv` and `rt_draws.csv` from `rt-estimation`** (city-wide and area-stratified) so full $R_t$ posterior uncertainty is propagated!
- Delegate standalone serial interval estimation to **`delay-distribution`**.
- Delegate indirect/herd-immunity counterfactuals to **`forecasting`** (which consumes this skill's `outputs/intervention_handoff.json` via `--ve-file`).

## Inputs & Data Discovery
- **Track A (Vaccination):** Any cleaned/processed outbreak dataset (CSV, Parquet, Excel, etc.) containing vaccination status/dates alongside test-negative line list (`R1`), vaccination register (`R2`/`R3`), contact tracing (`R4`), serosurvey (`R5`), population (`R6`), hospitalization/outcome (`R7`), and optional upstream `rt_posterior.csv`/`rt_draws.csv` (`R8`).
- **Track B (NPIs):** Intervention calendar (`N1`), upstream `rt_posterior.csv` + `rt_draws.csv` from **`rt-estimation`** (`N2`), optional mobility/contact time series (`N3`), and ascertainment audit from `rt-estimation/scripts/check_ascertainment.R` (`N4`).
- **Parameter provenance hierarchy** (see [references/parameters.md](references/parameters.md)): `User/Reviewer → Data Dictionary/Briefing → Data-Estimated → Documented Reference Default → Ask User`. **Never invent serosurvey assay Se/Sp defaults.**

## Step-by-Step Workflow

### 1. Data Inventory & Method Eligibility (`method_selection.md`)
Inventory all available roles (`R1–R8` for Track A; `N1–N4` for Track B) and record a quantitative **Run / Do Not Run** decision citing observed counts for EVERY method (thresholds in [references/parameters.md](references/parameters.md)):

**Track A — Vaccination Methods:**
- **`M1` Test-Negative Design (TND) against symptomatic illness** ($\ge 50$ protected; primary priority `M1 > M2 > M3`):
  - Reclassify patients vaccinated *after* onset (`date_vaccination > date_onset`) into the **unvaccinated-at-onset** reference group (prevents post-onset deferral bias!).
  - Adjust for finest `area × calendar week` (or `area × day`) fixed effects + age group when $\ge 50$ protected cases sit in matched strata; never silently coarsen areas.
  - **Exact stratified Mantel–Haenszel cross-check** alongside unconditional logistic GLM (avoid `survival::clogit(method = "exact")` on large strata — it hangs!).
  - Estimate VE by time-since-vaccination bands (`0–6, 7–13, 14–20, >=21d`) and by age group; report **days 0–6 VE as a mandatory negative-control bias check** (strongly negative days 0–6 VE diagnoses reactive targeting bias; keep bias-corrected VE in sensitivity only).
  - Verify control representativeness by comparing test-negative vaccination share against population register coverage for the same areas/dates.
  - Report crude unadjusted line-list VE **only** as a explicitly labeled `BIASED NAIVE` comparator.
- **`M1b` Causal Hospitalized TND VE** ($\ge 20$ protected hospitalized cases):
  - Cases = hospitalized confirmed cases (`!is.na(hospital)`); Controls = test-negative non-cases; same post-onset reclassification and `area × time + age` adjustment.
  - Explicitly label as **overall VE against hospitalized disease** — strictly distinct from `M5`!
- **`M2` Contact / Register Cohort VE** ($\ge 30$ protected with complete follow-up): Poisson with robust SE or adjusted logistic regression on `date_first_contact - date_vaccination >= lag`.
- **`M3` Farrington Screening Method** ($\ge 20$ protected cases): `offset(logit(PPV))`, excluding zero-coverage areas.
- **`M4` Serosurvey VE against Infection** ($\ge 20$ protected pre-exposure): Rogan–Gladen + bootstrap **only** when documented assay Se/Sp exist (otherwise crude seropositivity only); note assay antibody distinguishability.
- **`M5` Conditional Protection against Severe Outcome *Given Illness*** ($\ge 10$ severe events among protected): Explicitly labeled *"given illness"* so it is never confused with overall Hospitalized TND VE (`M1b`).
- **`M6` / `M7` Campaign Impact on Transmission ($R_t$):** Consume area-stratified and city-wide `rt_draws.csv` from **`rt-estimation`** (propagating $R_t$ posterior uncertainty); regress area $R_t$ on lagged coverage (`M6`, $\ge 20$ area-weeks with coverage `>10%`) or compare early- vs late-start areas descriptively (`M7`). Always flag reactive-targeting confounding.
- **Direct Cases Averted:** `obs_protected × (1 / (1 - VE) - 1)` with bootstrap/delta 95% UI; explicitly state indirect effects require `forecasting` mechanistic counterfactuals.

**Track B — Non-Pharmaceutical & Policy Interventions (see [references/npi_methods.md](references/npi_methods.md)):**
- **`NPI-1` Interrupted Time Series (ITS)** on `rt-estimation` `rt_draws.csv` (propagating full $R_t$ uncertainty across draws).
- **`NPI-2` Before / After Case Reproduction Number ($R_c$)** consuming Wallinga–Teunis `rt_draws.csv` + crude before/after growth cross-check from `human-review-report` (`references/crude_checks.md`).
- **`NPI-3` Staggered Regional Difference-in-Differences (DiD) / Synthetic Control** (parallel pre-trend test + mobility spillover check).
- **`NPI-4` Mobility / Contact-Reduction Mediation Check** (detects voluntary anticipation prior to mandate).
- Enforce the **Co-Intervention Rule** (refuse single-NPI attribution when multiple interventions overlap within $\pm 5$ days) and run **E-value sensitivity** (`uncertainty-analysis/scripts/bias_analysis.R evalue`).

### 2. Governance, Handoff & Automated Verification
1. Write all governance files (`method_selection.md`, `decision_log.md`, `uncertainty.md`, `questions_for_review.md` — marking estimates *provisional* if any assumption shifts VE `> 10 pp` or methods disagree `> 25 pp` — and 1-page jargon-free `summary_for_decision_makers.md`).
2. Write machine-readable **`outputs/intervention_handoff.json`** containing `skill`, `track`, `primary_estimate` (`method`, `endpoint`, `effect_pct`, `lo95_pct`, `hi95_pct`, `log_or`, `log_or_se`, `lag_days`, `provisional`), and `bias_flags` for **`forecasting --ve-file`**.
3. Write `outputs/data_capabilities.csv`, `outputs/modeling_choices.csv`, `outputs/modeling_assumptions.csv` (12-column unified schema), and `modeling_assumptions.md`.
4. Verify via:
   ```bash
   Rscript .agents/skills/intervention-effectiveness/scripts/check_intervention.R \
     --output-dir outputs/intervention_effectiveness --track auto

   node .agents/skills/modeling-audit/scripts/audit_modeling.mjs \
     --task intervention --output-dir outputs/intervention_effectiveness \
     --report outputs/intervention_effectiveness/summary_for_decision_makers.md
   ```

## Outputs
- `ve_estimates.csv` (Track A: `M1`, `M1b`, `M2–M5`, MH cross-check, crude naive benchmark), `ve_by_time_since_vaccination.csv`, `ve_by_age.csv`, `cases_averted.csv`, `coverage_by_area.csv`.
- `npi_effects.csv` (Track B: `NPI-1`..`NPI-4`, pre-trend tests, E-values).
- `outputs/intervention_handoff.json`, `outputs/data_capabilities.csv`, `outputs/modeling_choices.csv`, `outputs/modeling_assumptions.csv`, `modeling_assumptions.md`, `verification_summary.csv`.
- `method_selection.md`, `decision_log.md`, `uncertainty.md`, `questions_for_review.md`, `summary_for_decision_makers.md`, and `figures/`.

## Success Criteria (10 Gates: `I1–I10`)
Verified by `scripts/check_intervention.R`: `I1` governance & handoff artifacts present; `I2` zero PII; `I3` 12-column `modeling_assumptions.csv`; `I4` Track A VE CIs & days 0–6 negative-control check; `I5` `M1b` vs `M5` distinction & Mantel–Haenszel cross-check; `I6` Track B pre-trend, co-intervention & `rt_draws.csv` propagation; `I7` single-source `rt-estimation` delegation (zero inline Rt); `I8` valid `intervention_handoff.json`; `I9` clean `summary_for_decision_makers.md` separating protection from transmission; `I10` zero invented assay Se/Sp defaults.

## Assumptions Checklist
Every run MUST emit `outputs/modeling_assumptions.csv` and `modeling_assumptions.md` using the unified 12-column register (`assumption_id, domain, origin, assumption, value_or_spec, basis, alternatives_considered, handling, sensitivity_or_check, impact_if_violated, reviewer_check, status`) and verify every item below:
- [ ] **Protection / implementation lag (`origin: Literature/External`)**: Pre-specified lag sourced from `references/parameters.md` or briefing, verified against the lag curve (never cherry-picked), and tested in sensitivity (`handling: Sensitivity`).
- [ ] **Post-onset vaccination & immortal time (`origin: Analyst choice`)**: Post-onset vaccinations (`date_vaccination > date_onset`) retained in the unvaccinated-at-onset reference group; crude vaccinated vs unvaccinated attack rates never reported as VE (`handling: Bias-Analysis`).
- [ ] **Reactive targeting & negative-control bias (`origin: Data-dictated`)**: Days 0–6 VE reported as negative control; finest `area × time` fixed effects + exact Mantel–Haenszel cross-check run (`handling: Bias-Analysis`).
- [ ] **Endpoint separation (`origin: Analyst choice`)**: Overall Hospitalized TND VE (`M1b`) kept strictly separate from conditional severity *given illness* (`M5`), and individual protection kept strictly separate from population transmission impact (`handling: Sensitivity`).
- [ ] **Upstream $R_t$ uncertainty propagation (`origin: Data-dictated`)**: Transmission impact (`M6`/`M7` and Track B `NPI-1`..`NPI-3`) consumes `rt_draws.csv` from `rt-estimation` rather than inline Cori or point-only $R_t$ (`handling: Propagate`).
- [ ] **Concurrent NPIs & anticipation (`origin: Data-dictated`)**: Co-interventions within $\pm 5$ days reported as combined bundles; pre-trends, mobility anticipation, and ascertainment shifts audited (`handling: Bias-Analysis`).
- [ ] **Unmeasured confounding (`origin: Analyst choice`)**: E-value computed for primary observational effect and CI bound (`handling: Bias-Analysis`).
- [ ] **Serosurvey assay & register denominators (`origin: Literature/External`)**: Zero invented Se/Sp defaults; doses-vs-people and antibody-distinguishability caveats documented (`handling: Limitation`).

## Limitations and Human Review
- Observational VE estimates measure protection against *detected* illness; reactive targeting adjustment reduces but cannot completely eliminate residual confounding.
- Aggregate vaccination registers often record doses rather than unique individuals; name-based linkage can miss or mismatch records.
- A person must review `method_selection.md`, `questions_for_review.md`, `modeling_assumptions.md`, and `summary_for_decision_makers.md` before sharing with decision-makers.
