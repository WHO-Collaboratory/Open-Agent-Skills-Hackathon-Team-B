# Track B: Non-Pharmaceutical & Policy Intervention Effectiveness (`npi_methods.md`)

Use Track B when evaluating whether non-pharmaceutical or policy interventions (NPIs — e.g. school/workplace closures, gathering bans, mobility restrictions, quarantine/isolation mandates, mask mandates, border measures, or ring prophylaxis) reduced transmission.

**Hard Rule:** Never estimate $R_t$ inline inside `intervention-effectiveness`. Always consume `rt_posterior.csv` and `rt_draws.csv` from the **`rt-estimation`** skill (city-wide and/or area-stratified) and propagate $R_t$ posterior uncertainty across draws.

## Required & Optional Data Roles (`N1–N4`)
| Role | Description | Required? |
|---|---|---|
| `N1` | Intervention calendar: exact start/end dates, affected regions/areas, intervention type(s), and any stringency/compliance indicator | Required |
| `N2` | Upstream `rt_posterior.csv` and `rt_draws.csv` from **`rt-estimation`** (aligned to **infection dates** when available; onset-date $R_t$ requires explicit incubation-lag shifting) | Required |
| `N3` | Behavioral / mobility / contact-rate time series (e.g. mobility index, average daily contacts) | Optional (enables `NPI-4`) |
| `N4` | Ascertainment & testing audit (`ascertainment.csv` from `rt-estimation/scripts/check_ascertainment.R`) | Strongly recommended |

## Eligibility Matrix (`NPI-1` to `NPI-4`)
| Method | Eligible When | Estimand & Implementation |
|---|---|---|
| `NPI-1` Interrupted Time Series (ITS) on `rt_draws.csv` | $\ge 14$ reliable pre-intervention days and $\ge 10$ reliable post-lag days in `rt_draws.csv` | Fit segmented log-linear regression $\log R_t = \beta_0 + \beta_1 t + \beta_2 \mathbb{I}(t \ge t_0 + L) + \beta_3 (t - t_0 - L)_+$ separately on each posterior draw $b = 1 \dots B$ from `rt_draws.csv` (using Newey-West / AR(1) SEs per draw), then combine via Rubin's rules / posterior mixture to report relative reduction $1 - \exp(\beta_2)$ with 95% UI. |
| `NPI-2` Before / After Case Reproduction Number ($R_c$) | Wallinga–Teunis `rt_draws.csv` available with $\ge 10$ reliable days pre- and post-intervention | Compare mean/median $R_c$ before vs after $t_0 + L$ across posterior draws; cross-check independently with the crude before/after growth check in `human-review-report/references/crude_checks.md`. |
| `NPI-3` Staggered Regional Difference-in-Differences (DiD) / Synthetic Control | $\ge 4$ areas with staggered adoption dates ($\ge 7$ days apart) and area-stratified `rt_draws.csv` | Estimate two-way fixed-effects (area + calendar week) or Callaway–Sant'Anna / synthetic control effect on $\log R_{a,t}$ across posterior draws; **must** test parallel pre-trends ($p$-value + visual check) and document spatial spillover via mobility. |
| `NPI-4` Mobility / Contact Mediation Check | Role `N3` present alongside `N1` and `N2` | Quantify timing and magnitude of mobility/contact drop relative to $t_0$ (detects voluntary anticipation *before* official mandate) and correlation with $\Delta \log R_t$. |

## Mandatory Confounding & Bias Guardrails
1. **Concurrent Interventions (Co-Intervention Rule):** If two or more major NPIs (or an NPI + vaccination surge) start within $\pm 5$ days in the same geography, **refuse single-intervention attribution**. Report the **combined bundle effect** and flag `Requires-Human-Review`.
2. **Behavioral Anticipation:** Check whether $R_t$ or mobility began declining *before* $t_0$ (e.g. `t_0 - 7` to `t_0 - 1`). If pre-trend slope $\beta_1 < 0$ is significant, do not attribute the entire post-intervention level drop to the mandate.
3. **Ascertainment Confounding:** Inspect `N4` (`check_ascertainment.R`). If testing volume, case definition, or alert investigation shifted within $\pm 7$ days of $t_0$, mark the transmission effect **provisional** and flag `Requires-Human-Review`.
4. **Quantitative Bias Analysis (E-value):** Compute the VanderWeele & Ding (2017) E-value via `uncertainty-analysis/scripts/bias_analysis.R evalue` for the primary relative $R_t$ reduction (and its CI bound closest to 1) to state how strong an unmeasured confounder would need to be to explain away the effect.
5. **Pre-Specified Implementation Lag ($L$):** Pre-specify $L$ before fitting (0–2 days on infection-date $R_t$; 3–7 days on onset-date $R_t$ to account for incubation). Test sensitivity at $L \pm 3$ days; never cherry-pick the lag that maximizes the drop.
