# Human review: Scenario B modelling (Rt, severity, 4-week forecast and bed demand, vaccine effectiveness)

Prepared 2026-12-11 for the Ministry of Health incident team and the modelling lead. Analysis outputs: `../03_modelling/` (nowcast, rt, severity, forecast, ve); uncertainty register: `uncertainty/uncertainty_register.md`.
This file is for the person who must decide whether the result can be used.
It sets out why the result follows from the data and the method, and where
it might not.

## 1. Question and headline result
- Question: Is transmission of A(H5N12) in Kirmi City still growing, how severe is it, will hospital beds be exceeded in the next 2–4 weeks, and is the reactive vaccination campaign protecting people?
- Type of analysis: transmission, severity, projection, intervention (test-negative VE)
- Headline result (data to 2026-04-28):
  - Rt (Cori, 7-day window ending 2026-04-19, last ≥80%-complete date) **1.34 (95% CrI 1.29–1.40)**, P(R>1) = 1.00; doubling time 5.8 d (5.5–6.2).
  - Delay-adjusted CFR among confirmed cases **3.19% (2.44–4.15)**; CHR 15.5% (14.7–16.3).
  - Peak outbreak bed demand, weeks 1–4: **5,827 (95% UI 4,487–7,560)** vs 840 beds (jointly propagated, `uncertainty/`); P(demand > 840) = 1.00.
  - VE against detected illness ≥14 d after vaccination **27.6% (−1.1 to 48.2)**, provisional.
- Method: `outbreak-nowcast` (NB-GAM reporting triangle + chain-ladder, Cori), `rt-estimation` (`fit_delay.R`, `estimate_rt.R`, `check_ascertainment.R`), `outbreak-severity` (delay-adjusted CFR, AJ-IPW cross-check), `outbreak-forecast` (spatial-age SEIRV, RW-MH-MCMC), TND logistic regression with ward×week fixed effects; R 4.5.2.
- Data: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`, extract 2026-04-29; 52,957 line-list rows → 51,672 records after deduplication (8,640 confirmed, 1,928 suspected, 41,104 ruled out).

## 2. Data fitness
| Check | Result | Consequence |
|---|---|---|
| Records used / excluded | 1,285 duplicate rows removed (staged dedup); 464 confirmed without onset date excluded from onset-based analyses | Counts within 0.03% of briefing (51,672 vs 51,673); deaths 120 vs 122 (2 duplicated death rows) |
| Completeness | Onsets <95% complete from 04-16, <80% from 04-20; 44% of confirmed cases without outcome; 5.96% outcomes blanked | Rt after 04-19 and naive CFR not supported; headline Rt uses ≤04-19 and CFR is delay-adjusted |
| Duplicates, missing key fields | Dedup rules differ slightly between skills (51,672–51,716) | Negligible (<0.1%) effect on rates |
| Changes in definitions or data collection | Test positivity 2.9% → 38% (last complete week) while tests rose only 1.28× | Testing ceiling: case growth and Rt likely **under-estimate** infection growth |
| Enough data for the method | 8,640 confirmed; 101 onset→death pairs; 408 linked serial-interval pairs; 789 protected (≥14 d) records in TND | Adequate for Rt, CFR, CHR; VE imprecise (58 protected cases in main model) |

## 3. Crude cross-check
Why the rigorous answer is qualitatively right, shown with arithmetic a
reviewer can redo by hand. Crude checks use an independently prepared, simply deduplicated, PII-free extract (`input/prep_log.txt`, 51,865 records), not the models' data pipelines.

Argument: (a) If weekly onsets grow by a ratio W, the growth rate is r = ln(W)/7 and R lies between 1 + r·Tg and exp(r·Tg) (Tg = 2.76 d, from the data). (b) Any CFR must lie between deaths/all cases and (deaths + unresolved)/all, and a mature cohort gives an unbiased-ish check. (c) An adjusted VE is a weighted combination of stratum ORs, so it should be close to the Mantel-Haenszel OR stratified on the main confounder (place × time). (d) A projection should sit between "flat" and "continued growth at the last weekly ratio" unless a mechanism explains leaving it.

| Period / quantity | Crude data | Crude result (range) | Model result | Agreement |
|---|---|---|---|---|
| Rt, week of 04-06 | 1,387 vs 503 onsets (ratio 2.76) | R 1.36–1.55 | Cori mean 1.53 | within range |
| Rt, week of 04-13 | 2,944 vs 1,387 (ratio 2.12) | R 1.27–1.38 | Cori mean 1.43 (headline 1.34 on 04-19) | same direction; weekly mean slightly above, because crude counts for 04-16..19 are truncated (nowcast adds ~9%) |
| CFR | 116 deaths / 8,681 confirmed; 4,893 resolved; mature cohort 19/728 | naive 1.34% (1.11–1.60); resolved 2.37% (1.96–2.84); mature cohort 2.61% (1.58–4.05); bound [1.1%, 46%] | 3.19% (2.44–4.15) | within bounds; overlaps mature cohort |
| VE ≥14 d (TND, onsets from 04-07) | 320/469 vs 6,404/9,838 | crude OR 1.05 (0.91–1.21); MH by health zone × week OR 0.748 (0.643–0.869), VE 25% | OR 0.724 (0.518–1.011), VE 27.6% | within stratified interval; stratification moves OR by 40% |
| Growth before/after vaccination (+14 d lag) | onsets 03-10..23 vs 04-07..19 | r fell by 0.060/d (0.033–0.087); R 1.44–1.55 → 1.27–1.31 | forecast VE-driven + depletion | same direction; not attributable to vaccine (see below) |
| 4-week projection | last complete week 2,944, ratio 2.12 | growth envelope: wk to 04-26 6,249 (5,860–6,665); to 05-17 59,756 | 8,240 then 16,471, 26,779, 31,935 | weeks 1–2 ABOVE envelope; weeks 3–4 within |

Conclusion: The crude checks support the direction and approximate size of Rt, CFR and VE. The projection leaves the naive envelope in two places, and both are explained by data. Early weeks: the crude ratio uses truncated counts, while the nowcast-adjusted week of 04-20 is already 8,780 (8,155–9,442), matching the model's 8,240. Later weeks: the model decelerates below continued growth because of susceptible depletion (effective susceptible fraction 68%, renewal benchmark) and vaccination. That deceleration is a model assumption the data cannot yet confirm.

Known biases of the crude check: the crude Rt uses raw onsets, which are biased low near the cut-off. The crude CFR is biased low while outcomes are pending. The MH VE omits age and sex and uses zone rather than ward. The before/after change is confounded by the testing ceiling and by depletion: positivity rose sharply after 03-24.

## 4. Key assumptions and parameter choices
| # | Assumption or parameter | Value used | Source / evidence | Alternatives considered | Effect if wrong | Tested? |
|---|---|---|---|---|---|---|
| 1 | Generation interval ≈ serial interval | gamma mean 2.76 d (2.62–2.92) | estimated from 408 linked case pairs (contacts sheet) | literature SI mean 3.6 d (Cowling et al. 2009, *Epidemiology* 20:344–347); empirical gamma | Rt 1.34 → 1.47 | yes (`rt/rt_sensitivity_summary.csv`) |
| 2 | Onset→report delay stationary | gamma mean 5.84 d | fitted, truncation-adjusted (`rt/main/reporting_delay_fit.csv`) | last-14-d fit (6.26 d), lognormal | Rt 1.34–1.37 | yes |
| 3 | Headline Rt window ends at last ≥80%-complete day | 2026-04-19 | analyst choice | most recent day (1.44, 1% complete) | recent Rt unreliable | yes |
| 4 | Infection ascertainment ρ | posterior 40.6% (28.3–54.3) | forecast fit | fixed 20–55% | 4-wk cases 59k–127k; peak beds 3.6k–7.2k | yes (scenario) |
| 5 | CHR and LOS in bed model | 15.5%; LOS 8.27 d | fitted (severity, forecast) | joint draws | beds 95% UI widened ~10% | yes (`uncertainty/sens/`) |
| 6 | Susceptible depletion / behaviour constant | SEIRV, no behaviour change | model structure | renewal model 81.6k vs SEIRV 103.7k cases | timing and size of peak | yes (structural) |
| 7 | Immunity lag after vaccination | 14 d | analyst choice; influenza HI antibody responses peak ~2 weeks after vaccination (CDC Pink Book, Influenza chapter) | 18 d (as in severity/forecast skills) | VE 27.6% → 51.2% | yes; **changes conclusion** |
| 8 | TND controls = test-negative alerts represent vaccine coverage in source population | — | design assumption (Jackson & Nelson 2013, *Vaccine* 31:2165) | screening method 37.4% | bias toward or away from null | partly |
| 9 | Serosurvey of contacts represents infection-to-case ratio | IFR 1.58% (1.13–2.19) | contacts only | forecast ρ anchor IFR 1.29% | IFR overstated | yes (range) |
| 10 | Outbreak beds = 840 (facilities sheet) | 840 | data | bed returns | ratio only | no — confirm with bed returns |

Choices made by the analyst (not dictated by the data): 80% completeness cut-off for headline Rt; 7-day Cori window; 14-day immunity lag; TND restricted to onsets with test result; 2,000 LHS draws; 2×-supply scenario as the "expanded vaccination" scenario.

## 5. Diagnostics
Only those that apply to the method used.

| Diagnostic | Threshold | Result | Pass? |
|---|---|---|---|
| Convergence (R-hat, ESS, divergences, or optimiser codes, multiple starts; n/a for closed-form or descriptive) | R-hat < 1.01, ESS > 400 | Forecast MCMC: MAP converged (code 0), ESS 164.8 (single chain, R-hat not available); nowcast GAM converged; Cori closed form (n/a) | PARTIAL: ESS below 400 (passes the audit's 150 threshold) |
| Parameter correlation / identifiability | abs(r) < 0.8, condition number < 1000 | Posterior draws not exported; ρ and transmission are known to trade off (ρ sensitivity changes cases 2×) | NOT CHECKED — ρ weakly identified |
| Fit to data (residuals, influence, predictive checks, calibration) | no pattern; ~95% inside 95% PI | Forecast fit 15 Mar–19 Apr: 72% inside 95% PI on raw onsets; 86% after replacing truncated 04-15..19 counts with the nowcast; remaining misses are early-March over-prediction (`review/diagnostics/`) | PARTIAL |
| Overdispersion | NB dispersion estimated | Nowcast NB-GAM θ = 106.6; Rt overdispersion in `rt/main/incidence.csv` | PASS |
| Method validation (simulation recovery, coverage) | coverage >= 85% | Forecast back-test (2 origins): 14-d 95% PI 100%, 7-d 95% PI 86%, 7-d 50% PI 14%; parameters not refit per origin | FAIL for 50% PI; back-test is leaky (full-data parameters) |
| Monte Carlo error | small vs interval width | MC s.e. of q97.5 peak beds 63 vs width 3,073 | PASS |

## 6. Uncertainty and sensitivity
- Included in the interval: Rt includes Poisson and nowcast uncertainty. Beds include transmission, ascertainment, CHR and LOS, propagated jointly. CFR includes delay-distribution fitting. VE includes sampling error.
- Not included: generation-interval uncertainty in the nowcast skill's Rt (it is in the rt-estimation sensitivity runs). Future behaviour change. Testing-ceiling bias. Unmeasured confounding in VE: the E-value is 1.63 for the point estimate and 1.00 for the CI limit, so modest confounding could remove the effect.
- Sensitivity analyses: Rt 1.28–1.47 across 8 variants, all >1. Peak beds 3,626–7,233 across ρ, Tg and vaccination scenarios, all ≥4× capacity. VE 27.6–51.2% depending on lag. Conclusions on growth and bed shortfall do not change; the VE conclusion does.
- Structural alternatives: Cori and Wallinga–Teunis agree. NB-GAM and chain-ladder nowcasts differ by about 25%. SEIRV and renewal forecasts differ by about 20% in 4-week cases. Severity frameworks agree within 0.3 pp.

## 7. Red flags and open questions
- **Testing ceiling** (positivity 38–57%): confirmed counts increasingly under-represent infections, so Rt and growth are probably biased low. Projections of *confirmed* cases may be too low for infections and possibly too high for confirmed counts if testing saturates.
- **Expanded vaccination scenario shows almost no 4-week benefit** (103.6k vs 104.6k cases): this follows from the 14-day lag and the late horizon, not from absence of vaccine effect. Do not read it as "vaccination does not work".
- **VE depends on the lag definition** and is confounded by reactive targeting: early post-vaccination VE is negative (−28% at 0–6 d), a hallmark of vaccinating hot-spot wards first. Treat VE as provisional.
- **Forecast back-test is weak** (two origins, parameters fit on all data); the 50% intervals are too narrow. Use the forecast for direction and order of magnitude, not exact numbers.
- **Bed occupancy is estimated from the line list** (812 at cut-off by the forecast, 773 by the SitRep, peak 695 by the descriptive estimate). These differ by method and are not bed returns.
- **Modelled occupancy at cut-off (1,350; 1,259–1,441) is about 1.7× the line-list count (812).** Modelled and observed admissions agree up to 04-16 (60 vs 67/day). After that, observed admissions flatten (75 on 04-20, 105 on 04-26). This is consistent with reporting lag: onset→admission is 2.2 d against onset→report 5.8 d, and 68% of admitted cases were admitted before being reported. It may also partly be model over-prediction or a testing ceiling, which cannot be separated without bed returns.
  - The decision-relevant conclusion does not depend on this. If modelled bed demand were 1.7× too high throughout, peak demand would still be about 3,400 beds, 4× capacity.
  - **Daily bed returns are the single most valuable data request.**
- Skill tests for `rt-estimation` fail when run from a path containing a space. They pass from a copy, so results are unaffected.

## 8. Reviewer checklist
- [x] The headline matches the outputs (numbers, dates, units)
- [x] The crude check agrees qualitatively, or the disagreement is explained
- [x] Every key assumption has a source or a sensitivity analysis
- [ ] Diagnostics pass, or failures are explained and their impact assessed — forecast ESS < 400 and 50% PI coverage failure explained, impact: forecast precision overstated
- [x] Data limitations are reflected in which estimates are reported
- [x] What the interval does not include is stated
- [x] The wording does not claim more than the analysis supports (cause,
      precision, recency)

## 9. Verdict
PARTLY JUSTIFIED. These results are justified for decisions:
- sustained growth (Rt > 1);
- the order of magnitude of severity;
- outbreak bed demand exceeding 840 beds within 1–2 weeks.

Each passes its crude check and holds under every sensitivity analysis. The exact 4-week case and bed numbers are not justified to the precision shown, because back-test calibration is poor and ascertainment is weakly identified. VE is not justified as a definitive estimate, because it depends on the immunity-lag definition and on residual confounding. It would become justified with a lag-pre-specified analysis, more follow-up time, and ward-matched controls.
