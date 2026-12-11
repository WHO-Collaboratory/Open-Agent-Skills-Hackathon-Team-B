#!/usr/bin/env Rscript
# ==============================================================================
# Automated 12-Criterion Verification Gate for Skill: nowcasting
# Maps 1-to-1 to Success Criteria N1-N12 in SKILL.md. Exits 0 iff 0 FAIL.
# ==============================================================================

suppressPackageStartupMessages(library(data.table))

cmd_args <- commandArgs(trailingOnly = FALSE)
script_file <- sub("^--file=", "", cmd_args[grep("^--file=", cmd_args)])
script_dir <- if (length(script_file) >= 1L) dirname(normalizePath(script_file[1])) else "."
source(file.path(script_dir, "load_surveillance_data.R"))

args <- commandArgs(trailingOnly = TRUE)
get_arg <- function(flag, default = NULL) {
  idx <- match(flag, args)
  if (!is.na(idx) && idx < length(args)) args[idx + 1L] else default
}

input_path  <- get_arg("--input", NULL)
out_dir     <- get_arg("--output-dir", "outputs/nowcast")
report_path <- get_arg("--report", NULL)
if (is.null(report_path)) {
  mds <- list.files(out_dir, pattern = "^nowcast_report.*\\.md$", full.names = TRUE)
  if (length(mds) >= 1L) report_path <- mds[1]
}

checks <- list()
add_check <- function(id, name, ok, detail, skip = FALSE) {
  checks[[length(checks) + 1L]] <<- data.table(
    id = id, criterion = name,
    status = if (isTRUE(skip)) "SKIP" else if (isTRUE(ok)) "PASS" else "FAIL",
    detail = detail
  )
}

caps_path <- file.path(out_dir, "outputs", "data_capabilities.csv")
caps <- if (file.exists(caps_path)) fread(caps_path)[1] else NULL
n_reg_c <- if (!is.null(caps) && "n_regions" %in% names(caps)) as.integer(caps$n_regions[1]) else 1L

# N1: Required artifacts present
req_csv <- c(
  "daily_nowcast.csv", "nowcast_draws.csv", "reporting_delay_distribution.csv", "nowcast_benchmarks.csv",
  "sensitivity_and_scenarios.csv", "data_capabilities.csv",
  "modeling_choices.csv", "modeling_assumptions.csv", "run_metadata.csv"
)
if (n_reg_c > 1L) req_csv <- c(req_csv, "regional_nowcast.csv")
req_png <- c(
  "fig1_nowcast_epi_curve_and_completeness.png",
  "fig2_reporting_delay_triangle_and_drift.png",
  "fig3_retrospective_validation_and_zones.png"
)
csv_paths <- file.path(out_dir, "outputs", req_csv)
png_paths <- file.path(out_dir, "figures", req_png)
assump_md <- file.path(out_dir, "modeling_assumptions.md")
miss_csv <- req_csv[!file.exists(csv_paths) | file.info(csv_paths)$size <= 10]
miss_png <- req_png[!file.exists(png_paths) | file.info(png_paths)$size <= 1000]
assump_ok <- file.exists(assump_md) && file.info(assump_md)$size > 200
add_check("N1", "Required artifacts present",
          length(miss_csv) == 0L && length(miss_png) == 0L && assump_ok,
          if (length(miss_csv) == 0L && length(miss_png) == 0L && assump_ok)
            sprintf("%d CSVs + modeling_assumptions.md + 3 PNGs present", length(req_csv))
          else paste("Missing/empty:", paste(c(miss_csv, miss_png, if (!assump_ok) "modeling_assumptions.md"), collapse = ", ")))

# N2: Zero PII leakage
pii_cols <- c("case_name", "from", "to", "contact_name", "named_by", "id")
pii_hits <- character(0)
for (f in csv_paths[file.exists(csv_paths)]) {
  hdr <- tolower(names(fread(f, nrows = 0)))
  bad <- intersect(hdr, pii_cols)
  if (length(bad) > 0L) pii_hits <- c(pii_hits, paste0(basename(f), ":", paste(bad, collapse = "/")))
}
if (!is.null(input_path)) {
  pii_loaded <- load_surveillance_data(input_path = input_path, required_tables = c("linelist"), n_max = 300L, verbose = FALSE)
  ll_s <- pii_loaded$tables$linelist
  sample_names <- if ("case_name" %in% names(ll_s)) head(unique(na.omit(as.character(ll_s$case_name))), 200L) else character(0)
  sample_names <- sample_names[nchar(sample_names) >= 5L]
  scan_files <- c(csv_paths[file.exists(csv_paths)],
                  if (file.exists(assump_md)) assump_md else character(0),
                  if (!is.null(report_path) && file.exists(report_path)) report_path else character(0))
  for (f in scan_files) {
    body <- paste(readLines(f, warn = FALSE), collapse = "\n")
    if (any(vapply(sample_names, function(x) grepl(x, body, fixed = TRUE), logical(1)))) {
      pii_hits <- c(pii_hits, paste0(basename(f), ":name_match"))
    }
  }
}
add_check("N2", "Zero PII leakage", length(pii_hits) == 0L,
          if (length(pii_hits) == 0L) "0 PII column/token hits" else paste(pii_hits, collapse = "; "))

# N3: Reporting delay distribution valid
del_p <- file.path(out_dir, "outputs", "reporting_delay_distribution.csv")
if (file.exists(del_p)) {
  dl <- fread(del_p)
  s_emp <- sum(dl$emp_pmf, na.rm = TRUE); s_gam <- sum(dl$gam_pmf, na.rm = TRUE)
  mono_ok <- all(diff(dl$emp_cdf) >= -1e-6) && tail(dl$emp_cdf, 1L) >= 0.99
  n3_ok <- abs(s_emp - 1) <= 0.02 && abs(s_gam - 1) <= 0.02 && mono_ok && all(is.finite(dl$drift_recent_minus_all))
  add_check("N3", "Reporting delay distribution valid", n3_ok,
            sprintf("sum_emp=%.3f, sum_gam=%.3f, mono=%s, max_drift=%.3f", s_emp, s_gam, mono_ok, max(abs(dl$drift_recent_minus_all))))
} else {
  add_check("N3", "Reporting delay distribution valid", FALSE, "reporting_delay_distribution.csv missing")
}

# N4: Nowcast dominates raw onset over incomplete window with ordered PIs
dn_p <- file.path(out_dir, "outputs", "daily_nowcast.csv")
if (file.exists(dn_p)) {
  dn <- fread(dn_p)
  inc <- dn[is_incomplete_window == TRUE]
  ord_ok <- all(is.finite(dn$nb_gam_med) & dn$nb_gam_lo95 <= dn$nb_gam_med & dn$nb_gam_med <= dn$nb_gam_hi95)
  dom_ok <- sum(inc$nb_gam_med) > sum(inc$observed_raw_onset) && all(inc$nb_gam_med >= inc$observed_raw_onset - 1e-6)
  add_check("N4", "Nowcast dominates raw onset & ordered PIs", ord_ok && dom_ok,
            sprintf("incomplete_sum: nowcast=%.0f vs raw=%.0f; ordered_PIs=%s", sum(inc$nb_gam_med), sum(inc$observed_raw_onset), ord_ok))
} else {
  add_check("N4", "Nowcast dominates raw onset & ordered PIs", FALSE, "daily_nowcast.csv missing")
}

# N5: Multi-framework cross-check (NB-GAM vs Chain-Ladder + Alerts)
meta_p <- file.path(out_dir, "outputs", "run_metadata.csv")
if (file.exists(meta_p)) {
  m <- fread(meta_p)[1]
  n5_ok <- is.finite(m$cross_framework_diff_pct) && m$cross_framework_diff_pct <= 25 &&
           (!is.finite(m$alerts_spearman) || m$alerts_spearman >= 0.70)
  add_check("N5", "Multi-framework cross-check", n5_ok,
            sprintf("7d NB-GAM=%d vs Chain-Ladder=%d (diff=%.1f%% <=25%%); alerts_Spearman=%s",
                    m$nb_gam_7d_total, m$chain_ladder_7d_total, m$cross_framework_diff_pct,
                    if (is.finite(m$alerts_spearman)) sprintf("%.3f", m$alerts_spearman) else "N/A"))
} else {
  add_check("N5", "Multi-framework cross-check", FALSE, "run_metadata.csv missing")
}

# N6, N7, N8: Zero-leakage retrospective validation, calibration honesty & skill vs naive
bm_p <- file.path(out_dir, "outputs", "nowcast_benchmarks.csv")
if (file.exists(bm_p)) {
  bm <- fread(bm_p)
  ev1 <- bm$eval_cutoff[1]
  b1 <- bm[eval_cutoff == ev1]
  p1 <- b1[model_type == "Primary"][1]
  raw1 <- b1[grepl("Raw Onset", model)][1]
  pers1 <- b1[grepl("Persistence", model)][1]
  n6_ok <- nrow(p1) == 1L && all(is.finite(c(p1$wis, p1$crps, p1$mae, p1$cov95_pct))) && p1$cov95_pct >= 70
  add_check("N6", "Zero-leakage retrospective validation", n6_ok,
            sprintf("as-of %s: WIS=%.1f, CRPS=%.1f, MAE=%.1f, 95%%PI=%.0f%%", ev1, p1$wis, p1$crps, p1$mae, p1$cov95_pct))

  n7_ok <- is.finite(p1$cov95_pct) && p1$cov95_pct >= 70 && p1$cov95_pct >= p1$cov50_pct &&
           is.finite(p1$sharpness_rel95) && p1$sharpness_rel95 > 0.05 && p1$sharpness_rel95 <= 2.5
  add_check("N7", "Calibration honesty (anti-gaming)", n7_ok,
            sprintf("cov95=%.0f%%, cov50=%.0f%%, rel95_width=%.3f (0.05..2.5)", p1$cov95_pct, p1$cov50_pct, p1$sharpness_rel95))

  n8_ok <- nrow(raw1) == 1L && nrow(pers1) == 1L &&
           p1$wis < raw1$wis && p1$wis / max(1e-6, raw1$wis) < 0.50 && p1$mae < raw1$mae &&
           p1$wis < pers1$wis && p1$mae < pers1$mae
  add_check("N8", "Nowcast skill beats naive baselines", n8_ok,
            sprintf("NB-GAM WIS=%.1f vs RawOnset=%.1f (relWIS=%.3f) & Persist=%.1f",
                    p1$wis, raw1$wis, p1$rel_wis_vs_raw_onset, pers1$wis))
} else {
  add_check("N6", "Zero-leakage retrospective validation", FALSE, "nowcast_benchmarks.csv missing")
  add_check("N7", "Calibration honesty (anti-gaming)", FALSE, "nowcast_benchmarks.csv missing")
  add_check("N8", "Nowcast skill beats naive baselines", FALSE, "nowcast_benchmarks.csv missing")
}

# N9: Joint posterior draw & 9-quantile handoff integrity (for rt-estimation & forecasting)
dr_p <- file.path(out_dir, "outputs", "nowcast_draws.csv")
if (file.exists(dr_p) && file.exists(dn_p)) {
  dr <- fread(dr_p)
  dn_q <- fread(dn_p)
  qcols <- paste0("nb_gam_", c("q01", "q025", "q05", "q25", "q50", "q75", "q95", "q975", "q99"))
  has_cols <- all(c("draw_id", "reference_date", "count") %in% names(dr)) && all(qcols %in% names(dn_q))
  n_dr <- if (has_cols) length(unique(dr$draw_id)) else 0L
  fin_dr <- has_cols && all(is.finite(dr$count) & dr$count >= 0)
  mono_q <- has_cols && all(apply(as.matrix(dn_q[, ..qcols]), 1, function(v) all(diff(v) >= -1e-6)))
  add_check("N9", "Joint posterior draws & 9-quantile handoff", has_cols && n_dr >= 200L && fin_dr && mono_q,
            sprintf("draws=%d (>=200), finite=%s, 9q_monotonic=%s (ready for rt-estimation)", n_dr, fin_dr, mono_q))
} else {
  add_check("N9", "Joint posterior draws & 9-quantile handoff", FALSE, "nowcast_draws.csv or daily_nowcast.csv missing")
}

# N10: Sensitivity completeness
sens_p <- file.path(out_dir, "outputs", "sensitivity_and_scenarios.csv")
if (file.exists(sens_p)) {
  sn <- fread(sens_p)
  add_check("N10", "Sensitivity completeness", nrow(sn) >= 3L && all(is.finite(sn$nowcast_7d_med)),
            sprintf("%d sensitivity/cross-check rows documented", nrow(sn)))
} else {
  add_check("N10", "Sensitivity completeness", FALSE, "sensitivity_and_scenarios.csv missing")
}

# N11: Visual & report integrity
png_sizes <- ifelse(file.exists(png_paths), file.info(png_paths)$size, 0)
png_ok <- all(png_sizes > 40000)
rep_ok <- TRUE; rep_msg <- "no --report supplied"
if (!is.null(report_path)) {
  if (!file.exists(report_path)) {
    rep_ok <- FALSE; rep_msg <- "report file missing"
  } else {
    rtxt <- paste(readLines(report_path, warn = FALSE), collapse = "\n")
    rep_ok <- !grepl("\\{\\{[^}]+\\}\\}", rtxt) && nchar(rtxt) > 400 && grepl("reporting[- ]delay|right[- ]truncat", rtxt, ignore.case = TRUE)
    rep_msg <- if (rep_ok) sprintf("report clean (%d chars)", nchar(rtxt)) else "placeholders or missing delay explanation"
  }
}
add_check("N11", "Visual & report integrity", png_ok && rep_ok,
          sprintf("min_png=%.0fKB (>40KB); %s", min(png_sizes) / 1024, rep_msg))

# N12: Regional disaggregation (capability-adaptive)
if (n_reg_c <= 1L) {
  add_check("N12", "Regional nowcast disaggregation", TRUE, "N/A — single-region input", skip = TRUE)
} else {
  rg_p <- file.path(out_dir, "outputs", "regional_nowcast.csv")
  rg_ok <- file.exists(rg_p) && nrow(fread(rg_p)) >= 2L
  add_check("N12", "Regional nowcast disaggregation", rg_ok,
            if (rg_ok) sprintf("%d regions disaggregated in regional_nowcast.csv", nrow(fread(rg_p))) else "regional_nowcast.csv missing")
}

res_dt <- rbindlist(checks)
fwrite(res_dt, file.path(out_dir, "verification_summary.csv"))

cat("\n=== NOWCASTING VERIFICATION (12 CRITERIA) ===\n")
for (i in seq_len(nrow(res_dt))) {
  cat(sprintf("[%-4s] %-3s %-40s | %s\n", res_dt$status[i], res_dt$id[i], res_dt$criterion[i], res_dt$detail[i]))
}
n_pass <- sum(res_dt$status == "PASS")
n_skip <- sum(res_dt$status == "SKIP")
n_fail <- sum(res_dt$status == "FAIL")
cat(sprintf("TOTAL: %d PASS, %d SKIP [N/A], %d FAIL (of %d)\n", n_pass, n_skip, n_fail, nrow(res_dt)))
quit(status = if (n_fail == 0L) 0L else 1L)
