# Uncertainty register: Scenario B (H5N12, Kirmi City), cut-off 2026-04-28

Skill: `uncertainty-analysis` (scripts `params_from_ci.R`, `sensitivity.R run`, `bias_analysis.R evalue`, run unmodified).
Analysis types: transmission (Rt, growth), severity (CFR/CHR/IFR), projection (cases, beds), intervention effect (VE, test-negative design).
Decision thresholds: R = 1; outbreak bed capacity = 840 beds; VE = 0 (any protection) and VE = 50%.

## 1. Register

| # | Source | Type | Affects | Likely size | Handling | Result |
|---|---|---|---|---|---|---|
| 1 | Reporting delay (onset→report, gamma, mean 5.84 d, 5.71–5.97) | fitted input | nowcast, Rt last 10 d | moderate for last 7 d | propagate (nowcast draws) + sensitivity (lognormal, 14-d window) | Rt 1.34–1.37; conclusion R>1 unchanged |
| 2 | Generation interval (serial interval from 408 linked pairs, mean 2.76 d, 2.62–2.92) | fitted input | Rt, growth→R | small–moderate | sensitivity: empirical gamma, SI-as-GI, literature (Cowling et al. 2009, *Epidemiology* 20:344, mean 3.6 d) | Rt 1.34–1.47; all P(R>1)=1 |
| 3 | Right truncation of recent onsets | data | Rt, epi curve, CFR | large for last 7–10 d | headline Rt restricted to ≥80% complete days (≤04-19); nowcast Bayesian + chain-ladder alternative | last-week onsets 8,983 (7,566–10,607) vs chain-ladder 6,865 (5,671–8,332): **structural disagreement ~25%**, reported side by side |
| 4 | Ascertainment change (positivity 2.9%→38% while tests ×1.28) | measurement/selection | Rt, forecast | moderate, direction: Rt biased toward 1 | limitation + flag (`rt/ascertainment/`) | Rt likely an under-estimate of infection Rt |
| 5 | Infection ascertainment ρ (forecast SEIRV, 40.6%, 28.3–54.3) | fitted, weakly identified | 4-wk cases, beds | **dominant for cases** | propagated in forecast posterior + scenario ρ=20–55% | 4-wk cases 59k–127k; peak beds 3,626–7,233 — all ≥4× capacity |
| 6 | CHR (15.48%, 14.69–16.27) | fitted input | admissions, beds | small | **propagated here** (forecast fixed it) | 6% of variance in admissions |
| 7 | Hospital LOS (8.27 d, 7.27–9.40) | fitted input | beds | moderate | **propagated here** (forecast fixed it) | 23% of variance in excess beds |
| 8 | Model structure (SEIRV vs renewal) | structural | 4-wk cases | moderate | multi-model table §3 | 103.7k vs 81.6k; both far above capacity |
| 9 | Outcome blanking + pending outcomes | missing data | CFR, HFR | large for naive CFR | delay-adjusted estimator + competing-risk alternative | CFR 3.19% (2.44–4.15) vs 2.94%: agree within 0.3 pp |
| 10 | Serosurvey of contacts only (not random) | selection | IFR, IHR | large, direction: IFR upper bound | scenario: forecast ρ anchor | IFR 1.58% vs 1.29%; reported as range |
| 11 | Unmeasured confounding in TND VE (reactive targeting of hot-spot wards; health-seeking) | confounding | VE | potentially large | bias analysis (E-value) + ward×week FE | E-value 1.63 for point estimate, 1.00 for CI (already includes null) |
| 12 | Immunity lag definition (14 vs 18 d) | analytic choice | VE | large | sensitivity | VE 27.6% (−1.1 to 48.2) at 14 d vs 51.2% (10.6–73.4) at 18 d: **conclusion depends on choice** |
| 13 | Deduplication rule | data processing | all counts | small (0.4%) | multi-rule comparison | 51,672–51,865 records; briefing 51,673 |
| 14 | Forecast back-test only 2 origins, parameters fit on full data | validation | forecast calibration | unknown | limitation | 7-d 50% PI coverage 14%: intervals likely too narrow |
| 15 | Bed capacity denominator (840 outbreak beds from `facilities`) | fixed input | bed ratio | small | limitation; confirm with bed returns | — |

Nothing is silently ignored: rows 4, 14 and 15 are limitations that cannot be quantified from the data.

## 2. Joint propagation: peak bed demand (weeks 1–4)

The forecast skill's bed intervals contain transmission/ascertainment uncertainty only, with CHR and LOS fixed at point estimates. Here they are drawn jointly (2,000 Latin hypercube draws; inputs fitted with `params_from_ci.R`, max mismatch 3.7%), with peak beds scaled by (CHR/CHR₀)×(LOS/LOS₀) — `bed_model.R`.

| Output | Median | 95% UI | P(> threshold) | MC s.e. of q97.5 |
|---|---|---|---|---|
| Peak outbreak beds needed, weeks 1–4 | 5,827 | 4,487–7,560 | P(>840) = 1.00 | 63 |
| Ratio to 840 outbreak beds | 6.9× | 5.3–9.0× | P(>1) = 1.00 | 0.07 |
| Admissions, weeks 1–4 | 15,443 | 12,426–19,154 | — | 125 |

The interval widens about 10% compared with the forecast's own interval (4,628–7,287). What drives it: transmission/ascertainment 71% of variance, LOS 23%, CHR 4% (`sens/sensitivity_indices.csv`, `sens/tornado.csv`). Better LOS data (bed returns with discharge dates) would narrow it most after transmission.

**Threshold analysis:** to bring peak demand under 840 beds, the product of transmission × CHR × LOS would have to be about 7× lower than estimated. That is far outside every structural and ascertainment alternative considered (lowest: 3,626 beds at ρ=20%). **The conclusion "bed demand will exceed outbreak capacity within 2 weeks" is robust to every source in this register.**

## 3. Structural and analytic alternatives

| Quantity | Primary | Alternatives | Agree on decision? |
|---|---|---|---|
| Rt (latest reliable, 04-19) | Cori 1.34 (1.29–1.40) | WT 1.35; infection-date 1.34; report-date 1.37; SI literature 1.47; confirmed-only 1.28 | Yes, all >1 with P=1 |
| Last-week onsets (nowcast) | 8,983 (7,566–10,607) | chain-ladder 6,865 (5,671–8,332) | Direction yes; size differs ~25% |
| 4-week cases | SEIRV 103.7k (79.9–127.3k) | renewal 81.6k; ρ 20–55% 59–127k | Yes (all imply sustained growth) |
| CFR | 3.19% (2.44–4.15) | competing-risk 2.94%; resolved 2.38% (biased low); naive 1.34% (biased low) | Adjusted methods agree within 0.3 pp |
| VE (TND, any infection) | 27.6% (−1.1 to 48.2), lag 14 d | lag 18 d 51.2% (10.6–73.4); screening 37.4% (18.5–51.8); hospitalised TND 55.0% (30–70) | **No:** whether VE is significant depends on lag and outcome definition |

## 4. What the intervals do not include
- Future changes in behaviour, school closures, or testing policy (forecast assumes current contact patterns).
- Changing ascertainment beyond the fitted ρ (row 4).
- Unmeasured confounding in VE beyond the E-value bound (row 11).
- Miscalibration of the forecast (row 14): the reported 95% intervals should be treated as too narrow.

## 5. Stop conditions (skill step 9)
- **VE:** plausible analytic choices reach different conclusions (significant vs not). VE is therefore reported as **provisional, with scenarios**, not as a single interval for decisions.
- **4-week case totals:** the totals are dominated by the weakly identified ascertainment ρ. They are reported as a scenario range. The bed-capacity conclusion holds across that whole range.
