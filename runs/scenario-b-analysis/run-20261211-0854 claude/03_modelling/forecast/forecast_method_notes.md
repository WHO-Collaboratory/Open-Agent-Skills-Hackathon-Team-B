# Forecast method notes and limitations (Scenario B, cut-off 2026-04-28)

Pipeline: `outbreak-forecast` skill, `run_forecast.R` (copied to `../scripts_3b/run_forecast_patched.R`; the only change is an **output-only** block that writes `outputs/scenario_horizon_summary.csv` with 2- and 4-week per-scenario quantiles; all original outputs were byte-identical to the unpatched run kept in `../logs_3b/forecast_unpatched_reference/`, except the runtime field in `run_metadata.csv`). Flags: `--horizon 28 --cutoff 2026-04-28 --rt-methods cori --seed 20260429`; auto-selected Tier 2 spatial-age SEIRV (30 wards x 4 age groups).

## Scenarios
- **Baseline**: future supply fixed at the last-7-day mean, 4,290 doses/day, allocated by ward population, 1 dose, 14-day protection lag (skill default).
- **Expanded vaccination**: the skill's built-in "Surge 2x supply" = 8,580 doses/day from 2026-04-29, same allocation. Not redefined. Also reported: halt (0 doses/day) and no-vaccination counterfactual.
- Because new doses only protect 14 days later, the 2x scenario is **identical to baseline for the first 2 weeks** and differs by ~1% at 4 weeks. Hotspot-targeted or earlier expansion was not modelled (question for review).

## Parameters not estimated from these data (disclosed)
| Parameter | Value in skill | Status |
|---|---|---|
| Latent period L / infectious period D (Erlang-2) | 1.65 d / 1.75 d (Tg = 2.84 d) | Hard-coded in the skill, **no literature citation in code**. Checked against the data: implied generation time 2.84 d vs serial interval estimated from 184 linked pairs 2.90 d (95% CI 2.65-3.15) and incubation 2.83 d (2.68-2.99). Sensitivity Tg 2.4 and 3.4 d in `sensitivity_and_scenarios.csv` (4-wk cases 97,809 and 106,225). |
| Ascertainment prior | Beta(7,13) (mean 35%) | Uncited prior; posterior 40.6% (28.3-54.3). Sensitivity rho 20-55% gives 4-wk cases 59,484-127,117: **the dominant uncertainty**. The serosurvey-contact ratio (49.5%, 40.4-59.9) is an upper-bound context because contacts are watched closely. |
| VE prior | log-normal from the skill's own TND (>= 18 d) | Data-derived; posterior VE 33.8% (21.2-45.4). |
| Serosurvey Se/Sp | 87.3% / 98.9% | Data dictionary. |
All delays (onset->report/test/admission/death, LOS), CHR/CFR by age and the serial interval are estimated from the line list with right-truncation adjustment.

## Right truncation
- Onset counts in the last ~13 days are incomplete (95th percentile onset->test 13 d; median onset->report 5 d). The model is fitted to **validated alerts by alert date minus a pre-outbreak ward baseline**, which are not onset-truncated, plus age-stratified confirmed cases up to cut-off - 3 d. At cut-off, predicted onset cases 1,942/day vs 1,919 excess validated alerts/day (1.2% error).
- The apparent fall in raw onset counts after mid-April is a reporting artefact, not a decline.
- Residual truncation: the excess-alert signal assumes background (non-outbreak) alerts stayed at the early-March level; 41,104 test-negative alerts show background illness is large, so any background rise would be read as outbreak growth.

## Hindcast / backtest limitations
- Two hindcasts (fit to data up to 2026-04-14 and 2026-04-21, scored on the following 14 / 7 days): 14-day MAPE 4.2%, 95% PI coverage 100%, 50% PI 71%; 7-day MAPE 7.4%, 50% PI coverage **14%**, 95% PI 86% (intervals too narrow at short horizon).
- Targets are **excess validated alerts**, which share the same construction as the fitting target; they are not an independent confirmed-case series.
- Only 2 origins, both during exponential growth: the model has **never been tested across a peak or turnover**, which is exactly what the 3-4 week projection relies on (projected Rt falls from 1.36 to 0.79 through susceptible depletion; peak 2026-05-14).
- Not fully leakage-free: delay distributions, CHR/CFR, serial interval, mobility weights and the TND VE prior were estimated once with all data to 2026-04-28 and reused in the hindcasts; only the transmission fit was cut. Hindcast skill is therefore optimistic.
- Posterior: MCMC fallback (SNIS ESS 214 < 250); thinned ESS ~165 (threshold 150). UIs reflect parameter uncertainty only; scenario UIs additionally hold CHR and LOS at point estimates and omit observation noise, so bed UIs are too narrow.
- No EpiNow2 cross-check (not installed; `--rt-methods cori` requested): checker criterion 5 fails for this reason only. Cori Rt at cut-off 1.36 agrees with the SEIRV NGM Rt 1.36 (1.34-1.37).

## Beds
- Capacity: 840 outbreak beds (30 hospitals; referral Ilvelko 242).
- Line-list occupancy at cut-off (records with an admission date, no outcome by cut-off; exact-duplicate removal only): 812 (585 confirmed, 124 suspected, 103 test-negative) - a **lower bound** because date_admission is blanked for ~5% and recent admissions are under-reported. The model's 1,350 (1,259-1,441) at cut-off includes admissions not yet in the line list (onset->admission 2.2 d is faster than onset->report 5.5 d). Verify against live bed returns.
- Bed occupancy uses clinical date_outcome, not discharge; LOS 8.3 d (recovered) / 12.6 d (fatal).

## Other assumptions
No new NPIs or behaviour change; constant alert investigation rates; no lab saturation; no waning; doses = people; 1-dose schedule.
