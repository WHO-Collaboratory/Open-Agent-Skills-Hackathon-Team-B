# Questions for review - vaccine effectiveness (Scenario B)

Results stay **provisional** until these are answered. Defaults used now are stated.

## Q1. Methods disagree by more than 25 points
- Found: main M1 TND (lag 14 d) VE 27.6% (-1.1 to 48.2); M3 screening 37.4% (18.5-51.8); the outbreak-forecast skill's TND (>= 18 d, day + ward + age) 48.5% (36.7-58.1); the outbreak-severity skill's hospitalised TND (>= 18 d) 55.0% (30.0-70.0); our lag-18 sensitivity 51.2% (10.6-73.4).
- Why it matters: the headline "about a quarter fewer" vs "about half fewer" illnesses.
- Options: (a) keep lag-14 M1 as main (skill rule); (b) define protection relative to estimated infection date (onset - incubation ~3 d), equivalent to ~17-18 d before onset; (c) report a range.
- Default now: (a), with (b) shown as sensitivity. Effect: (b) raises main VE by ~24 points.
- Answer:

## Q2. Lag check: the VE curve plateaus later than 14 d
- Found: VE 14-17 d = 12.9% (-29.6 to 41.4); 18-24 d = 51.4% (11.0 to 73.5).
- Why it matters: if protection starts ~14 d after vaccination with respect to *infection*, onset-based classification should use ~17-18 d.
- Options: keep 14 d; use 18 d; use infection-date-based classification.
- Default now: 14 d (skill parameters.md; I-MOVE / US Flu VE Network convention). Answer:

## Q3. Negative VE in days 0-6 (bias check)
- Found: VE 0-6 d = -28.4% (-60.5 to -2.8); recently vaccinated overall -18.6%.
- Why it matters: indicates residual targeting bias (vaccination of people already exposed/infected in hot wards) that may also bias protected-group VE downward.
- Options: accept as bias indicator; bias-corrected sensitivity only (never main).
- Default now: report only. Answer:

## Q4. Expanded vaccination scenario definition (forecast)
- Found: the forecast skill's built-in "expanded" scenario doubles current supply (4,290 -> 8,580 doses/day) from 2026-04-29, allocated by population.
- Default now: used as "expanded vaccination". Confirm whether a different supply or hotspot-targeted allocation should be modelled. Answer:
