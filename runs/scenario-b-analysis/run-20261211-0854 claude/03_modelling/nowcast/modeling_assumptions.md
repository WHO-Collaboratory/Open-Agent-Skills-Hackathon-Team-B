# Modeling Assumptions Register — Real-Time Outbreak Nowcast

> **Generated:** 2026-12-11 · **Cut-off:** 2026-04-28 · **Model tier:** Tier 2: Multi-Method Reporting-Triangle Nowcast (NB-GAM + Chain-Ladder + Dual Rt + 5 regions) · **Total assumptions logged:** 10 (2 flagged `Requires-Human-Review`)

Machine-readable register: `outputs/modeling_assumptions.csv`

## Priority Items Requiring Human Review Before Release

- **[N04 — Pending Lab Tests]** Reporting days with >5% pending suspected cases are unfinalized; recent finalized test positivity applies to pending tests (*Value/Spec:* Finalized cutoff T_final=2026-04-26 (2d before T_cutoff); recent test positivity=46.4%) — **Reviewer action:** Confirm with lab focal point whether pending suspected specimens have typical positivity
- **[N05 — Date Blanking (MCAR)]** Missing date_onset or date_reporting among confirmed cases is Missing Completely at Random (MCAR) (*Value/Spec:* p_blank_onset=5.4%, p_blank_rep=5.7% -> inflation factor=1.057) — **Reviewer action:** Check with data entry team whether missing onset/reporting dates are random across days

## Complete Assumptions Register

### Data & Deduplication

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| N01 | Partial duplicate records arise from random field blanking and are merged via 7-key union-find | Raw=52,957 -> Dedup=51,716 (merged 1,241) | Empirical | Verified against raw/exact counts in run_metadata.csv | Inflates counts if partial duplicates remain | Confirm deduplicated confirmed count aligns with surveillance master line list | Verified |

### Reporting Delay Stationarity

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| N02 | Onset-to-reporting delay distribution is approximately stationary over the recent nowcast window | Median delay=4.0d, 95th=10.0d; max recent-vs-all PMF drift=0.003 | Empirical | Recent 21d vs all-history delay drift audited in reporting_delay_distribution.csv | Under-predicts recent days if reporting slows down during surge (or over-predicts if reporting speeds up) | Inspect fig2 Panel A for delay drift; check if lab turnaround slowed this week | Cross-Checked |

### Max Delay Truncation

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| N03 | Reporting delays exceeding D_max days contribute negligible mass (<1%) to total incidence | D_max=13 days (99th pct of observed delays; sensitivity tested at 10d & 17d) | Empirical | Sensitivity tested across D_max-3 and D_max+4 in sensitivity_and_scenarios.csv | Slightly under-estimates total if long >D_max tail delays grow | Increase --max-delay if >2% of cases report after D_max | Sensitivity-Tested |

### Pending Lab Tests

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| N04 | Reporting days with >5% pending suspected cases are unfinalized; recent finalized test positivity applies to pending tests | Finalized cutoff T_final=2026-04-26 (2d before T_cutoff); recent test positivity=46.4% | Operational | Sensitivity tested across +/-10 pp positivity in sensitivity_and_scenarios.csv | Biases final 1-2 days if pending lab backlog has different positivity than recent finalized tests | Confirm with lab focal point whether pending suspected specimens have typical positivity | Requires-Human-Review |

### Date Blanking (MCAR)

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| N05 | Missing date_onset or date_reporting among confirmed cases is Missing Completely at Random (MCAR) | p_blank_onset=5.4%, p_blank_rep=5.7% -> inflation factor=1.057 | Structural | Binomial variance of date completeness propagated in B=400 bootstrap draws | Biases absolute level if blanking is concentrated in recent days or specific wards | Check with data entry team whether missing onset/reporting dates are random across days | Requires-Human-Review |

### Primary NB-GAM Structure

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| N06 | Log expected triangle counts decompose additively into smooth onset trend, smooth delay curve, and day-of-week effect | mgcv::gam REML NB (theta=106.6, converged=TRUE, B=400 draws); epinowcast fallback | Structural | Cross-checked against non-parametric Mack Chain-Ladder and retrospective WIS | Spline edge extrapolation over >2 unfinalized days can widen uncertainty or overshoot turning points | Inspect final 2 days of fig1 Panel A (widest PI) alongside un-truncated alerts | Verified |

### Chain-Ladder Independence

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| N07 | Mack Chain-Ladder multiplicative delay factors are independent across onset cohorts | Chain-Ladder 7d=6865 vs NB-GAM 7d=8983 (diff=23.6%) | Structural | Evaluated head-to-head in nowcast_benchmarks.csv | High variance on the very last day when F(0) is very small | Confirm NB-GAM and Chain-Ladder 7d totals agree within <=25% | Cross-Checked |

### Alerts Cross-Check

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| N08 | Excess validated alerts (when present) provide an un-truncated external benchmark for onset trend | Spearman corr(NB-GAM nowcast, excess validated alerts) = 0.981 | Empirical | Plotted on fig1 Panel A and correlated in run_metadata.csv | Divergence indicates surveillance testing saturation or definition shift | Investigate immediately if alerts and linelist nowcast diverge | Cross-Checked |

### Real-Time Rt (Cori & EpiNow2)

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| N09 | Serial interval and incubation delay used for Cori and EpiNow2 Rt are stationary over the observed wave | Empirical contact pairs (n=183, mean=2.83d, SD=1.43d) / EpiNow2=NA, Cori(nowcast)=1.38 vs Naive Cori(raw)=0.63 | Empirical | Cross-checked EpiNow2 vs Cori on nowcast vs Naive Cori on raw onset | Shifts Rt magnitude if true serial interval differs from assumed/estimated SI | Never use unadjusted raw-onset Rt for outbreak control decisions | Cross-Checked |

### Retrospective Evaluation

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| N10 | Retrospective ground truth at T_cutoff-14d and T_cutoff-10d is >=99% complete by T_cutoff | Zero-leakage T_eval=2026-04-14: NB-GAM WIS=13.3 vs Raw Onset=117.2 (relWIS=0.113, 95%PI=90%) | Structural | Strict date_reporting <= T_eval censoring audited by M3 | Slightly understates ground truth if >1% of reports arrive after D_max | Review 10-day retrospective WIS and 95% PI coverage in nowcast_benchmarks.csv | Verified |

