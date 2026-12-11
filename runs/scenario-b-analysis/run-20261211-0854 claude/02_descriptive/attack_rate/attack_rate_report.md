# Attack rates (skill b2-attack-rate)

**Inputs:** processed workbook (sheets linelist, population, contacts, serosurvey, alerts), `areas.geojson`, `health_zones.geojson`.
Cut-off 28 Apr 2026. Denominators come from the census `population` sheet, 857,900 people. This equals the sum over `areas.geojson`; the briefing rounds it to 858,000.

**Audit** (`attack_rate_audit.csv`): 52,957 rows were de-duplicated to 51,684 records (`../dedup_audit.csv`).
41,114 Not a case records were excluded from all numerators. The primary numerator is 8,642 confirmed cases; the sensitivity numerator adds suspected cases, giving 10,570.
Among the 10,570 eligible cases, 554 have missing age (456 of them confirmed), 594 have missing sex, and none has missing ward.
Ward sums equal the city total for both cases and population. Confirmed AR is at most the confirmed+suspected AR in every stratum.

**Methods:**
- AR = cases / population, with Wilson 95% CIs, reported as % and per 1,000.
- Attack rate ratios (ARR) use Katz log CIs. References: age 15-64, and the lowest-rate zone (Ostan) for zones.
- Direct age standardisation over 4 age groups (0-4, 5-14, 15-64, 65+), weighted by the city population, with Fay-Feuer gamma CIs. Cases with missing age are excluded from the standardised AR only, so it is slightly lower than the crude AR.
- Sex-specific ARs were not computed because the population is not stratified by sex. Only case shares are given.

**Results (confirmed, per 1,000):**

| stratum | cases | crude AR (95% CI) | conf+susp AR (95% CI) | age-standardised AR (95% CI) | ARR vs Ostan (95% CI) |
|---|---:|---|---|---|---|
| Kirmi City | 8,642 | 10.07 (9.86-10.29) | 12.32 (12.09-12.56) | 9.54 (9.34-9.75) | |
| Lifelo | 2,613 | 14.18 (13.65-14.73) | 16.57 (16.00-17.16) | 13.47 (12.95-14.01) | 2.47 (2.30-2.65) |
| Mita | 2,314 | 12.53 (12.03-13.05) | 14.94 (14.40-15.51) | 11.85 (11.36-12.36) | 2.18 (2.03-2.35) |
| Renna | 1,272 | 9.44 (8.93-9.97) | 11.90 (11.33-12.49) | 8.94 (8.44-9.46) | 1.64 (1.52-1.78) |
| Renren | 1,377 | 8.18 (7.76-8.62) | 10.31 (9.84-10.81) | 7.71 (7.30-8.14) | 1.43 (1.32-1.54) |
| Ostan | 1,066 | 5.74 (5.40-6.09) | 7.62 (7.24-8.03) | 5.44 (5.11-5.79) | ref |

**Top wards** (crude AR, confirmed, per 1,000):
- Feka 33.1 (24.6-44.3). Only 43 cases in a population of 1,300, so the CI is wide.
- Dabel 29.7 (28.3-31.1). 1,575 cases; this is where the index case lived.
- Nosmi 16.8 (13.9-20.4), almost tied with Ilvelko 16.8 (16.0-17.7).

Age standardisation does not change the ranking much. Lowest: Vami 2.7 and Mimo 3.1. Full table: `attack_rates_geo.csv`.

**Age** (`attack_rates_age.csv`, confirmed, per 1,000):

| age group | AR (95% CI) | ARR vs 15-64 (95% CI) |
|---|---|---|
| 0-4 | 17.5 (16.7-18.4) | 2.78 (2.62-2.95) |
| 5-14 | 15.7 (15.1-16.3) | 2.49 (2.37-2.62) |
| 15-64 | 6.3 (6.1-6.5) | ref |
| 65+ | 6.7 (6.1-7.4) | 1.07 (0.97-1.19) |

Children carry the highest notified burden.

**Sex:** 49.2% of confirmed cases are female (48.1-50.2), 45.1% male, and 5.7% have sex unknown (`cases_by_sex.csv`).

**Secondary attack rates** (`secondary_attack_rates.csv`), from 6,354 traced contacts with 582 who became cases:
- Clinical SAR, excluding the 792 contacts lost or unknown: **10.5% (9.7-11.3)**.
- Lower bound over all contacts: **9.2% (8.5-9.9)**.
- 4,980 contacts are still under follow-up (right-censored), so both are underestimates.
- By contact age: 0-4: 20.8%, 5-14: 17.1%, 15-64: 6.6%, 65+: 8.1%. No sex difference (f 10.3%, m 10.7%).
- By zone: from Ostan 8.1% to Mita 12.5%. Wards with fewer than 20 contacts were suppressed.
- Contacts vaccinated at least 14 d before first contact: 3.5% (2.0-6.2), against 11.3% (10.4-12.3) for unvaccinated contacts. This is descriptive only. It is NOT a vaccine-effectiveness estimate (confounding, follow-up time).
- Serosurvey (n=542): apparent seropositivity 26.8% (23.2-30.6). The Rogan-Gladen infection SAR is **29.8% (25.5-34.0)**, using Se 0.873 and Sp 0.989 from the data dictionary, with a bootstrap of 2,000. Uncertainty in Se and Sp is not propagated.
- The infection SAR is about 3 times the clinical SAR. Most infected contacts are never notified, so ascertainment is low.

**Surveillance context:** investigated / alerts ranges by ward from 0.82 (Dateri) to 1.00, and tested / validated from 0.69 to 0.83 (`../surveillance/`).
The high-AR wards Dabel and Ilvelko have high investigation (0.95 and 1.00). Some of the gradient between zones (Ostan lowest)
may come from lower investigation in Ostan wards (0.82-0.84).

**Figures:**
- `fig_attack_rate_by_ward.png`
- `fig_attack_rate_choropleth.png`: crude and age-standardised maps.
- `fig_attack_rate_by_age.png`
- `fig_sar_comparison.png`

**Limits:**
- These are notified, not infection, attack rates. Ascertainment differs by ward.
- Suspected cases and contacts still under follow-up bias recent rates downward.
- The denominator is static.
- Vaccinated versus unvaccinated comparisons carry immortal-time bias.
- Contacts are linked by name.

**Human review:** check the small cells in Feka (pop 1,300), Koli and Torve (0 contact cases) before sharing.
