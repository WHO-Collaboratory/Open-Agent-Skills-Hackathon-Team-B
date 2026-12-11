# Human review: <analysis name>

Prepared <date> for <reviewer / audience>. Analysis outputs: <path>.
This file is for the person who must decide whether the result can be used.
It sets out why the result follows from the data and the method, whether it
answers the decision question, and where it might not. A section that does
not apply says `n/a` and why.

## Summary in plain language
<Three or four sentences: the result; the main assumption it rests on; how
uncertain it is and whether that uncertainty could change the decision; the
verdict.>

## 1. Question and headline result
- Decision or policy question: <the decision this result is meant to inform>
- Analysis question: <what was actually estimated, in one sentence>
- Match: <does the analysis answer the decision question? Name mismatches in
  population, intervention, outcome, time horizon or setting, and what they
  mean for interpretation>
- Cannot answer: <what the analysis cannot say, e.g. an exact number rather
  than a plausible range>
- Type of analysis: <descriptive / association / severity / transmission / projection / intervention / decision model / data processing>
- Headline result: <value, interval and its type, units, population, date or period, P(threshold)>
- Method: <model / estimator, deterministic or stochastic, software, version>
- Data: <source file, extract date, rows used, rows excluded and why>

## 2. Data fitness and relevance
| Check | Result | Consequence |
|---|---|---|
| Records used / excluded | <n used, n excluded, reasons> | <...> |
| Completeness | <e.g. recent data incomplete, outcomes pending, response rate> | <which results are not supported> |
| Duplicates, missing key fields | <...> | <...> |
| Changes in definitions or data collection | <...> | <...> |
| Enough data for the method | <events, events per variable, cases per window, cell sizes> | <...> |
| Source and representativeness | <surveillance / trial / literature / other model; does it represent the target population, setting and period?> | <...> |
| Inputs borrowed from elsewhere | <which inputs come from other settings or the literature; is the transfer justified?> | <...> |
| Quality assessment of key inputs | <done (how, e.g. GRADE) / not done> | <...> |

## 3. Crude cross-check
Why the rigorous answer is qualitatively right, shown with arithmetic a
reviewer can redo by hand.

Argument: <the simple reasoning, e.g. "the crude 2x2 odds ratio is X and
stratifying by the main confounder gives Y, so an adjusted estimate near Y is
expected", or "cases doubled every N days, so R must lie between 1 + rG and
exp(rG)">.

| Period / quantity | Crude data | Crude result (range) | Model result | Agreement |
|---|---|---|---|---|
| <...> | <...> | <...> | <...> | <within range / same direction / DISAGREE> |

Conclusion: <does the crude check support the direction and approximate size
of the model result? If not, why do they differ, and which should be
trusted?>

Known biases of the crude check: <e.g. ignores confounders not stratified,
ignores weights, lags the model, biased low while outcomes are pending>.

Epidemiological sense: <are fitted parameter values and outputs plausible?
Anything counterintuitive, and what an expert said about it>.

## 4. Key assumptions and parameter choices
| # | Category | Assumption or parameter | Value used | Source / evidence | Alternatives considered | Effect if wrong | Tested? |
|---|---|---|---|---|---|---|---|
| 1 | <disease / intervention / behaviour & population / data handling / structure> | <...> | <...> | <...> | <...> | <...> | <sensitivity result / not tested> |

Key mechanism: <how the central mechanism is represented (e.g. protection
against infection vs disease vs transmission) and whether it agrees with the
empirical evidence>.

Left out for simplicity: <e.g. closed population, homogeneous mixing,
campaign delivered instantly; for each, which way it biases the result or
its uncertainty>.

Choices made by the analyst (not dictated by the data): <window lengths,
thresholds, exclusions, priors, distribution families>.

## 5. Diagnostics and fit
Only those that apply to the method used.

| Diagnostic | Threshold | Result | Pass? |
|---|---|---|---|
| Convergence (R-hat, ESS, divergences, or optimiser codes, multiple starts; n/a for closed-form or descriptive) | R-hat < 1.01, ESS > 400 | <...> | <...> |
| Parameter correlation / identifiability | abs(r) < 0.8, condition number < 1000 | <...> | <...> |
| Fit to data, quantitative (mean error, MAE, likelihood, predictive coverage) | ~95% inside 95% PI; no systematic error | <...> | <...> |
| Fit to data, qualitative (reproduces the fitted data; residual patterns) | no pattern | <...> | <...> |
| Over-fitting (parameters vs data, out-of-sample vs in-sample fit) | comparable | <...> | <...> |
| Overdispersion | <...> | <...> | <...> |
| Monte Carlo error | small vs interval width | <...> | <...> |

## 6. Validation
| Type | What was done | Result |
|---|---|---|
| Face validity (expert review of structure, inputs, results) | <...> | <...> |
| Internal validity (code and calculations verified; recount, reconciliation) | <...> | <...> |
| Cross-validation (held-out data or period) | <...> | <...> |
| External validity (against observed data or other studies not used in fitting) | <...> | <...> |
| Predictive validity (earlier predictions vs what was observed) | <...> | <...> |
| Multi-model comparison / method validation (simulation recovery, coverage) | <...> | <...> |

Reproduces historical data before projecting: <yes / no / n/a>.
Inputs with the greatest influence on the output: <...>.

## 7. Uncertainty
| Type | Included in the interval? | How / why not |
|---|---|---|
| Parameter (inputs, fitted parameters) | <...> | <...> |
| Structural (model form, assumptions) | <...> | <...> |
| Heterogeneity (averaged differences between groups or areas) | <...> | <...> |
| Stochastic (chance, small numbers) | <...> | <...> |
| Data (measurement, missing data, bias) | <...> | <...> |

- Interval reported: <confidence (sampling only) / credible / prediction / uncertainty interval>
- Effect of time horizon and population size on the width: <...>
- Sensitivity analyses: <what was varied, over what plausible range, one-way / multi-way / probabilistic; results>
- Structural alternatives: <other models or methods and whether they agree>

## 8. Robustness of the conclusion
- Decision threshold vs interval: <where the threshold sits; P(threshold)>
- Does the conclusion change within the explored uncertainty, in sensitivity
  analyses or over another time horizon? <sign, side of threshold, ranking>
- Scenarios (projections, interventions, decision models; otherwise n/a):
  <baseline / counterfactual used; scenarios feasible and realistic; do
  scenario intervals overlap?>

## 9. Generalisability, limitations and red flags
- Transfer to the setting of use: <population, health system, pathogen, time>
- Not covered by the analysis: <feasibility, equity, acceptability, cost>
- Red flags and open questions: <anything that could make the result wrong,
  or that the analyst could not resolve; "none found" with the checks done>
- Later validation: <which future observation would confirm or refute the
  result, and when to look>

## 10. Reviewer checklist
- [ ] The decision question is stated and the analysis answers it, or the mismatch is explained
- [ ] The headline matches the outputs (numbers, dates, units, interval type)
- [ ] The crude check agrees qualitatively, or the disagreement is explained
- [ ] Data represent the setting; borrowed inputs are justified
- [ ] Every key assumption has a source or a sensitivity analysis; simplifications are listed
- [ ] Diagnostics pass, or failures are explained and their impact assessed
- [ ] Validation appropriate to the analysis was done
- [ ] Uncertainty by type is described, including what the interval does not include
- [ ] The conclusion is robust within the explored uncertainty and time horizon, or this is stated
- [ ] Reporting is transparent: data sources, outputs, structure, simplifying assumptions, code, estimated vs assumed parameters, validation, scenarios, uncertainty, limitations
- [ ] Applicable reporting guideline followed: <EPIFORGE / GATHER / CHEERS / STROBE / RECORD / none>
- [ ] The wording does not claim more than the analysis supports (cause, precision, recency, transferability)

## 11. Verdict
<JUSTIFIED | PARTLY JUSTIFIED | NOT JUSTIFIED>: <one or two sentences on
why, and what would change the verdict>.

This review was prepared with the analysis and supports, but does not
replace, review by a person who knows the subject, the data and the setting.
