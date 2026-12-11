# Epidemiological Severity Estimates: {{outbreak_title}}

- **Data cut-off**: End of **{{cutoff_date}}** (source: `{{input_path}}`)
- **Base dataset**: Deduplicated line list (**{{dedup_rows}}** records after merging {{merged_rows}} partial duplicates: **{{confirmed}} confirmed**, **{{suspected}} suspected**, **{{not_a_case}} ruled out**; **{{deaths_conf}} confirmed + {{deaths_susp}} suspected deaths**, plus {{deaths_not}} deaths among ruled-out records).
- **Data governance**: Aggregates only; no personal identifiers (names or record IDs) appear in any output.

---

## 1. Executive Summary — The Full Severity Pyramid

State clearly why naive fatality ratios (`{{naive_cfr_all}}%` of all confirmed; `{{naive_cfr_res}}%` of resolved) are downward-biased (pending outcomes, slower onset-to-death vs onset-to-recovery, and `{{p_blank_out}}%` random outcome blanking).

| Severity Metric | Primary Estimate [95% CI / CrI] | Method & Denominator | Cross-Validation / Context |
|---|---:|---|---|
| **Infection Fatality Ratio (IFR)** | {{ifr_med}}% [{{ifr_lo}}–{{ifr_hi}}%] | {{rho_source}} × delay+blank-adj CFR | Sensitivity range across $\rho \in [20\%, \text{sero ceiling}]$ |
| **Infection Hospitalization Ratio (IHR)** | {{ihr_med}}% [{{ihr_lo}}–{{ihr_hi}}%] | {{rho_source}} × delay-adj CHR | Sensitivity range across $\rho$ |
| **Case Hospitalization Ratio (CHR)** | {{chr_est}}% [{{chr_lo}}–{{chr_hi}}%] | Delay-adjusted via `hospital` (not `date_admission`) | Exact effective denominator |
| **Case Fatality Ratio (CFR)** | {{cfr_est}}% [{{cfr_lo}}–{{cfr_hi}}%] | Delay+blank-adj Gamma (1,000-draw bootstrap) | Weibull, Lognormal, IPW Aalen-Johansen, complete cohorts *(Naive biased: {{naive_cfr_all}}% / {{naive_cfr_res}}%)* |
| **Hospital Fatality Ratio (HFR)** | {{hfr_est}}% [{{hfr_lo}}–{{hfr_hi}}%] | Delay+blank-adj among admitted confirmed | Adm→Death Weibull & IPW Aalen-Johansen |
| **Non-Hospitalized CFR** | {{nh_cfr_est}}% [{{nh_cfr_lo}}–{{nh_cfr_hi}}%] | Delay+blank-adj among non-admitted confirmed | Share of confirmed deaths without recorded admission |

Source: [severity_pyramid_summary.csv](outputs/severity_pyramid_summary.csv)

![CFR Estimator Comparison and Competing-Risks Curves](figures/fig1_severity_methods_and_pyramid.png)

---

## 2. Age-Specific Severity Profile

Source: [severity_by_age.csv](outputs/severity_by_age.csv)

| Age Group | Confirmed (with onset) | Admitted | Obs. Deaths | Delay-Adj. CHR [95% CI] | Delay+Blank-Adj. CFR [95% CI] | HFR [95% CI] | Implied IHR [95% CrI] | Implied IFR [95% CrI] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| {{populate_0_4_to_65plus_and_Unknown_from_severity_by_age_csv}} | | | | | | | | |

Summarize fine-band peaks (e.g., ages 1–2 and 75+) and conditional HFR selection patterns.

![U-Shaped Continuous Age Severity Curves](figures/fig2_age_severity_curves.png)

---

## 3. Clinical Progression Timelines & Hospital Mortality

Source: [clinical_progression_delays.csv](outputs/clinical_progression_delays.csv)

| Clinical Interval | Best-AIC Family | $n$ | RT-Adjusted Mean [95% CI] | SD | Median | 95th Pct |
|---|---|---:|---:|---:|---:|---:|
| {{populate_best_aic_rows_from_clinical_progression_delays_csv}} | | | | | | |

Summarize referral hospital vs local hospital HFR (unadjusted and age/sex-adjusted RRs with CIs) and non-hospitalized deaths (counts, zone distribution, onset-to-reporting delay).

---

## 4. Clinical Risk Factors, Handoff & Death Reconciliation

Sources: [severity_stratified_risk_factors.csv](outputs/severity_stratified_risk_factors.csv) | [non_case_and_suspected_deaths_reconciliation.csv](outputs/non_case_and_suspected_deaths_reconciliation.csv) | [ifr_ihr_sensitivity.csv](outputs/ifr_ihr_sensitivity.csv)

- **Sex, health zone & calendar time**: Report adjusted CHR ORs and CFR RRs with 95% CIs and p-values.
- **Downstream handoff & VE boundary**: Export `outputs/severity_handoff.json` for `forecasting --severity-file`. Causal vaccine effectiveness against hospitalized disease belongs to `intervention-effectiveness` (never embedded here).
- **Death reconciliation**: Reconcile confirmed + suspected deaths in the deduplicated line list, and document deaths among "Not a case" records separately so background mortality is never mixed into outbreak CFR.

![Clinical Progression Delays, Risk Factors, and IFR/IHR Sensitivity](figures/fig3_clinical_delays_and_risk_factors.png)

---

## 5. Limitations & Human Review Checklist

1. **Ascertainment uncertainty for IFR/IHR**: Quote full sensitivity grid across $\rho$ and fatal-case capture rate.
2. **Random blanking assumption**: State empirical blanking rate and MCAR check.
3. **Hospital capacity strain**: Note whether severity was stable up to cut-off and flag potential HFR increase under bed saturation.
4. **Clinical outcome vs discharge**: Note `date_outcome` may differ from physical discharge and comorbidities are unrecorded.
