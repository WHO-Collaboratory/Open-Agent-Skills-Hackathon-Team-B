---
name: modeling-audit
description: >-
  Language-agnostic, spec-driven 12-gate code, artifact, and report integrity auditor
  (M1-M12) for epidemiological modeling pipelines (nowcasting, rt-estimation,
  severity-estimation, intervention-effectiveness, forecasting, or generic) written in
  Python, R, Julia, or Stan. Checks data capability honesty, unified 12-column assumptions
  register, multi-language static anti-data-leakage, anti-cheating, convergence,
  calibration sharpness honesty, naive-baseline skill, parsimony, sensitivity transparency,
  prose-to-artifact traceability, and zero PII leakage. Pairs with human-review-report
  (which provides independent crude back-of-envelope cross-checks and the final human
  decision verdict). Use when auditing or certifying a modeling workflow.
license: MIT
---

# Modeling Integrity Audit (`modeling-audit`)

Automated **code + artifact + report integrity gate** (`M1–M12`) certifying that any epidemiological modelling pipeline (`nowcasting`, `rt-estimation`, `severity-estimation`, `intervention-effectiveness`, `forecasting`, or `generic`) is honest, zero-leakage, reproducible, and PII-free. **This skill ships zero language-locked scripts** — generate and run the lightweight zero-dependency 12-gate auditor in the user's chosen language from [references/audit-gates-spec.md](references/audit-gates-spec.md).

- **Clean QA Division of Labor (Non-Overlapping Pairing):**
  - **`modeling-audit`** (this skill) = automated static code & artifact verification (`M1–M12`: multi-language temporal leakage, hardcoded scenario strings, calibration sharpness bounds, naive-baseline skill, prose-to-CSV traceability, PII scan).
  - **`human-review-report`** = substantive 15-minute human decision brief (`HUMAN_REVIEW.md`) with independent hand-reproducible crude back-of-envelope cross-checks, MCMC/MLE/identifiability diagnostics, and a `JUSTIFIED / PARTLY JUSTIFIED / NOT JUSTIFIED` verdict.

## Session Setup & Workflow Selection (First-Invocation Intake)

Before generating or running the audit script:
1. **Check for an active session profile**: Inspect conversation context and `outputs/00_modeling_session.json`. If active (`"persist_for_session": true`), display a 1-line summary (language, compute, time budget, implementation style), allow per-skill overrides, and skip re-asking. Pre-fill any answers already stated in the prompt.
2. **If unset, ask these 5 questions in one concise exchange** (check locally installed runtimes read-only if helpful; never install anything without consent):
   - **Language**: Which programming language should the audit script be written in? (e.g., Python, R, Julia, or Node.js — never force a default.)
   - **Compute available**: `laptop` (<=4 cores / <=16 GB RAM), `workstation` (8–32 cores), `hpc` (cluster), or `gpu`?
   - **Time budget**: `rapid` (<15 min), `standard` (15–60 min), or `deep` (>1 hr / publication-grade)?
   - **Implementation style**: `from_scratch` (stdlib-only — recommended for zero-dependency auditing), `existing_packages`, or `hybrid`?
   - **Session persistence**: Save these choices to `outputs/00_modeling_session.json` for this session/project so all subsequent modelling skills inherit them automatically?
3. **Recommend an audit workflow & confirm**: Propose generating a zero-dependency stdlib 12-gate auditor (`M1–M12`) in the user's chosen language (plus the Phase 2 perturbation sanity test for `standard`/`deep` workflows).
4. **Persist & implement**: Write `outputs/00_modeling_session.json` if opted in, then write and execute the auditor under `scripts/modeling_audit/` (never inside `.agents/skills/`).

## Spec-Driven Execution Workflow
1. Read [references/audit-gates-spec.md](references/audit-gates-spec.md) (exact `M1–M12` pass/fail/skip rules across R, Python, Julia, and Stan) and [references/leakage_and_honesty_checklist.md](references/leakage_and_honesty_checklist.md) (6 failure modes + Phase 2 perturbation test).
2. Generate a lightweight, stdlib-only audit script in the user's chosen language inspecting `<output_dir>`, `<scripts>`, and `<report>`, emitting `<output_dir>/modeling_audit_summary.csv` (`gate,dimension,status,detail`), and exiting `0` iff `0 FAIL`.
3. Fill [assets/audit_report_template.md](assets/audit_report_template.md) for the signed integrity certificate when requested.

## 12 Automated Integrity Gates (`M1–M12`)
Full exact thresholds in [references/audit-gates-spec.md](references/audit-gates-spec.md):
- **M1 Data Capability & Scope Honesty:** No fabricated spatial/age structure or over-engineering beyond `data_capabilities.csv`.
- **M2 Choices & Persistent Assumptions Register:** `modeling_choices.csv` (`>= 5` rows) + `modeling_assumptions.csv` (9-col base or 12-col unified schema) + `modeling_assumptions.md`.
- **M3 Anti-Data-Leakage (Multi-Language Static Code Audit):** Neutral hindcast init (never warm-started from full-data `par_map`), strict `date_reporting <= T_asof` and `cutoff_date` slicing across R, Python, Julia, and Stan.
- **M4 Anti-Cheating:** Zero hardcoded scenario names, fixed dates, absolute paths (`/Users/`, `/home/`, `C:\`), or working-directory mutators (`setwd(`, `os.chdir(`, `cd(`).
- **M5 Optimization & Estimation Integrity:** Convergence flags (`map_converged == 0`, `gam_converged`, `ess >= 150` for SNIS; note MCMC requires `ESS >= 400` in `human-review-report`).
- **M6 Validation & Single-Source Handoff Integrity:** Verifies task-specific validation & handoff contracts (`nowcast_draws.csv`, monotonic `rt_posterior.csv`, `severity_handoff.json`, `intervention_handoff.json`, `forecast_regime` + 14d hindcast) without forcing cross-skill Rt/VE duplication.
- **M7 Calibration Honesty (Anti-Gaming):** `cov95 >= 70%`, `cov95 >= cov50`, and bounded sharpness `0.05 < sharpness_rel95 <= 2.5`.
- **M8 Genuine Skill Over Naive Baselines:** Strictly beats naive baselines on WIS & MAE (or removes documented truncation/blanking bias).
- **M9 Parsimony & Complexity Honesty:** Evaluates simpler baselines and discloses whenever simpler matches or beats complex.
- **M10 Sensitivity & Uncertainty Transparency:** Sensitivity scenarios, `uncertainty.md`, or full posterior draws documented.
- **M11 Prose-to-Artifact Traceability:** Zero `{{...}}`/`TODO`/`TBD` placeholders, limitations section present, headline numbers traced to CSVs.
- **M12 Multi-Language Reproducibility & Zero PII Leakage:** Reproducible seed present across R/Python/Julia/Stan scripts; zero forbidden PII columns across CSVs and `modeling_assumptions.md`.

## Assumptions Checklist
Before issuing an audit pass certificate, verify:
- [ ] **Static audit limits (`origin: Analyst choice`)**: Regex checks in M3/M4 catch known leakage/hardcoding patterns across languages but cannot prove absence of subtle indirect leakage — run Phase 2 perturbation test (`0.5x` scaling / `-7d` cutoff shift) on critical analyses (`handling: Bias-Analysis`).
- [ ] **Task auto-detection (`origin: Data-dictated`)**: Confirmed `task` matches the actual skill being audited (`nowcast | rt | severity | intervention | forecast`) (`handling: Sensitivity`).
- [ ] **Schema completeness (`origin: Analyst choice`)**: Verified `outputs/modeling_assumptions.csv` includes all 12 unified columns and `Requires-Human-Review` items are surfaced (`handling: Sensitivity`).
- [ ] **MCMC vs SNIS ESS threshold (`origin: Analyst choice`)**: M5 enforces `ESS >= 150` for SNIS importance sampling; for MCMC chains, enforce `ESS >= 400` and `R-hat < 1.01` via `human-review-report` (`handling: Sensitivity`).
- [ ] **Complementary human review (`origin: Analyst choice`)**: Pair `modeling-audit` with `human-review-report` before policy release (`handling: Limitation`).

## Limitations and Human Review
- Passing `M1–M12` certifies pipeline hygiene, not biological truth; always pair with `human-review-report` for substantive epidemiological judgment.
