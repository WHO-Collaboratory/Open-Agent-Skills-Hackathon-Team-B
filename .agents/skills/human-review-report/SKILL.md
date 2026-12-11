---
name: human-review-report
description: >-
  Language-agnostic, spec-driven human assessment of any quantitative result - descriptive
  statistics and proportions, regression and associations (risk factors, vaccine
  effectiveness), severity and survival, transmission (Rt, growth), forecasts and
  projections, intervention effects, decision models, data processing. Writes a separate
  HUMAN_REVIEW.md so a person can judge whether the result is justified by the data and the
  method, with an independent crude back-of-envelope cross-check, a table of key
  assumptions and analytic choices, data-fitness checks, convergence, parameter-correlation,
  fit and model diagnostics, red flags, a reviewer checklist, and a verdict, implemented in
  the user's chosen language. Use after any analysis whose result will inform a decision or
  be shared, or when asked for a human review, sanity check, plausibility check, QA, audit
  or "can we trust this".
license: MIT
---

# Human Assessment Report (`human-review-report`)

Every result that will be used for a decision or shared gets a separate file, `HUMAN_REVIEW.md`, written for the person who must decide whether to trust it. It does not repeat the analysis. It shows why the result follows from the data and the method, and where it might not, in a form a reviewer can check in 15 minutes. **This skill ships zero language-locked scripts** — all crude cross-checks, diagnostics, and completeness checks are specified in `references/` and implemented in the user's chosen language (or by hand for simple arithmetic).

The central part is a **crude cross-check**: an independent, simple calculation a reviewer can redo by hand, showing that the rigorous answer is qualitatively right — same direction, same side of the decision threshold, same order of magnitude — or explaining why it is not.

## Session Setup & Workflow Selection (First-Invocation Intake)

Before writing or running any review/diagnostic scripts:
1. **Check for an active session profile**: Inspect conversation context and `outputs/00_modeling_session.json`. If active (`"persist_for_session": true`), display a 1-line summary (language, compute, time budget, implementation style), allow per-skill overrides, and skip re-asking. Pre-fill any answers already stated in the prompt.
2. **If unset, ask these 5 questions in one concise exchange** (check locally installed runtimes read-only if helpful; never install anything without consent):
   - **Language**: Which programming language should helper/verification scripts be written in? (e.g., Python, R, Julia, or other — never force a default.)
   - **Compute available**: `laptop` (<=4 cores / <=16 GB RAM), `workstation` (8–32 cores), `hpc` (cluster), or `gpu`?
   - **Time budget**: `rapid` (<15 min), `standard` (15–60 min), or `deep` (>1 hr / publication-grade)?
   - **Implementation style**: `from_scratch` (minimal/standard libraries), `existing_packages` (e.g., R `posterior`, Python `arviz`/`statsmodels`, Julia `MCMCDiagnosticTools.jl`), or `hybrid`?
   - **Session persistence**: Save these choices to `outputs/00_modeling_session.json` for this session/project so all subsequent modelling skills inherit them automatically?
3. **Recommend a review workflow & confirm**: Select the applicable crude checks (`proportion`, `association`, `cfr`, `rt`, `projection`, `before-after`), applicable method diagnostics, and automated `HUMAN_REVIEW.md` completeness checker matching the analysis type and user stack.
4. **Persist & implement**: Write `outputs/00_modeling_session.json` if opted in, then generate relative-path, seeded review scripts under `scripts/human_review/` (never inside `.agents/skills/`).

## Inputs
- Required: the results to be reported (estimates with intervals, logs, warnings) and the data they came from.
- Required: the method and its settings (scripts, options, inputs and their sources, analytic choices).
- Optional: posterior or bootstrap draws, covariance matrix, observed vs predicted values, residuals, validation results, `outputs/modeling_assumptions.csv`, and `uncertainty_register.md` (`uncertainty-analysis`).

## Reference Specifications & Templates
- [templates/HUMAN_REVIEW_template.md](templates/HUMAN_REVIEW_template.md): the 9-section structure of `HUMAN_REVIEW.md`. Copy and fill every section.
- [references/crude_checks.md](references/crude_checks.md): crude cross-checks by analysis type, with argument, bias, and agreement criteria. **Start here.**
- [references/diagnostics.md](references/diagnostics.md): method-applicable diagnostics, thresholds, and remediation rules.
- [references/algorithms-and-schemas.md](references/algorithms-and-schemas.md): exact language-neutral formulas and CSV schemas for all 6 crude checks, Vehtari split $\hat{R}$, FFT/Geyer bulk ESS, covariance/identifiability checks, predictive check flags, and the `HUMAN_REVIEW.md` automated completeness gate.

## Instructions
1. **Complete Session Setup** (inherit `outputs/00_modeling_session.json` or ask the 5 intake questions) and confirm the workflow.
2. **Question and headline result**: state exact value, interval, units, population, and date.
3. **Data fitness**: records used/excluded (and why), completeness, duplicates, missing values, definition/surveillance shifts, and whether sample size supports the method.
4. **Crude cross-check** ([references/crude_checks.md](references/crude_checks.md), [references/algorithms-and-schemas.md](references/algorithms-and-schemas.md) §1):
   - Use simpler data handling than the analysis (raw counts, 2×2 table, weekly totals) so a shared error is less likely.
   - Exclude incomplete recent data or explain its bias.
   - Generate and run the matching crude check(s) in the user's chosen language (saving `review/crude_*.csv`) or compute transparently in a small table.
   - Write the argument in words, then the numbers, then agreement. If they disagree without explanation, the result is not supported.
5. **Key assumptions and analytic choices**: populate Section 4 from `outputs/modeling_assumptions.csv` and `uncertainty_register.md`, explicitly separating analyst choices from data-dictated constraints.
6. **Diagnostics** ([references/diagnostics.md](references/diagnostics.md), [references/algorithms-and-schemas.md](references/algorithms-and-schemas.md) §2): run only those applicable to the method, with thresholds; explicitly name inapplicable diagnostics and why.
7. **Uncertainty and sensitivity**: what the intervals include and exclude; sensitivity, bias, and structural results; whether conclusions change.
8. **Red flags and open questions**: surface all `Requires-Human-Review` items and anything that could invalidate the result (or list checks that found none).
9. **Verdict**: `JUSTIFIED`, `PARTLY JUSTIFIED` (specifying conditions), or `NOT JUSTIFIED`, with clear rationale. Be strict: an unexplained crude-check disagreement or failed diagnostic is `NOT JUSTIFIED`.
10. **Verify completeness**: run the `HUMAN_REVIEW.md` completeness gate ([references/algorithms-and-schemas.md](references/algorithms-and-schemas.md) §3) in the user's chosen language and fix everything it flags.

## Outputs
Save in the analysis output folder (never inside `.agents/skills/`):
- `HUMAN_REVIEW.md` following the 9-section template.
- `review/crude_*.csv` and `review/diagnostics/*` referenced from it.

## Success Criteria
- The `HUMAN_REVIEW.md` automated completeness gate ([references/algorithms-and-schemas.md](references/algorithms-and-schemas.md) §3) passes with 0 failures.
- The crude check uses hand-recomputable numbers from the data and explicitly states agreement or explains disagreement.
- Every input or choice that moves the headline result appears in the assumptions table with a source or sensitivity result.
- Method-applicable diagnostics are reported with thresholds; inapplicable ones are named with reasons.
- The verdict follows logically from Sections 1–8.

## Pairing with Automated Audit & Modelling Skills
- Pairs cleanly with **`modeling-audit`** (non-overlapping QA roles): run `modeling-audit` for automated static code/leakage/hardcoding/PII gates (`M1–M12`), then run `human-review-report` for substantive human judgment, independent crude back-of-envelope cross-checks, and the final `JUSTIFIED / PARTLY JUSTIFIED / NOT JUSTIFIED` verdict.
- Consumes `outputs/modeling_assumptions.csv` (from `nowcasting`, `rt-estimation`, `severity-estimation`, `intervention-effectiveness`, `forecasting`) and `uncertainty_register.md` (from `uncertainty-analysis`) directly into Section 4 of `HUMAN_REVIEW.md`.

## Assumptions Checklist
Every `HUMAN_REVIEW.md` MUST verify and document:
- [ ] **Independent crude cross-check (`origin: Analyst choice`)**: Hand-recomputable sanity check computed with simpler data handling; direction of bias and explicit agreement/disagreement stated (`handling: Bias-Analysis`).
- [ ] **Analyst choices vs data constraints (`origin: Analyst choice`)**: Discretionary choices (windows, cutoffs, exclusions, priors) explicitly separated from data-dictated constraints in Section 4 (`handling: Sensitivity`).
- [ ] **Method-applicable diagnostics (`origin: Data-dictated`)**: Convergence ($\hat{R} < 1.01$, bulk/tail $\text{ESS} \ge 400$, 0 divergences), identifiability ($|r| < 0.8$, condition number $< 1000$), and PPC checks verified; inapplicable diagnostics explicitly named with reasons (`handling: Sensitivity`).
- [ ] **Upstream register completeness (`origin: Data-dictated`)**: All `Requires-Human-Review` items from `outputs/modeling_assumptions.csv` and `uncertainty_register.md` surfaced in Section 7 (`handling: Limitation`).
- [ ] **Shared-agent blind-spot disclosure (`origin: Analyst choice`)**: Explicitly state that `HUMAN_REVIEW.md` supports rather than replaces independent subject-matter human review (`handling: Limitation`).

## Limitations and Human Review
- A crude check that agrees does not prove the result right: both can share a data error (such as a testing shift or biased sample). It shows the analysis is not doing something unexpected with the data.
- Diagnostics show that a fit converged and fits the data, not that the model or design is free of confounding or selection bias.
- The review is written by the agent that ran the analysis and may share its blind spots; it supports and never replaces independent subject-matter human review.
