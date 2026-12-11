---
name: nowcasting
description: >-
  Single source of truth for real-time epidemiological nowcasting from right-truncated
  reporting triangles (correcting reporting delays, pending lab tests, and MCAR date
  blanking) in any tabular or container format (CSV, TSV, Parquet, Feather, JSON, Excel,
  SQLite, DuckDB, RDS, Stata/SPSS, ZIP, or mixed-format folders). Unifies the method-neutral
  5-stage canonical-fixture protocol (N1-N3) with a tested dual-framework R engine
  (Penalized NB-GAM + Empirical Mack Chain-Ladder + un-truncated alerts cross-check +
  zero-leakage retrospective validation) exporting full correlated posterior draws for
  rt-estimation and forecasting. Use when estimating completed counts from incomplete recent
  surveillance reports. Do not use for standalone delay fitting, Rt estimation (use
  rt-estimation), or standalone forecast scoring (use forecast-evaluation).
license: MIT
---

# Real-Time Nowcasting (`nowcasting`)

**Single Source of Truth:** Resolves right-truncation, onset-to-reporting delays, pending laboratory tests, and MCAR date blanking so decision-makers never mistake incomplete recent counts for an epidemic decline. **This skill does NOT estimate $R_t$** — it exports full correlated posterior draws (`outputs/nowcast_draws.csv`) and a 9-quantile grid (`outputs/daily_nowcast.csv`) for **`rt-estimation`** and **`forecasting`**.

This skill unifies two complementary modes:
- **Mode A — Method-Neutral 5-Stage Audited Protocol** (any language/inference engine, required when running custom Bayesian/Julia models or via `transmission-modelling`):
  - Stage 1 (start here): [references/01-scope-and-audit.md](references/01-scope-and-audit.md)
  - Stage 2 (after Stage 1 log entry): [references/02-specification-and-scaling.md](references/02-specification-and-scaling.md)
  - Stage 3 (after Stage 2 log entry): [references/03-verify-canonical.md](references/03-verify-canonical.md)
  - Stage 4 (after Stage 3 commit-before-reveal pass): [references/04-fit-and-diagnose.md](references/04-fit-and-diagnose.md)
  - Stage 5 (after Stage 4 diagnostics and PPCs): [references/05-report-and-handoff.md](references/05-report-and-handoff.md)
  - On-demand references: [references/nowcasting-pitfalls.md](references/nowcasting-pitfalls.md), [references/nowcasting-checklist.md](references/nowcasting-checklist.md), [references/handoff-contracts.md](references/handoff-contracts.md).
  - Never inspect `assets/fixtures/reference/tier2/` before committing blind estimates to `nowcast-analysis-log.md`. Fixture manifest digest (`SHA256SUMS`): `5688c9524d1e0fc09e4ef157c15b98d4d094711d4879ea942c162c4185f489f5`.
- **Mode B — Tested Format-Agnostic R Engine** (`scripts/run_nowcast.R`, `scripts/check_nowcast.R`, `scripts/load_surveillance_data.R`, [references/implementation_blueprint.md](references/implementation_blueprint.md), [assets/report_template.md](assets/report_template.md)):
  - Accepts `.csv`, `.tsv`, `.parquet`, `.feather`, `.json`, `.xlsx`/`.xls`, `.sqlite`, `.duckdb`, `.rds`, `.dta`/`.sav`, `.zip`, or mixed-format directories.
  - Combines Penalized NB-GAM (`mgcv::gam REML`) + independent Empirical Mack Chain-Ladder + optional un-truncated alerts cross-check + zero-leakage retrospective validation (`date_reporting <= T_eval`) against 3 naive baselines.

## Quick Execution (Mode B)
```bash
Rscript .agents/skills/nowcasting/scripts/run_nowcast.R \
  --input <file_or_dir> \
  --output-dir outputs/nowcast

Rscript .agents/skills/nowcasting/scripts/check_nowcast.R \
  --input <file_or_dir> \
  --output-dir outputs/nowcast \
  --report outputs/nowcast/nowcast_report_<cutoff>.md

# Optional meta-audit
node .agents/skills/modeling-audit/scripts/audit_modeling.mjs \
  --task nowcast \
  --output-dir outputs/nowcast \
  --scripts .agents/skills/nowcasting/scripts/run_nowcast.R \
  --report outputs/nowcast/nowcast_report_<cutoff>.md
```

## Outputs & Downstream Handoffs
- `outputs/nowcast_draws.csv`: Full correlated joint posterior draws (`draw_id, reference_date, count`; $B \ge 200$ draws) — pass directly to `rt-estimation --nowcast-draws` (never pass median-only summaries into $R_t$!).
- `outputs/daily_nowcast.csv`: Daily nowcast with 9-quantile grid (`nb_gam_q01..q99`), `nb_gam_med/lo50/hi50/lo95/hi95`, `completeness_cdf`, Chain-Ladder cross-check, and optional excess alerts — pass to `forecasting --nowcast-file`.
- `outputs/reporting_delay_distribution.csv`, `outputs/nowcast_benchmarks.csv`, `outputs/sensitivity_and_scenarios.csv`, `outputs/data_capabilities.csv`, `outputs/modeling_choices.csv`, `outputs/modeling_assumptions.csv`, `outputs/run_metadata.csv` (plus `outputs/regional_nowcast.csv` when `n_regions > 1`).
- `figures/` (300 DPI PNG): `fig1_nowcast_epi_curve_and_completeness.png`, `fig2_reporting_delay_triangle_and_drift.png`, `fig3_retrospective_validation_and_zones.png`.
- `nowcast_report_<cutoff>.md`, `modeling_assumptions.md`, `verification_summary.csv` (and `nowcast-analysis-log.md` in Mode A).

## Success Criteria (12 Pass/Fail Gates: `N1–N12`)
1. **N1**: All required CSVs (including `nowcast_draws.csv`), `modeling_assumptions.md`, and 3 PNGs present and non-empty.
2. **N2**: Zero PII column or token leakage across all CSVs, `modeling_assumptions.md`, and report.
3. **N3**: Reporting delay PMF sums to 1, CDF is monotonic to 1, and recent-vs-all drift is audited.
4. **N4**: Nowcast dominates raw onset counts over the incomplete window with finite ordered 50%/95% PIs.
5. **N5**: NB-GAM Primary and Empirical Mack Chain-Ladder 7d totals agree within `<= 25%` (and align with un-truncated alerts when present).
6. **N6**: Zero-leakage retrospective validation (`date_reporting <= T_eval`) yields finite WIS, CRPS, MAE, and `95% PI coverage >= 70%`.
7. **N7**: Calibration honesty (anti-gaming: `cov95 >= 70%`, `cov95 >= cov50`, `sharpness_rel95` in `0.05..2.5`).
8. **N8**: Primary NB-GAM strictly beats Naive Raw Onset (`rel_wis < 0.50`) and Naive Flat Persistence on WIS and MAE.
9. **N9**: Joint posterior draw & 9-quantile handoff integrity (`nowcast_draws.csv` has `>= 200` finite non-negative draws and `daily_nowcast.csv` has monotonic `q01..q99` quantiles).
10. **N10**: Sensitivity grid covers `>= 3` delay-tail / pending-test scenarios.
11. **N11**: Visual artifacts `> 40 KB` and report free of placeholders with explicit reporting-delay explanation.
12. **N12**: Regional nowcast disaggregation present when `n_regions > 1` (`SKIP [N/A]` for single-region input).

## Assumptions Checklist
Every run MUST emit `outputs/modeling_assumptions.csv` and `modeling_assumptions.md` using the unified 12-column register (`assumption_id, domain, origin, assumption, value_or_spec, basis, alternatives_considered, handling, sensitivity_or_check, impact_if_violated, reviewer_check, status`) and verify every item below:
- [ ] **Deduplication & triangle construction (`origin: Data-dictated`)**: Partial duplicates merged before triangle tabulation; negative delays (`date_reporting < date_onset`) and negative revisions audited (`handling: Sensitivity`).
- [ ] **0-indexed delay & beyond-$D_{\max}$ tail (`origin: Analyst choice`)**: Delays indexed $d = 0, \dots, D_{\max}$; mature-cohort share beyond $D_{\max}$ audited and within-$D$ vs unbounded estimand stated (`handling: Sensitivity`).
- [ ] **Delay stationarity & report vs reference weekday (`origin: Data-dictated`)**: Recent-vs-all delay drift audited; report-date weekday effects separated from reference-date incidence trends (`handling: Sensitivity`).
- [ ] **Two-stage lab-pending truncation (`origin: Data-dictated`)**: Unfinalized recent reporting days (`>5%` pending suspected) excluded from delay fit; pending positivity tested across $\pm 10\text{ pp}$ (`handling: Sensitivity`).
- [ ] **MCAR date blanking (`origin: Analyst choice`)**: Missing `date_onset`/`date_reporting` inflation factor $f_{\text{blank}}$ documented with binomial variance propagated across draws (`handling: Propagate`).
- [ ] **Overdispersion & observed-to-date lower bound (`origin: Data-dictated`)**: Negative Binomial dispersion modelled; nowcast respects observed-to-date counts (`handling: Propagate`).
- [ ] **Multi-framework & external cross-check (`origin: Analyst choice`)**: NB-GAM cross-checked against independent Mack Chain-Ladder and un-truncated alerts when present (`handling: Bias-Analysis`).
- [ ] **Zero-leakage retrospective validation (`origin: Analyst choice`)**: All backtest cutoffs strictly censor `date_reporting <= T_eval` and score against naive baselines (`handling: Sensitivity`).
- [ ] **Correlated joint-draw handoff (`origin: Analyst choice`)**: Full `outputs/nowcast_draws.csv` exported for `rt-estimation` and `forecasting`; zero embedded $R_t$ estimation (`handling: Propagate`).

## Limitations and Human Review
- Sudden laboratory or reporting backlogs during an outbreak surge violate stationary delay assumptions; always inspect `fig2` drift and un-truncated alerts alongside the nowcast.
- If date blanking is concentrated in specific wards or recent days (non-MCAR), the global blanking inflation factor will be biased.
- A person must review `modeling_assumptions.md` (especially `Requires-Human-Review` items on pending lab positivity and date blanking) before releasing real-time nowcasts.
