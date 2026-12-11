# Modeling Assumptions Register — Clinical Severity Estimates

> **Generated:** 2026-12-11 · **Cut-off:** 2026-04-28 · **Model tier:** Full Clinical Severity Suite · **Total assumptions logged:** 12 (3 flagged `Requires-Human-Review`)

Machine-readable register: `outputs/modeling_assumptions.csv`

## Summary by Basis & Verification Status

| Basis | Count | Status | Count |
|---|---:|---|---:|
| Empirical (data-estimated) | 6 | Verified | 5 |
| Prior / Literature | 1 | Sensitivity-Tested | 1 |
| Structural / Mathematical | 3 | Cross-Checked | 3 |
| Operational / Policy | 2 | **Requires-Human-Review** | **3** |
| Fallback (absent data) | 0 | **Total** | **12** |

## Priority Items Requiring Human Review Before Release

- **[S02 — Missingness & Blanking]** Missing outcome labels among records with a recorded date_outcome are Missing Completely at Random (MCAR) (*Value/Spec:* Empirical outcome blanking p_blank_out = 5.96%; date_outcome blanking p_blank_dt = 5.73%) — **Reviewer action:** Check with data team whether outcome blanking is truly random across deaths vs recoveries
- **[S06 — Length of Stay]** Hospital length of stay (LOS) uses clinical date_outcome as a proxy for physical discharge date (*Value/Spec:* Admission -> Death / Recovery intervals fitted via right-truncated MLE) — **Reviewer action:** Cross-check modeled LOS against physical hospital admission/discharge registers
- **[S09 — Fatal Capture Rate]** Baseline IFR assumes 100% fatal-case capture among confirmed cases (with sensitivity down to city alert investigation rate) (*Value/Spec:* 2D grid in ifr_ihr_sensitivity.csv spans rho in [15%, ceiling] x fatal capture (100% vs city alert investigation rate)) — **Reviewer action:** Verify community mortality surveillance completeness for uncaptured fatal cases

## Complete Assumptions Register

### Data & Deduplication

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| S01 | Partial duplicate linelist records arise from random field blanking and are merged via staged 7-key union-find | Raw=52,957 -> Exact=52,475 -> Staged 7-key=51,672 (merged 1,285) | Empirical | Benchmarked against exact unique() in severity_benchmarks.csv | Double-counts cases and biases severity denominators if duplicates remain | Confirm deduplicated case/death totals match surveillance master line list | Verified |

### Missingness & Blanking

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| S02 | Missing outcome labels among records with a recorded date_outcome are Missing Completely at Random (MCAR) | Empirical outcome blanking p_blank_out = 5.96%; date_outcome blanking p_blank_dt = 5.73% | Structural | Cross-checked via IPW Aalen-Johansen and complete early cohorts | Under- or over-estimates CFR if deaths are blanked more or less often than recoveries | Check with data team whether outcome blanking is truly random across deaths vs recoveries | Requires-Human-Review |

### Right-Truncation & Delays

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| S03 | Onset-to-death and onset-to-admission delays follow stationary right-truncated Gamma/Weibull/Lognormal distributions | Primary Gamma Onset->Death CFR=3.19%; Weibull & Lognormal cross-checked; truncation bound T_end - t_onset + 0.5 | Empirical | Cross-checked Gamma vs Weibull vs Lognormal + IPW Aalen-Johansen (spread <= 1.0 pp) | Biases delay-adjusted CFR if clinical progression speeds up or slows down mid-outbreak | Monitor onset-to-death delay if hospital care capacity deteriorates | Cross-Checked |

### Competing Risks

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| S04 | Censoring at the data cut-off date is non-informative in the IPW Aalen-Johansen competing-risks estimator | IPW weight w = 1/(1 - p_blank_out) on known resolved cases; blanked-outcome resolved excluded; AJ-IPW CFR=2.94% (gap=0.65 pp) | Structural | Verified /Gamma CFR - AJ-IPW CFR/ <= 1.0 pp (Gate S5 & M6) | Biases Aalen-Johansen CIF if late-onset cases have systematically different follow-up | Confirm Gamma and IPW Aalen-Johansen CFRs remain aligned within 1 pp | Cross-Checked |

### Hospitalization Definition

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| S05 | True hospitalization status is defined by !is.na(hospital) rather than !is.na(date_admission) | CHR=15.48% via !is.na(hospital) (has_hospital=TRUE, has_date_admission=TRUE) | Empirical | Benchmarked against naive !is.na(date_admission) in severity_benchmarks.csv | Underestimates CHR by ~5% if blanked admission dates are used instead of hospital name | Verify hospital field completeness with hospital surveillance focal points | Verified |

### Length of Stay

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| S06 | Hospital length of stay (LOS) uses clinical date_outcome as a proxy for physical discharge date | Admission -> Death / Recovery intervals fitted via right-truncated MLE | Operational | Untested against physical hospital discharge logs -- flagged for human review | Over- or under-states physical bed-days if clinical outcome date differs from discharge | Cross-check modeled LOS against physical hospital admission/discharge registers | Requires-Human-Review |

### Case Classification

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| S07 | Primary outbreak CFR/CHR/HFR exclude 'Not a case' alerts and keep suspected cases separate in reconciliation | Confirmed=8,640 (deaths=116), Suspected=1,928 (deaths=4), Not-a-case=41,104 (deaths=46) | Empirical | Full reconciliation exported in non_case_and_suspected_deaths_reconciliation.csv | Dilutes CFR if non-cases are mixed in or undercounts deaths if suspected deaths are missed | Review suspected-case deaths once pending lab tests are finalized | Verified |

### Ascertainment (IFR/IHR)

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| S08 | City-wide infection ascertainment rho follows the linked forecast posterior (or serosurvey-anchored prior), below the watched-contact ceiling | rho source=Serosurvey-anchored prior: median=35.0% [95% CrI 20.0%-50.0%]; watched-contact serosurvey ceiling=49.6% -> IFR=1.09% | Prior | Continuous IFR/IHR sensitivity curves (fig3 Panel C) + ifr_ihr_sensitivity.csv | Proportionally scales IFR and IHR (dominant driver of infection-level uncertainty) | Cite IFR/IHR alongside the rho sensitivity band in ifr_ihr_sensitivity.csv | Sensitivity-Tested |

### Fatal Capture Rate

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| S09 | Baseline IFR assumes 100% fatal-case capture among confirmed cases (with sensitivity down to city alert investigation rate) | 2D grid in ifr_ihr_sensitivity.csv spans rho in [15%, ceiling] x fatal capture (100% vs city alert investigation rate) | Operational | Explicitly tabulated across fatal capture scenarios in ifr_ihr_sensitivity.csv | Underestimates IFR if community deaths outside surveillance go unrecorded | Verify community mortality surveillance completeness for uncaptured fatal cases | Requires-Human-Review |

### Age Severity Curve

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| S10 | Continuous age-specific CHR and CFR follow smooth non-linear U-shaped thin-plate spline GAMs | REML thin-plate spline GAM (k=10): dAIC_CFR=-10.6, dAIC_CHR=-174.0 vs linear-age GLM | Empirical | Benchmarked against naive linear-age GLM (dAIC) in severity_benchmarks.csv | Misses pediatric/geriatric bimodal risk if linear age trend is forced | Inspect fig2_age_severity_curves.png for pediatric (0-4) and geriatric (65+) risk | Verified |

### Causal Vaccine Effectiveness

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| S11 | Hospitalized Test-Negative Design (TND) adjusted for age, sex, zone, and onset week removes reactive targeting & post-onset deferral bias | Vacc >=18d pre-onset (post-onset vacc reclassified unvacc): Hosp TND VE=54.6% vs crude=25.8% | Empirical | Benchmarked against confounded crude line-list VE in severity_benchmarks.csv | Severe confounding (even negative VE) if reactive ward targeting or post-onset deferral is ignored | Confirm vaccination date accuracy and 1-dose vs 2-dose definitions | Cross-Checked |

### Uncertainty Propagation

| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |
|---|---|---|---|---|---|---|---|
| S12 | Uncertainty reflects 1,000-draw joint parametric bootstrap (delay + blanking + binomial) and 2,000-draw MC for IFR/IHR | B=1,000 joint bootstrap draws (CFR/CHR/HFR) + M=2,000 MC draws (IFR/IHR); seed=20260429 | Structural | CI widths audited for anti-gaming bounds (0.05..15.0 pp) in Gate M7 | Understates uncertainty if unmodeled structural biases dominate sampling error | Verify 12/12 severity checks and modeling_audit_summary.csv before release | Verified |

