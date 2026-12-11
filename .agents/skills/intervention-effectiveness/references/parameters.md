# Default parameters for the intervention-effectiveness skill

Use a value from this file **only** when the user, a reviewer, the data
dictionary or the briefing does not give it, and it cannot be estimated from
the data (or handed off from `delay-distribution` / `rt-estimation`). Each time
you use one, copy the value and the source into `decision_log.md` and
`outputs/modeling_assumptions.csv`. If the pathogen or intervention is not
listed, ask the user. Do not borrow a value from a different pathogen.

Values marked *check* are reasonable starting points. A person should confirm
them against current literature before results are released.

## Track A: Protection lag (days from vaccination to protection)

| Vaccine type | Default | Sensitivity range | Source |
|---|---|---|---|
| Inactivated or recombinant influenza vaccine, including pandemic strains | 14 | 10–21 | Antibody response takes about 2 weeks; the usual definition in influenza VE studies (e.g. I-MOVE and US Flu VE Network protocols) |
| mRNA or viral-vector vaccine (e.g. COVID-19) | 14 after the dose analysed | 7–21 | Usual definition in COVID-19 VE studies (*check*) |
| rVSV-ZEBOV (Ebola), ring vaccination | 10 | 7–14 | Henao-Restrepo et al., Lancet 2017; 389:505–518 |
| Unknown or new vaccine | 14 | 10–21 | Convention; write a question for review |

Always check the chosen lag against the VE-by-time-since-vaccination curve
(never cherry-pick the lag that maximises VE).

## Track B: NPI implementation lag (days from mandate date to $R_t$ response)

| $R_t$ date alignment (from `rt-estimation`) | Default lag $L$ | Sensitivity range | Rationale |
|---|---|---|---|
| Infection-date $R_t$ (`gp_renewal`, `cori_infection`) | 1 day | 0–3 days | Behavioral/policy rollout takes ~1 day to affect new infections |
| Onset-date $R_t$ (`cori`, `wt`) | Mean incubation period (e.g. 3–5d) | $\pm 3$ days | Onset lags infection by the incubation period |

## Serosurvey test accuracy

There is **no default**. Sensitivity and specificity depend on the assay, so
take them from the data dictionary, the briefing or the assay's validation.
If none is available, ask. Without them, report crude seropositivity only.

## Eligibility thresholds

| Track / Method | Threshold | Rationale |
|---|---|---|
| Track A `M1` TND (illness) | ≥ 50 protected | With ~50 vaccinated records, VE=50% has ~±25 pp 95% CI |
| Track A `M1b` Hospitalized TND (severe disease) | ≥ 20 protected hospitalized cases | Minimum precision for overall VE against hospitalized disease |
| Track A `M2` Cohort | ≥ 30 protected | Smallest group to detect ~15 pp attack-rate difference |
| Track A `M3` Screening | ≥ 20 protected cases | Less data-hungry but more sensitive to coverage errors |
| Track A `M4` Serosurvey | ≥ 20 protected | As M3, plus assay misclassification |
| Track A `M5` Conditional severity given illness | ≥ 10 severe events among protected | Below this CI almost always spans −100% to 100% |
| Track A `M6` Area $R_t$ regression | ≥ 20 area-weeks with coverage > 10% (using `rt-estimation` outputs) | Below 10% coverage no transmission effect is detectable |
| Track B `NPI-1` / `NPI-2` ITS / Before-After | ≥ 14 reliable pre-days & ≥ 10 reliable post-lag days in `rt_draws.csv` | Required to separate pre-trend from intervention step/slope change |
| Track B `NPI-3` Staggered DiD | ≥ 4 areas with ≥ 7d staggered adoption | Needed to test parallel pre-trends and separate calendar trends |

These thresholds are pragmatic minimums, not power calculations. A user or
reviewer may change them, and the change must be logged. A method run below
its threshold is labelled "exploratory".
