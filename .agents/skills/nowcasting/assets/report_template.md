# Real-Time Outbreak Nowcast Report (As of {{CUTOFF_DATE}})

> **Data Cut-Off:** {{CUTOFF_DATE}} · **Finalized Reporting Date:** {{FINALIZED_DATE}} · **Max Delay (`D_max`):** {{D_MAX}} days · **Model Tier:** {{MODEL_TIER}}

## Executive Summary
- **Preventing the Reporting-Delay Decline Fallacy:** Raw confirmed onset counts over the last 7 days total **{{RAW_7D}}**, creating a false appearance of epidemic decline due to onset-to-reporting delays (median **{{MEDIAN_DELAY}}d**, 95th percentile **{{P95_DELAY}}d**), pending laboratory tests, and date blanking (`f_blank = {{F_BLANK}}`).
- **Real-Time Nowcast:** The primary **Penalized NB-GAM** estimates **{{NB_GAM_7D}}** confirmed cases over the last 7 days (cross-checked by the independent **Empirical Mack Chain-Ladder**: **{{CL_7D}}**, difference **{{CROSS_DIFF_PCT}}%**; un-truncated alerts Spearman correlation **{{ALERTS_SPEARMAN}}**).
- **Retrospective Skill (Zero-Leakage):** As of {{RETRO_CUTOFF}}, NB-GAM achieved **WIS = {{RETRO_WIS}}** vs **Naive Raw Onset WIS = {{RAW_WIS}}** (`relWIS = {{REL_WIS}}`, **95% PI coverage = {{RETRO_COV95}}%**).
- **Downstream Handoff:** **{{N_DRAWS}}** correlated joint posterior draws exported to `outputs/nowcast_draws.csv` for **`rt-estimation`** (`--nowcast-draws`) and **`forecasting`** (`--nowcast-file`).

## Key Figures
- ![Nowcasted Epi Curve & Daily Completeness](figures/fig1_nowcast_epi_curve_and_completeness.png)
- ![Reporting Delay Distribution & Triangle](figures/fig2_reporting_delay_triangle_and_drift.png)
- ![Zero-Leakage Retrospective Validation & Regional Trends](figures/fig3_retrospective_validation_and_zones.png)

## Modeling Choices, Assumptions & Limitations
- See `outputs/modeling_choices.csv`, `outputs/modeling_assumptions.csv`, and `modeling_assumptions.md` for all explicit assumptions (including items flagged `Requires-Human-Review`).
- **Key caveats:** Sudden reporting or lab backlogs can violate stationary delay assumptions; non-MCAR date blanking biases level estimates; reproduction number ($R_t$) estimation must be run via `rt-estimation` using `outputs/nowcast_draws.csv`.
