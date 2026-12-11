# Crude cross-checks

A crude check is an independent, simple calculation a reviewer can redo by
hand, which should agree with the rigorous result **qualitatively**: same
direction, same side of the decision threshold, same order of magnitude. It
need not match the value. It guards against bugs, wrong inputs, wrong date
or unit conventions, wrong reference groups, and models that fit noise.

Rules:
- Use different and simpler data handling than the analysis, so the same
  error does not affect both.
- Give a range, not a point, and say which way the crude method is biased.
- Write the argument in words first, then the numbers.
- Decide in advance what counts as agreement: inside the crude range, or at
  least the same direction and side of the threshold.
- If they disagree, explain why before the result is used. Common reasons:
  adjustment for confounding, weighting, incomplete recent data handled by
  the model, different reference dates or groups, a mechanism the crude
  check ignores. If no reason is found, suspect the analysis.

## By analysis type

### Descriptive statistics, counts, proportions
| Result | Crude check | Agreement | Bias of the crude check |
|---|---|---|---|
| Any reported count or total | Recount from the raw data with a one-line filter; totals across groups add up to the overall total; numbers match across tables and text | exact (or difference explained, e.g. deduplication) | none, if filters are right |
| Proportion, prevalence, positivity | Raw k/n with Wilson interval: centre (p + z²/2n)/(1 + z²/n), half-width z·sqrt(p(1−p)/n + z²/4n²)/(1 + z²/n), z = 1.96 | model or weighted estimate within the raw interval, or difference explained by weighting | ignores weights and design |
| Standardised or adjusted proportion | Stratum-specific raw proportions | must lie within the range of stratum proportions (it is a weighted average of them) | none for the range argument |
| Prevalence with imperfect test | Rogan-Gladen (p + Sp − 1)/(Se + Sp − 1) | same order | point values of Se, Sp |
| Epidemic curve, trend | First vs last complete period; sign of week-on-week change | same direction | recent incompleteness |

### Associations, risk factors, vaccine effectiveness
| Result | Crude check | Agreement | Bias of the crude check |
|---|---|---|---|
| Adjusted OR/RR/HR | Crude 2x2 OR = ad/bc and RR = [a/(a+b)]/[c/(c+d)]; Mantel-Haenszel OR = Σ(aᵢdᵢ/nᵢ)/Σ(bᵢcᵢ/nᵢ) over strata of the main confounder | same direction; adjusted within or near the MH interval; if adjustment moves it a lot, the covariates responsible are named | confounding by variables not stratified |
| Vaccine effectiveness | 1 − crude OR/RR; screening method VE ≈ 1 − [PCV/(1 − PCV)]/[PPV/(1 − PPV)] (PCV share of cases vaccinated, PPV coverage) | same direction, same order | confounding by age, exposure, timing |
| Dose-response | Crude rates by exposure category | monotone in the same direction | confounding |
| Interaction / effect modification | Stratum-specific crude estimates | heterogeneity visible in strata | small strata |

### Severity, survival, delays
| Result | Crude check | Agreement | Bias of the crude check |
|---|---|---|---|
| CFR / IFR / hospitalisation risk | Naive deaths/cases (lower), (deaths + unresolved)/cases (upper), resolved-case deaths/(deaths + recovered), and naive CFR in a mature cohort (onset long enough ago for outcomes to be known) | model inside the bounds | naive biased low while outcomes pending |
| Median time to event, hazard | Kaplan-Meier median; events per person-time by group | same order and direction | censoring handled simply |
| Delay distribution | Median and 90th percentile of raw delays among records old enough to be complete | similar | older period may differ |
| Serial interval / GI | Median of raw pair intervals | similar | ignores truncation |

### Transmission and growth
| Result | Crude check | Agreement | Bias |
|---|---|---|---|
| Rt / R0 | Week-on-week ratio of complete weeks → r = ln(ratio)/7 → R between 1 + r·Tg and exp(r·Tg) (Tg mean generation interval). For a gamma GI with shape ≥ 1, R = (1 + r·Tg/k)^k lies in this bracket | model inside the bracket | lags about a week; recent weeks low unless the last ~95th percentile of the reporting delay is excluded |
| Doubling time | Days for weekly counts to double | same order | weekday and reporting effects |
| Final size / attack rate | Cumulative cases / population ÷ ascertainment; final-size bound z = 1 − exp(−R0·z) | below the bound | heterogeneity lowers it |

### Forecasts and projections
| Result | Crude check | Agreement | Bias |
|---|---|---|---|
| Projected counts | Naive envelope: flat at the last complete week vs growth continuing at the last weekly ratio | inside, or the mechanism that takes it outside (change in R, depletion, intervention) is named and supported | assumes nothing changes |
| Beds / ICU demand | Little's law: occupancy ≈ admissions per day × mean length of stay | same order | changing stay or policy |
| Peak timing | Time for susceptibles to fall by 1 − 1/R at the current growth | same order | homogeneous mixing |

### Interventions and counterfactuals
| Result | Crude check | Agreement | Bias |
|---|---|---|---|
| Effect on transmission or incidence | Weekly growth ratio before vs after the intervention plus the delay to the data (log-linear trend in each period); same in an area or group without it (crude difference-in-differences) | same direction; effect appears after the lag, not before | co-interventions, testing changes, regression to the mean |
| Cases averted | Observed vs naive counterfactual (pre-intervention trend continued, and flat) | inside the range of the two | counterfactual is an assumption |

### Decision and economic models
| Result | Crude check | Agreement | Bias |
|---|---|---|---|
| ICER | Difference in mean costs / difference in mean effects from the main inputs | same order and sign | ignores time and discounting |
| Doses needed / budget | Population × coverage × doses per person × unit cost | same order | wastage, uptake |

### Data processing and cleaning
| Result | Crude check | Agreement |
|---|---|---|
| Cleaned dataset | Row counts before and after each step reconcile with the log of removals; key totals unchanged except by documented rules | exact |
| Deduplication | Hand-check a random sample of 20 removed and 20 kept near-duplicates | no clear errors |
| Imputation | Distribution of imputed vs observed values; key result with and without imputed rows | similar, or difference explained |

## Writing the argument

Good (illustrative numbers): "Cases with onset in week 2 (600) were 2.0
times those of week 1 (300), a growth rate of ln(2)/7 = 0.099 per day. With
a mean generation interval of 5 days, R must lie between 1 + 0.099 × 5 =
1.50 and exp(0.099 × 5) = 1.64. The model's mean Rt over these two weeks was
1.55: within the crude range."

Good (illustrative numbers): "Among contacts, 40 of 800 vaccinated (5%)
and 500 of 5,000 unvaccinated (10%) became cases: crude OR 0.47
(0.34-0.66); stratified by area, Mantel-Haenszel OR 0.49 (0.35-0.69). The
adjusted model OR 0.50 is within both: adjustment changes little, and a VE
of about 50% is supported by the raw table."

Not enough: "The crude estimate is similar."
