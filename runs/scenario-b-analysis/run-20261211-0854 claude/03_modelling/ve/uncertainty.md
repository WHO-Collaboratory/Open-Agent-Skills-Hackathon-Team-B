# Uncertainty - vaccine effectiveness (Scenario B)

Main estimate: M1 TND, protected (>= 14 d before onset) vs unvaccinated, VE 27.6% (95% CI -1.1 to 48.2), provisional.

| Source | What it is | How handled | Effect on main estimate |
|---|---|---|---|
| Sampling error | 203 protected records | 95% Wald CI | CI spans -1% to 48% |
| Targeting bias | Campaign went first to wards with cases; recently vaccinated include people already infected | Ward x week FE; VE 0-6 d reported as bias check | VE 0-6 d = -28% (-61 to -3): residual targeting bias or vaccination of already-infected people. Crude VE -133% shows the size of the confounding |
| **Protection lag** | 14 d convention applies to vaccination->infection; onset is ~3 d later | Lag 10/18/21 d sensitivity | **Dominant**: 7.6% (lag 10), 27.6% (14), 51.2% (18), 46.8% (21; very wide). Moves estimate > 20 points |
| Area/time adjustment | Choice of strata | Ward x 3-day: 31.6%; ward + day separate: 35.4%; health zone x week: 6.2% | +/- ~20 points; coarser area adjustment is clearly confounded |
| Unknown status | 1,640 TND records without status or date | Counted as unvaccinated: 27.4% | < 1 point |
| Doses as people | Register counts doses | Controls' vaccination share (9.7%) matches register coverage (9.6%) | Small for M1; affects M3 |
| Reporting incompleteness | Last 13 d of onsets incomplete | Excluded; without exclusion 30.1% (18.1-40.4) | ~3 points |
| Area differences in testing | Positivity among unvaccinated 0-66% by ward-week | Ward x week FE | Not quantifiable further |
| Linkage quality | Serosurvey and SI pairs linked by name | Unique names only; 100% sero linked, 184 SI pairs | Affects M4/M8 only |
| Method disagreement | M3 screening 37.4% (18.5-51.8) shares cases with M1; skill estimates 49-55% use an 18-d lag | Reported side by side; Q1 | See Q1 |
| Methods not run | M2 (5 protected contacts), M4 (0 protected), M6 (0 eligible ward-weeks) | Reported as exploratory/descriptive | No independent confirmation from cohorts or serology yet |
| Detected illness only | VE is against laboratory-confirmed, detected illness | Stated | Unknown |

**Dominant source: the protection lag (and its interaction with targeting bias).** Under any lag the point estimates are positive (except 10 d, which mixes in the negatively biased early days), but the interval only excludes 0 for lags >= 18 d and for the M3 screening method.
