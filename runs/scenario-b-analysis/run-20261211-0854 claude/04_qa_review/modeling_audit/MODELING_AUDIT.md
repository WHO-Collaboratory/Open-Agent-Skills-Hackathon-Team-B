# Modeling-process integrity audit (`modeling-audit`, `audit_modeling.mjs`, Node v22)

Run 2026-12-11 against the unmodified skill scripts that produced the outputs. Raw logs are in `audit_*.txt`; per-gate CSVs are in `modeling_audit_summary_*.csv`.

| Gate | Forecast | Nowcast | Severity |
|---|---|---|---|
| M1 Data capability honesty | PASS | PASS | PASS |
| M2 Choices & assumptions register | **FAIL** (layout) | **FAIL** (layout) | **FAIL** (layout) |
| M3 Anti-data-leakage (static) | PASS | PASS | SKIP [N/A] no hindcast block |
| M4 No hardcoded answers | PASS | PASS | PASS |
| M5 Estimation integrity | PASS (MAP code 0, ESS 164.8 ≥ 150) | PASS (GAM converged, θ 106.6) | PASS |
| M6 Out-of-sample / dual-Rt / multi-framework | **FAIL** (EpiNow2 absent) | **FAIL** (EpiNow2 absent) | PASS (|ΔCFR| 0.25 pp) |
| M7 Calibration honesty | PASS (cov95 100%, cov50 71%, rel. width 0.42) | PASS (cov95 90%, cov50 40%) | PASS (CI width 1.71 pp) |
| M8 Skill over naive baselines | PASS (WIS 31.1 vs 259–677) | PASS (relWIS 0.11) | PASS |
| M9 Parsimony honesty | PASS (renewal won ≥1 horizon, disclosed) | PASS | PASS |
| M10 Sensitivity transparency | PASS (14 rows) | PASS (6 rows) | PASS (10 rows) |
| M11 Prose traceability | PASS | PASS | SKIP [N/A] no report |
| M12 Seed & zero PII | PASS (0 PII hits in 14 CSVs) | PASS (0/10) | PASS (0/11) |
| **Total** | **10 PASS, 2 FAIL** | **10 PASS, 2 FAIL** | **9 PASS, 2 SKIP, 1 FAIL** |

## FAILs and caveats, logged transparently
1. **M2 (all three): layout mismatch, not missing content.** The audit expects `modeling_assumptions.md` inside `outputs/`; the outbreak-* skills write it one folder up. Re-running the audit on scratch copies with the file placed in `outputs/` gives M2 PASS for all three (`m2_layout_check.txt`). The model folders were not changed to force a pass. Suggested fix: align the skills' output layout with the audit.
2. **M6 forecast and nowcast: dual-Rt cross-check impossible.** EpiNow2 is not installed and the run was specified with `--rt-methods cori`. As a substitute, Cori Rt was cross-checked against the independent `rt-estimation` skill (Cori, Wallinga–Teunis, infection-date Rt; `03_modelling/rt/rt_comparison.csv`). Medians differ by ≤0.07 and intervals overlap on every date. This substitute does not satisfy the gate as written.
3. **M7 forecast passes but the back-test is weak.** There are only 2 origins, and parameters were fit on full data (M3 static scan cannot detect this). The 7-day 50% PI coverage is 14% (`forecast/forecast_method_notes.md`). See `../HUMAN_REVIEW.md` §5.
4. **M9 forecast:** the simpler renewal model beat the SEIRV on at least one hindcast horizon. This is disclosed in `modeling_choices.csv`, so treat the SEIRV's extra structure (age, space, vaccination) as useful for scenarios, not as proven more accurate.
5. **M5 forecast:** ESS 164.8 passes the audit threshold (≥150) but is below the 400 recommended by `human-review-report`. Posterior tails, and so 95% UIs, carry extra Monte Carlo error.
6. Phase 2 perturbation test (×0.5 cases, −7 d cut-off) was **not run**, because of time. It is recommended before external release.
