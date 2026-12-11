# Delay distributions for Rt

| Delay | Needed for | Typical data |
|---|---|---|
| Generation interval (GI): infection → infection | every method except final size and NGM | rarely observed; use the serial interval or literature |
| Serial interval (SI): onset in infector → onset in infectee | proxy for the GI | linked case pairs from contact tracing |
| Incubation period: infection → onset | shifting Rt from onset date to infection date; checking SI against GI | exposure windows (first and last contact with source) |
| Reporting delay: onset → report | nowcasting recent onsets | onset and report dates in the line list |

## Biases to correct

1. **Daily (interval) censoring.** Dates are recorded to the day. Assume the
   primary event is uniform within its day and integrate:

       P(daily delay = d) = ∫_0^1 [F(d + 1 − u) − F(d − u)] du

   (see `pc_pmf` in `references/porting.md`, approximated on a 20-point grid of u).
2. **Exposure windows.** When infection is only known to lie in [L, U]
   (first and last contact, but not after onset), assume it is uniform there:

       P(onset day o) = mean over e in [L, U+1) of [F(o + 1 − e) − F(o − e)]

   Set U = min(last contact, onset). A missing last contact means U = onset.
3. **Right truncation.** Near the extract date T, only short delays have been
   observed. Condition each record on the delay being observable:

       L_i = P(d_i) / P(delay ≤ T − primary_i)

   Without this, recent reporting delays and serial intervals are too short,
   and nowcasts are too small. Ignoring it is the most common error.
4. **Dynamical bias.** During growth, recent infectors dominate, so SIs from
   onset-date cohorts are short. Truncation conditioning above mostly removes
   it; also compare fits on early and late pairs.
5. **Linkage errors.** Pairs linked by name can be wrong (duplicate names,
   wrong direction). Use only unique names; inspect negative or very long SIs.

## Fitting

- Candidate families: lognormal, gamma, Weibull. Fit each by maximum
  likelihood with the censoring and truncation terms; compare by AIC. A
  difference under 2 means no preference: show both if they lead to different
  Rt or nowcasts.
- Report: n, mean, SD, median, 95th percentile, 95% intervals of mean and SD
  (from the inverse Hessian, by drawing parameters from a multivariate normal).
- Check stability over time: fit the best family per ISO week (`n >= 30`) of
  the primary event with truncation correction and inspect weekly means.
  Compare the reporting delay in the last 14 days with the 14 days before
  (`>= 30` cases per half) and warn if their 95% intervals do not overlap;
  then rerun using the recent 14-day delay window as a sensitivity analysis.
- **Which records to use for the reporting delay:** every record that
  enters the case series, including weighted suspected cases. Truncation is
  by report date, so dropping the most recently reported records (often the
  untested suspects) makes the delay look shorter and the nowcast too small.
- Implementations: delegate standalone delay fitting to `delay-distribution`,
  implement from scratch per `references/porting.md`, or use language packages
  (R: `primarycensored`, `epidist`, `EpiNow2::estimate_delay`, `coarseDataTools`;
  Python: `scipy.optimize` / `pymc`; Julia: `CensoredDistributions.jl` via
  `epiaware-packages`).

## Serial interval as GI

- Same mean when incubation and infectiousness are independent; the SI has
  larger variance and can be negative with pre-symptomatic transmission.
- **Negative serial intervals** (infectee onset before infector onset)
  happen with pre-symptomatic transmission. Dropping them biases the mean
  up. Fit a normal distribution instead (signed-SI mode in `references/porting.md`)
  and derive the GI via `gi_from_si`:

      mean_GI = mean_SI,   var_GI = var_SI − 2 var_incubation

  This assumes the two incubation periods are independent of each other and
  of infectiousness. If var_SI − 2 var_inc is very small or negative, the
  assumption fails (floor the GI CV at 0.15 and emit a warning): then
  prefer a GI from the literature and say so.
- Contact tracing finds pairs forwards (index case → contacts they
  infected), so conditioning on the infector's onset (right truncation at
  T − infector onset) is the right correction. Pairs found backwards
  (infectee → who infected them) have shorter intervals during growth and
  need a growth-rate correction instead.
- The discretised GI used in renewal methods must have w_0 = 0 (no same-day
  transmission): drop w_0 and renormalise.
- Literature values: record the source, the population, and the mean and SD
  with their uncertainty. Use the closest setting and pathogen variant.

## Nowcasting with a reporting delay

Expected completeness of onset day t at extract date T:

    F_t = P(onset-to-report delay ≤ T − t)        (pc_cdf in references/porting.md)

Draw the not-yet-reported cases N_t − O_t ~ NegBin(size = O_t, prob = F_t)
(the number of failures before O_t successes), for each draw of the delay
parameters. This keeps the zero-count problem (no observed cases means no
nowcast) and becomes unstable when F_t is small; treat days with F_t < 0.5
as unreliable and say so.

Better nowcasting (EpiNow2, `epinowcast`, `NobBS`) models the reporting
triangle (onset × report date) and changes in delay over time. Use them when
delays vary by weekday or are changing.

## Missing onset dates

Impute onset = report date − a draw from the reporting delay (per simulation),
rather than dropping the cases. Report how many were imputed.
