---
name: B2_epi_cfr_skill
description: >-
  Estimates crude and delay-adjusted case fatality ratios (CFR) from an
  outbreak line list, overall and stratified by age and sex, with 95%
  confidence intervals. Crude CFR is reported for confirmed cases and for
  confirmed plus suspected cases, including when only suspected cases are
  available. Writes every estimate to CSV. Fits onset-to-death and reporting
  delay from the data, and uses a cited literature value only when the data
  cannot support the fit. Use when the user asks for descriptive
  epidemiology, CFR, case fatality, severity, or deaths among confirmed or
  suspected cases.
---

# Case fatality ratio

Estimate how many cases die. Produce one overall summary and the same
estimates by age and by sex. Write the report so a reader can follow every
choice without opening the code.

Report two crude ratios. One uses confirmed cases only. The other uses
confirmed and suspected cases together, so the estimate still exists when
the line list has not been laboratory-confirmed. During a growing outbreak
a crude ratio is too low, because many recent cases have not had time to
die. The delay-adjusted ratio corrects for that wait among confirmed cases.
It is the primary result when confirmed cases exist.

## Inputs

- **De-duplicated / upstream line list (preferred):** When run via `B2_epi_descriptive-epi` or `full-pipeline`, read Domain 1's gated export (`outputs/12_export/`) or the orchestrator's canonical deduplicated line list alongside `schema_mapping.json`. Say which source was used and do **not** re-deduplicate already-deduplicated inputs.
- **Standalone fallback:** Read the cleaned/processed line list (e.g., `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`, sheet `linelist`, or any equivalent `.xlsx`/`.csv`). Do not use the raw workbook for this estimate.
- Columns used (mapped via `schema_mapping.json` when available): `case_type`, `sex`, `age`, `date_onset`, `date_reporting`, `outcome`, `date_outcome`. `id` is used only to audit duplicates in standalone mode.
- Do not copy `case_name` or any other personal identifier into outputs.
- Optional: explicit extract/cutoff date ($T_{\text{cutoff}}$). If not given, read from `schema_mapping.json` or metadata/data dictionary (e.g., `2026-04-28` for Scenario B), or infer from the maximum event date and log it.
- **Scope boundary:** This skill estimates descriptive crude and Nishiura delay-adjusted CFR (`cfr::cfr_static()`). For standalone reporting-delay analysis, see `b2-time-to-clinical-presentation`; for the full severity pyramid (IFR, IHR, CHR, HFR, MCAR outcome-blanking IPW adjustment, and continuous age-severity GAMs), see Domain 3 `severity-estimation`.

## Tools and resources

Work in R. Save the script that produces the numbers.

- **Adjusted and crude CFR:** [`cfr`](https://epiverse-trace.github.io/cfr/)
  function `cfr_static()`. Install it if it is missing
  (`install.packages("cfr")`) and record `packageVersion("cfr")`.
  If installation fails, stop. Do not replace this function with a
  hand-written estimator.
- **Observed delay summary:** `fitdistrplus::fitdist`, which is already
  installed.
- **Right-truncated delay used in the adjustment:** `stats::optim`. The
  truncation time differs for each person, so one `fitdist()` call on the
  raw delays would treat the sample as complete.
- Read the workbook with `readxl`.

### Why `cfr::cfr_static` is the adjusted-CFR method

Use this method for the adjusted estimate, and write this rationale in the
report.

`cfr_static()` implements Nishiura, Klinkenberg, Roberts, and Heesterbeek,
"Early epidemiological assessment of the virulence of emerging infectious
diseases: a case study of an influenza pandemic," *PLoS ONE* 4(8): e6852
(2009), https://doi.org/10.1371/journal.pone.0006852. That paper defines the
confirmed CFR while an epidemic is still underway. The estimator divides
cumulative deaths by the cases who have had time to die, not by all cases.
The proportion who have had time to die is \(u_t\), calculated from the
onset-to-death distribution. The package returns a maximum-likelihood
estimate and a 95% interval.

The interval method is fixed by the package documentation. State which one
applied:

- No delay density (crude ratio): Clopper-Pearson interval from
  `stats::binom.test()`.
- Delay density and fewer than 100 cases: binomial profile likelihood.
- Delay density, at least 100 cases, and an estimate below 0.05: Poisson
  approximation of that profile likelihood.
- Delay density, at least 100 cases, and an estimate of 0.05 or higher:
  normal approximation of that profile likelihood.

Leave `poisson_threshold` at its default of 100.

Do not use `coarseDataTools::EMforCFR` for this task. That function
implements Reich, Lessler, Cummings, and Brookmeyer, *Biometrics* (2012),
for the **relative** CFR between two groups when reporting rates change
over time. It does not estimate the absolute CFR requested here.

The `cfr` interval treats the onset-to-death distribution as known. Say
that in the report, and add the delay-mean sensitivity in the instructions
below.

## Instructions

Carry out the steps in this order. In the report, give each step a short
heading, the numbers that came out of it, and one paragraph that says why
the step was done.

### 1. Define the ratios

Report every ratio below for the overall population and for every stratum.
A death is a row with `outcome == "died"`. A missing outcome stays in the
denominator. Rows classified `Not a case` never enter a numerator or a
denominator.

- **Crude CFR, confirmed.** Confirmed deaths / confirmed cases. Skip it,
  and say so, when that stratum has no confirmed cases.
- **Crude CFR, confirmed and suspected.** (Confirmed deaths + suspected
  deaths) / (confirmed cases + suspected cases). Always calculate this when
  the denominator is at least 1. If the line list has only suspected cases,
  this ratio is suspected deaths / suspected cases. Say that explicitly.
  Explain that suspected cases meet the clinical definition but are not yet
  tested, so this ratio mixes confirmed infections with illnesses that may
  later be ruled out.
- **Delay-adjusted CFR.** `cfr_static()` with the onset-to-death density,
  on the confirmed cohort. This is the primary estimate when confirmed
  cases exist. Explain \(u_t\) in words: it is the share of cases expected
  to have died already if they were going to die. If the stratum has no
  confirmed cases, fit and apply the adjustment to suspected cases instead,
  and label the result "delay-adjusted CFR among suspected cases".

Both crude ratios are naive. Explain that each is biased downward while new
cases are still appearing. Give each a Clopper-Pearson 95% interval from
`binom.test()` (deaths as successes, cases in the denominator as trials).
That is the same interval `cfr_static()` returns when no delay density is
passed. Do not build a daily series just to obtain the crude interval.

Also compute, as a labelled sensitivity and not as a headline, the
resolved-outcome ratio for the same two denominators: deaths / (deaths +
recovered), first among confirmed cases and then among confirmed plus
suspected cases. Explain that this ratio is biased upward if deaths are
recorded sooner than recoveries. Give each a Clopper-Pearson 95% interval.

The line list records sex (`f`, `m`), not gender. Stratify by sex and say
that. Age groups must match the census sheet `population`: `0-4`, `5-14`,
`15-64`, `65+`. Put missing age and missing sex in their own rows. Do not
impute them.

### 2. Build the analysis cohort

The delay-adjusted cohort is confirmed cases when any confirmed row exists.
If none do, use suspected cases and label every adjusted result as
suspected. Keep a row in that cohort only when all of these hold:

- `case_type` is `Confirmed case`, or `Suspected case` if no confirmed rows
  exist
- `date_onset` is present and on or before the last included day
- if `outcome` is `died`, `date_outcome` is present, on or after
  `date_onset`, and on or before the last included day

The date rules above define the cohort for the delay-adjusted estimate.
They do not define the crude ratios. Crude counts use every confirmed row,
and every suspected row, even when onset or death dates are missing.

Count and report every exclusion. In particular, report separately:

- suspected cases, and how many of them died (they stay out of the
  confirmed crude CFR and out of the confirmed delay adjustment; they enter
  the confirmed-and-suspected crude CFR)
- rows classified `Not a case`, and how many of them died (leave them out
  of every ratio; a negative test is not a case death)
- confirmed cases with no onset date (out of the delay adjustment only)
- confirmed deaths with no usable death date, or with death before onset
  (out of the delay adjustment only; they remain in the crude numerators)

When confirmed cases exist, the delay-adjusted ratio uses the confirmed
date-complete cohort. Also quote the all-row confirmed crude ratio (every
confirmed row, missing dates left as they are), which is the crude CFR
defined above, so the effect of the date exclusions is visible. When no
confirmed cases exist, skip that comparison and say that only suspected
cases were available.

If reading an already-deduplicated upstream source (`outputs/12_export/` or `B2_epi_descriptive-epi`), log the upstream deduplication basis and skip the duplicate-id sensitivity (note `"already deduplicated upstream"` in `cfr_sensitivities.csv`). In standalone mode on an undeduplicated workbook, count missing `id` values and duplicate non-missing ids, keep all validated rows in the primary alert-row estimate, and add a deduplicated sensitivity keeping one row per non-missing `id` (if any row for that id died, keep a death); flag for human review if it changes overall CFR by more than 10% relative.

### 3. Estimate the two delays from the data

Fit both delays on the delay-adjusted cohort from step 2 (confirmed when
confirmed cases exist, otherwise suspected). Say which group was used.

**Onset to death**, among rows with `outcome == "died"`:
`date_outcome - date_onset`, in days.

**Reporting delay**, among rows with both `date_onset` and `date_reporting`,
and `date_reporting` on or after `date_onset`:
`date_reporting - date_onset`, in days.

Reporting delay does **not** go into `cfr_static()` when death dates exist.
It answers a different question: how long after onset a confirmed case was
investigated and entered. Say that explicitly so the two parameters are not
swapped. The delay that adjusts the CFR is onset to death.

For each delay, report the number of observations, the observed median and
mean, and two gamma fits. Parameterise gamma as R does in `dgamma`:
`shape` and `scale`, with mean = `shape * scale`.

1. **Observed fit**, `fitdistrplus::fitdist(delays, "gamma")`. This
   describes the delays actually seen. It is not the density passed to
   `cfr_static()`.
2. **Right-truncated fit**, which is the density used for adjustment.
   A person with onset date \(s\) can contribute an observed delay only if
   the event happened by the last included day \(T\). The truncation time is
   \(\tau = T - s\). Maximise

   \[
   \sum_i \left[\log f(d_i) - \log F(\tau_i)\right]
   \]

   with `stats::optim`, where \(f\) and \(F\) are `dgamma` and `pgamma` on
   the shape-scale scale, and only rows with `0 <= d_i <= tau_i` enter.
   Start from the observed shape and scale. Use the Hessian to give a 95%
   interval for the mean (delta method: mean = shape × scale). If `optim`
   does not converge, or the truncated mean is below 1 day or above 60 days,
   discard it, use the observed gamma, and say that the truncation
   correction failed.

Fit a lognormal to the same truncated sample and report its AIC next to the
gamma AIC. Pass the **gamma** density to `cfr_static()`, because that is the
distribution used by Nishiura et al. (2009) and by the package examples.
If the lognormal AIC is lower by more than 2, repeat the overall adjusted
CFR with `dlnorm` and show that result as a sensitivity.

**When the data cannot support a fit.** If fewer than 20 deaths have a
usable onset and death date, do not fit onset-to-death. Search the
literature and cite what you use. Search for the time from symptom onset to
death in human avian influenza A(H5N1): this scenario is a novel H5 virus
with viral pneumonia, so H5N1 case series are the closest analogue.
Pandemic A(H1N1)pdm09 is a weaker analogue for this severity; use it only
if no usable H5N1 source is found, and say why it is weaker. For each
source record authors, year, title, journal, DOI or URL, the population,
the distribution (or the mean and variance), and the sample size. Do not
invent a number and do not cite a page that does not state one. If sources
disagree, show the range, pick the estimate used in `delay_density`, and
say why.

Apply the same 20-observation rule to the reporting delay. If it cannot be
fit, search for the interval from symptom onset to case report or
investigation for human H5N1 or, failing that, pandemic influenza, and
document it the same way. Still do not put the reporting delay into
`cfr_static()`.

### 4. Make the daily series

Build one unbroken daily `Date` sequence from the earliest included onset
through the last included day. No gaps.

- `cases`: rows in the delay-adjusted cohort, counted on `date_onset`
- `deaths`: deaths in that cohort, counted on `date_outcome`

Days with none are explicit zeros. Check `sum(cases)` equals the cohort
size and `sum(deaths)` equals the deaths in the cohort. `cfr_static()`
requires `sum(cases) > sum(deaths)` and a `Date` column named `date`.

For age and sex, use the same date index and subset the rows. Use the
pooled right-truncated onset-to-death gamma for every stratum. If a stratum
has at least 20 deaths with usable dates, also fit a stratum-specific gamma
and use that density for that stratum; say so. Otherwise state that the
pooled delay was used because the stratum had too few deaths for its own
fit.

### 5. Estimate crude and adjusted CFR

For the overall population and for each age and sex stratum, including the
missing rows:

1. Crude CFR, confirmed: `binom.test(confirmed_deaths, confirmed_cases)`.
   Leave the estimate blank when `confirmed_cases` is 0.
2. Crude CFR, confirmed and suspected:
   `binom.test(confirmed_deaths + suspected_deaths, confirmed_cases + suspected_cases)`.
   When `confirmed_cases` is 0, this is the suspected-only crude CFR. Still
   report it, and write "only suspected cases available" in `notes`.
3. Call `cfr_static(data, delay_density = ...)` with the gamma density from
   the truncated fit (or the cited literature density). The series is the
   confirmed cohort when that cohort has any cases, and the suspected cohort
   otherwise. Report `severity_estimate`, `severity_low`, and
   `severity_high` as the adjusted CFR and its 95% interval.
4. If the stratum has fewer than 20 cases in the series used for adjustment,
   report both crude estimates and their intervals, skip the adjusted call,
   and write "fewer than 20 cases for delay adjustment".
5. If a call returns `NA` or errors, report the failure. Do not fill the
   cell with a hand calculation.

State the interval method using the rule in Tools and resources and the
case count and point estimate of that call.

Keep every estimate in a data frame as it is calculated. Do not type a
result into the report and leave it out of the data frame. The CSV files
in Outputs are written from these data frames, and the report is written
from the same data frames.

**Delay sensitivity**, overall only. Re-run the adjusted call twice, with
the gamma mean set to the lower and upper 95% bound from the truncated fit
(hold `shape` fixed and change `scale`). If the delay came from the
literature, use the range across the cited sources or the interval in the
chosen source. Report these two point estimates beside the main result.
Do not replace the main 95% interval with this range. Say that the main
interval does not include delay uncertainty, and that this pair is the
check on that assumption.

### 6. Explain the results in prose

After the table, write:

- what the two overall crude estimates and the adjusted estimate are, in
  percent to one decimal place, with the 95% intervals, and whether the
  inclusive crude ratio is confirmed plus suspected or suspected only
- the direction of the adjustment (adjusted higher or lower than crude) and
  why that direction is expected while cases are still increasing
- which age group and which sex have the highest adjusted CFR, and whether
  any stratum was too small for an adjusted estimate
- the onset-to-death mean used, and the reporting-delay mean, with where
  each number came from
- that the confirmed ratio is not an infection fatality ratio, and that the
  confirmed-and-suspected ratio still omits people who were never reported
  as an alert

## Outputs

Honor any caller-supplied `--output-dir` / pipeline `write_to` path. Default standalone output folder: `outputs/20_descriptive/B2_epi_cfr_skill/`. Do not modify the data files. The script writes the CSV datasets before the narrative. A run that produces only a report is incomplete.

Write CSV as UTF-8 with a header row and one estimate per row. Store ratios
as proportions, not percentages. Leave a cell blank when that estimate was
not calculated. Do not write the word `NA` in place of a blank. Do not put
names in any CSV.

- `cfr_analysis.R` — the script that reads the workbook and writes the
  other files. A reader must be able to re-run it.
- `cfr_estimates.csv` — the primary estimate dataset, one row per stratum
  (overall, each age group, each sex group, including missing). Columns:
  `stratum_type` (`overall`, `age`, `sex`), `stratum`,
  `confirmed_cases`, `confirmed_deaths`, `suspected_cases`,
  `suspected_deaths`, `recovered_confirmed`, `recovered_suspected`,
  `crude_confirmed_cfr`, `crude_confirmed_low`, `crude_confirmed_high`,
  `crude_incl_suspected_cfr`, `crude_incl_suspected_low`,
  `crude_incl_suspected_high`, `adjusted_cfr`, `adjusted_low`,
  `adjusted_high`, `adjusted_population` (`confirmed` or `suspected`),
  `delay_source`, `notes`.
  Leave the confirmed crude columns blank when there are no confirmed cases.
- `cfr_sensitivities.csv` — the other estimate dataset, one row per
  sensitivity. Columns: `estimate_name`, `stratum`, `cases`, `deaths`,
  `recovered`, `estimate`, `low`, `high`, `notes`. Include these rows when
  the analysis produces them:
  `resolved_confirmed`, `resolved_incl_suspected`,
  `dedup_crude_confirmed`, `dedup_crude_incl_suspected`, `dedup_adjusted`,
  `delay_mean_low`, `delay_mean_high`, and `lognormal_adjusted` only when
  the lognormal sensitivity was required. `estimate`, `low`, and `high`
  are proportions.
- `delay_parameters.csv` — one row per delay (onset-to-death, reporting)
  and, where fitted, per stratum-specific onset-to-death. Columns:
  `parameter`, `stratum`, `n`, `observed_median`, `observed_mean`,
  `gamma_shape`, `gamma_scale`, `gamma_mean`, `mean_low`, `mean_high`,
  `aic_gamma`, `aic_lognormal`, `source` (`data` or a citation), `notes`.
- `cfr_report.md` — the narrative, quoting the CSV datasets rather than a
  second set of hand-typed numbers. Use this structure:

  1. Question and the estimands, including both crude ratios
  2. Data, last included day, and cohort, with exclusion counts
  3. Why `cfr::cfr_static` was selected, with the Nishiura et al. (2009)
     citation, and why `EMforCFR` was not
  4. Onset-to-death and reporting delay, with the likelihood and the source
  5. Overall confirmed crude CFR, confirmed-and-suspected crude CFR, and
     adjusted CFR, with 95% intervals and which interval method was used
  6. Age and sex results
  7. Sensitivities: resolved-outcome ratios for both denominators, duplicate
     ids, lognormal delay if required, delay-mean bounds
  8. What this does not estimate, and what a person should check

## Success criteria

- `cfr_estimates.csv` has one row for overall, one row for each age group,
  and one row for each sex group. Each row that has a denominator of at
  least 1 has both crude CFRs (confirmed deaths / confirmed cases, and
  confirmed-plus-suspected deaths / confirmed-plus-suspected cases) and an
  adjusted CFR, each with a 95% interval. If confirmed cases are zero, the
  confirmed crude columns are blank and the second crude CFR is the
  suspected-only ratio.
- `cfr_sensitivities.csv` contains the resolved-outcome, duplicate-id, and
  delay-mean estimates, and the lognormal estimate when that sensitivity
  was required. `delay_parameters.csv` contains onset-to-death and the
  reporting delay. The report quotes these files and does not introduce a
  number that is absent from them.
- Onset-to-death and reporting delay each have a sample size, a mean, and a
  source. The source is the line list, or a full citation. Reporting delay
  is not the density passed to `cfr_static()` unless death dates were
  unusable, and that substitution is stated if it happened.
- The report cites Nishiura et al. (2009) and says why this package was
  used instead of `EMforCFR`.
- Exclusion counts are in the report, and `sum(cases)` in the series matches
  the analysis cohort.
- No estimate sits outside its own reported interval. The script runs from
  the processed workbook without pasted counts.

## Limitations and human review

- The adjusted interval is conditional on the delay distribution. The
  delay-mean sensitivity does not replace a full propagation of delay
  uncertainty.
- The confirmed CFR misses infections that were never tested. The
  confirmed-and-suspected CFR adds untested alerts, some of which will be
  classified "Not a case" after testing, so it is not a cleaner severity
  estimate. Neither ratio is an infection fatality ratio, and neither
  measures whether vaccination worked. Both mix early and later periods of
  care.
- One onset-to-death distribution for every age is a strong assumption.
  Stratum-specific fits are used only when at least 20 deaths are available.
- Duplicate alert ids and blank ids remain in the primary count. The
  one-row-per-id sensitivity has to be read before the number is treated as
  a count of people.
- Names in the workbook are fictional and must still be handled as personal
  data. Do not put them in the report.
- A person responsible for the analysis should check the cohort counts, the
  sign of the crude-versus-adjusted difference, and every literature
  citation before the figures are used in a decision.
