---
name: delay-distribution
description: Estimates epidemiological delay distributions (incubation period, serial interval, onset-to-event) from linelist data with double interval censoring, right truncation, right censoring, and growth-rate effects. Use when auditing delay data, specifying or verifying delay models in any language or inference method, fitting delay distributions, or reporting per Charniga et al. (2024). Do not use for time-varying reproduction number (Rt) estimation, reporting-triangle nowcasting, or forecast scoring.
---

# Delay Distribution Estimation

This skill guides tool- and method-neutral delay estimation grounded in Charniga et al. (2024, doi:10.1371/journal.pcbi.1012520).
Every stage writes auditable outputs to `delay-analysis-log.md` in the user's project directory.
Follow the five stages in strict order and read only the current stage file plus the reference files its triggers request.

## Session Setup & Workflow Selection (First-Invocation Intake)

Before writing any delay-estimation code:
1. **Check for an active session profile**: Check conversation context and `outputs/00_modeling_session.json`. If active (`"persist_for_session": true`), display a 1-line summary (language, compute, time budget, implementation style), allow per-skill overrides, and skip re-asking. Pre-fill any answers already stated in the prompt.
2. **If unset, ask these 5 questions in one concise exchange** (never force a language, package, or algorithm; never install packages without consent):
   - **Language**: Which programming language should scripts be written in? (e.g., Python, R, Julia, Stan/CmdStan, or other.)
   - **Compute available**: `laptop` (<=4 cores / <=16 GB RAM), `workstation` (8–32 cores), `hpc` (cluster), or `gpu`?
   - **Time budget**: `rapid` (<15 min), `standard` (15–60 min), or `deep` (>1 hr / publication-grade)?
   - **Implementation style**: `from_scratch` (minimal/standard libraries), `existing_packages` (established packages in your language), or `hybrid`?
   - **Session persistence**: Save these choices to `outputs/00_modeling_session.json` for this session/project so other modelling skills inherit them automatically?
3. **Recommend a delay workflow & confirm**:
   - `rapid` / `laptop` / `from_scratch`: unique-tuple aggregated double-interval-censored + right-truncated/right-censored MLE (Gamma, LogNormal, Weibull; Normal for signed SI) with Hessian MVN draws.
   - `standard` + `existing_packages`/`hybrid`: R (`primarycensored`, `epidist`), Python (`scipy.optimize`, `pymc`/`numpyro`), Julia (`CensoredDistributions.jl` + `DistributionsInference.jl` via `epiaware-packages`).
   - `deep` + `workstation`/`hpc`/`gpu`: full Bayesian HMC/NUTS with hierarchical partial pooling across strata and posterior predictive checks.
4. **Persist & implement**: Write `outputs/00_modeling_session.json` (`schema_version`, `language`, `compute`, `cpu_cores`, `time_budget`, `implementation_style`, `preferred_packages`, `persist_for_session`, `confirmed_on`, `overrides`) if opted in, then generate relative-path, seeded scripts in the user's chosen language.

## Sequential Stages

1. Start here to define the estimand, audit linelist data, and classify biases: [references/01-scope-and-audit.md](references/01-scope-and-audit.md).
2. Load after Stage 01 exits to specify the latent delay, observation model, scaling, and fixture list: [references/02-specification-and-scaling.md](references/02-specification-and-scaling.md).
3. Load after Stage 02 exits to verify the isolated delay module against static canonical fixtures before touching real data: [references/03-verify-canonical.md](references/03-verify-canonical.md).
4. Load after Stage 03 exits to run prior-predictive checks, fit, diagnose, and compare families on real data: [references/04-fit-and-diagnose.md](references/04-fit-and-diagnose.md).
5. Load after Stage 04 exits to complete the Charniga checklist and export downstream delay outputs: [references/05-report-and-handoff.md](references/05-report-and-handoff.md).

## Fast-Entry Rule

If the user asks only to verify existing delay code or audit reporting, enter at Stage 03 or Stage 05 after recording the Stage 01–02 prerequisites in `delay-analysis-log.md`.
Those prerequisites are the estimand, ascertainment direction, censoring and truncation regime, candidate families, and module path.

## On-Demand Reference Guides

- Load during Stage 01 when classifying censoring, truncation, or dynamical bias: [references/bias-decision-tree.md](references/bias-decision-tree.md).
- Load during Stage 02 or Stage 04 when checking parameter conversions, operation ordering, Jacobians, priors, or PPCs: [references/modelling-pitfalls.md](references/modelling-pitfalls.md).
- Load during Stage 03 before opening any CSV under `assets/fixtures/data/`: [assets/fixtures/README.md](assets/fixtures/README.md).
- Load during Stage 05 to produce the auditable Charniga Tables 2 and 3 review: [references/charniga-checklist.md](references/charniga-checklist.md).
- Load during Stage 05 when exporting PMFs, CDFs, or posterior draws to `nowcasting`, `rt-estimation`, `severity-estimation`, `forecasting`, or `intervention-effectiveness`: [references/downstream-handoff.md](references/downstream-handoff.md).

## Assumptions Checklist
Alongside the Charniga et al. (2024) checklist (`references/charniga-checklist.md`) in `delay-analysis-log.md`, record all key assumptions in the unified 12-column register (`outputs/modeling_assumptions.csv` when exporting to downstream modelling skills) and verify:
- [ ] **Double interval censoring (`origin: Data-dictated`)**: Calendar-date observations modelled with double interval censoring rather than midpoint `+0.5` or single censoring (`handling: Propagate`).
- [ ] **Ascertainment direction (`origin: Data-dictated`)**: Primary-ascertained right censoring (`ccdf`) strictly separated from secondary-ascertained right truncation (`cdf`), with zero double-adjustment of forward truncation and backward $e^{-rx}$ weighting (`handling: Sensitivity`).
- [ ] **Family & parameterisation check (`origin: Analyst choice`)**: $\ge 2$ parametric families compared on shared natural-scale priors; scale vs rate and `meanlog`/`sdlog` conversions verified (`handling: Sensitivity`).
- [ ] **Small-$N$ prior dominance (`origin: Analyst choice`)**: Shifted-prior sensitivity rerun at actual study $N$ (not only large canonical fixtures) (`handling: Sensitivity`).
- [ ] **Handoff indexing & no double-counting (`origin: Analyst choice`)**: `delay-handoff.json` states lag-1-first GI vs lag-0-first observation PMF, SI-as-GI proxy caveat, and warns `nowcasting` not to double-count linelist delays on the same triangle (`handling: Limitation`).

## Hard Guardrails

- Never open `assets/fixtures/reference/tier2/` before committing your Stage 03 blind fit outputs to git and `delay-analysis-log.md`.
- Always verify fixture integrity with `shasum -a 256 -c SHA256SUMS` inside `assets/fixtures/` (expected `SHA256SUMS` SHA-256: `ee81eaf22507325b62bb22b95abaa0af0bf8da5107d0dfcad09d56715d10c0e8`).
- Never force a language, package, or inference algorithm on the user.
