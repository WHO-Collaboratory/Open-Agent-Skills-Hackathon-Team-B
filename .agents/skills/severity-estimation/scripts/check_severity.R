#!/usr/bin/env Rscript
# ==============================================================================
# Automated 12-Criterion Verification Script for Skill: severity-estimation
# Maps 1-to-1 to Success Criteria S1-S12 in SKILL.md. Exits 0 iff 0 FAIL.
# ==============================================================================

suppressPackageStartupMessages(library(data.table))

cmd_args <- commandArgs(trailingOnly = FALSE)
script_file <- sub("^--file=", "", cmd_args[grep("^--file=", cmd_args)])
script_dir <- if (length(script_file) >= 1L) dirname(normalizePath(script_file[1])) else "."
if (file.exists(file.path(script_dir, "load_surveillance_data.R"))) {
  source(file.path(script_dir, "load_surveillance_data.R"))
}

args <- commandArgs(trailingOnly = TRUE)
get_arg <- function(flag, default = NULL) {
  idx <- match(flag, args)
  if (!is.na(idx) && idx < length(args)) args[idx + 1L] else default
}

input_path  <- get_arg("--input", NULL)
out_dir     <- get_arg("--output-dir", "outputs/severity")
report_path <- get_arg("--report", NULL)

checks <- list()
add_check <- function(id, name, ok, detail, skip = FALSE) {
  checks[[length(checks) + 1L]] <<- list(id = id, name = name, status = if (isTRUE(skip)) "SKIP" else if (isTRUE(ok)) "PASS" else "FAIL", detail = detail)
}

caps_path <- file.path(out_dir, "outputs", "data_capabilities.csv")
caps <- if (file.exists(caps_path)) fread(caps_path)[1] else NULL
has_age_c   <- if (!is.null(caps) && "has_age" %in% names(caps)) isTRUE(as.logical(caps$has_age[1])) else TRUE
has_hosp_c  <- if (!is.null(caps) && "has_hospital" %in% names(caps)) isTRUE(as.logical(caps$has_hospital[1])) else TRUE
has_adm_c   <- if (!is.null(caps) && "has_date_admission" %in% names(caps)) isTRUE(as.logical(caps$has_date_admission[1])) else TRUE
has_vacc_c  <- if (!is.null(caps) && "has_vacc" %in% names(caps)) isTRUE(as.logical(caps$has_vacc[1])) else TRUE
has_ct_c    <- if (!is.null(caps) && "has_case_type" %in% names(caps)) isTRUE(as.logical(caps$has_case_type[1])) else TRUE

# S1: Required artifacts present and non-empty
req_csv <- c(
  "severity_pyramid_summary.csv", "severity_by_age.csv",
  "clinical_progression_delays.csv", "severity_stratified_risk_factors.csv",
  "ifr_ihr_sensitivity.csv", "non_case_and_suspected_deaths_reconciliation.csv",
  "run_metadata.csv", "severity_benchmarks.csv",
  "data_capabilities.csv", "modeling_choices.csv", "modeling_assumptions.csv"
)
req_png <- c(
  "fig1_severity_methods_and_pyramid.png",
  "fig2_age_severity_curves.png",
  "fig3_clinical_delays_and_risk_factors.png"
)
csv_paths <- file.path(out_dir, "outputs", req_csv)
png_paths <- file.path(out_dir, "figures", req_png)
assump_md_path <- file.path(out_dir, "modeling_assumptions.md")
handoff_path   <- file.path(out_dir, "outputs", "severity_handoff.json")
assump_md_ok <- file.exists(assump_md_path) && file.info(assump_md_path)$size > 200
handoff_ok   <- file.exists(handoff_path) && file.info(handoff_path)$size > 50
miss_csv  <- req_csv[!file.exists(csv_paths) | file.info(csv_paths)$size <= 10]
miss_png  <- req_png[!file.exists(png_paths) | file.info(png_paths)$size <= 1000]
add_check("S1", "Required artifacts present",
          length(miss_csv) == 0L && length(miss_png) == 0L && assump_md_ok && handoff_ok,
          if (length(miss_csv) == 0L && length(miss_png) == 0L && assump_md_ok && handoff_ok) "11 CSVs + severity_handoff.json + modeling_assumptions.md + 3 PNGs present"
          else paste("Missing/empty:", paste(c(miss_csv, miss_png, if (!assump_md_ok) "modeling_assumptions.md", if (!handoff_ok) "severity_handoff.json"), collapse = ", ")))

# S2: Zero PII leakage
pii_cols <- c("case_name", "from", "to", "contact_name", "named_by", "id")
pii_hits <- character(0)
for (f in csv_paths[file.exists(csv_paths)]) {
  hdr <- tolower(names(fread(f, nrows = 0)))
  bad <- intersect(hdr, pii_cols)
  if (length(bad) > 0L) pii_hits <- c(pii_hits, paste0(basename(f), ":", paste(bad, collapse = "/")))
}
if (!is.null(report_path) && file.exists(report_path)) {
  txt <- paste(readLines(report_path, warn = FALSE), collapse = "\n")
  if (grepl("\\b(case_name|contact_name|named_by)\\b", txt)) pii_hits <- c(pii_hits, "report:pii_column_name")
}
if (!is.null(input_path) && exists("load_surveillance_data")) {
  pii_loaded <- load_surveillance_data(
    input_path = input_path, required_tables = c("linelist"), optional_tables = c("contacts"),
    n_max = 300L, verbose = FALSE
  )
  ll_s <- pii_loaded$tables$linelist
  ct_s <- pii_loaded$tables$contacts
  sample_names <- unique(na.omit(c(
    if ("case_name" %in% names(ll_s)) as.character(ll_s$case_name) else character(0),
    if (!is.null(ct_s) && "from" %in% names(ct_s)) as.character(ct_s$from) else character(0),
    if (!is.null(ct_s) && "to" %in% names(ct_s)) as.character(ct_s$to) else character(0)
  )))
  sample_names <- head(sample_names[nchar(sample_names) >= 5L], 200L)
  scan_files <- c(csv_paths[file.exists(csv_paths)],
                  if (file.exists(assump_md_path)) assump_md_path else character(0),
                  if (!is.null(report_path) && file.exists(report_path)) report_path else character(0))
  for (f in scan_files) {
    body <- paste(readLines(f, warn = FALSE), collapse = "\n")
    if (any(vapply(sample_names, function(x) grepl(x, body, fixed = TRUE), logical(1)))) {
      pii_hits <- c(pii_hits, paste0(basename(f), ":name_match"))
    }
  }
}
add_check("S2", "Zero PII leakage", length(pii_hits) == 0L,
          if (length(pii_hits) == 0L) "0 PII column/token hits" else paste(pii_hits, collapse = "; "))

# S3: Full severity pyramid & internal ordering
if (file.exists(csv_paths[1])) {
  pyr <- fread(csv_paths[1])
  prim <- pyr[is_primary == TRUE]
  get_p <- function(m) { r <- prim[metric == m]; if (nrow(r) >= 1L) r[1] else NULL }
  p_ifr <- get_p("IFR"); p_ihr <- get_p("IHR"); p_chr <- get_p("CHR")
  p_cfr <- get_p("CFR"); p_hfr <- get_p("HFR"); p_nh  <- get_p("Non-hosp CFR")
  core_present <- !is.null(p_ifr) && !is.null(p_cfr)
  hosp_present <- (!has_hosp_c) || (!is.null(p_ihr) && !is.null(p_chr) && !is.null(p_hfr) && !is.null(p_nh))
  all_present  <- core_present && hosp_present
  ci_rows <- if (has_hosp_c) prim else prim[metric %in% c("IFR", "CFR")]
  ci_ok <- all_present && all(ci_rows$lo95_pct <= ci_rows$estimate_pct & ci_rows$estimate_pct <= ci_rows$hi95_pct, na.rm = TRUE)
  ord_ok <- all_present &&
    p_ifr$estimate_pct <= p_cfr$estimate_pct &&
    (!has_hosp_c || (p_ihr$estimate_pct <= p_chr$estimate_pct && p_hfr$estimate_pct > p_cfr$estimate_pct && p_cfr$estimate_pct > p_nh$estimate_pct))
  add_check("S3", "Severity pyramid & internal ordering",
            all_present && ci_ok && ord_ok,
            if (core_present && has_hosp_c) sprintf("IFR=%.2f%% <= CFR=%.2f%% < HFR=%.2f%%; Non-hosp=%.2f%%; IHR=%.2f%% <= CHR=%.2f%%",
                                     p_ifr$estimate_pct, p_cfr$estimate_pct, p_hfr$estimate_pct,
                                     p_nh$estimate_pct, p_ihr$estimate_pct, p_chr$estimate_pct)
            else if (core_present) sprintf("IFR=%.2f%% <= CFR=%.2f%% (hospital column absent; CHR/HFR N/A)", p_ifr$estimate_pct, p_cfr$estimate_pct)
            else "Missing primary severity metrics")

  # S4: Naive bias & blanking audit
  naive_rows <- pyr[metric == "CFR" & grepl("BIASED NAIVE", method, ignore.case = TRUE)]
  meta_ok <- FALSE; meta_msg <- "run_metadata.csv missing"
  if (file.exists(csv_paths[7])) {
    meta <- fread(csv_paths[7])
    meta_ok <- all(c("p_blank_out_pct", "merged_rows") %in% names(meta)) &&
               is.finite(meta$p_blank_out_pct[1]) && meta$p_blank_out_pct[1] >= 0
    meta_msg <- sprintf("p_blank_out=%.2f%%, merged=%d", meta$p_blank_out_pct[1], meta$merged_rows[1])
  }
  s4_ok <- all_present && nrow(naive_rows) >= 2L && all(naive_rows$estimate_pct < p_cfr$estimate_pct) && meta_ok
  add_check("S4", "Naive bias & blanking audit", s4_ok,
            sprintf("naive=%s vs primary=%.2f%%; %s",
                    paste(sprintf("%.2f%%", naive_rows$estimate_pct), collapse = "/"),
                    if (all_present) p_cfr$estimate_pct else NA_real_, meta_msg))

  # S5: Cross-estimator convergence
  aj_ipw <- pyr[metric == "CFR" & grepl("Aalen-Johansen \\(IPW", method)]
  weib   <- pyr[metric == "CFR" & grepl("Weibull", method)]
  lnorm  <- pyr[metric == "CFR" & grepl("Lognormal", method)]
  gap_aj <- if (all_present && nrow(aj_ipw) >= 1L) abs(p_cfr$estimate_pct - aj_ipw$estimate_pct[1]) else Inf
  s5_ok  <- is.finite(gap_aj) && gap_aj <= 1.0 &&
            nrow(weib) >= 1L && is.finite(weib$estimate_pct[1]) &&
            nrow(lnorm) >= 1L && is.finite(lnorm$estimate_pct[1])
  add_check("S5", "Cross-estimator convergence", s5_ok,
            sprintf("|Gamma - AJ_IPW| = %.2f pp (<=1.0 pp); Weibull=%.2f%%, Lognormal=%.2f%%",
                    gap_aj,
                    if (nrow(weib) >= 1L) weib$estimate_pct[1] else NA_real_,
                    if (nrow(lnorm) >= 1L) lnorm$estimate_pct[1] else NA_real_))
} else {
  add_check("S3", "Severity pyramid & internal ordering", FALSE, "severity_pyramid_summary.csv missing")
  add_check("S4", "Naive bias & blanking audit", FALSE, "severity_pyramid_summary.csv missing")
  add_check("S5", "Cross-estimator convergence", FALSE, "severity_pyramid_summary.csv missing")
}

# S6: Clinical progression delays complete (capability-adaptive)
if (file.exists(csv_paths[3])) {
  dl <- fread(csv_paths[3])
  req_int <- if (has_adm_c) c("Onset -> Admission", "Onset -> Death", "Onset -> Recovery", "Admission -> Death", "Admission -> Recovery")
             else c("Onset -> Death", "Onset -> Recovery")
  have_int <- all(req_int %in% dl$interval)
  best_od <- dl[interval == "Onset -> Death" & best_aic == TRUE]
  best_or <- dl[interval == "Onset -> Recovery" & best_aic == TRUE]
  tail_ok <- nrow(best_od) >= 1L && nrow(best_or) >= 1L &&
             is.finite(best_od$mean_days[1]) && is.finite(best_or$mean_days[1]) &&
             best_od$mean_days[1] > best_or$mean_days[1]
  fin_ok  <- all(is.finite(dl$mean_days)) && nrow(dl) >= (3L * length(req_int))
  add_check("S6", "Clinical progression delays complete",
            have_int && tail_ok && fin_ok,
            sprintf("%d rows (%d intervals); Onset->Death=%.2fd > Onset->Recovery=%.2fd",
                    nrow(dl), length(req_int),
                    if (nrow(best_od) >= 1L) best_od$mean_days[1] else NA_real_,
                    if (nrow(best_or) >= 1L) best_or$mean_days[1] else NA_real_))
} else {
  add_check("S6", "Clinical progression delays complete", FALSE, "clinical_progression_delays.csv missing")
}

# S7: Age-specific & GAM convergence (capability-adaptive)
if (!has_age_c) {
  add_check("S7", "Age-specific & GAM convergence", TRUE, "N/A — age column absent in input data", skip = TRUE)
} else if (file.exists(csv_paths[2]) && file.exists(csv_paths[7])) {
  ag   <- fread(csv_paths[2])
  meta <- fread(csv_paths[7])
  std  <- ag[grepl("^Standard", age_scheme)]
  have_std  <- all(c("0-4", "5-14", "15-64", "65+") %in% std$age_group)
  have_fine <- sum(grepl("^Fine", ag$age_scheme)) >= 5L
  cfr_65  <- std[age_group == "65+", cfr_pct][1]
  cfr_15  <- std[age_group == "15-64", cfr_pct][1]
  cfr_04  <- std[age_group == "0-4", cfr_pct][1]
  u_shape <- is.finite(cfr_65) && is.finite(cfr_15) && is.finite(cfr_04) && (cfr_65 > cfr_15)
  gam_ok  <- isTRUE(as.logical(meta$gam_cfr_converged[1])) && (!has_hosp_c || isTRUE(as.logical(meta$gam_chr_converged[1])))
  add_check("S7", "Age-specific & GAM convergence",
            have_std && have_fine && u_shape && gam_ok,
            sprintf("CFR 0-4=%.2f%%, 15-64=%.2f%%, 65+=%.2f%%; GAMs converged=%s",
                    cfr_04, cfr_15, cfr_65, gam_ok))
} else {
  add_check("S7", "Age-specific & GAM convergence", FALSE, "severity_by_age.csv or run_metadata.csv missing")
}

# S8: Death reconciliation clean (capability-adaptive)
if (file.exists(csv_paths[6]) && file.exists(csv_paths[7])) {
  rec  <- fread(csv_paths[6])
  meta <- fread(csv_paths[7])
  hosp_sec <- rec[section == "Confirmed deaths by hospitalization status"]
  ct_sec   <- rec[section == "All deduplicated deaths by case_type"]
  exp_rows <- if (has_hosp_c) 2L else 1L
  n_rows_ok <- nrow(hosp_sec) == exp_rows
  sum_ok    <- n_rows_ok && sum(hosp_sec$deaths) == meta$deaths_confirmed[1]
  sep_ok    <- (!has_ct_c) || ("Confirmed case" %in% ct_sec$group)
  add_check("S8", "Death reconciliation clean",
            n_rows_ok && sum_ok && sep_ok,
            sprintf("hosp_section_rows=%d (exp %d), sum=%d (expected %d); case_type_ok=%s",
                    nrow(hosp_sec), exp_rows, sum(hosp_sec$deaths), meta$deaths_confirmed[1], sep_ok))
} else {
  add_check("S8", "Death reconciliation clean", FALSE, "reconciliation or metadata CSV missing")
}

# S9: IFR/IHR sensitivity grid & multivariable clinical risk factors (capability-adaptive; VE delegated to intervention-effectiveness)
if (file.exists(csv_paths[5]) && file.exists(csv_paths[4])) {
  sens <- fread(csv_paths[5])
  rf   <- fread(csv_paths[4])
  sens_ok <- nrow(sens) >= 10L && all(is.finite(sens$ifr_pct)) && (!has_hosp_c || all(is.finite(sens$ihr_pct)))
  rf_ok   <- (!has_age_c) || ("Age group" %in% rf$dimension)
  no_ve   <- !any(grepl("TND", rf$dimension, ignore.case = TRUE))
  add_check("S9", "IFR/IHR sensitivity & clinical risk factors",
            sens_ok && rf_ok && no_ve,
            sprintf("sensitivity_rows=%d; risk_factor_rows=%d; no_embedded_VE=%s",
                    nrow(sens), nrow(rf), no_ve))
} else {
  add_check("S9", "IFR/IHR sensitivity & clinical risk factors", FALSE, "sensitivity or risk_factors CSV missing")
}

# S10: Visual & report integrity
png_sizes <- ifelse(file.exists(png_paths), file.info(png_paths)$size, 0)
png_ok    <- all(png_sizes > 40000)
rep_ok    <- TRUE
rep_msg   <- "no --report passed"
if (!is.null(report_path)) {
  if (!file.exists(report_path)) {
    rep_ok <- FALSE; rep_msg <- "report file not found"
  } else {
    rtxt <- paste(readLines(report_path, warn = FALSE), collapse = "\n")
    has_ph <- grepl("\\{\\{[^}]+\\}\\}", rtxt)
    rep_ok <- !has_ph && nchar(rtxt) > 500
    rep_msg <- if (rep_ok) sprintf("report clean (%d chars)", nchar(rtxt)) else "unresolved {{...}} placeholders or too short"
  }
}
add_check("S10", "Visual & report integrity", png_ok && rep_ok,
          sprintf("min_png=%.0f KB (>40 KB); %s", min(png_sizes) / 1024, rep_msg))

# S11: Naive-vs-Calibrated bias audit complete (capability-adaptive)
if (file.exists(csv_paths[8])) {
  sb <- fread(csv_paths[8])
  get_b <- function(pat) { r <- sb[grepl(pat, benchmark, fixed = TRUE)]; if (nrow(r) >= 1L) r[1] else NULL }
  b_cfr1 <- get_b("CFR vs Naive All-Confirmed")
  b_cfr2 <- get_b("CFR vs Naive Resolved-Only")
  b_chr  <- get_b("CHR vs Naive date_admission")
  b_hfr  <- get_b("HFR vs Naive All-Admitted")
  b_del  <- get_b("Onset->Death Delay vs Naive")
  b_ded  <- get_b("Staged 7-Key Dedup")
  core_b <- !any(vapply(list(b_cfr1, b_cfr2, b_del, b_ded), is.null, logical(1)))
  hosp_b <- (!has_hosp_c || !is.null(b_hfr)) && (!(has_hosp_c && has_adm_c) || !is.null(b_chr))
  dir_ok <- core_b && hosp_b &&
    b_cfr1$calibrated_est > b_cfr1$naive_baseline &&
    b_cfr2$calibrated_est > b_cfr2$naive_baseline &&
    b_del$calibrated_est  > b_del$naive_baseline  &&
    b_ded$calibrated_est  <= b_ded$naive_baseline &&
    (!has_hosp_c || b_hfr$calibrated_est > b_hfr$naive_baseline) &&
    (!(has_hosp_c && has_adm_c) || b_chr$calibrated_est > b_chr$naive_baseline)
  add_check("S11", "Naive-vs-calibrated bias audit", core_b && hosp_b && dir_ok,
            if (core_b) sprintf("CFR %.2f vs %.2f/%.2f%%; Delay %.2f vs %.2fd%s",
                                b_cfr1$calibrated_est, b_cfr1$naive_baseline, b_cfr2$naive_baseline,
                                b_del$calibrated_est, b_del$naive_baseline,
                                if (has_hosp_c && !is.null(b_hfr)) sprintf("; HFR %.2f vs %.2f%%", b_hfr$calibrated_est, b_hfr$naive_baseline) else "")
            else "Missing benchmark rows in severity_benchmarks.csv")
} else {
  add_check("S11", "Naive-vs-calibrated bias audit", FALSE, "severity_benchmarks.csv missing")
}

# S12: Non-linear age GAM beats naive linear-age GLM (capability-adaptive)
if (!has_age_c) {
  add_check("S12", "Non-linear age GAM beats linear GLM", TRUE, "N/A — age column absent in input data", skip = TRUE)
} else if (file.exists(csv_paths[7])) {
  meta <- fread(csv_paths[7])
  gam_ok <- is.finite(meta$delta_aic_cfr_gam_vs_linear[1]) && meta$delta_aic_cfr_gam_vs_linear[1] < -2 &&
    (!has_hosp_c || (is.finite(meta$delta_aic_chr_gam_vs_linear[1]) && meta$delta_aic_chr_gam_vs_linear[1] < -10))
  add_check("S12", "Non-linear age GAM beats linear GLM", gam_ok,
            sprintf("dAIC_CHR=%s, dAIC_CFR=%s",
                    meta$delta_aic_chr_gam_vs_linear[1], meta$delta_aic_cfr_gam_vs_linear[1]))
} else {
  add_check("S12", "Non-linear age GAM beats linear GLM", FALSE, "run_metadata.csv missing")
}

# Summary printout
cat(sprintf("\n=== SEVERITY-ESTIMATION VERIFICATION (%d CRITERIA) ===\n", length(checks)))
n_pass <- 0L; n_skip <- 0L; n_fail <- 0L
for (ck in checks) {
  if (ck$status == "PASS") n_pass <- n_pass + 1L
  else if (ck$status == "SKIP") n_skip <- n_skip + 1L
  else n_fail <- n_fail + 1L
  cat(sprintf("[%-4s] %-3s %-38s | %s\n", ck$status, ck$id, ck$name, ck$detail))
}
cat(sprintf("TOTAL: %d PASS, %d SKIP [N/A], %d FAIL (of %d)\n", n_pass, n_skip, n_fail, length(checks)))
quit(status = if (n_fail == 0L) 0L else 1L)
