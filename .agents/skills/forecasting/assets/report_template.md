# Outbreak Forecast & Conditional Scenario Report (As of {{CUTOFF_DATE}})

> **Data Cut-Off:** {{CUTOFF_DATE}} · **Model Tier:** {{MODEL_TIER}} · **Operational Forecast Window:** Days 1–14 · **Conditional Scenario Window:** Days 15–{{HORIZON_DAYS}}

## Executive Decision Brief (<2 Minutes)

### What the Data Show
- **Cut-off & Delay Hygiene:** Through **{{CUTOFF_DATE}}**, deduplicated surveillance records confirm active transmission (raw onset counts dip near cut-off solely due to reporting delay; calibrated to un-truncated validated alerts / upstream nowcast).
- **Operational Forecast (Weeks 1–2, Days 1–14):** Projected cases = **{{CASES_WK1_2}}** [95% PI: {{CASES_WK1_2_LO}}–{{CASES_WK1_2_HI}}]; internal model $R_t$ at cut-off = **{{RT_CUTOFF}}** (cross-checked with upstream `rt-estimation` when supplied).
- **Conditional Scenarios (Weeks 3–4, Days 15–{{HORIZON_DAYS}}):** Under status-quo transmission and fixed intervention rollout, projected 4-week cases = **{{CASES_4WK}}** [95% PI: {{CASES_4WK_LO}}–{{CASES_4WK_HI}}], peak around **{{PEAK_DATE}}** (**{{PEAK_CASES}}/day**).
- **Zero-Leakage Backtest Skill:** 14-day held-out WIS = **{{HC14_WIS}}** vs Naive Flat Persistence (**{{PERS_WIS}}**, `relWIS = {{REL_WIS}}`), 95% PI coverage = **{{HC14_COV95}}%**.
- **Clinical Severity & Historical Bed Validation (Tier 2):** Admissions and deaths use delay-adjusted and outcome-blanking-adjusted CHR/CFR (from `severity-estimation` when supplied); historical observed-vs-modeled admissions ratio = **{{HIST_BED_OBS_VS_MOD_RATIO}}**.

### Actions to Consider (Non-Prescriptive Options)
- Verify modeled hospital bed demand against **live daily facility bed returns** and designated bed capacity before activating surge directives.
- Interpret small-population wards (`< 10,000` residents) with caution due to stochastic variability; monitor ward alert investigation rates and laboratory turnaround for surge saturation.
- Re-run immediately if new NPIs, movement changes, or altered vaccine supply schedules are introduced.

## Key Figures
- ![City Forecast & Internal Rt Trajectory](figures/fig1_city_forecast_cases_rt.png)
- *(Tier 2 only)* ![Clinical Burden, Hospital Beds & Deaths](figures/fig2_clinical_burden_beds_deaths.png)
- *(Tier 2 only)* ![Health Zones & Top Wards Forecast](figures/fig3_health_zones_and_wards.png)
- ![Diagnostics, 14-Day Hindcast & Scenarios](figures/fig4_diagnostics_backtest_sensitivity.png)

## Modeling Choices, Upstream Handoffs, Sensitivity & Assumptions
- **Upstream Handoffs Used:** `rt-estimation` (`rt_posterior.csv`), `nowcasting` (`daily_nowcast.csv`), `severity-estimation` (`severity_handoff.json` / `severity_by_age.csv`), `intervention-effectiveness` (`intervention_handoff.json` / `ve_estimates.csv`). Any omitted handoff is transparently logged as `Prior` or `Fallback` in `outputs/modeling_assumptions.csv`.
- **Ascertainment ($\rho$) & Clinical Severity Caveats:** City-wide infection ascertainment ($\rho$, swept across `20%–55%` in `outputs/sensitivity_and_scenarios.csv`) dominates peak-height and total-infection uncertainty; clinical burden projections rely on delay-adjusted / blanking-adjusted severity rates and clinical `date_outcome` as a discharge proxy.
- Full machine-readable and human-readable register: `outputs/modeling_assumptions.csv` and `modeling_assumptions.md` (review all `Requires-Human-Review` items before release).
