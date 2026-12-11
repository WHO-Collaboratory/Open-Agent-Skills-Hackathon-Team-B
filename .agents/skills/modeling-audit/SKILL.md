---
name: modeling-audit
description: >-
  Automated 12-gate code, artifact, and report integrity auditor (M1-M12) for
  epidemiological modeling pipelines (nowcasting, rt-estimation, severity-estimation,
  intervention-effectiveness, forecasting, or generic). Checks data capability honesty,
  unified 12-column assumptions register, static anti-data-leakage, anti-cheating,
  convergence, calibration sharpness honesty, naive-baseline skill, parsimony,
  sensitivity transparency, prose-to-artifact traceability, and zero PII leakage. Pairs
  with human-review-report (which provides independent crude back-of-envelope cross-checks
  and the final human decision verdict). Use when auditing or certifying a modeling workflow.
---

# Modeling Integrity Audit (`modeling-audit`)

Automated **code + artifact + report integrity gate** (`M1–M12`) certifying that any epidemiological modelling pipeline (`nowcasting`, `rt-estimation`, `severity-estimation`, `intervention-effectiveness`, `forecasting`, or `generic`) is honest, zero-leakage, reproducible, and PII-free.

- **Clean QA Division of Labor (Non-Overlapping Pairing):**
  - **`modeling-audit`** (this skill) = automated static code & artifact verification (`M1–M12`: temporal leakage, hardcoded scenario strings, calibration sharpness bounds, naive-baseline skill, prose-to-CSV traceability, PII scan).
  - **`human-review-report`** = substantive 15-minute human decision brief (`HUMAN_REVIEW.md`) with independent hand-reproducible crude back-of-envelope cross-checks (`references/crude_checks.md`), MCMC/MLE/identifiability diagnostics, and a `JUSTIFIED / PARTLY JUSTIFIED / NOT JUSTIFIED` verdict.

## Usage
```bash
node .agents/skills/modeling-audit/scripts/audit_modeling.mjs \
  --task auto \ # auto | nowcast | rt | severity | intervention | forecast | generic
  --output-dir <output_dir> \
  --scripts <script1.R,script2.R> \
  --report <output_dir>/<report>.md \
  [--forbidden-terms term1,term2]
```
See [references/leakage_and_honesty_checklist.md](references/leakage_and_honesty_checklist.md) for the 6 failure modes and the Phase 2 manual perturbation sanity test, and [assets/audit_report_template.md](assets/audit_report_template.md) for the signed integrity certificate.

## 12 Automated Integrity Gates (`M1–M12`)
- **M1 Data Capability & Scope Honesty:** No fabricated spatial/age structure or over-engineering beyond `data_capabilities.csv`.
- **M2 Choices & Persistent Assumptions Register:** `modeling_choices.csv` (`>= 5` rows) + `modeling_assumptions.csv` (9-col base or 12-col unified schema) + `modeling_assumptions.md`.
- **M3 Anti-Data-Leakage (Static Code Audit):** Neutral hindcast init (never warm-started from full-data `par_map`), strict `date_reporting <= T_asof` and `cutoff_date` slicing.
- **M4 Anti-Cheating:** Zero hardcoded scenario names, fixed dates, absolute paths (`/Users/`, `/home/`, `C:\`), or `setwd(`.
- **M5 Optimization & Estimation Integrity:** Convergence flags (`map_converged == 0`, `gam_converged`, `ess >= 150` for SNIS; note MCMC requires `ESS >= 400` in `human-review-report`).
- **M6 Validation & Single-Source Handoff Integrity:** Verifies task-specific validation & handoff contracts (`nowcast_draws.csv`, monotonic `rt_posterior.csv`, `severity_handoff.json`, `intervention_handoff.json`, `forecast_regime` + 14d hindcast) without forcing cross-skill Rt/VE duplication.
- **M7 Calibration Honesty (Anti-Gaming):** `cov95 >= 70%`, `cov95 >= cov50`, and bounded sharpness `0.05 < sharpness_rel95 <= 2.5`.
- **M8 Genuine Skill Over Naive Baselines:** Strictly beats naive baselines on WIS & MAE (or removes documented truncation/blanking bias).
- **M9 Parsimony & Complexity Honesty:** Evaluates simpler baselines and discloses whenever simpler matches or beats complex.
- **M10 Sensitivity & Uncertainty Transparency:** Sensitivity scenarios, `uncertainty.md`, or full posterior draws documented.
- **M11 Prose-to-Artifact Traceability:** Zero `{{...}}`/`TODO`/`TBD` placeholders, limitations section present, headline numbers traced to CSVs.
- **M12 Reproducibility & Zero PII Leakage:** Seed present in scripts; zero forbidden PII columns across CSVs and `modeling_assumptions.md`.

## Assumptions Checklist
Before issuing an audit pass certificate, verify:
- [ ] **Static audit limits (`origin: Analyst choice`)**: Regex checks in M3/M4 catch known leakage/hardcoding patterns but cannot prove absence of subtle indirect leakage — run Phase 2 perturbation test (`0.5x` scaling / `-7d` cutoff shift) on critical analyses (`handling: Bias-Analysis`).
- [ ] **Task auto-detection (`origin: Data-dictated`)**: Confirmed `--task` matches the actual skill being audited (`nowcast | rt | severity | intervention | forecast`) (`handling: Sensitivity`).
- [ ] **Schema completeness (`origin: Analyst choice`)**: Verified `outputs/modeling_assumptions.csv` includes all 12 unified columns and `Requires-Human-Review` items are surfaced (`handling: Sensitivity`).
- [ ] **MCMC vs SNIS ESS threshold (`origin: Analyst choice`)**: M5 enforces `ESS >= 150` for SNIS importance sampling; for MCMC chains, enforce `ESS >= 400` and `R-hat < 1.01` via `human-review-report` (`handling: Sensitivity`).
- [ ] **Complementary human review (`origin: Analyst choice`)**: Pair `modeling-audit` with `human-review-report` (crude cross-check) before policy release (`handling: Limitation`).

## Limitations and Human Review
- Passing `M1–M12` certifies pipeline hygiene, not biological truth; always pair with `human-review-report` for substantive epidemiological judgment.
