---
name: human-review-report
description: General, method-independent human assessment of any quantitative
  result - descriptive statistics and proportions, regression and
  associations (risk factors, vaccine effectiveness), severity and survival,
  transmission (Rt, growth), forecasts and projections, intervention
  effects, scenario and decision models, data processing. Writes a separate
  HUMAN_REVIEW.md so a person can judge whether the result is justified by
  the data and the method and answers the decision question - a crude
  back-of-envelope cross-check, data relevance, key assumptions, diagnostics,
  validation, uncertainty by type, robustness of the conclusion,
  generalisability, a reviewer checklist and a verdict - following the WHO
  guidance on interpreting and evaluating model results. Conceptual: no
  bundled code. Use after any analysis whose result will inform a decision
  or be shared, or when asked for a human review, sanity check,
  plausibility check, QA, appraisal of a model or "can we trust this".
---

# Human assessment report

Every result that will be used for a decision or shared gets a separate
file, `HUMAN_REVIEW.md`, written for the person who must decide whether to
trust it. It does not repeat the analysis. It shows why the result follows
from the data and the method, whether it answers the decision question, and
where it might not, in a form a reviewer can check in about 15 minutes. It
applies to any analysis, our own or a published model being appraised, and
sits above the method skills (for example `rt-estimation`): run it after
them.

The skill is conceptual: it says what to check and how to argue, not which
code to run. Any arithmetic (the crude check, diagnostics) is done in
whatever language the analysis uses, or by hand, and the numbers used are
written into the file.

Two ideas carry the review:
- **Crude cross-check**: an independent, simple calculation a reviewer can
  redo by hand, showing the rigorous answer is qualitatively right - same
  direction, same side of the decision threshold, same order of magnitude -
  or explaining why it is not.
- **Robustness of the conclusion** (WHO guidance): models are not facts but
  structured explorations under assumptions. What matters is whether the
  conclusion - the decision it supports, the ranking of options - changes
  within the uncertainty that has been explored.

## Inputs
- Required: the results to be reported (estimates with intervals, logs,
  warnings) and the data they came from.
- Required: the method and its settings (code or description, options,
  inputs and their sources, analytic choices).
- Recommended: the decision or policy question the result is meant to
  inform, and the setting it will be applied to.
- Optional: posterior or bootstrap draws, covariance matrix, observed vs
  predicted values, residuals, validation results, scenario results, the
  uncertainty register and sensitivity analyses (`uncertainty-analysis`
  skill), `outputs/modeling_assumptions.csv`.

## Resources
- `templates/HUMAN_REVIEW_template.md`: the structure of the review file
  (plain-language summary and 11 sections). Copy it and fill every
  section; a section that does not apply says `n/a` with the reason.
- `references/crude_checks.md`: crude cross-checks by analysis type, with
  formulas, their bias and what counts as agreement. **Start here.**
- `references/diagnostics.md`: which diagnostics apply to which method
  (convergence, identifiability and parameter correlation, fit, regression,
  prediction, forecasts, descriptive outputs) and the types of validation,
  with thresholds and what to do when they fail.
- `references/evaluation_questions.md`: the key questions from the WHO
  *Guidance for using modelling for immunization decision-making* (2025),
  general to any model, mapped to the template sections: relevance, data,
  assumptions, uncertainty, validation, scenarios, robustness,
  generalisability, transparent reporting.

## Instructions
1. **Plain-language summary** (write it last, put it first): three or four
   sentences for a decision-maker - the result, the main assumption it
   rests on, how uncertain it is, and whether it is justified.
2. **Question and headline result**, exactly as they will be reported:
   value, interval (and what kind of interval), units, the population and
   date or period they refer to.
   - State the **decision or policy question** and whether the analysis
     answers it. Name any mismatch (population, intervention, outcome,
     time horizon, setting) and what it means for interpretation.
   - Say what the analysis cannot answer (for example an exact number of
     cases averted rather than a plausible range).
3. **Data fitness and relevance**: records used and excluded (and why),
   completeness, duplicates, missing values and how handled, changes in
   definitions or data collection, enough data for the method. Then:
   - where the data come from (surveillance, trial, literature, another
     model) and whether they **represent** the target population, setting
     and time period;
   - inputs **borrowed** from other settings or the literature, and whether
     the transfer is justified;
   - whether a **quality assessment** of the key inputs was done.
   Say which results the data can and cannot support.
4. **Crude cross-check** (`references/crude_checks.md`):
   - pick the check(s) for the analysis type; several if the result has
     several parts;
   - use simpler data handling than the analysis (raw counts, a 2x2 table,
     weekly totals), so a shared error is less likely;
   - exclude data the analysis treats specially (incomplete recent data)
     or explain the bias this causes;
   - write the argument in words, then the numbers in a small table a
     reviewer can recompute, then the agreement. If they disagree, find the
     reason before going on; if none is found, the result is not supported.
   - Also ask whether the results make **epidemiological sense** (plausible
     parameter values, no unexplained jumps). Counterintuitive results go
     to a subject-matter expert: insight or error?
5. **Key assumptions and analytic choices**: one row each with category,
   value, source, alternatives, effect if wrong, and whether it was tested
   (link the uncertainty register or `modeling_assumptions.csv`).
   - Categories: disease and natural history; intervention mechanism (for
     example protection against infection vs disease vs transmission,
     waning); behaviour and population (contacts, demography, care-seeking,
     reporting); data handling; structural simplifications.
   - List what the model **leaves out for simplicity** (closed population,
     homogeneous mixing, a campaign delivered instantly) and which way each
     omission biases the result or its uncertainty.
   - Check the key mechanism is represented correctly and agrees with the
     empirical evidence.
   - Separate choices made by the analyst (definitions, exclusions,
     covariates, windows, priors, cut-offs) from those dictated by the data.
6. **Diagnostics** (`references/diagnostics.md`): only those that apply to
   the method, with thresholds; name those that do not apply and why.
   Include fit to the data quantitatively (mean error, mean absolute error,
   likelihood, predictive coverage) and qualitatively (does the model
   reproduce the data it was fitted to?), and warn about over-fitting: a
   close fit to the past does not guarantee good projections.
7. **Validation** (`references/diagnostics.md`, *Validation*): which of
   face, internal (verification), cross-, external, predictive and
   multi-model validity were assessed, how, and with what result. For
   projections and scenario models: does the model reproduce historical
   data before projecting, and which inputs drive the output most?
   Required for projections, interventions and decision models; for simple
   descriptive results internal validity (recount, reconciliation) is
   enough - say so.
8. **Uncertainty**: by type - parameter, structural, heterogeneity,
   stochastic, data (measurement, missing data, bias) - say which are
   included in the interval and which are not.
   - Is the model deterministic or stochastic? Which interval is reported
     (confidence = sampling only; credible; prediction; uncertainty
     interval including other sources)?
   - How do the time horizon and the size of the population modelled
     affect the width?
   - Sensitivity, bias and structural analyses: what was varied, over what
     plausible range (one-way, multi-way, probabilistic).
9. **Robustness of the conclusion**:
   - Where does the decision threshold sit relative to the interval?
   - Does the conclusion (sign, side of threshold, ranking of options)
     change within the uncertainty explored, in sensitivity analyses, or
     over a different time horizon? Conclusions that depend on the
     evaluation period must say so.
   - For scenarios (projections, interventions, decision models): is there
     a baseline / status quo or counterfactual; are scenarios feasible and
     realistic (no 100% coverage, no contraindicated use); do intervals of
     the scenarios overlap (no clear winner) or not?
10. **Generalisability, limitations and red flags**: whether the result
    transfers to the setting where it will be used (population, health
    system, pathogen, time); considerations the analysis does not cover
    (feasibility, equity, acceptability, cost if not modelled); anything
    that could make the result wrong; and **what future observation would
    confirm or refute it, and when**, so it can be validated in retrospect.
    If no red flags, list the checks that found none.
11. **Reviewer checklist**, including the transparent-reporting items (data
    sources, outputs, structure, simplifying assumptions, code, estimated vs
    assumed parameters, validation, scenarios, uncertainty, limitations)
    and the reporting guideline that applies (EPIFORGE for forecasts,
    GATHER for health estimates, CHEERS for economic evaluations, STROBE or
    RECORD for observational studies).
12. **Verdict**: JUSTIFIED, PARTLY JUSTIFIED (which parts, under which
    conditions) or NOT JUSTIFIED, with the reason and what would change it.
    The review continues until either a fatal flaw is found or there is
    confidence that the key drivers of the result are captured. Be strict:
    a result whose crude check disagrees without explanation, whose fit
    failed its diagnostics, or whose conclusion flips within plausible
    uncertainty is not justified as stated.
13. **Self-check the file** before handing it over: every section present
    and filled or `n/a` with a reason; no template placeholders (`<...>`)
    left; the headline numbers match the outputs; the crude-check table has
    numbers; the verdict is one of the three words and follows from the
    sections above.

## Outputs
Save in the analysis output folder (never in the skill folder):
- `HUMAN_REVIEW.md` following the template.
- Any small tables used for the crude check or diagnostics
  (`review/crude_*.csv`, `review/diagnostics/*`), referenced from it.

## Success criteria
- The file passes the self-check in step 13.
- The decision question is stated and any mismatch with the analysis is
  named.
- The crude check uses numbers a reviewer can recompute from the data and
  states agreement or explains disagreement.
- Every input or choice that moves the headline result appears in the
  assumptions table with a source or a sensitivity result; simplifications
  are listed.
- Diagnostics and validation appropriate to the method are reported;
  non-applicable ones are named with the reason.
- Uncertainty is described by type, including what is not in the interval.
- Robustness of the conclusion is stated explicitly.
- The verdict follows from the sections above it.

## Pairing with automated audit and modelling skills
- Pairs with **`modeling-audit`** (non-overlapping roles): run
  `modeling-audit` for automated code, leakage, hardcoding and PII gates
  (`M1–M12`), then `human-review-report` for substantive judgement, the
  independent crude cross-check and the final
  `JUSTIFIED / PARTLY JUSTIFIED / NOT JUSTIFIED` verdict.
- Consumes `outputs/modeling_assumptions.csv` (from `nowcasting`,
  `rt-estimation`, `severity-estimation`, `intervention-effectiveness`,
  `forecasting`) and `uncertainty_register.md` (from
  `uncertainty-analysis`) into Sections 4, 7 and 9 of `HUMAN_REVIEW.md`.

## Assumptions Checklist
Every `HUMAN_REVIEW.md` MUST verify and document:
- [ ] **Decision relevance (`origin: Analyst choice`)**: the decision
  question is stated and mismatches with the analysis question are named
  (`handling: Limitation`).
- [ ] **Independent crude cross-check (`origin: Analyst choice`)**:
  hand-recomputable check with simpler data handling; direction of its bias
  and explicit agreement or disagreement stated (`handling: Bias-Analysis`).
- [ ] **Analyst choices vs data constraints (`origin: Analyst choice`)**:
  discretionary choices separated from data-dictated constraints; structural
  simplifications listed (`handling: Sensitivity`).
- [ ] **Method-applicable diagnostics and validation (`origin:
  Data-dictated`)**: convergence (R-hat < 1.01, ESS ≥ 400, 0 divergences),
  identifiability (|r| < 0.8, condition number < 1000), fit and the
  applicable validation types reported; inapplicable ones named with reasons
  (`handling: Sensitivity`).
- [ ] **Robustness (`origin: Analyst choice`)**: whether the conclusion
  changes within the explored uncertainty and time horizon is stated
  (`handling: Scenario`).
- [ ] **Upstream register completeness (`origin: Data-dictated`)**: all
  `Requires-Human-Review` items from `outputs/modeling_assumptions.csv` and
  `uncertainty_register.md` surfaced in Section 9 (`handling: Limitation`).
- [ ] **Shared-agent blind-spot disclosure (`origin: Analyst choice`)**:
  state that `HUMAN_REVIEW.md` supports rather than replaces independent
  subject-matter review (`handling: Limitation`).

## Limitations and human review
- A crude check that agrees does not prove the result right: both can share
  a data error (for example a change in testing or a biased sample). It
  shows the analysis is not doing something unexpected with the data.
- Diagnostics show that a fit converged and fits the data, not that the
  model or design is right (confounding, selection). A good fit to the past
  does not validate projections.
- Two models that agree may still share assumptions; agreement is not
  independent confirmation unless their structures and inputs differ.
- The review is written by the agent that did the analysis and may share
  its blind spots. It supports, and does not replace, review by a person
  who knows the subject, the data and the setting.
