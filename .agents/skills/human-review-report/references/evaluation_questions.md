# Key questions for evaluating a model result

Adapted from WHO, *Guidance for using modelling for immunization
decision-making* (Geneva, 2025; ISBN 978-92-4-011954-3;
https://www.who.int/publications/b/81996), Section 5 and Annexes 3-5. The
questions were written for vaccine policy models but apply to any model or
statistical analysis used for a decision. Each block names the template
section it feeds.

Core message of the guidance: models do not report facts. They estimate
what may happen under assumptions. There is no single correct model, and
results are judged by whether they are **relevant** to the question,
**grounded** in suitable data, **honest about uncertainty**, and whether
their conclusion is **qualitatively stable** within that uncertainty.
Review iteratively until either a fatal flaw is found or there is
confidence that the key drivers of the outcome are captured.

## Relevance (Section 1)
- What is the decision or policy question? Can it be addressed with this
  kind of analysis, or would another study design answer it better (an
  existing field study, a simpler statistical analysis)?
- What question does the analysis address? Does it match the decision
  question in population, intervention, comparator, outcome and time
  horizon? (Example: a model of vaccinating girls only, used for a question
  about girls and boys.)
- Is the main outcome the one the decision needs (deaths vs cases vs
  hospitalisations vs cost)? If it is a composite, what drives it?
- Does the analysis claim something it cannot deliver, such as an exact
  number rather than a plausible range?

## Methodology and assumptions (Section 4)
- What type of model or estimator is used, and is it appropriate (e.g.
  compartmental, agent-based, renewal, regression)? Is it deterministic or
  stochastic?
- Assumptions on disease dynamics and natural history: severity,
  transmission routes and heterogeneity, herd effects, immunity and waning.
- Assumptions on the intervention: what it protects against (infection,
  disease, transmission, death), duration, doses, timing of delivery.
- Assumptions on behaviour and population: contacts by age, demography,
  care-seeking, reporting.
- Simplifying assumptions (open vs closed population, instantaneous
  campaigns, homogeneous mixing) and how they affect the result and its
  uncertainty.
- How were assumptions chosen, how realistic are they, and do they agree
  with trial and post-licensure or other empirical evidence? Write down
  discrepancies with prior understanding and ask experts how much they
  matter.

## Data (Section 2)
- What data were used, and do they represent the population, setting and
  period of interest?
- Where did they come from: trials, observational studies, surveillance,
  literature reviews, other models?
- Are the epidemiological setting and period of the source studies
  relevant? Prefer local, recent, real-world data.
- Were there gaps or missingness, and how were they filled (assumptions,
  extrapolation, borrowing from other settings)? Was transferability
  assessed?
- Was the quality of the key data assessed (e.g. GRADE for effect
  estimates; case definitions and reporting systems for surveillance)?
- "Models are only as good as the data they rely on."

## Fit and epidemiological sense (Sections 3 and 5)
- Does the model reproduce the data it was fitted to (qualitatively, and by
  mean error, mean absolute error or likelihood)?
- Is it over-parameterised, fitting noise and generalising poorly?
- Are the data it was fitted to incomplete, and how could that affect the
  outcome?
- Do fitted parameter values make epidemiological sense? Are there
  implausible trends or predictions that deviate from data without
  explanation? Consult experts when results are counterintuitive.
- Do the results intuitively make sense?

## Validation (Section 6)
No single checklist applies to all models; decide what matters for this
one. Types:
- **Face validity**: experts review structure, data, assumptions, results.
- **Internal validity**: code and calculations are checked.
- **Cross-validation**: test on held-out data, data subsets or parameter
  sets; multi-model comparison is a special case.
- **External validity**: compare with real-world observations.
- **Predictive validity**: do later observed outcomes fall within the
  model's uncertainty range? This may only be possible years later: say
  what to compare and when.
Key questions: before projecting, does the model reproduce historical
estimates? Which inputs or assumptions influence results most (these are
the data worth collecting)?

## Uncertainty (Section 7)
Types:
- **Structural**: assumptions about how the disease spreads or progresses.
- **Parameter**: unknown exact values of inputs.
- **Heterogeneity**: individual or group differences averaged in the model.
- **Stochastic**: random variation that more data cannot reduce
  (absent in deterministic models).
Questions:
- Was uncertainty in the data sources included? If only fitting
  uncertainty is captured, interpret cautiously.
- Were ranges of input parameters tested (epidemiological, health-system,
  intervention, operational)? One-way, multi-way, probabilistic?
- What assumptions were tested across scenarios?
- Over what time period? Longer horizons mean more uncertainty.
- What population? A whole country should be more uncertain than a small
  subset.
- Do simplifications hide real-world variability (e.g. doses delivered in
  one instant rather than over weeks and areas)?
- Confidence intervals reflect sampling uncertainty in a parameter;
  uncertainty intervals also reflect model limitations and data quality.
  Label which is reported.
- Two models that agree may capture different uncertainties: look at the
  uncertainty of each, not only the agreement.

## Robustness and scenarios (Section 8)
- How will uncertainty affect the decision? Does the decision differ
  depending on where in the range the truth lies (e.g. an ICER range
  straddling a threshold)?
- Do key results change **qualitatively** within the explored range of key
  parameters? Stable rankings of scenarios across sensitivity analyses give
  more confidence.
- Over what time period were impacts measured? Different horizons can
  favour different options.
- How do scenarios compare with the status quo? Is there a baseline or
  counterfactual?
- Do scenario intervals overlap (no clear superior option) or not?
- Are scenarios feasible and relevant (no 100% coverage, no
  contraindicated use)? Infeasible scenarios make results less useful.

## Generalisability and context (Section 9)
- Intervention characteristics (efficacy, duration, schedule, delivery)
  usually transfer; demography, health-seeking, transmission and pathogen
  epidemiology often do not.
- Health-care infrastructure (delivery capacity, supply, cold chain) and
  population characteristics (income, education, access) affect coverage
  and effect.
- Warning signs of poor transfer: large gaps between predictions and
  observations, mismatch between assumed and achieved coverage, models
  built for very different settings.
- Beyond the model: feasibility (existing platforms, time, financing,
  acceptance) and equity (access for hard-to-reach groups, non-health
  effects, stigma).
- New evidence (e.g. a safety signal) can invalidate earlier results:
  results are re-examined as evidence accumulates.

## Transparent reporting (Section 10)
Report: data sources used as inputs; outputs measured; model structure;
simplifying assumptions; software or code; estimated and assumed
parameters; validation performed; scenarios considered; uncertainty of the
results; limitations. Use the reporting guideline that applies:
- EPIFORGE: epidemic forecasting and prediction;
- GATHER: global or population health estimates;
- CHEERS: health economic evaluations;
- STROBE / RECORD: observational studies using routinely collected data.

## Success of the analysis (Section 9, later validation)
- Usefulness: relevant to its audience and used in the decision.
- Predictive success: observed outcomes fall within the uncertainty range.
- Procedural success: developed according to good practice, rigorous and
  transparent.
