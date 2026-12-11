# Decision brief: Pandemic influenza A(H5N12), Kirmi City

**For:** Ministry of Health, Ostloora: incident management and response leads
**Data:** line list, alerts, vaccination, contacts and facility data to the end of **28 April 2026** (extract 29 April 2026)
**Status:** analytical draft for decision support. Every figure has passed an independent crude check (`04_qa_review/HUMAN_REVIEW.md`, verdict: *partly justified*, see "How sure are we").

---

## Recommended decision

> **Activate hospital surge capacity now.** Expand dedicated outbreak beds from 840 to at least **2,700 within 7 days** and prepare for **about 4,500 by 12 May**. Start daily bed returns from all 30 hospitals immediately to steer the expansion.

**Why:** current transmission is high enough that bed demand will exceed capacity in every scenario modelled, including doubled vaccine supply. The line list already shows at least 812 patients in hospital against 840 outbreak beds (≥97%). Expanded vaccination cannot change bed demand in the next two weeks, because protection takes about 14 days to develop.

| What the evidence shows (95% intervals) | Value |
|---|---|
| Epidemic still growing: reproduction number Rt (to 19 Apr, last complete data) | **1.34 (1.29–1.40)**, probability >1: 100% |
| Cases doubling every | **5.8 days (5.5–6.2)** |
| Confirmed cases expected, next 2 weeks (29 Apr–12 May) | **48,800 (43,900–54,000)** |
| Confirmed cases expected, next 4 weeks (to 26 May) | **104,000 (80,000–128,000)**; plausible range 59,000–127,000 depending on how many infections are detected |
| Peak outbreak beds needed, week 1 / week 2 | **2,650 (2,460–2,850) / 4,410 (3,890–4,900)** |
| Peak outbreak beds needed, weeks 1–4 (all model uncertainties combined) | **5,830 (4,490–7,560)**, 5–9 times current capacity |
| Hospital admissions, next 4 weeks | **15,400 (12,400–19,200)** |
| Deaths expected, next 4 weeks | **2,050 (1,640–2,580)** |
| Of confirmed cases: admitted / die (adjusted for pending outcomes) | **15.5% (14.7–16.3) / 3.2% (2.4–4.2)** |
| Effect of doubling vaccine supply on 4-week bed peak | 5,840 → 5,815: **no meaningful change within 4 weeks** |

The forecast peak is around **14 May**, but this timing is the least certain part of the projection.

## Who and where to prioritise within the surge
- **Children under 5 and adults 65+.** Of confirmed cases, 25% (23–27) of under-5s and 32% (27–37) of adults 65+ are admitted. Fatality among confirmed cases is about 5.7% (3.9–7.4) in under-5s and 5.2% (1.8–8.6) in 65+. Paediatric beds and oxygen need specific planning. School-age and young children have the highest attack rates (17.5 per 1,000 under-5s, against 6.3 in adults 15–64).
- **The referral hospital (Ilvelko, 242 beds)** is already at or above capacity on line-list estimates. Half its patients come from other wards, so step-down and transfer capacity is needed across zones.
- **Lifelo and Mita zones** carry the most cases now. Dabel's rate is 29.7 per 1,000 (28.3–31.1). **The model expects Ostan and Renren to catch up in May** (each about 20,000–23,000 cases over 4 weeks). Ostan currently has the lowest detection.

## Actions that make the decision work
1. **Daily bed returns** (occupied, free, discharges) from all 30 hospitals. The bed estimates come from the line list and models; bed returns are the most valuable missing data.
2. **Reinforce alert investigation** in the 14 wards investigating under 90% of alerts (lowest: Dateri, Velbelfe, Feumlo, Feka). Clear testing for the 1,928 suspected cases awaiting a result. Test positivity has reached 38–57%, a sign that testing is saturating and cases are being missed.
3. **Keep vaccinating at full supply,** prioritising high-incidence, low-coverage wards (Nosmi: 10% coverage) and the groups most often admitted. Vaccination matters for the course of the epidemic after mid-May: the model attributes about 23,000 fewer cases over 4 weeks to the campaign so far. It will not relieve hospitals in the next 2 weeks.

## How sure are we
- **Robust:** the epidemic is growing (every method and sensitivity analysis gives Rt > 1), and bed demand will exceed 840 within 1–2 weeks. Even the most optimistic alternative gives at least 3,600 beds. If the model over-states demand by the largest discrepancy seen against the line list, demand is still about 3,400 beds.
- **Less certain:** exact case and bed numbers beyond 2 weeks, and the peak date. The forecast back-test is weak (two test points), and the share of infections detected is poorly known. Use the 2-week figures for planning and re-forecast weekly.
- **Not yet known: whether the vaccine protects well.** Estimated effectiveness against detected illness is **28% (−1 to 48)** and not statistically clear. It rises to 51% (11–73) when counting protection from day 18. The estimate is confounded by vaccinating outbreak wards first. Do not base supply decisions on this number yet.

## Key data caveats
- **Recent counts are incomplete.** Cases with onset after about 18 April are still being reported (median onset-to-report delay 5 days, with a tail to 13+ days). **The apparent fall in the last days of the epidemic curve is not a decline.**
- **Records:** 52,957 rows contained 1,285 duplicates; 51,672 records remain (briefing: 51,673). Deaths: 120 after removing 2 duplicated records (briefing: 122).
- **Fatality figures are uncertain:** 44% of confirmed cases have no outcome yet. The crude 1.3% understates fatality and the adjusted 3.2% is the better estimate. The infection fatality ratio (1.3–1.6%) comes from a serosurvey of contacts only and is an upper bound.
- **Serial interval** (2.8 days) and all delays were estimated from these data. No external parameters drive the headline results.

---
*Sources: `02_descriptive/STAGE2_SUMMARY.md`; `03_modelling/STAGE3A_SUMMARY.md`, `STAGE3B_SUMMARY.md`; `04_qa_review/uncertainty/uncertainty_register.md`; full methods in `technical_report.md`.*
