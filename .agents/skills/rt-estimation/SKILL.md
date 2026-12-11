---
name: rt-estimation
description: Single source of truth for reproduction number estimation (R0, time-varying instantaneous Rt, case reproduction number Rc, growth rate, and doubling time) from outbreak case data or correlated nowcast draws, with full delay and overdispersion uncertainty. Unifies the 5-stage Gostic et al. (2020) canonical-fixture protocol with tested R (Cori/EpiEstim, Wallinga-Teunis, growth rate, Richardson-Lucy deconvolution, and EpiNow2 / Matern-3/2 GP-Renewal Laplace) and Python reference implementations. Use when asked for Rt, R0, R, reproduction number, transmissibility, growth rate, or doubling time. Do not duplicate Rt inside nowcasting, forecasting, or intervention-effectiveness skills.
---

# Reproduction Number Estimation (`rt-estimation`)

**Single Source of Truth:** All reproduction number ($R_0$, instantaneous $R_t$, case $R_c$, growth rate $r_t$) estimation across the modelling suite lives in this skill. Downstream skills (`forecasting`, `intervention-effectiveness`, `forecast-evaluation`) **consume** `rt_posterior.csv` and `rt_draws.csv` from `rt-estimation` rather than re-implementing Cori or EpiNow2 inline.

This skill unifies two complementary layers:
- **Mode A — Method-Neutral 5-Stage Audited Protocol** (`references/01-scope-and-audit.md` through `05-report-and-handoff.md`, `references/gostic-best-practices.md`, `references/delay-handoff-contract.md`, `references/rt-checklist.md`, and canonical fixtures `assets/fixtures/R1–R4`). Required when building custom Bayesian/Julia/Stan models or running via `transmission-modelling`.
- **Mode B — Tested Reference Implementation** (`references/methods.md`, `delays.md`, `uncertainty.md`, `porting.md`, and `scripts/` in R + stdlib Python), supporting Cori with quasi-likelihood overdispersion $\phi$, Wallinga–Teunis, growth rate (onset & report-date), Richardson–Lucy infection deconvolution, and `gp_renewal` (native `EpiNow2::epinow` Stan HMC or offline R Matérn-3/2 GP-Renewal Laplace fallback).

## Inputs & Upstream Handoffs
- **Required (one of)**:
  - Correlated nowcast posterior draws `--nowcast-draws <nowcasting_out>/outputs/nowcast_draws.csv` (`draw_id, reference_date, count`, $\ge 10$ distinct draws) from the **`nowcasting`** skill (**preferred** in real-time outbreaks — never plug in point/median nowcasts without explicit override and warning).
  - Case line list `--input CSV` (with `--date-col`, optional `--report-col`, `--weight-col`, `--imported-col`, `--filter`).
  - Daily incidence `--incidence CSV` (`date, cases [, imported]`).
- **Required for renewal / growth methods**: Generation interval (`--gi-fit` from **`delay-distribution`** / `fit_delay.R` or `--gi DIST:MEAN:SD[:MEAN_SE:SD_SE]`, strictly lag-1-first with $g_0 = 0$). Use `--gi-from-si yes --incubation-fit` when deriving GI from a serial interval.
- **Optional**: Incubation period (`--incubation-fit`), testing/alerts tables for `scripts/check_ascertainment.R`, and `--nowcast-summary` (`daily_nowcast.csv` for `completeness_cdf`).

### From the pipeline's published dataset

In a pipeline run, make the flat files this skill's R scripts read from the published dataset,
whatever the scenario calls its columns (they are found by role in `schema.json`):

```bash
python .agents/skills/rt-estimation/scripts/prepare_rt_inputs.py --published outputs/12_export/published --out outputs/32_rt/inputs
```

It writes `cases_confirmed.csv`, `incidence.csv`, `si_pairs.csv` (infector and infectee onsets
through the declared person links), `incubation.csv`, `tests.csv`, `pending.csv` and a report of
what was dropped and why. Give `--confirmed`, `--negative`, `--suspected` when the case classes
are not recognisable by the words "confirm", "not a case" and "suspect".

## Mode A: 5-Stage Method-Neutral Protocol (Gostic et al. 2020 + Canonical Fixtures)
Follow stages 1–5 in order and append each exit gate to `rt-analysis-log.md`:
1. **Stage 1 (Scope & Audit):** [references/01-scope-and-audit.md](references/01-scope-and-audit.md)
2. **Stage 2 (Specification & Delay Alignment):** [references/02-specification.md](references/02-specification.md)
3. **Stage 3 (Canonical Verification `R1–R4`, commit-before-reveal):** [references/03-verify-canonical.md](references/03-verify-canonical.md)
4. **Stage 4 (Fit, Diagnostics & PPCs):** [references/04-fit-and-diagnose.md](references/04-fit-and-diagnose.md)
5. **Stage 5 (Checklist Reporting & Handoff):** [references/05-report-and-handoff.md](references/05-report-and-handoff.md)

On-demand methodological references:
- Best practices (Gostic et al. 2020): [references/gostic-best-practices.md](references/gostic-best-practices.md)
- Delay & nowcast handoff contract: [references/delay-handoff-contract.md](references/delay-handoff-contract.md)
- Auditable 12-item $R_t$ checklist: [references/rt-checklist.md](references/rt-checklist.md)
- Fixture manifest digest (`SHA256SUMS`): verify with `shasum -a 256 -c assets/fixtures/SHA256SUMS` before Stage 3. Never open `assets/fixtures/reference/tier2/` before committing blind estimates to `rt-analysis-log.md`.

## Mode B: Tested Reference Implementation (R Default, Python Core)
Reference guides: [references/methods.md](references/methods.md) (9-method decision table), [references/delays.md](references/delays.md), [references/uncertainty.md](references/uncertainty.md), [references/porting.md](references/porting.md).

1. **Consume upstream nowcast draws (preferred)** or run directly on a line list:
   ```bash
   # Preferred: consume correlated joint draws from the nowcasting skill
   Rscript .agents/skills/rt-estimation/scripts/estimate_rt.R \
     --nowcast-draws outputs/nowcast/outputs/nowcast_draws.csv \
     --nowcast-summary outputs/nowcast/outputs/daily_nowcast.csv \
     --gi gamma:3.1:1.8 \
     --methods cori,wt,growth,gp_renewal \
     --out-dir outputs/rt

   # Standalone line-list mode (uses lightweight fallback nowcast_draw if report-col supplied)
   Rscript .agents/skills/rt-estimation/scripts/estimate_rt.R \
     --input cases.csv --date-col date_onset --report-col date_reporting \
     --gi-fit si_fit.csv --gi-from-si yes --incubation-fit inc_fit.csv \
     --methods cori,wt,growth,growth_report,cori_infection,gp_renewal \
     --out-dir outputs/rt
   ```
2. **Audit ascertainment stability** whenever testing or alerts tables exist:
   ```bash
   Rscript .agents/skills/rt-estimation/scripts/check_ascertainment.R \
     --tests tests.csv --date-col date_onset --result-col result \
     --positive-value positive --out-dir outputs/rt
   ```
3. **Cross-check with at least two independent methods** (e.g., `cori` with overdispersion $\phi$ vs `gp_renewal` or `wt` or `growth_report`), and never rely on naive unshifted report-date fitting or median-only nowcast plug-ins.
4. **Optional meta-audit & human review:** Run `modeling-audit` (`--task rt`) and `human-review-report` (crude week-on-week growth → R bracket cross-check) before releasing $R_t$ conclusions.

## Outputs & Downstream Handoff Contract
- `rt_posterior.csv` (and `outputs/rt_posterior.csv`): Standardized 9-quantile grid (`day_or_date, rt_q01, rt_q025, rt_q05, rt_q25, rt_q50, rt_q75, rt_q95, rt_q975, rt_q99, prob_rt_gt_1, infections_q50, infections_q025, infections_q975, method, date_type, is_right_edge, reliable`) consumed by **`forecasting`** (`--rt-file`) and **`forecast-evaluation`**.
- `rt_draws.csv` (and `outputs/rt_draws.csv`): Long-format correlated posterior draws (`draw_id, date, method, rt`) consumed by **`intervention-effectiveness`** (Track A `M6`/`M7` and Track B ITS/DiD) so full $R_t$ uncertainty is propagated.
- `rt_estimates.csv`, `incidence.csv`, `summary.txt`, `rt_plot.png`, plus optional `ascertainment.csv` and `rt-analysis-log.md`.
- `outputs/data_capabilities.csv`, `outputs/modeling_choices.csv`, `outputs/run_metadata.csv`, `outputs/modeling_assumptions.csv`, and `modeling_assumptions.md`.

## Success Criteria
1. Single-source compliance: no median-only nowcast plug-in; correlated draws propagated when `--nowcast-draws` is supplied.
2. All 9 quantiles in `rt_posterior.csv` are finite, strictly positive, and monotonically ordered (`rt_q01 <= ... <= rt_q99`), with `prob_rt_gt_1` in `[0, 1]`.
3. At least two independent methods compared when assumptions allow, with overdispersion $\phi$ (or NegBin likelihood in `gp_renewal`) enabled.
4. Right-edge truncation / completeness cut-off (`>= 80%` onset / `>= 90%` infection) clearly flagged and never reported as an epidemic decline.
5. `outputs/modeling_assumptions.csv` (12-column schema) and `modeling_assumptions.md` produced with zero PII leakage.
6. Unit tests (`Rscript scripts/tests/run_tests.R`) and fixture digests (`SHA256SUMS`) pass.

## Assumptions Checklist
Every run MUST emit `outputs/modeling_assumptions.csv` and `modeling_assumptions.md` using the unified 12-column register (`assumption_id, domain, origin, assumption, value_or_spec, basis, alternatives_considered, handling, sensitivity_or_check, impact_if_violated, reviewer_check, status`) and verify every item below:
- [ ] **Estimand clarity (`origin: Analyst choice`)**: Instantaneous $R_t$ vs case $R_c$ vs exponential growth $r_t$ explicitly named and matched to the policy question (`handling: Sensitivity`).
- [ ] **Generation interval & indexing (`origin: Data-dictated | Literature/External`)**: GI is strictly lag-1-first ($g_0 = 0$), source & uncertainty are propagated across draws, and any SI-as-GI proxy or variance-floor warning is explicitly logged (`handling: Propagate`).
- [ ] **Delay alignment (`origin: Analyst choice`)**: Infection-to-observation delay handled via forward convolution (`gp_renewal`) or deconvolution (`cori_infection`) rather than naive mean-date shifting (`handling: Sensitivity`).
- [ ] **Right-edge truncation (`origin: Data-dictated`)**: Correlated nowcast draws from `nowcasting` propagated (or standalone fallback explicitly flagged `Requires-Human-Review`), with unreliable right-edge days masked/shaded (`handling: Propagate`).
- [ ] **Observation overdispersion (`origin: Data-dictated`)**: Quasi-likelihood $\phi$ or NegBin dispersion estimated rather than assuming Poisson noise (`handling: Propagate`).
- [ ] **Ascertainment & testing stability (`origin: Data-dictated`)**: Testing volume, positivity ceiling, and alert-investigation stability audited via `check_ascertainment.R` (`handling: Bias-Analysis`).
- [ ] **Smoothness & seeding history (`origin: Analyst choice`)**: Window width / GP lengthscale and pre-$t=1$ seeding history documented and checked against abrupt changepoints (`handling: Sensitivity`).
- [ ] **Spatial & importation homogeneity (`origin: Data-dictated`)**: Imported cases separated where recorded; sub-national heterogeneity checked (`--filter`) before reporting aggregate $R_t$ (`handling: Limitation`).

## Limitations and Human Review
- $R_t$ measures transmission among *detected* cases; testing or case-definition shifts mimic transmission changes unless reviewed via `check_ascertainment.R`.
- Back-calculated or GP-Renewal infection-date $R_t$ at the right edge is prior-influenced and sensitive to reporting-delay drift.
- An epidemiologist must review `modeling_assumptions.md`, the GI source, ascertainment flags, and right-edge wording before sharing results.
