#!/usr/bin/env Rscript
# ==============================================================================
# Automated 12-Criterion Verification Gate for Skill: forecasting
# Exits 0 only if all 12 criteria PASS (or SKIP [N/A] for absent dimensions).
# ==============================================================================

suppressPackageStartupMessages({
  library(data.table)
})

cmd_args <- commandArgs(trailingOnly = FALSE)
script_file <- sub("^--file=", "", cmd_args[grep("^--file=", cmd_args)])
script_dir <- if (length(script_file) >= 1L) dirname(normalizePath(script_file[1])) else "."
source(file.path(script_dir, "load_surveillance_data.R"))

args <- commandArgs(trailingOnly = TRUE)
get_arg <- function(flag, default = NULL) {
  idx <- match(flag, args)
  if (!is.na(idx) && idx < length(args)) args[idx + 1L] else default
}

input_path  <- get_arg("--input")
ll_override <- get_arg("--linelist")
ct_override <- get_arg("--contacts")
out_dir     <- get_arg("--output-dir", "outputs/forecast")
report_path <- get_arg("--report")

if (is.null(input_path) && is.null(ll_override)) stop("Missing --input (file or directory in any supported format) or --linelist.")
if (!is.null(input_path) && !file.exists(input_path) && !dir.exists(input_path)) stop(paste("Non-existent --input path:", input_path))
if (is.null(report_path)) {
  mds <- list.files(out_dir, pattern = "^forecast_report.*\\.md$", full.names = TRUE)
  if (length(mds) >= 1L) report_path <- mds[1]
}

checks <- list()
add_check <- function(id, criterion, passed, detail, skip = FALSE) {
  checks[[length(checks) + 1L]] <<- data.table(
    id = id, criterion = criterion,
    status = if (isTRUE(skip)) "SKIP" else ifelse(isTRUE(passed), "PASS", "FAIL"),
    detail = detail
  )
}

# Read data capabilities if present (makes checks 100% capability- & tier-adaptive!)
caps_path <- file.path(out_dir, "outputs", "data_capabilities.csv")
caps <- if (file.exists(caps_path)) fread(caps_path)[1] else NULL
tier_str   <- if (!is.null(caps)) as.character(caps$model_tier_selected[1]) else "Tier 2"
is_tier0   <- grepl("^Tier\\s*0\\b", tier_str, ignore.case = TRUE)
is_tier1a  <- grepl("^Tier\\s*1A\\b", tier_str, ignore.case = TRUE)
is_tier1b  <- grepl("^Tier\\s*1B\\b", tier_str, ignore.case = TRUE)
is_tier2   <- !is_tier0 && !is_tier1a && !is_tier1b
n_reg_cap  <- if (!is.null(caps) && "n_regions" %in% names(caps)) as.integer(caps$n_regions[1]) else 2L
has_mob_c  <- if (!is.null(caps) && "has_mobility" %in% names(caps)) isTRUE(as.logical(caps$has_mobility[1])) else TRUE
has_vacc_c <- if (!is.null(caps) && "has_vacc" %in% names(caps)) isTRUE(as.logical(caps$has_vacc[1])) else TRUE
has_ll_c   <- if (!is.null(caps) && "has_linelist" %in% names(caps)) isTRUE(as.logical(caps$has_linelist[1])) else TRUE
has_sero_c <- if (!is.null(caps) && "has_serosurvey" %in% names(caps)) isTRUE(as.logical(caps$has_serosurvey[1])) else TRUE
has_out_c  <- if (!is.null(caps) && "has_outcome" %in% names(caps)) isTRUE(as.logical(caps$has_outcome[1])) else TRUE

# 1. Data integrity & deduplication
req_csvs <- if (is_tier2) {
  c("daily_city_forecast.csv", "weekly_city_forecast.csv", "health_zone_forecast.csv",
    "ward_forecast.csv", "age_group_forecast.csv", "parameter_estimates.csv",
    "sensitivity_and_scenarios.csv", "forecast_benchmarks.csv", "rt_comparison.csv",
    "data_capabilities.csv", "modeling_choices.csv", "modeling_assumptions.csv",
    "run_metadata.csv")
} else if (is_tier1a) {
  c("daily_city_forecast.csv", "weekly_city_forecast.csv", "ward_forecast.csv",
    "parameter_estimates.csv", "sensitivity_and_scenarios.csv", "forecast_benchmarks.csv",
    "rt_comparison.csv", "data_capabilities.csv", "modeling_choices.csv",
    "modeling_assumptions.csv", "run_metadata.csv")
} else if (is_tier1b) {
  c("daily_city_forecast.csv", "weekly_city_forecast.csv", "age_group_forecast.csv",
    "parameter_estimates.csv", "sensitivity_and_scenarios.csv", "forecast_benchmarks.csv",
    "rt_comparison.csv", "data_capabilities.csv", "modeling_choices.csv",
    "modeling_assumptions.csv", "run_metadata.csv")
} else {
  c("daily_city_forecast.csv", "weekly_city_forecast.csv", "parameter_estimates.csv",
    "sensitivity_and_scenarios.csv", "forecast_benchmarks.csv", "rt_comparison.csv",
    "data_capabilities.csv", "modeling_choices.csv", "modeling_assumptions.csv",
    "run_metadata.csv")
}
assump_md_path <- file.path(out_dir, "modeling_assumptions.md")
assump_md_ok <- file.exists(assump_md_path) && file.info(assump_md_path)$size > 200
missing_csvs <- req_csvs[!file.exists(file.path(out_dir, "outputs", req_csvs))]
c1_ok <- FALSE; c1_msg <- ""
if (length(missing_csvs) > 0L || !assump_md_ok) {
  c1_msg <- paste(c(if (length(missing_csvs) > 0L) paste("Missing CSVs:", paste(missing_csvs, collapse = ", ")),
                    if (!assump_md_ok) "Missing/empty modeling_assumptions.md"), collapse = "; ")
} else {
  daily_dt <- fread(file.path(out_dir, "outputs", "daily_city_forecast.csv"))
  wk_dt    <- fread(file.path(out_dir, "outputs", "weekly_city_forecast.csv"))
  meta_dt  <- fread(file.path(out_dir, "outputs", "run_metadata.csv"))
  fc_rows  <- daily_dt[period == "Forecast"]
  fc_cols  <- grep("_(med|lo50|hi50|lo95|hi95)$|^renewal", names(fc_rows), value = TRUE)
  mat_fc   <- as.matrix(fc_rows[, ..fc_cols])
  n_bad_fc <- sum(!is.finite(mat_fc)) + sum(mat_fc < 0, na.rm = TRUE)
  wk_cols  <- setdiff(names(wk_dt), c("forecast_week", "start_date", "end_date"))
  mat_wk   <- as.matrix(wk_dt[, ..wk_cols])
  n_bad_wk <- sum(!is.finite(mat_wk)) + sum(mat_wk < 0, na.rm = TRUE)
  dedup_ok <- is.finite(meta_dt$dedup_rows[1]) && meta_dt$dedup_rows[1] <= meta_dt$raw_rows[1]
  c1_ok <- (nrow(fc_rows) >= 7L && n_bad_fc == 0L && n_bad_wk == 0L && dedup_ok)
  c1_msg <- sprintf("%d/%d CSVs + assumptions.md; forecast_days=%d; bad_fc=%d; bad_wk=%d; dedup=%d/%d (merged %d)",
                    length(req_csvs), length(req_csvs), nrow(fc_rows), n_bad_fc, n_bad_wk, meta_dt$dedup_rows[1], meta_dt$raw_rows[1], meta_dt$merged_rows[1])
}
add_check(1L, "Data integrity & deduplication", c1_ok, c1_msg)

# 2. Empirical parameter estimation completeness (capability- & tier-adaptive)
c2_ok <- FALSE; c2_msg <- "parameter_estimates.csv missing"
if (file.exists(file.path(out_dir, "outputs", "parameter_estimates.csv"))) {
  pe <- fread(file.path(out_dir, "outputs", "parameter_estimates.csv"))
  has_si  <- any(grepl("Serial interval", pe$parameter, ignore.case = TRUE))
  has_ve  <- (!is_tier2 || !has_vacc_c) || any(grepl("VE|Vaccine effectiveness", pe$parameter, ignore.case = TRUE))
  has_cfr <- (!is_tier2 || !has_out_c)  || any(grepl("adjusted CFR", pe$parameter, ignore.case = TRUE))
  has_ser <- (!is_tier2 || !has_sero_c) || any(grepl("Serosurvey", pe$parameter, ignore.case = TRUE))
  has_r0  <- any(grepl("Basic reproduction number", pe$parameter, ignore.case = TRUE))
  c2_ok   <- has_si && has_ve && has_cfr && has_ser && has_r0
  c2_msg  <- sprintf("SI=%s; VE_prior_handoff=%s; adj_CFR=%s; serosurvey=%s; R0=%s (%d total params)",
                     has_si, has_ve, has_cfr, has_ser, has_r0, nrow(pe))
}
add_check(2L, "Empirical parameter estimation", c2_ok, c2_msg)

rep_exists <- !is.null(report_path) && file.exists(report_path)
rep_lines  <- if (rep_exists) readLines(report_path, warn = FALSE) else character(0)
rep_text   <- paste(rep_lines, collapse = "\n")
rep_head   <- paste(head(rep_lines, 25L), collapse = "\n")

# 3. No reporting-delay decline fallacy & cut-off stated upfront
if (!rep_exists) {
  add_check(3L, "No reporting-delay decline fallacy", TRUE, "N/A — no --report supplied", skip = TRUE)
} else {
  c3_ok <- FALSE; c3_msg <- "run_metadata.csv missing"
  if (file.exists(file.path(out_dir, "outputs", "run_metadata.csv"))) {
    m <- fread(file.path(out_dir, "outputs", "run_metadata.csv"))
    cs <- as.character(m$cutoff_date[1])
    ca1 <- format(as.Date(cs), "%d %B %Y"); ca2 <- sub("^0", "", ca1)
    has_cutoff <- grepl(cs, rep_head, fixed = TRUE) || grepl(ca1, rep_head, ignore.case = TRUE) || grepl(ca2, rep_head, ignore.case = TRUE)
    has_delay  <- grepl("reporting.{0,20}delay|incomplete.{0,20}onset|right[- ]truncat", rep_text, ignore.case = TRUE)
    has_alerts <- grepl("validated alert", rep_text, ignore.case = TRUE)
    c3_ok <- has_cutoff && has_delay && has_alerts
    c3_msg <- sprintf("cutoff_in_header=%s; reporting_delay_explained=%s; alerts_referenced=%s", has_cutoff, has_delay, has_alerts)
  }
  add_check(3L, "No reporting-delay decline fallacy", c3_ok, c3_msg)
}

# 4. Posterior convergence & historical calibration
c4_ok <- FALSE; c4_msg <- "run_metadata.csv missing"
if (file.exists(file.path(out_dir, "outputs", "run_metadata.csv"))) {
  m <- fread(file.path(out_dir, "outputs", "run_metadata.csv"))
  err_c <- abs(m$cutoff_pred_cases[1] - m$cutoff_obs_cases[1]) / max(1, m$cutoff_obs_cases[1])
  if (!is_tier2) {
    c4_ok <- (m$map_converged[1] == 0L) && (err_c <= 0.25)
    c4_msg <- sprintf("%s_conv=%d; cutoff_case_err=%.1f%% (<=25%%)", sub(":.*", "", tier_str), m$map_converged[1], 100 * err_c)
  } else {
    err_d <- abs(m$cum_pred_deaths[1] - m$cum_adj_obs_deaths[1]) / max(1, m$cum_adj_obs_deaths[1])
    c4_ok <- (m$map_converged[1] == 0L) && (m$ess[1] >= 150) && (err_c <= 0.15) && (err_d <= 0.35)
    c4_msg <- sprintf("MAP_conv=%d; ESS=%.1f (>=150); cutoff_case_err=%.1f%% (<=15%%); cum_death_err=%.1f%% (<=35%%)",
                      m$map_converged[1], m$ess[1], 100 * err_c, 100 * err_d)
  }
}
add_check(4L, "Posterior convergence & historical calibration", c4_ok, c4_msg)

# 5. Internal Rt trajectory, horizon regime separation & optional upstream rt-estimation cross-check
c5_ok <- FALSE; c5_msg <- "daily_city_forecast.csv missing"
if (file.exists(file.path(out_dir, "outputs", "daily_city_forecast.csv"))) {
  dd <- fread(file.path(out_dir, "outputs", "daily_city_forecast.csv"))
  fc <- dd[period == "Forecast"]
  rt_ok <- all(is.finite(fc$rt_med) & is.finite(fc$rt_lo95) & is.finite(fc$rt_hi95) &
               fc$rt_lo95 > 0 & fc$rt_lo95 <= fc$rt_med & fc$rt_med <= fc$rt_hi95)
  reg_ok <- "forecast_regime" %in% names(dd) && any(grepl("Operational Forecast", fc$forecast_regime))
  rtc_path <- file.path(out_dir, "outputs", "rt_comparison.csv")
  rtc_ok <- file.exists(rtc_path) && nrow(fread(rtc_path)) >= nrow(fc)
  up_str <- "none (standalone)"
  if (rtc_ok) {
    rtc <- fread(rtc_path)
    if ("upstream_rt_med" %in% names(rtc) && any(is.finite(rtc$upstream_rt_med))) {
      up_last <- tail(rtc$upstream_rt_med[is.finite(rtc$upstream_rt_med)], 1L)
      up_str <- sprintf("upstream rt-estimation=%.2f", up_last)
    }
  }
  c5_ok <- rt_ok && reg_ok && rtc_ok
  c5_msg <- sprintf("Internal Rt=%.2f->%.2f [%.2f-%.2f]; horizon_regime=%s; %s",
                    fc$rt_med[1], tail(fc$rt_med, 1), tail(fc$rt_lo95, 1), tail(fc$rt_hi95, 1), reg_ok, up_str)
}
add_check(5L, "Internal Rt & horizon regime separation", c5_ok, c5_msg)

# 6. Out-of-sample hindcast validation & proper scoring rules
c6_ok <- FALSE; c6_msg <- "run_metadata.csv or forecast_benchmarks.csv missing"
if (file.exists(file.path(out_dir, "outputs", "run_metadata.csv")) &&
    file.exists(file.path(out_dir, "outputs", "forecast_benchmarks.csv"))) {
  m <- fread(file.path(out_dir, "outputs", "run_metadata.csv"))
  bm <- fread(file.path(out_dir, "outputs", "forecast_benchmarks.csv"))
  p14 <- bm[horizon_days == 14L & model_type == "Primary"]
  scores_fin <- nrow(p14) >= 1L && all(is.finite(c(p14$wis[1], p14$crps[1], p14$rmse[1], p14$smape_pct[1], p14$rmsle[1])))
  c6_ok <- is.finite(m$hc14_mape[1]) && m$hc14_mape[1] <= 25 && m$hc14_cov95[1] >= 70 && scores_fin
  c6_msg <- sprintf("14d_MAPE=%.1f%% (<=25%%); 14d_95PI=%.0f%% (>=70%%); WIS=%.1f; CRPS=%.1f; sMAPE=%.1f%%; RMSLE=%.3f",
                    m$hc14_mape[1], m$hc14_cov95[1],
                    if (nrow(p14) >= 1L) p14$wis[1] else NA_real_,
                    if (nrow(p14) >= 1L) p14$crps[1] else NA_real_,
                    if (nrow(p14) >= 1L) p14$smape_pct[1] else NA_real_,
                    if (nrow(p14) >= 1L) p14$rmsle[1] else NA_real_)
}
add_check(6L, "Out-of-sample hindcast & proper scoring", c6_ok, c6_msg)

# 7. Benchmark & sensitivity completeness (capability-adaptive)
c7_ok <- FALSE; c7_msg <- "sensitivity_and_scenarios.csv missing"
if (file.exists(file.path(out_dir, "outputs", "sensitivity_and_scenarios.csv"))) {
  sc <- fread(file.path(out_dir, "outputs", "sensitivity_and_scenarios.csv"))
  has_bm  <- (!is_tier2) || any(sc$group == "Benchmark" & is.finite(sc$cases_4wk) & sc$cases_4wk > 0)
  has_rho <- sum(sc$group == "Ascertainment sensitivity" & is.finite(sc$cases_4wk)) >= 3L
  has_vac <- (!is_tier2 || !has_vacc_c) || (sum(sc$group == "Vaccination policy" & is.finite(sc$cases_4wk)) >= 3L)
  c7_ok   <- has_bm && has_rho && has_vac
  c7_msg  <- sprintf("renewal_benchmark=%s; rho_rows=%d; vacc_policy_rows=%d (has_vacc=%s)",
                     has_bm, sum(sc$group == "Ascertainment sensitivity"), sum(sc$group == "Vaccination policy"), has_vacc_c)
}
add_check(7L, "Benchmark & sensitivity completeness", c7_ok, c7_msg)

# 8. Clinical burden, uncertainty & required caveats in report
if (!rep_exists) {
  add_check(8L, "Clinical burden, uncertainty & report caveats", TRUE, "N/A — no --report supplied", skip = TRUE)
} else {
  has_pi   <- grepl("95% PI|95% CrI", rep_text)
  has_beds <- grepl("bed returns|designated", rep_text, ignore.case = TRUE)
  has_asc  <- grepl("ascertainment|rho", rep_text, ignore.case = TRUE)
  has_cfr  <- grepl("delay.{0,20}adjusted|blanking", rep_text, ignore.case = TRUE)
  has_ded  <- grepl("deduplicat|duplicate", rep_text, ignore.case = TRUE)
  c8_ok    <- has_pi && has_beds && has_asc && has_cfr && has_ded
  c8_msg   <- sprintf("PIs=%s; bed_caveat=%s; ascertainment=%s; delay_adj_CFR=%s; dedup=%s",
                      has_pi, has_beds, has_asc, has_cfr, has_ded)
  add_check(8L, "Clinical burden, uncertainty & report caveats", c8_ok, c8_msg)
}

# 9. Visual artifacts present & valid (>50 KB for Tier 2; >20 KB for Tier 0/1A/1B)
req_pngs <- if (!is_tier2) {
  c("fig1_city_forecast_cases_rt.png", "fig4_diagnostics_backtest_sensitivity.png")
} else {
  c("fig1_city_forecast_cases_rt.png", "fig2_clinical_burden_beds_deaths.png",
    "fig3_health_zones_and_wards.png", "fig4_diagnostics_backtest_sensitivity.png")
}
png_paths <- file.path(out_dir, "figures", req_pngs)
png_sizes <- ifelse(file.exists(png_paths), file.info(png_paths)$size, 0)
min_png_b <- if (!is_tier2) 20000 else 50000
c9_ok  <- all(png_sizes > min_png_b)
c9_msg <- paste(sprintf("%s=%.0fKB", req_pngs, png_sizes / 1024), collapse = "; ")
add_check(9L, "Visual artifacts present & valid", c9_ok, c9_msg)

# 10. Zero personal data (format-agnostic & capability-adaptive)
if (!has_ll_c) {
  add_check(10L, "Zero personal data (privacy scan)", TRUE, "Aggregate-only input (no linelist/PII columns)")
} else {
  pii_loaded <- load_surveillance_data(
    input_path      = input_path,
    table_overrides = list(linelist = ll_override, contacts = ct_override),
    required_tables = c("linelist"),
    optional_tables = c("contacts"),
    n_max           = 300L,
    verbose         = FALSE
  )
  ll_s <- pii_loaded$tables$linelist
  ct_s <- pii_loaded$tables$contacts
  sample_names <- unique(na.omit(c(
    if ("case_name" %in% names(ll_s)) as.character(ll_s$case_name) else character(0),
    if (!is.null(ct_s) && "from" %in% names(ct_s)) as.character(ct_s$from) else character(0),
    if (!is.null(ct_s) && "to" %in% names(ct_s)) as.character(ct_s$to) else character(0)
  )))
  sample_names <- sample_names[nchar(sample_names) >= 5L]
  if (length(sample_names) > 200L) sample_names <- sample_names[1:200L]
  sample_ids <- if ("id" %in% names(ll_s)) unique(na.omit(as.character(ll_s$id))) else character(0)
  sample_ids <- sample_ids[nchar(sample_ids) >= 4L]
  if (length(sample_ids) > 100L) sample_ids <- sample_ids[1:100L]

  scan_files <- c(list.files(file.path(out_dir, "outputs"), pattern = "\\.csv$", full.names = TRUE),
                  if (file.exists(assump_md_path)) assump_md_path else character(0),
                  if (rep_exists) report_path else character(0))
  hits_name <- 0L; hits_id <- 0L
  for (f in scan_files) {
    txt <- paste(readLines(f, warn = FALSE), collapse = "\n")
    hits_name <- hits_name + sum(vapply(sample_names, function(x) grepl(x, txt, fixed = TRUE), logical(1)))
    hits_id   <- hits_id   + sum(vapply(sample_ids,   function(x) grepl(paste0("\\b", x, "\\b"), txt), logical(1)))
  }
  c10_ok  <- (hits_name == 0L && hits_id == 0L)
  c10_msg <- sprintf("Scanned %d files against %d names & %d IDs: name_hits=%d, id_hits=%d",
                     length(scan_files), length(sample_names), length(sample_ids), hits_name, hits_id)
  add_check(10L, "Zero personal data (privacy scan)", c10_ok, c10_msg)
}

# 11. Probabilistic & point skill strictly beats naive baselines (14d hindcast)
c11_ok <- FALSE; c11_msg <- "forecast_benchmarks.csv missing"
if (file.exists(file.path(out_dir, "outputs", "forecast_benchmarks.csv"))) {
  bm <- fread(file.path(out_dir, "outputs", "forecast_benchmarks.csv"))
  b14 <- bm[horizon_days == 14L]
  prim <- b14[model_type == "Primary"]
  naives <- b14[model_type == "Naive baseline"]
  min_n <- if (is_tier2 && has_ll_c) 3L else 2L
  if (nrow(prim) >= 1L && nrow(naives) >= min_n) {
    rel_wis_all <- prim$wis[1] / pmax(1e-6, naives$wis)
    mae_beat    <- all(prim$mae[1] < naives$mae)
    wis_beat    <- all(rel_wis_all < 1.0)
    pers_row    <- naives[grepl("Persistence", model, ignore.case = TRUE)]
    raw_row     <- naives[grepl("Raw-Onset", model, ignore.case = TRUE)]
    strong_beat <- (nrow(pers_row) >= 1L && prim$wis[1] / pers_row$wis[1] < 0.70) &&
                   (nrow(raw_row) == 0L || prim$wis[1] / raw_row$wis[1] < 0.70)
    c11_ok <- mae_beat && wis_beat && strong_beat
    c11_msg <- sprintf("Primary WIS=%.1f vs Naive [%s] (relWIS=%s); MAE beat=%s",
                       prim$wis[1],
                       paste(sprintf("%s=%.1f", gsub("Naive ", "", naives$model), naives$wis), collapse = ", "),
                       paste(sprintf("%.2f", rel_wis_all), collapse = "/"),
                       mae_beat)
  } else {
    c11_msg <- sprintf("Expected Primary + >=%d naive baselines on 14d hindcast; found %d naive rows", min_n, nrow(naives))
  }
}
add_check(11L, "Forecast skill beats naive baselines", c11_ok, c11_msg)

# 12. Spatial skill beats naive uniform population allocation (capability- & tier-adaptive)
if (n_reg_cap <= 1L || is_tier0 || is_tier1b) {
  add_check(12L, "Spatial skill beats naive uniform allocation", TRUE,
            sprintf("N/A — non-spatial model (%s, n_regions=%d)", sub(":.*", "", tier_str), n_reg_cap), skip = TRUE)
} else {
  c12_ok <- FALSE; c12_msg <- "run_metadata.csv missing spatial metrics"
  if (file.exists(file.path(out_dir, "outputs", "run_metadata.csv"))) {
    m <- fread(file.path(out_dir, "outputs", "run_metadata.csv"))
    if (all(c("hc14_spatial_spearman", "hc14_seirv_ward_mae", "hc14_naive_ward_mae", "hc14_spatial_mae_skill") %in% names(m))) {
      need_sp <- (n_reg_cap >= 10L && has_mob_c)
      c12_ok <- is.finite(m$hc14_spatial_mae_skill[1]) && m$hc14_spatial_mae_skill[1] > 0 &&
                (!need_sp || (is.finite(m$hc14_spatial_spearman[1]) && m$hc14_spatial_spearman[1] >= 0.75))
      c12_msg <- sprintf("Region Spearman=%.3f%s; Model MAE=%.1f vs Naive Uniform=%.1f (skill=%.1f%%)",
                         m$hc14_spatial_spearman[1], if (need_sp) " (>=0.75)" else " (n<10/no-mob)",
                         m$hc14_seirv_ward_mae[1], m$hc14_naive_ward_mae[1], 100 * m$hc14_spatial_mae_skill[1])
    }
  }
  add_check(12L, "Spatial skill beats naive uniform allocation", c12_ok, c12_msg)
}

res_dt <- rbindlist(checks)
fwrite(res_dt, file.path(out_dir, "verification_summary.csv"))

cat("\n================== FORECASTING VERIFICATION SCORECARD ==================\n")
for (i in seq_len(nrow(res_dt))) {
  cat(sprintf("[%s] %2d. %s -- %s\n", res_dt$status[i], res_dt$id[i], res_dt$criterion[i], res_dt$detail[i]))
}
n_pass <- sum(res_dt$status == "PASS")
n_skip <- sum(res_dt$status == "SKIP")
n_fail <- sum(res_dt$status == "FAIL")
cat("==========================================================================\n")
cat(sprintf("RESULT: %d PASS, %d SKIP [N/A], %d FAIL (of %d). Saved to %s\n",
            n_pass, n_skip, n_fail, nrow(res_dt), file.path(out_dir, "verification_summary.csv")))

if (n_fail > 0L) quit(status = 1L)
