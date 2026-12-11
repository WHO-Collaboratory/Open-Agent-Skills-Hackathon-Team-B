---
name: human-review-report
description: General, method-independent human assessment of any quantitative
  result - descriptive statistics and proportions, regression and
  associations (risk factors, vaccine effectiveness), severity and survival,
  transmission (Rt, growth), forecasts and projections, intervention
  effects, decision models, data processing. Writes a separate
  HUMAN_REVIEW.md so a person can judge whether the result is justified by
  the data and the method, with a crude back-of-envelope cross-check showing
  the rigorous answer is qualitatively right, a table of key assumptions and
  analytic choices, data-fitness checks, convergence, parameter-correlation,
  fit and model diagnostics as appropriate, red flags, a reviewer checklist
  and a verdict. Use after any analysis whose result will inform a decision
  or be shared, or when asked for a human review, sanity check, plausibility
  check, QA, audit or "can we trust this".
---

# Human assessment report

Every result that will be used for a decision or shared gets a separate
file, `HUMAN_REVIEW.md`, written for the person who must decide whether to
trust it. It does not repeat the analysis. It shows why the result follows
from the data and the method, and where it might not, in a form a reviewer
can check in 15 minutes. It applies to any analysis and sits above method
skills (for example `rt-estimation`): run it after them.

The central part is a **crude cross-check**: an independent, simple
calculation a reviewer can redo by hand, showing that the rigorous answer is
qualitatively right - same direction, same side of the decision threshold,
same order of magnitude - or explaining why it is not.

## Inputs
- Required: the results to be reported (estimates with intervals, logs,
  warnings) and the data they came from.
- Required: the method and its settings (scripts, options, inputs and their
  sources, analytic choices).
- Optional: posterior or bootstrap draws, covariance matrix, observed vs
  predicted values, residuals, validation results, the uncertainty register
  and sensitivity analyses (`uncertainty-analysis` skill).

## Tools and resources
- `templates/HUMAN_REVIEW_template.md`: the structure of the review file
  (9 sections). Copy it and fill every section.
- `references/crude_checks.md`: crude cross-checks by analysis type
  (descriptive, proportions, associations, severity, transmission,
  forecasts, interventions, VE, decision models, data processing), each
  with its argument, its bias and what counts as agreement. **Start here.**
- `references/diagnostics.md`: which diagnostics apply to which method -
  convergence (MCMC, optimisation, simulation), identifiability and
  parameter correlation, regression diagnostics (residuals, influence,
  collinearity, separation, proportional hazards), prediction models
  (calibration, discrimination), forecasts (scoring), descriptive outputs
  (reconciliation) - with thresholds and what to do when they fail.
- `scripts/` (base R only):
  - `crude_checks.R`, each subcommand with `--compare` / `--compare-value`
    to state agreement with the model:
    - `proportion`: raw or weighted proportion overall and by stratum;
      an adjusted or standardised estimate must lie in the stratum range
    - `association`: crude 2x2 and Mantel-Haenszel OR/RR; direction, size,
      and how much stratification moves it
    - `projection`: naive envelope (flat vs continued growth) for a
      projection
    - `rt`: week-on-week growth → R bracket [1 + r·Tg, exp(r·Tg)]
    - `cfr`: naive, resolved, upper-bound and mature-cohort CFR
    - `before-after`: growth before vs after an intervention with lag
  - `diagnostics.R`: R-hat and ESS from chains, correlation of draws or
    covariance, condition number, failed Hessian, predictive coverage and
    runs; `diagnostic_flags.txt`
  - `check_review.R`: checks the finished file is complete
  - `tests/run_tests.R`

## Instructions
1. **Language.** R by default; the crude checks are simple arithmetic that
   can be done in any language or by hand (formulas in `references/`).
2. **Question and headline result** exactly as they will be reported:
   value, interval, units, the population and date they refer to.
3. **Data fitness**: records used and excluded (and why), completeness,
   duplicates, missing values and how handled, changes in definitions or
   data collection, whether there are enough data for the method. Say which
   results the data can and cannot support.
4. **Crude cross-check** (`references/crude_checks.md`):
   - pick the check(s) for the analysis type; several if the result has
     several parts (for example an association and a projection)
   - use simpler data handling than the analysis (raw counts, a 2x2 table,
     weekly totals), so a shared error is less likely
   - exclude data the analysis treats specially (incomplete recent data) or
     explain the bias this causes
   - run `crude_checks.R` where a subcommand fits; otherwise do the
     arithmetic in a small table with the numbers used
   - write the argument in words, then the numbers, then the agreement. If
     they disagree, find the reason before going on; if none is found, the
     result is not supported.
5. **Key assumptions and analytic choices**: one row each with value,
   source, alternatives, effect if wrong, and whether it was tested (link
   the uncertainty register if one exists). Separate choices made by the
   analyst (definitions, exclusions, covariates, windows, priors, cut-offs)
   from those dictated by the data.
6. **Diagnostics** (`references/diagnostics.md`): only those that apply to
   the method, with thresholds; name those that do not apply and why. Use
   `diagnostics.R` for draws, covariance matrices and predictive checks.
7. **Uncertainty and sensitivity**: what the intervals include and do not;
   results of sensitivity, bias and structural analyses; whether the
   conclusion changes.
8. **Red flags and open questions**: anything that could make the result
   wrong. If none, list the checks that found none.
9. **Verdict**: JUSTIFIED, PARTLY JUSTIFIED (which parts, under which
   conditions) or NOT JUSTIFIED, with the reason and what would change it.
   Be strict: a result whose crude check disagrees without explanation, or
   whose fit failed its diagnostics, is not justified.
10. **Check the file**: `Rscript scripts/check_review.R --review
    <path>/HUMAN_REVIEW.md`; fix what it reports.

## Outputs
Save in the analysis output folder (never in the skill folder):
- `HUMAN_REVIEW.md` following the template.
- `review/crude_*.csv` and `review/diagnostics/*` referenced from it.

## Success criteria
- `check_review.R` passes.
- The crude check uses numbers a reviewer can recompute from the data and
  states agreement or explains disagreement.
- Every input or choice that moves the headline result appears in the
  assumptions table with a source or a sensitivity result.
- Diagnostics appropriate to the method are reported with thresholds;
  non-applicable ones are named with the reason.
- The verdict follows from the sections above it.

## Pairing with Automated Audit & Modelling Skills
- Pairs cleanly with **`modeling-audit`** (non-overlapping QA roles): run `modeling-audit` for automated static code/leakage/hardcoding/PII gates (`M1–M12`), then run `human-review-report` for substantive human judgment, independent crude back-of-envelope cross-checks (`scripts/crude_checks.R`), and the final `JUSTIFIED / PARTLY JUSTIFIED / NOT JUSTIFIED` verdict.
- Consumes `outputs/modeling_assumptions.csv` (from `nowcasting`, `rt-estimation`, `severity-estimation`, `intervention-effectiveness`, `forecasting`) and `uncertainty_register.md` (from `uncertainty-analysis`) directly into Section 4 of `HUMAN_REVIEW.md`.

## Assumptions Checklist
Every `HUMAN_REVIEW.md` MUST verify and document:
- [ ] **Independent crude cross-check (`origin: Analyst choice`)**: Hand-recomputable sanity check computed with simpler data handling (`scripts/crude_checks.R`); direction of bias and explicit agreement/disagreement stated (`handling: Bias-Analysis`).
- [ ] **Analyst choices vs data constraints (`origin: Analyst choice`)**: Discretionary choices (windows, cutoffs, exclusions, priors) explicitly separated from data-dictated constraints in Section 4 (`handling: Sensitivity`).
- [ ] **Method-applicable diagnostics (`origin: Data-dictated`)**: Convergence ($\hat{R} < 1.01$, bulk/tail $\text{ESS} \ge 400$, 0 divergences), identifiability ($|r| < 0.8$, condition number $< 1000$), and PPC checks verified; inapplicable diagnostics explicitly named with reasons (`handling: Sensitivity`).
- [ ] **Upstream register completeness (`origin: Data-dictated`)**: All `Requires-Human-Review` items from `outputs/modeling_assumptions.csv` and `uncertainty_register.md` surfaced in Section 7 (`handling: Limitation`).
- [ ] **Shared-agent blind-spot disclosure (`origin: Analyst choice`)**: Explicitly state that `HUMAN_REVIEW.md` supports rather than replaces independent subject-matter human review (`handling: Limitation`).

## Limitations and human review
- A crude check that agrees does not prove the result right: both can share
  a data error (for example a change in testing or a biased sample). It
  shows the analysis is not doing something unexpected with the data.
- Diagnostics show that a fit converged and fits the data, not that the
  model or design is right (confounding, selection).
- The review is written by the agent that did the analysis and may share
  its blind spots. It supports, and does not replace, review by a person
  who knows the subject and the data.
