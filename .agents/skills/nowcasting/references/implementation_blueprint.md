# Implementation Blueprint: Real-Time Nowcasting (`nowcasting`)

1. **Format-Agnostic Ingestion & Capability Profiling (`load_surveillance_data.R`)**:
   - Auto-discover `linelist` (required: `date_onset`, `date_reporting`) and optional `alerts` across Excel, CSV, TSV, Parquet, Feather, JSON, SQLite, DuckDB, RDS, Stata/SPSS, or ZIP.
   - Run staged 7-key union-find deduplication when ID/name columns exist; compute exact date-blanking rates (`p_blank_onset`, `p_blank_rep`, `f_blank = 1 / p_both`), negative-delay count (`n_neg_delay`), and mature beyond-`D_max` tail share (`pct_beyond_dmax`).
   - Profile capabilities (`n_regions`, `has_suspected`, `has_blanking`, `has_alerts`, `max_delay_days`) and write `outputs/data_capabilities.csv`.

2. **Two-Stage Truncation & Reporting Triangle (`fit_nowcast_asof`)**:
   - Strictly censor records at `date_reporting <= T_asof` (for both real-time `T_cutoff` and retrospective validation cutoffs `T_cutoff - 14d`, `T_cutoff - 10d` — zero temporal leakage).
   - Detect finalized reporting date `T_final`: the latest reporting day where pending suspected cases are `<= 5%` of total (`confirmed + suspected`) reported that day.
   - Build the onset × delay reporting triangle `(t, d)` for `d = 0..D_max`, marking cells `(t + d <= T_final)` as finalized training cells.

3. **Two Independent Nowcasting Frameworks**:
   - **Primary — Penalized Negative Binomial GAM (`mgcv::gam(..., family = nb(), method = "REML")`)**: Fit `count ~ s(t_num) + s(delay) + dow` on finalized triangle cells. Draw `B = 400` joint posterior coefficient vectors via `MASS::mvrnorm(B, coef(fit), vcov(fit))`, simulate unobserved triangle cells via `rnbinom`, sum with observed finalized counts, and propagate binomial uncertainty on `f_blank`.
   - **Independent Cross-Check — Empirical Mack Chain-Ladder (`baselinenowcast`-style)**: Estimate empirical delay PMF and cumulative completeness `F(d)` from finalized cohorts; inflate incomplete days incorporating recent finalized test positivity `p_pos_recent` for pending suspected cases and `f_blank` uncertainty.
   - Cross-check recent 7-day totals between NB-GAM and Chain-Ladder (`<= 25%` agreement) and Spearman correlation with un-truncated validated alerts when present.

4. **Zero-Leakage Retrospective Validation vs 3 Naive Baselines**:
   - Evaluate as-of `T_cutoff - 14d` and `T_cutoff - 10d` over each 10-day incomplete window against eventual matured ground truth, scoring **NB-GAM**, **Mack Chain-Ladder**, **Naive Raw Onset**, **Naive Flat Persistence**, and **Naive Shifted Reporting Date** with exact WIS, `O(B log B)` CRPS, MAE, RMSE, MAPE, sMAPE, RMSLE, bias, 50%/80%/95% PI coverage, and `sharpness_rel95`.

5. **Correlated Joint-Draw Handoff (Zero Embedded Rt)**:
   - Export `outputs/nowcast_draws.csv` (`draw_id, reference_date, count`; `B = 400` draws) and 9-quantile grid (`nb_gam_q01..q99`) + `completeness_cdf` in `outputs/daily_nowcast.csv`.
   - Never run Cori or EpiNow2 inside `nowcasting` — pass `outputs/nowcast_draws.csv` to `rt-estimation --nowcast-draws` and `outputs/daily_nowcast.csv` to `forecasting --nowcast-file`.

6. **Persistent 12-Column Modeling Assumptions Register & 12-Gate Verification**:
   - Export `outputs/modeling_choices.csv`, `outputs/modeling_assumptions.csv` (12 columns), `modeling_assumptions.md`, 3 300-DPI PNGs, and verify `N1–N12` via `scripts/check_nowcast.R` + `modeling-audit --task nowcast`.
