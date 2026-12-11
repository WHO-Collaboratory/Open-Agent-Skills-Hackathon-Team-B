---
name: transmission-modelling
description: >-
  Orchestrates end-to-end Domain 3 outbreak modelling by chaining the consolidated,
  non-overlapping canonical skills: delay-distribution, nowcasting, rt-estimation,
  severity-estimation, intervention-effectiveness, forecasting, forecast-evaluation,
  uncertainty-analysis, modeling-audit, and human-review-report (plus optional
  epiaware-packages for Julia). Use when asked for an integrated modelling pipeline from
  surveillance data. Do not use for a single standalone task (call the specific canonical
  skill directly).
license: MIT
---

# Outbreak Transmission & Impact Modelling Orchestrator (`transmission-modelling`)

Orchestrates the **consolidated Domain 3 skill DAG** with strict single-source-of-truth handoffs (zero duplicated Rt, nowcasting, severity, or VE routines):

```text
1. delay-distribution      --> delay-handoff.json + posterior draws
2. nowcasting              --> outputs/nowcast_draws.csv + daily_nowcast.csv (NO Rt)
3. rt-estimation           --> rt_posterior.csv + rt_draws.csv (consumes Stage 2 draws)
4. severity-estimation     --> outputs/severity_handoff.json + severity pyramid (NO VE)
5. intervention-effectiveness --> outputs/intervention_handoff.json (consumes Stage 3 rt_draws.csv)
6. forecasting             --> Tier 0-2 1-14d forecasts & 15-28d scenarios (consumes Stages 2-5)
7. forecast-evaluation + uncertainty-analysis + modeling-audit + human-review-report
```

## Inputs
- Required: Processed outbreak surveillance data (Excel, CSV, Parquet, SQLite, DuckDB, or folder) containing onset/reporting dates and case classification.
- Optional: Alerts, population, mobility, vaccination register, contact tracing, serosurvey (with documented assay Se/Sp), facilities, and explicit data cut-off / forecast horizon.

## Component Skills Delegated
- **Stage 1 — Delays:** [delay-distribution](../delay-distribution/SKILL.md)
- **Stage 2 — Real-Time Nowcasting:** [nowcasting](../nowcasting/SKILL.md)
- **Stage 3 — Reproduction Number ($R_t$ / $R_0$ / $R_c$):** [rt-estimation](../rt-estimation/SKILL.md)
- **Stage 4 — Clinical Severity Pyramid:** [severity-estimation](../severity-estimation/SKILL.md)
- **Stage 5 — Intervention & Vaccine Effectiveness:** [intervention-effectiveness](../intervention-effectiveness/SKILL.md)
- **Stage 6 — Multi-Week Forecasting & Scenarios:** [forecasting](../forecasting/SKILL.md)
- **Stage 7 — Evaluation, Uncertainty & QA:** [forecast-evaluation](../forecast-evaluation/SKILL.md), [uncertainty-analysis](../uncertainty-analysis/SKILL.md), [modeling-audit](../modeling-audit/SKILL.md), and [human-review-report](../human-review-report/SKILL.md)
- **Optional Julia Backend:** [epiaware-packages](../epiaware-packages/SKILL.md) (load only if the user opts into EpiAware Julia packages).

## Instructions
1. **Audit data & protect privacy:** Verify cleaned/deduplicated inputs and zero PII export across all stages.
2. **Execute only applicable stages in DAG order**, passing machine-readable handoffs downstream:
   - Never pass point-median nowcasts into `rt-estimation` — pass `outputs/nowcast_draws.csv`.
   - Never re-estimate $R_t$ inside `nowcasting`, `forecasting`, or `intervention-effectiveness`.
   - Never re-estimate causal VE inside `severity-estimation` or `forecasting`.
   - Never invent serosurvey assay Se/Sp defaults.
3. **Synthesize cross-stage assumptions & QA:** Merge component `outputs/modeling_assumptions.csv` registers into `outputs/transmission-modelling/modeling_assumptions_master.csv` and `summary.md`, run `modeling-audit` on each executed stage, and draft `HUMAN_REVIEW.md` via `human-review-report`.

## Outputs
- Component stage outputs under `outputs/transmission-modelling/{delays,nowcasting,rt,severity,intervention,forecasting,evaluation}/`.
- `outputs/transmission-modelling/modeling_assumptions_master.csv` and `outputs/transmission-modelling/summary.md`.
- Component audit summaries (`modeling_audit_summary.csv`) and `HUMAN_REVIEW.md`.

## Success Criteria
- Every executed component skill passes its own verification gate (`check_*.R` / canonical fixtures) and `modeling-audit` (`0 FAIL`).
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
