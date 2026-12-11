---
name: transmission-modelling
description: >-
  Language-agnostic, spec-driven orchestrator for end-to-end Domain 3 outbreak modelling.
  Runs a first-invocation intake (language, compute, time budget, from-scratch vs existing
  packages, session persistence) to configure a tailored workflow and chains the canonical
  non-overlapping skills: delay-distribution, nowcasting, rt-estimation, severity-estimation,
  intervention-effectiveness, forecasting, forecast-evaluation, uncertainty-analysis,
  modeling-audit, and human-review-report (plus optional epiaware-packages for Julia). Use
  when asked for an integrated modelling pipeline from surveillance data. Do not use for a
  single standalone task (call the specific canonical skill directly).
license: MIT
---

# Outbreak Transmission & Impact Modelling Orchestrator (`transmission-modelling`)

Orchestrates the **consolidated, 100% language-agnostic Domain 3 skill DAG** with strict single-source-of-truth handoffs (zero bundled execution scripts; zero duplicated Rt, nowcasting, severity, or VE routines):

```text
0. Session Setup           --> outputs/00_modeling_session.json (language, compute, time, style)
1. delay-distribution      --> delay-handoff.json + posterior draws
2. nowcasting              --> outputs/nowcast_draws.csv + daily_nowcast.csv (NO Rt)
3. rt-estimation           --> rt_posterior.csv + rt_draws.csv (consumes Stage 2 draws)
4. severity-estimation     --> outputs/severity_handoff.json + severity pyramid (NO VE)
5. intervention-effectiveness --> outputs/intervention_handoff.json (consumes Stage 3 rt_draws.csv)
6. forecasting             --> Tier 0-2 1-14d forecasts & 15-28d scenarios (consumes Stages 2-5)
7. forecast-evaluation + uncertainty-analysis + modeling-audit + human-review-report
```

## Session Setup & Workflow Selection (First-Invocation Intake)

Before executing Stage 1 or writing any code, establish the modelling session profile (full reference: [references/modeling-session-intake.md](references/modeling-session-intake.md)):

1. **Check for an active session profile**: Inspect conversation context and `outputs/00_modeling_session.json`. If active (`"persist_for_session": true`), display a 1-line summary (language, compute, time budget, implementation style), offer per-stage overrides, and skip re-asking. Pre-fill any choices already stated by the user.
2. **If unset, ask these 5 questions in one short exchange** (check locally installed runtimes read-only if helpful; never install anything without consent):
   - **Language**: Which programming language should scripts be written in? (e.g., Python, R, Julia, Stan/CmdStan, or other — never force a default.)
   - **Compute available**: `laptop` (<=4 cores / <=16 GB RAM), `workstation` (8–32 cores), `hpc` (cluster), or `gpu`?
   - **Time budget**: `rapid` (<15 min), `standard` (15–60 min), or `deep` (>1 hr / publication-grade)?
   - **Implementation style**: `from_scratch` (minimal/standard libraries, maximum transparency), `existing_packages` (established domain packages in your language), or `hybrid` (packages for heavy inference + custom glue/verification)?
   - **Session persistence**: Save these choices to `outputs/00_modeling_session.json` for this session/project so all component skills inherit them automatically?
3. **Recommend a tailored DAG workflow & confirm**: Based on `(language, compute, time_budget, implementation_style)` and observed data capabilities, propose which stages, model tiers, inference engines, and (if `existing_packages`/`hybrid`) packages to use across Stages 1–7. Load `epiaware-packages` **only** if the user selects `julia` + `existing_packages`/`hybrid`.
4. **Persist & propagate**: Once confirmed, write `outputs/00_modeling_session.json` (`schema_version`, `language`, `compute`, `cpu_cores`, `time_budget`, `implementation_style`, `preferred_packages`, `persist_for_session`, `confirmed_on`, `overrides`) if opted in, so Stages 1–7 generate all analysis and verification scripts in the user's chosen language without re-asking.

## Inputs
- Required: Processed outbreak surveillance data (Excel, CSV, Parquet, SQLite, DuckDB, or folder) containing onset/reporting dates and case classification.
- Optional: Alerts, population, mobility, vaccination register, contact tracing, serosurvey (with documented assay Se/Sp), facilities, explicit data cut-off / forecast horizon, and existing `outputs/00_modeling_session.json`.

## Component Skills Delegated
- **Stage 1 — Delays:** [delay-distribution](../delay-distribution/SKILL.md)
- **Stage 2 — Real-Time Nowcasting:** [nowcasting](../nowcasting/SKILL.md)
- **Stage 3 — Reproduction Number ($R_t$ / $R_0$ / $R_c$):** [rt-estimation](../rt-estimation/SKILL.md)
- **Stage 4 — Clinical Severity Pyramid:** [severity-estimation](../severity-estimation/SKILL.md)
- **Stage 5 — Intervention & Vaccine Effectiveness:** [intervention-effectiveness](../intervention-effectiveness/SKILL.md)
- **Stage 6 — Multi-Week Forecasting & Scenarios:** [forecasting](../forecasting/SKILL.md)
- **Stage 7 — Evaluation, Uncertainty & QA:** [forecast-evaluation](../forecast-evaluation/SKILL.md), [uncertainty-analysis](../uncertainty-analysis/SKILL.md), [modeling-audit](../modeling-audit/SKILL.md), and [human-review-report](../human-review-report/SKILL.md)
- **Optional Julia Backend:** [epiaware-packages](../epiaware-packages/SKILL.md) (load only if the user opts into Julia + EpiAware packages).

## Instructions
1. **Run Stage 0 (Session Setup Intake)** and confirm the tailored workflow before writing code.
2. **Audit data & protect privacy:** Verify cleaned/deduplicated inputs and zero PII export across all stages.
3. **Execute only applicable stages in DAG order**, generating modular, relative-path, seeded scripts in the user's chosen language and passing machine-readable handoffs downstream:
   - Never pass point-median nowcasts into `rt-estimation` — pass `outputs/nowcast_draws.csv`.
   - Never re-estimate $R_t$ inside `nowcasting`, `forecasting`, or `intervention-effectiveness`.
   - Never re-estimate causal VE inside `severity-estimation` or `forecasting`.
   - Never invent serosurvey assay Se/Sp defaults.
4. **Synthesize cross-stage assumptions & QA:** Merge component `outputs/modeling_assumptions.csv` registers into `outputs/transmission-modelling/modeling_assumptions_master.csv` and `summary.md`, run `modeling-audit` on each executed stage, and draft `HUMAN_REVIEW.md` via `human-review-report`.

## Outputs
- `outputs/00_modeling_session.json` (when session persistence is enabled).
- Component stage outputs under `outputs/transmission-modelling/{delays,nowcasting,rt,severity,intervention,forecasting,evaluation}/`.
- `outputs/transmission-modelling/modeling_assumptions_master.csv` and `outputs/transmission-modelling/summary.md`.
- Component audit summaries (`modeling_audit_summary.csv`) and `HUMAN_REVIEW.md`.

## Success Criteria
- Every executed component skill passes its own objective verification gates (implemented in the user's chosen language) / canonical fixtures and `modeling-audit` (`M1–M12`, `0 FAIL`).
- Zero duplicated Rt/VE/severity computations across stages; every downstream stage consumes upstream handoff files.
- Master assumptions register consolidates all `Requires-Human-Review` items with zero PII leakage.

## Assumptions Checklist
Every orchestrated run MUST consolidate component 12-column registers into `modeling_assumptions_master.csv` and verify:
- [ ] **Consistent cut-off & denominators (`origin: Data-dictated`)**: Identical `cutoff_date` and deduplication basis across all executed stages (`handling: Sensitivity`).
- [ ] **No double-counting of delays (`origin: Analyst choice`)**: Linelist delay fits from `delay-distribution` are not double-counted when `nowcasting` re-estimates on the same triangle (`handling: Sensitivity`).
- [ ] **Correlated draw propagation (`origin: Analyst choice`)**: Full `nowcast_draws.csv` fed into `rt-estimation` and full `rt_draws.csv` fed into `intervention-effectiveness` (`handling: Propagate`).
- [ ] **Consistent natural history & ascertainment (`origin: Literature/External`)**: Same GI/SI, incubation, and $\rho$ sensitivity bounds reconciled across `rt-estimation`, `severity-estimation`, and `forecasting` (`handling: Propagate`).
- [ ] **End-to-end QA sign-off (`origin: Analyst choice`)**: `modeling-audit` (`0 FAIL`) and `human-review-report` (`HUMAN_REVIEW.md`) completed before release (`handling: Bias-Analysis`).

## Limitations and Human Review
- Cross-stage cut propagation (feeding Stage $k$ draws into Stage $k+1$) is an approximation to fully joint inference; note any feedback (e.g., ascertainment $\rho$ linking `forecasting` and `severity-estimation`).
- A person must review `summary.md`, `modeling_assumptions_master.csv`, and `HUMAN_REVIEW.md` before operational release.
