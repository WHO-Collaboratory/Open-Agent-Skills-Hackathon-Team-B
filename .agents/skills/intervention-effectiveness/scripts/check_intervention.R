#!/usr/bin/env Rscript
# ==============================================================================
# Automated 10-Criterion Verification Gate for Skill: intervention-effectiveness
# Base R only (zero external packages). Maps 1-to-1 to I1-I10 in SKILL.md.
# Exits 0 iff 0 FAIL (SKIP [N/A] for inactive tracks is non-failing).
# ==============================================================================

args <- commandArgs(trailingOnly = TRUE)
get_arg <- function(flag, default = NULL) {
  idx <- match(flag, args)
  if (!is.na(idx) && idx < length(args)) args[idx + 1L] else default
}

out_dir <- get_arg("--output-dir", "outputs/intervention_effectiveness")
track   <- tolower(get_arg("--track", "auto")) # auto | vaccine | npi | both

checks <- list()
add_check <- function(id, name, ok, detail, skip = FALSE) {
  checks[[length(checks) + 1L]] <<- data.frame(
    id = id, criterion = name,
    status = if (isTRUE(skip)) "SKIP" else if (isTRUE(ok)) "PASS" else "FAIL",
    detail = detail, stringsAsFactors = FALSE
  )
}

sub_out <- if (dir.exists(file.path(out_dir, "outputs"))) file.path(out_dir, "outputs") else out_dir
read_txt <- function(p) if (file.exists(p)) paste(readLines(p, warn = FALSE), collapse = "\n") else ""

# Detect active tracks if auto
ve_csv_p  <- if (file.exists(file.path(sub_out, "ve_estimates.csv"))) file.path(sub_out, "ve_estimates.csv") else file.path(out_dir, "ve_estimates.csv")
npi_csv_p <- if (file.exists(file.path(sub_out, "npi_effects.csv"))) file.path(sub_out, "npi_effects.csv") else file.path(out_dir, "npi_effects.csv")
if (track == "auto") {
  has_v <- file.exists(ve_csv_p)
  has_n <- file.exists(npi_csv_p)
  track <- if (has_v && has_n) "both" else if (has_n) "npi" else "vaccine"
}
run_v <- track %in% c("vaccine", "both")
run_n <- track %in% c("npi", "both")

# I1: Required governance & handoff artifacts present
req_files <- c(
  file.path(out_dir, "method_selection.md"),
  file.path(out_dir, "decision_log.md"),
  file.path(out_dir, "uncertainty.md"),
  file.path(out_dir, "questions_for_review.md"),
  file.path(out_dir, "summary_for_decision_makers.md"),
  file.path(out_dir, "modeling_assumptions.md"),
  file.path(sub_out, "modeling_assumptions.csv"),
  file.path(sub_out, "data_capabilities.csv"),
  file.path(sub_out, "modeling_choices.csv"),
  file.path(sub_out, "intervention_handoff.json")
)
miss_f <- basename(req_files[!file.exists(req_files) | file.info(req_files)$size <= 10])
add_check("I1", "Governance & handoff artifacts present", length(miss_f) == 0L,
          if (length(miss_f) == 0L) "All 10 governance, assumptions & handoff files present" else paste("Missing/empty:", paste(miss_f, collapse = ", ")))

# I2: Zero PII leakage
pii_cols <- c("case_name", "contact_name", "named_by", "from", "to", "id", "patient_name", "full_name")
csvs <- unique(c(list.files(out_dir, pattern = "\\.csv$", full.names = TRUE),
                 list.files(sub_out, pattern = "\\.csv$", full.names = TRUE)))
pii_hits <- character(0)
for (f in csvs) {
  hdr <- tolower(trimws(gsub('^"|"$', "", strsplit(readLines(f, n = 1L, warn = FALSE), ",")[[1]])))
  bad <- intersect(hdr, pii_cols)
  if (length(bad) > 0L) pii_hits <- c(pii_hits, paste0(basename(f), ":", paste(bad, collapse = "/")))
}
mds <- list.files(out_dir, pattern = "\\.md$", full.names = TRUE)
for (f in mds) {
  if (grepl("\\b(case_name|contact_name|named_by|patient_name)\\b", read_txt(f))) {
    pii_hits <- c(pii_hits, paste0(basename(f), ":pii_col"))
  }
}
add_check("I2", "Zero PII leakage", length(pii_hits) == 0L,
          if (length(pii_hits) == 0L) sprintf("Scanned %d CSVs & %d MDs: 0 PII hits", length(csvs), length(mds)) else paste(pii_hits, collapse = "; "))

# I3: Unified 12-column modeling_assumptions.csv
assump_p <- file.path(sub_out, "modeling_assumptions.csv")
req_acols <- c("assumption_id", "domain", "origin", "assumption", "value_or_spec", "basis",
               "alternatives_considered", "handling", "sensitivity_or_check", "impact_if_violated", "reviewer_check", "status")
if (file.exists(assump_p)) {
  af <- read.csv(assump_p, stringsAsFactors = FALSE)
  ok_a <- nrow(af) >= 6L && all(req_acols %in% names(af))
  add_check("I3", "12-column assumptions register", ok_a,
            sprintf("rows=%d (>=6), 12_cols=%s", nrow(af), all(req_acols %in% names(af))))
} else {
  add_check("I3", "12-column assumptions register", FALSE, "outputs/modeling_assumptions.csv missing")
}

# I4: Track A VE estimates & days 0-6 negative-control bias check
if (!run_v) {
  add_check("I4", "Track A VE & days 0-6 negative control", TRUE, "N/A — Track B (NPI) only", skip = TRUE)
} else if (file.exists(ve_csv_p)) {
  ve <- read.csv(ve_csv_p, stringsAsFactors = FALSE)
  has_ci <- all(c("ve", "lo95", "hi95") %in% tolower(names(ve))) ||
            all(c("ve_pct", "lo95_pct", "hi95_pct") %in% tolower(names(ve)))
  ms_txt <- paste(read_txt(file.path(out_dir, "method_selection.md")),
                  read_txt(file.path(out_dir, "uncertainty.md")),
                  read_txt(file.path(out_dir, "decision_log.md")))
  has_nc <- grepl("0.?6|negative[- ]control|days 0", ms_txt, ignore.case = TRUE)
  add_check("I4", "Track A VE & days 0-6 negative control", nrow(ve) >= 1L && has_ci && has_nc,
            sprintf("rows=%d, ci_cols=%s, days_0_6_check=%s", nrow(ve), has_ci, has_nc))
} else {
  add_check("I4", "Track A VE & days 0-6 negative control", FALSE, "ve_estimates.csv missing")
}

# I5: Track A M1b vs M5 distinction & Mantel-Haenszel cross-check
if (!run_v) {
  add_check("I5", "Track A Hosp TND (M1b) vs M5 & MH check", TRUE, "N/A — Track B (NPI) only", skip = TRUE)
} else {
  all_md <- paste(vapply(mds, read_txt, character(1)), collapse = "\n")
  has_mh <- grepl("Mantel[- ]Haenszel|\\bMH\\b", all_md, ignore.case = TRUE)
  has_m5 <- grepl("given illness|M1b|hospitalized TND|conditional severity", all_md, ignore.case = TRUE)
  add_check("I5", "Track A Hosp TND (M1b) vs M5 & MH check", has_mh || has_m5,
            sprintf("MH_documented=%s, M1b_vs_M5_distinction=%s", has_mh, has_m5))
}

# I6: Track B NPI pre-trend, co-intervention confounding & Rt uncertainty propagation
if (!run_n) {
  add_check("I6", "Track B NPI confounding & Rt draws", TRUE, "N/A — Track A (Vaccination) only", skip = TRUE)
} else {
  all_md <- paste(vapply(mds, read_txt, character(1)), collapse = "\n")
  ok_npi <- file.exists(npi_csv_p) &&
    grepl("pre[- ]trend|concurrent|co[- ]intervention|ascertainment", all_md, ignore.case = TRUE) &&
    grepl("rt_draws|rt-estimation|posterior draw", all_md, ignore.case = TRUE)
  add_check("I6", "Track B NPI confounding & Rt draws", ok_npi,
            sprintf("npi_effects.csv=%s, confounding_and_draws_documented=%s", file.exists(npi_csv_p), ok_npi))
}

# I7: Single-source Rt compliance (no inline Cori/EpiNow2 recomputation)
dec_txt <- paste(read_txt(file.path(out_dir, "decision_log.md")), read_txt(file.path(out_dir, "method_selection.md")))
rt_deleg <- grepl("rt-estimation|rt_posterior|rt_draws|not run|ineligible", dec_txt, ignore.case = TRUE)
add_check("I7", "Single-source Rt delegation compliance", rt_deleg,
          if (rt_deleg) "Upstream rt-estimation handoff or non-eligibility documented" else "Missing reference to upstream rt-estimation handoff")

# I8: intervention_handoff.json valid
hj_p <- file.path(sub_out, "intervention_handoff.json")
hj_txt <- read_txt(hj_p)
hj_ok <- nchar(hj_txt) > 30L && grepl('"skill"\\s*:\\s*"intervention-effectiveness"', hj_txt) &&
  grepl('"primary_estimate"', hj_txt)
add_check("I8", "intervention_handoff.json valid", hj_ok,
          if (hj_ok) "Valid handoff JSON ready for forecasting (--ve-file)" else "Missing or malformed outputs/intervention_handoff.json")

# I9: Decision-maker summary clean & separates protection from transmission
sum_txt <- read_txt(file.path(out_dir, "summary_for_decision_makers.md"))
no_ph <- !grepl("\\{\\{[^}]+\\}\\}|\\b(TODO|TBD)\\b", sum_txt)
sep_ok <- nchar(sum_txt) > 200L && grepl("transmission", sum_txt, ignore.case = TRUE)
add_check("I9", "Decision-maker summary clean & honest", no_ph && sep_ok,
          sprintf("chars=%d, no_placeholders=%s, separates_transmission=%s", nchar(sum_txt), no_ph, sep_ok))

# I10: Zero invented serosurvey Se/Sp defaults
all_md <- paste(vapply(mds, read_txt, character(1)), collapse = "\n")
no_fake_se <- !grepl("assumed Se\\s*=\\s*0\\.873|invented Se", all_md, ignore.case = TRUE)
add_check("I10", "Serosurvey Se/Sp provenance", no_fake_se,
          if (no_fake_se) "No invented assay Se/Sp defaults detected" else "Potential unverified Se/Sp default detected")

res <- do.call(rbind, checks)
write.csv(res, file.path(out_dir, "verification_summary.csv"), row.names = FALSE)
cat(sprintf("\n=== INTERVENTION-EFFECTIVENESS VERIFICATION (%d CRITERIA, track=%s) ===\n", nrow(res), track))
for (i in seq_len(nrow(res))) {
  cat(sprintf("[%-4s] %-3s %-40s | %s\n", res$status[i], res$id[i], res$criterion[i], res$detail[i]))
}
n_fail <- sum(res$status == "FAIL")
cat(sprintf("TOTAL: %d PASS, %d SKIP [N/A], %d FAIL (of %d)\n",
            sum(res$status == "PASS"), sum(res$status == "SKIP"), n_fail, nrow(res)))
quit(status = if (n_fail == 0L) 0L else 1L)
