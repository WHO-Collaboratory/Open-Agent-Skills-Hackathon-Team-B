# Modeling Assumptions Register — Outbreak Forecast (Tier 2 SEIRV)

> **Generated:** 2026-12-11 · **Cut-off:** 2026-04-28 · **Model tier:** Tier 2: Modular Spatial-Age SEIRV (30 regions x 4 ages) · **Total assumptions logged:** 15 (2 flagged `Requires-Human-Review`)

Machine-readable register: `outputs/modeling_assumptions.csv`

## Summary by Basis & Verification Status

| Basis | Count | Status | Count |
|---|---:|---|---:|
| Empirical (data-estimated) | 6 | Verified | 4 |
| Prior / Literature | 1 | Sensitivity-Tested | 4 |
| Structural / Mathematical | 5 | Cross-Checked | 5 |
| Operational / Policy | 3 | **Requires-Human-Review** | **2** |
| Fallback (absent data) | 0 | **Total** | **15** |

## Priority Items Requiring Human Review Before Release

- **[A10 — Forecast Horizon & Policy]** No new non-pharmaceutical interventions (NPIs) or abrupt behavioral shifts occur during the forecast horizon (*Value/Spec:* Constant transmission beta over 28 days beyond 2026-04-28) — **Reviewer action:** Re-run immediately if NPIs, movement restrictions, or school closures are announced
- **[A14 — Clinical Capacity]** Hospital bed occupancy uses clinical date_outcome as discharge proxy plus steady-state non-case bed baseline (*Value/Spec:* Steady-state non-case beds ~94; designated capacity=840 beds (Ilvelko Hospital=242)) — **Reviewer action:** Verify current modeled bed occupancy against live daily hospital bed returns before release

## Complete Assumptions Register

### Data & Surveillance

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| A01 | Partial duplicate records arise from ~5% MCAR field blanking and are resolved via 7-key union-find | Raw=52,957 -> Dedup=51,672 (merged 1,285 partial duplicates) | Empirical | Verified against exact unique() and hackathon brief count | Inflates case counts by ~2-3% if duplicates remain unmerged | Confirm deduplication count aligns with surveillance team master linelist | Verified |
| A02 | Excess validated alerts track true onset incidence with constant pre-outbreak baseline and ward investigation rate | City baseline=800.2 alerts/day (first 14d); mean ward investigation=93.3% | Empirical | Cross-checked via reporting-triangle nowcast and ward investigation-rate adjustment | Biases apparent growth rate if alert investigation drops during peak surge | Monitor daily ward alert investigation rates for saturation during peak surge | Cross-Checked |

### Natural History

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| A03 | Empirical serial interval and interval-censored incubation period are stationary over the outbreak | Empirical SI mean=2.86d; Incubation Gamma mean=2.83d (SD=1.03d) | Empirical | Generation-time sensitivity scenario tested in sensitivity_and_scenarios.csv | Shifts R0 and peak timing if pathogen generation time changes | Re-estimate SI/incubation if new contact-tracing clusters emerge | Sensitivity-Tested |

### Transmission & Mixing

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| A04 | Erlang-2 E/I compartments discretized at dt=0.25d (4 substeps/day) match empirical generation time | dt=0.25d, Erlang-2 E (L=1.65d) & I (D=1.75d) | Structural | Verified dt=0.25d vs dt=0.5d (+32% GT stretching bug eliminated) | Distorts R0-to-growth mapping if compartment shape is far from Erlang-2 | No action needed unless pathogen biology changes | Verified |
| A05 | Age groups mix proportionately with fitted relative susceptibility multipliers | A=4 age strata (0-4, 5-14, 15-64, 65+); fitted rel_s anchored to 15-64=1.0 | Structural | Checked empirical contact-by-age shares vs population shares | Shifts age-specific peak admissions if school/workplace assortativity is strong | Review age-group forecasts if school closures are implemented | Cross-Checked |
| A06 | Spatial transmission blends within-ward/household retention (1 - alpha_mob) and outside mobility (alpha_mob) | W=30 wards; fitted alpha_mob=0.56 [95% CrI 0.52-0.60] | Empirical | Fitted jointly via likelihood; 14d ward Spearman > 0.90 vs naive uniform allocation | Misallocates ward-level peak timing if movement patterns change under outbreak fear | Verify top-12 hotspot wards against field epi reports (small wards <10k pop cautiously) | Verified |

### Vaccination & Immunity

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| A07 | Single-dose vaccination confers protection after a 14-day pre-infection (~18-day pre-onset) lag | Causal TND VE prior=48.5% (lag >=18d before onset); posterior VE=33.8% [21.2%-45.4%] | Empirical | Verified lag profile across 0-25+d bins (fig4 Panel B) + 0x/2x/targeted scenarios | Overstates vaccination impact if immunity wanes or requires 2 doses | Confirm 1-dose vs 2-dose policy and vaccine cold-chain efficacy with immunization team | Sensitivity-Tested |
| A08 | Future daily vaccine supply remains fixed at the recent 7-day average, allocated proportionally by ward population | Fixed supply = 4290 doses/day (1-dose schedule) over 28-day forecast | Operational | Policy scenarios tested: 0x (no vacc), 1x (current), 2x supply, and hotspot targeting | Alters averted cases/deaths if vaccine supply scales up or stalls | Update --vaccinations or policy scenario if Ministry of Health alters daily supply | Sensitivity-Tested |

### Ascertainment & Immunity

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| A09 | City-wide infection ascertainment rho follows Beta(7,13) prior (below watched-contact serosurvey ceiling) | Beta(7,13) prior (mean 35%); posterior rho=40.6% [28.3%-54.3%] | Prior | Sensitivity grid tested at fixed rho = 20%, 35%, 55% in sensitivity_and_scenarios.csv | Dominates peak-height and true infection uncertainty (lower rho = earlier peak) | Present 20%-55% rho sensitivity band alongside headline projections | Sensitivity-Tested |

### Forecast Horizon & Policy

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| A10 | No new non-pharmaceutical interventions (NPIs) or abrupt behavioral shifts occur during the forecast horizon | Constant transmission beta over 28 days beyond 2026-04-28 | Operational | Untested -- future NPIs or behavioral shifts cannot be inferred from historical alerts | Overestimates peak height and total 4-week burden if NPIs or behavior change reduce beta | Re-run immediately if NPIs, movement restrictions, or school closures are announced | Requires-Human-Review |

### Rt Estimation (Cori)

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| A11 | Cori (2013) conjugate Gamma-Poisson sliding-window Rt on excess validated alerts (non-depleting forecast) | Gamma(mean=5.0, SD=5.0; a0=1.00, b0=0.20), tau=7d sliding window; EpiEstim::estimate_R (native); cut-off Rt=1.36 (shifted 6d) | Structural | Cross-checked in rt_comparison.csv and scored on 14d & 7d hindcasts in forecast_benchmarks.csv | Lags turning points by ~tau/2 + incubation; non-depleting forecast overshoots near herd immunity | Use Cori 7d for transparent real-time trend checks; note lag vs EpiNow2/SEIRV | Cross-Checked |

### Rt Estimation (EpiNow2)

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| A12 | EpiNow2-style Matern-3/2 GP on log(Rt) with empirical incubation deconvolution and future='latest' | Disabled | Structural | Cross-checked in rt_comparison.csv and scored on 14d & 7d hindcasts in forecast_benchmarks.csv | Non-depleting future='latest' overshoots multi-week horizon when susceptibles deplete rapidly | Note backend (native EpiNow2 Stan vs R Laplace fallback) and non-depleting multi-week caveat | Cross-Checked |

### Clinical Progression

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| A13 | Age-specific delay-adjusted CHR, CFR, and onset-to-admission/death distributions remain constant over horizon | Onset->Death mean=13.1d; onset->admission & LOS fitted from deduplicated linelist | Empirical | Cross-checked against IPW Aalen-Johansen and cumulative blanking-adjusted deaths | Underestimates deaths if hospital overload raises HFR during surge | Re-check HFR if designated outbreak beds exceed 100% occupancy | Cross-Checked |

### Clinical Capacity

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| A14 | Hospital bed occupancy uses clinical date_outcome as discharge proxy plus steady-state non-case bed baseline | Steady-state non-case beds ~94; designated capacity=840 beds (Ilvelko Hospital=242) | Operational | Untested against physical hospital census -- flagged for live bed-return check | Physical bed occupancy may differ from clinical date_outcome proxy if discharge lags recovery | Verify current modeled bed occupancy against live daily hospital bed returns before release | Requires-Human-Review |

### Statistical & Inference

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| A15 | Joint posterior approximated via MAP + Hessian + SNIS (or RW-MH MCMC) with Negative Binomial observation noise | MAP conv=0; sampler=RW-MH-MCMC; ESS=164.8; 14d zero-leakage hindcast WIS=31.1 (95% PI=100%) | Structural | Zero-leakage 14d & 7d hindcasts beat all 3 naive baselines on WIS & MAE | Tail intervals may be slightly narrow if posterior is strongly skewed | Check 14d hindcast WIS, 95% PI coverage, and modeling_audit_summary.csv (12/12 gates) | Verified |

