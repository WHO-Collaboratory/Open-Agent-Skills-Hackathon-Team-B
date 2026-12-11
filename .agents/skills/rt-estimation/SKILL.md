---
name: rt-estimation
description: >-
  Language-agnostic, spec-driven single source of truth for reproduction number estimation
  (R0, time-varying instantaneous Rt, case reproduction number Rc, growth rate, and doubling
  time) from outbreak case data or correlated nowcast draws, with full delay and
  overdispersion uncertainty. Unifies the 5-stage Gostic et al. (2020) canonical-fixture
  protocol (R1-R4) with complete language-neutral specifications for Cori/EpiEstim,
  Wallinga-Teunis, growth rate, Richardson-Lucy deconvolution, ascertainment audits, and
  generative GP-Renewal (HMC or Matern-3/2 KL Laplace), implemented in the user's chosen
  language. Use when asked for Rt, R0, R, reproduction number, transmissibility, growth
  rate, or doubling time. Do not duplicate Rt inside nowcasting, forecasting, or
  intervention-effectiveness skills.
license: MIT
---

# Reproduction Number Estimation (`rt-estimation`)

**Single Source of Truth:** All reproduction number ($R_0$, instantaneous $R_t$, case $R_c$, growth rate $r_t$) estimation across the modelling suite lives in this skill. **This skill ships zero language-locked scripts** — you generate, run, and verify the estimation pipeline in the user's chosen language from the bundled specifications. Downstream skills (`forecasting`, `intervention-effectiveness`, `forecast-evaluation`) **consume** `rt_posterior.csv` and `rt_draws.csv` from `rt-estimation` rather than re-implementing Cori or EpiNow2 inline.

## Session Setup & Workflow Selection (First-Invocation Intake)

Before writing or running any $R_t$ code:
1. **Check for an active session profile**: Inspect conversation context and `outputs/00_modeling_session.json`. If active (`"persist_for_session": true`), display a 1-line summary (language, compute, time budget, implementation style), allow per-skill overrides, and skip re-asking. Pre-fill any answers already stated in the prompt.
2. **If unset, ask these 5 questions in one concise exchange** (check locally installed runtimes read-only if helpful; never install anything without consent):
   - **Language**: Which programming language should scripts be written in? (e.g., Python, R, Julia, Stan/CmdStan, or other — never force a default.)
   - **Compute available**: `laptop` (<=4 cores / <=16 GB RAM), `workstation` (8–32 cores), `hpc` (cluster), or `gpu`?
   - **Time budget**: `rapid` (<15 min), `standard` (15–60 min), or `deep` (>1 hr / publication-grade)?
   - **Implementation style**: `from_scratch` (minimal/standard libraries), `existing_packages` (established packages in your language), or `hybrid`?
   - **Session persistence**: Save these choices to `outputs/00_modeling_session.json` for this session/project so all subsequent modelling skills inherit them automatically?
3. **Recommend a tailored $R_t$ workflow & confirm**:
   - `rapid` / `laptop` or `from_scratch`: Cori with overdispersion $\phi$ + Wallinga–Teunis + exponential growth rate (+ Richardson–Lucy deconvolution when incubation is known) + Matérn-3/2 KL GP-Renewal Laplace (all specified in [references/porting.md](references/porting.md)).
   - `standard` / `deep` + `existing_packages`/`hybrid`: R (`EpiEstim`, `EpiNow2::epinow`, `epinowcast`), Python (`scipy`/`statsmodels` + `pymc`/`numpyro` latent-infection renewal), Julia (`ComposableRecurrences.jl` / `ComposableTuringIDModels.jl` via `epiaware-packages`), plus canonical fixtures `R1–R4`.
4. **Persist & implement**: Write `outputs/00_modeling_session.json` (`schema_version`, `language`, `compute`, `cpu_cores`, `time_budget`, `implementation_style`, `preferred_packages`, `persist_for_session`, `confirmed_on`, `overrides`) if opted in. Generate relative-path, seeded scripts under `scripts/rt_estimation/` (never inside `.agents/skills/`).

## Inputs & Upstream Handoffs
- **Required (one of)**:
  - Correlated nowcast posterior draws `outputs/nowcast_draws.csv` (`draw_id, reference_date, count`, $\ge 10$ distinct draws) from the **`nowcasting`** skill (**preferred** in real-time outbreaks — never plug in point/median nowcasts without explicit override and warning).
  - Case line list (with event date, optional report date, case weight, imported flag, stratum filter).
  - Daily incidence (`date, cases [, imported]`).
- **Required for renewal / growth methods**: Generation interval (`delay-handoff.json` / `delay-posterior-draws.csv` from **`delay-distribution`** or literature mean/SD/SEs, strictly lag-1-first with $g_0 = 0$). Use SI-to-GI conversion with incubation uncertainty when deriving GI from a serial interval.
- **Optional**: Incubation period distribution, testing/alerts tables for the ascertainment stability audit, and `daily_nowcast.csv` for `completeness_cdf`.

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

## Mode B: Spec-Driven Operational Workflow (Any Language)
Reference specifications: [references/methods.md](references/methods.md) (9-method decision table), [references/delays.md](references/delays.md), [references/uncertainty.md](references/uncertainty.md), [references/porting.md](references/porting.md) (exact formulas, Matérn-3/2 GP-Renewal Laplace, ascertainment checks, schemas, simulation-recovery benchmarks, and cross-language package map).

1. **Complete Session Setup** and confirm the selected methods and language stack.
2. **Consume upstream nowcast draws (preferred)** or apply the standalone fallback nowcast (`references/porting.md` §2.1, flagged `Requires-Human-Review`).
3. **Generate & execute the $R_t$ script(s)** in the user's chosen language comparing **at least two independent methods** (e.g., Cori with overdispersion $\phi$ vs `gp_renewal` or Wallinga–Teunis or `growth_report`), propagating full GI, delay, and nowcast uncertainty across draws. Never rely on naive unshifted report-date fitting or median-only nowcast plug-ins.
4. **Audit ascertainment stability** whenever testing or alerts tables exist (`references/porting.md` §4 -> `ascertainment_weekly.csv`, `ascertainment_summary.txt`, `ascertainment.png`).
5. **Verify invariants & QA**: Run edge-case verification checks (`references/porting.md` §6), canonical fixtures (`SHA256SUMS`) where applicable, **`modeling-audit`** (`M1–M12`), and **`human-review-report`** (`HUMAN_REVIEW.md`).

## Outputs & Downstream Handoff Contract
- `rt_posterior.csv` (and `outputs/rt_posterior.csv`): Standardized 9-quantile grid (`day_or_date, rt_q01, rt_q025, rt_q05, rt_q25, rt_q50, rt_q75, rt_q95, rt_q975, rt_q99, prob_rt_gt_1, infections_q50, infections_q025, infections_q975, method, date_type, is_right_edge, reliable`) consumed by **`forecasting`** and **`forecast-evaluation`**.
- `rt_draws.csv` (and `outputs/rt_draws.csv`): Long-format correlated posterior draws (`draw_id, date, method, rt`) consumed by **`intervention-effectiveness`** (Track A `M6`/`M7` and Track B ITS/DiD) so full $R_t$ uncertainty is propagated.
- `rt_estimates.csv`, `incidence.csv`, `summary.txt`, `rt_plot.png`, plus optional `ascertainment_weekly.csv` and `rt-analysis-log.md`.
- `outputs/data_capabilities.csv`, `outputs/modeling_choices.csv`, `outputs/run_metadata.csv`, `outputs/modeling_assumptions.csv`, and `modeling_assumptions.md`.

## Success Criteria
1. Single-source compliance: no median-only nowcast plug-in; correlated draws propagated when `nowcast_draws.csv` is supplied.
2. All 9 quantiles in `rt_posterior.csv` are finite, strictly positive, and monotonically ordered (`rt_q01 <= ... <= rt_q99`), with `prob_rt_gt_1` in `[0, 1]`.
3. At least two independent methods compared when assumptions allow, with overdispersion $\phi$ (or NegBin likelihood in `gp_renewal`) enabled.
4. Right-edge truncation / completeness cut-off (`>= 80%` onset / `>= 90%` infection) clearly flagged and never reported as an epidemic decline.
5. `outputs/modeling_assumptions.csv` (12-column schema) and `modeling_assumptions.md` produced with zero PII leakage.
6. Edge-case verification invariants (`references/porting.md` §6) and fixture digests (`SHA256SUMS`) pass.

## Assumptions Checklist
Every run MUST emit `outputs/modeling_assumptions.csv` and `modeling_assumptions.md` using the unified 12-column register (`assumption_id, domain, origin, assumption, value_or_spec, basis, alternatives_considered, handling, sensitivity_or_check, impact_if_violated, reviewer_check, status`) and verify every item below:
- [ ] **Estimand clarity (`origin: Analyst choice`)**: Instantaneous $R_t$ vs case $R_c$ vs exponential growth $r_t$ explicitly named and matched to the policy question (`handling: Sensitivity`).
- [ ] **Generation interval & indexing (`origin: Data-dictated | Literature/External`)**: GI is strictly lag-1-first ($g_0 = 0$), source & uncertainty are propagated across draws, and any SI-as-GI proxy or variance-floor warning is explicitly logged (`handling: Propagate`).
- [ ] **Delay alignment (`origin: Analyst choice`)**: Infection-to-observation delay handled via forward convolution (`gp_renewal`) or deconvolution (`cori_infection`) rather than naive mean-date shifting (`handling: Sensitivity`).
- [ ] **Right-edge truncation (`origin: Data-dictated`)**: Correlated nowcast draws from `nowcasting` propagated (or standalone fallback explicitly flagged `Requires-Human-Review`), with unreliable right-edge days masked/shaded (`handling: Propagate`).
- [ ] **Observation overdispersion (`origin: Data-dictated`)**: Quasi-likelihood $\phi$ or NegBin dispersion estimated rather than assuming Poisson noise (`handling: Propagate`).
- [ ] **Ascertainment & testing stability (`origin: Data-dictated`)**: Testing volume, positivity ceiling, and alert-investigation stability audited per `references/porting.md` §4 (`handling: Bias-Analysis`).
- [ ] **Smoothness & seeding history (`origin: Analyst choice`)**: Window width / GP lengthscale and pre-$t=1$ seeding history documented and checked against abrupt changepoints (`handling: Sensitivity`).
- [ ] **Spatial & importation homogeneity (`origin: Data-dictated`)**: Imported cases separated where recorded; sub-national heterogeneity checked before reporting aggregate $R_t$ (`handling: Limitation`).

## Limitations and Human Review
- $R_t$ measures transmission among *detected* cases; testing or case-definition shifts mimic transmission changes unless reviewed via the ascertainment stability audit.
- Back-calculated or GP-Renewal infection-date $R_t$ at the right edge is prior-influenced and sensitive to reporting-delay drift.
- An epidemiologist must review `modeling_assumptions.md`, the GI source, ascertainment flags, and right-edge wording before sharing results.
