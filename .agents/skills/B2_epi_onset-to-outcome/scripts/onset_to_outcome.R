#!/usr/bin/env Rscript
# onset_to_outcome.R (v02) -- descriptive statistics of the delay from symptom onset to outcome
# (death, recovery) from a case line list: pending cases right-censored, death and recovery as
# competing risks (Aalen-Johansen), bootstrap CIs, right-truncation-adjusted fits, a fixed
# deduplication procedure, data checks that look for systematic recording problems (by place,
# facility and source; heaped outcome dates; day/month swaps; cross-id duplicates), sanity
# bounds, and sensitivity analyses for every exclusion and every flagged problem.
#
# Packages: readxl, dplyr, ggplot2, survival, jsonlite (all required).
# Usage: Rscript onset_to_outcome.R --input=FILE.xlsx --sheet=linelist --censor-date=YYYY-MM-DD \
#            --outdir=DIR [--start-date=YYYY-MM-DD] [--col-...=...] [options]      (--help for all)
#
# Robustness: every check and every analysis section runs inside run_section(); a failure is
# logged (checks_summary.csv, console) and the run continues. The data-quality outputs and
# results.json are written as soon as the checks are done, and again at the end.

suppressPackageStartupMessages({
  library(readxl); library(dplyr); library(ggplot2); library(survival); library(jsonlite)
})

# ============================================================================= arguments
defaults <- list(
  input = NA, sheet = "linelist", outdir = "outputs/20_descriptive/B2_epi_onset-to-outcome",
  `censor-date` = NA,            # last calendar day fully covered by the extract
  `start-date` = NA,             # earliest plausible onset; earlier case onsets are excluded (sensitivity)
  `col-id` = "id", `col-name` = "case_name", `col-case-type` = "case_type",
  `col-sex` = "sex", `col-age` = "age", `col-place` = "ward",
  `col-zone` = "health_zone",    # larger geographic unit (district, zone); optional
  `col-facility` = "hospital",   # reporting / admitting facility; optional
  `col-source` = "source",       # reporting stream (e.g. community, hospital, death notification); optional
  `col-onset` = "date_onset", `col-reporting` = "date_reporting",
  `col-admission` = "date_admission", `col-outcome` = "outcome",
  `col-date-outcome` = "date_outcome",
  `died-values` = "died,dead,death,deceased,fatal",
  `recovered-values` = "recovered,recovery,cured,alive,survived,discharged alive",
  `confirmed-values` = "confirmed case,confirmed",
  `suspected-values` = "suspected case,suspected,probable case,probable",
  `notcase-values` = "not a case,non-case,noncase,discarded,ruled out,negative",
  `official-counts` = "",        # e.g. records=51673,confirmed=8642,suspected=1928,not_a_case=41103,deaths_confirmed_suspected=122
  `max-delay` = "90",            # onset->outcome longer than this (days) is implausible
  `followup-days` = NA,          # complete-follow-up cohort window; default from clean events, 28-60 d
  `min-n` = "10",                # suppress quantiles with fewer events than this
  `tau-min-risk` = "25",         # tau = last day with at least this many still at risk
  boot = "200", seed = "20260429",
  `age-breaks` = "0,5,15,45,65,Inf",
  horizons = "7,14,21,28,42,56"
)
args <- commandArgs(trailingOnly = TRUE)
if (any(args %in% c("-h", "--help"))) {
  cat("Options (defaults):\n"); for (k in names(defaults)) cat(sprintf("  --%s=%s\n", k, defaults[[k]])); quit(save = "no")
}
opt <- defaults
for (a in args) {
  m <- regmatches(a, regexec("^--([^=]+)=(.*)$", a))[[1]]
  if (length(m) != 3) stop("Cannot parse argument: ", a, " (use --key=value)")
  if (!m[2] %in% names(defaults)) stop("Unknown option --", m[2], ". Run with --help.")
  opt[[m[2]]] <- m[3]
}
if (is.na(opt$input)) stop("--input is required")
if (is.na(opt$`censor-date`)) stop("--censor-date is required (last day covered by the extract, YYYY-MM-DD)")
censor_date <- as.Date(opt$`censor-date`)
if (is.na(censor_date)) stop("--censor-date must be YYYY-MM-DD")
start_date <- if (is.na(opt$`start-date`) || opt$`start-date` == "") as.Date(NA) else as.Date(opt$`start-date`)
max_delay <- as.numeric(opt$`max-delay`); min_n <- as.integer(opt$`min-n`); tau_risk <- as.integer(opt$`tau-min-risk`)
B <- as.integer(opt$boot); set.seed(as.integer(opt$seed))
horizons <- as.numeric(strsplit(opt$horizons, ",")[[1]])
age_breaks <- as.numeric(strsplit(opt$`age-breaks`, ",")[[1]])
splitv <- function(x) tolower(trimws(strsplit(x, ",")[[1]]))
outdir <- opt$outdir
dir.create(file.path(outdir, "figures"), recursive = TRUE, showWarnings = FALSE)
wcsv <- function(x, f) write.csv(x, file.path(outdir, f), row.names = FALSE, na = "")
log_lines <- character()
say <- function(...) { s <- paste0(...); log_lines <<- c(log_lines, s); cat(s, "\n") }

# provenance: exact command, R version
full_args <- commandArgs(trailingOnly = FALSE)
script_path <- sub("^--file=", "", grep("^--file=", full_args, value = TRUE)[1])
shq <- function(x) ifelse(grepl("^[A-Za-z0-9_./=:,+-]+$", x), x, paste0("'", gsub("'", "'\\\\''", x), "'"))
cmd_line <- paste(c("Rscript", shq(script_path), shq(args)), collapse = " ")
# relative paths only: run it from the project root (no absolute cd, so the project can be moved)
writeLines(c("#!/bin/sh", paste0("# ", R.version.string, "; run ", format(Sys.time(), "%Y-%m-%d %H:%M"), "; run from the project root"),
             cmd_line), file.path(outdir, "run_command.sh"))

# ---- sections, checks and STOP list
section_status <- data.frame(section = character(), status = character(), message = character())
skip <- function(msg) stop(structure(class = c("skip", "error", "condition"), list(message = msg, call = NULL)))
run_section <- function(name, expr) {
  ok <- tryCatch({ expr; TRUE }, skip = function(e) {
    section_status[nrow(section_status) + 1, ] <<- c(name, "skipped", conditionMessage(e)); NA }, error = function(e) {
    msg <- conditionMessage(e); say("SECTION FAILED: ", name, ": ", msg)
    section_status[nrow(section_status) + 1, ] <<- c(name, "FAILED", msg); FALSE })
  if (isTRUE(ok)) section_status[nrow(section_status) + 1, ] <<- c(name, "ok", "")
  invisible(ok)
}
checks <- data.frame(check = character(), status = character(), n_flagged = integer(), detail = character(), file = character())
add_check <- function(check, status, n_flagged = NA, detail = "", file = "") {
  checks[nrow(checks) + 1, ] <<- list(check, status, as.integer(n_flagged), detail, file)
  if (status %in% c("FLAG", "STOP")) say(status, ": ", check, ": ", detail)
}

# ============================================================================= read
ext <- tolower(tools::file_ext(opt$input))
raw <- if (ext %in% c("xlsx", "xls")) {
  read_excel(opt$input, sheet = opt$sheet, guess_max = 1e6)
} else if (ext == "csv") {
  read.csv(opt$input, stringsAsFactors = FALSE, check.names = FALSE, na.strings = c("", "NA"))
} else stop("Unsupported input type: ", ext)
raw <- as.data.frame(raw, stringsAsFactors = FALSE)
say("Read ", nrow(raw), " rows x ", ncol(raw), " columns from ", opt$input, if (ext != "csv") paste0(" (sheet ", opt$sheet, ")") else "")

colmap <- c(id = opt$`col-id`, name = opt$`col-name`, case_type = opt$`col-case-type`,
            sex = opt$`col-sex`, age = opt$`col-age`, place = opt$`col-place`, zone = opt$`col-zone`,
            facility = opt$`col-facility`, source = opt$`col-source`,
            onset = opt$`col-onset`, reporting = opt$`col-reporting`,
            admission = opt$`col-admission`, outcome = opt$`col-outcome`, date_outcome = opt$`col-date-outcome`)
required <- c("case_type", "onset", "outcome", "date_outcome")
missing_req <- required[!colmap[required] %in% names(raw)]
if (length(missing_req)) stop("Required columns not found: ",
  paste0(missing_req, " (expected '", colmap[missing_req], "')", collapse = ", "),
  ". Map them with --col-...=. Columns present: ", paste(names(raw), collapse = ", "))
present <- names(colmap)[colmap %in% names(raw)]
absent <- setdiff(names(colmap), present)
if (length(absent)) say("Optional columns not found (features skipped): ", paste0(absent, " ('", colmap[absent], "')", collapse = ", "))
has <- function(k) k %in% present

# ============================================================================= parse dates
n_unparsed <- list(); date_format_notes <- list(); unparsed_rows <- list()
parse_date <- function(x, nm) {
  if (inherits(x, "Date")) return(x)
  if (inherits(x, "POSIXt")) return(as.Date(format(x, "%Y-%m-%d")))
  if (is.numeric(x)) return(as.Date(x, origin = "1899-12-30"))   # Excel serial dates
  x <- trimws(as.character(x)); x[x %in% c("", "NA", "na", "N/A", "NULL", "-")] <- NA
  out <- as.Date(rep(NA_real_, length(x)), origin = "1970-01-01")
  num <- !is.na(x) & grepl("^[0-9]{5}(\\.[0-9]+)?$", x)
  out[num] <- as.Date(as.numeric(x[num]), origin = "1899-12-30")
  iso <- !is.na(x) & grepl("^[0-9]{4}[-/.][0-9]{1,2}[-/.][0-9]{1,2}", x)
  out[iso] <- as.Date(gsub("[/.]", "-", substr(x[iso], 1, 10)), format = "%Y-%m-%d")
  dmy <- !is.na(x) & grepl("^[0-9]{1,2}[-/.][0-9]{1,2}[-/.][0-9]{4}$", x)
  if (any(dmy)) {
    p <- do.call(rbind, strsplit(x[dmy], "[-/.]")); a <- as.integer(p[, 1]); b <- as.integer(p[, 2])
    mdy <- any(b > 12) && !any(a > 12)
    if (!any(a > 12) && !any(b > 12)) date_format_notes[[nm]] <<- "day/month order ambiguous; assumed DD/MM/YYYY"
    if (any(a > 12) && any(b > 12)) date_format_notes[[nm]] <<- "MIXED day/month order (some first fields > 12, some second fields > 12); read as DD/MM/YYYY, others unparseable"
    if (mdy) date_format_notes[[nm]] <<- "slash dates read as MM/DD/YYYY (second field > 12)"
    out[dmy] <- suppressWarnings(as.Date(sprintf("%s-%02d-%02d", p[, 3], if (mdy) a else b, if (mdy) b else a), optional = TRUE))
  }
  txt <- is.na(out) & !is.na(x) & !num & !iso & !dmy
  for (f in c("%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%b %d %Y", "%B %d, %Y")) {
    todo <- txt & is.na(out); if (!any(todo)) break
    out[todo] <- as.Date(x[todo], format = f)
  }
  bad <- sum(is.na(out) & !is.na(x))
  if (bad > 0) { n_unparsed[[nm]] <<- bad; unparsed_rows[[nm]] <<- which(is.na(out) & !is.na(x)) }
  out
}
getcol <- function(k) if (has(k)) raw[[colmap[[k]]]] else rep(NA, nrow(raw))
cleanchr <- function(x) { x <- trimws(as.character(x)); x[x %in% c("", "NA")] <- NA; x }
d <- data.frame(row = seq_len(nrow(raw)))
d$id <- cleanchr(getcol("id"))
d$name <- tolower(cleanchr(getcol("name")))
d$case_type_raw <- cleanchr(getcol("case_type"))
d$sex <- tolower(cleanchr(getcol("sex")))
d$age <- suppressWarnings(as.numeric(getcol("age")))
for (k in c("place", "zone", "facility", "source")) d[[k]] <- cleanchr(getcol(k))
for (k in c("onset", "reporting", "admission", "date_outcome")) d[[k]] <- parse_date(getcol(k), k)
d$outcome_raw <- cleanchr(getcol("outcome"))
extra <- setdiff(names(raw), colmap)
for (e in extra) d[[paste0("x_", e)]] <- if (inherits(raw[[e]], c("POSIXt", "Date"))) as.character(as.Date(raw[[e]])) else raw[[e]]
for (k in names(date_format_notes)) say("NOTE: ", colmap[[k]], ": ", date_format_notes[[k]], ".")
for (k in names(n_unparsed)) say("WARNING: ", n_unparsed[[k]], " non-blank values in ", colmap[[k]], " could not be parsed as dates (set to missing).")

issues <- list()
add_issue <- function(rows, issue, action, severity = "warning") {
  if (length(rows)) issues[[length(issues) + 1]] <<- data.frame(row = rows, issue = issue, action = action, severity = severity)
}
for (k in names(unparsed_rows)) add_issue(unparsed_rows[[k]], paste0("unparseable date in ", colmap[[k]]), "date set to missing", "error")

# ============================================================================= deduplication
# Fixed procedure:
#  1. Remove exact duplicate rows (all columns identical).
#  2. Rows sharing a non-missing id are one record: compatible rows merged; conflicting fields set
#     to missing and the record flagged (sensitivity: removed).
#  3. Rows with a missing id join a unique compatible match (same name+place and agreeing on >= 2
#     of sex, age, onset, reporting; or, without a name, same place, onset, sex, age, reporting).
#     Several compatible matches -> kept separate, flagged ambiguous.
#  4. Cross-id duplicates (a person registered again by another stream under a new id, often with
#     a different onset): same normalised name, sex, age, place AND same outcome date or same
#     admission date. Merged in the primary analysis: the copy with the EARLIEST onset is kept
#     (community onset), missing outcome/outcome date/admission filled from the other copy.
#     Sensitivity: both copies kept as given.
#  5. Same normalised name, sex, age and place with different ids but no shared outcome or
#     admission date: listed as possible duplicates for review (sensitivity: removed).
cmp_cols <- setdiff(names(d), "row")
n0 <- nrow(d)
key_all <- do.call(paste, c(lapply(d[cmp_cols], as.character), sep = "\r"))
exact <- duplicated(key_all)
if (!any(c("id", "name") %in% present)) {
  add_issue(d$row[exact], "identical row but no id/name column to confirm it is a duplicate", "kept; review", "warning")
  say("Deduplication: no id or name column; ", sum(exact), " identical rows reported but NOT removed.")
  exact[] <- FALSE
} else {
  add_issue(d$row[exact], "exact duplicate row", "removed", "info")
  say("Deduplication: ", sum(exact), " exact duplicate rows removed.")
}
n_exact <- sum(exact)
d <- d[!exact, ]
d$grp <- ifelse(is.na(d$id), paste0("row", d$row), paste0("id", d$id))
merge_group <- function(g) {
  conf <- character(); out <- g[1, , drop = FALSE]
  for (cc in setdiff(cmp_cols, "id")) {
    v <- g[[cc]]; u <- unique(v[!is.na(v)])
    if (length(u) == 1) out[[cc]] <- u else if (length(u) > 1) { out[[cc]] <- v[NA_integer_][1]; conf <- c(conf, cc) }
  }
  out$dup_rows <- paste(g$row, collapse = ";"); out$dup_conflict <- paste(conf, collapse = ";")
  out
}
compatible <- function(a, b) {
  for (cc in setdiff(cmp_cols, "id")) {
    x <- a[[cc]]; y <- b[[cc]]
    if (!is.na(x) && !is.na(y) && !identical(as.character(x), as.character(y))) return(FALSE)
  }
  TRUE
}
cand <- which(is.na(d$id)); n_ambig <- 0; n_nameless_merged <- 0
if (length(cand)) {
  blk_n <- ifelse(is.na(d$name), NA, paste(d$name, d$place))
  blk_o <- ifelse(is.na(d$onset), NA, paste(d$place, d$onset))
  idx_n <- split(seq_len(nrow(d)), blk_n); idx_o <- split(seq_len(nrow(d)), blk_o)
  eqv <- function(a, b) !is.na(a) && !is.na(b) && isTRUE(as.character(a) == as.character(b))
  for (i in cand) {
    named <- !is.na(d$name[i])
    if (!named && is.na(blk_o[i])) next
    js <- setdiff(if (named) idx_n[[blk_n[i]]] else idx_o[[blk_o[i]]], i)
    if (!length(js)) next
    ok <- js[vapply(js, function(j) {
      agree <- c(eqv(d$sex[i], d$sex[j]), eqv(d$age[i], d$age[j]), eqv(d$onset[i], d$onset[j]), eqv(d$reporting[i], d$reporting[j]))
      (if (named) sum(agree) >= 2 else all(agree)) && compatible(d[i, ], d[j, ])
    }, logical(1))]
    gs <- unique(d$grp[ok])
    if (length(gs) == 1) { d$grp[i] <- gs; if (!named) n_nameless_merged <- n_nameless_merged + 1 }
    else if (length(gs) > 1) { n_ambig <- n_ambig + 1; add_issue(d$row[i], "id missing; several compatible possible duplicates", "kept separate; review", "warning") }
  }
}
gsize <- table(d$grp); multi <- names(gsize)[gsize > 1]
single <- d[!d$grp %in% multi, ]; single$dup_rows <- as.character(single$row); single$dup_conflict <- ""
merged <- if (length(multi)) do.call(rbind, lapply(split(d[d$grp %in% multi, ], d$grp[d$grp %in% multi]), merge_group)) else NULL
dd <- rbind(single, merged); dd <- dd[order(dd$row), ]
n_merged_rows <- sum(gsize[multi]) - length(multi)
conf_recs <- dd[dd$dup_conflict != "", ]
for (k in seq_len(nrow(conf_recs))) add_issue(as.integer(strsplit(conf_recs$dup_rows[k], ";")[[1]]),
  paste0("duplicate record with conflicting values in: ", conf_recs$dup_conflict[k]), "merged; conflicting fields set to missing; record flagged", "error")
say("Deduplication: ", n_merged_rows, " further rows merged into ", length(multi), " records (same id, or id missing and compatible match); ",
    nrow(conf_recs), " merged records had conflicting values; ", n_ambig, " ambiguous id-less rows kept separate; ", n_nameless_merged, " merged rows had neither id nor name.")
d <- dd; rm(dd, single, merged)
d$dup_conflict_flag <- d$dup_conflict != ""
d$outcome_raw0 <- d$outcome_raw; d$date_outcome0 <- d$date_outcome   # as-given values (before cross-id fill)

wcsv(d[d$dup_rows != as.character(d$row), c("id", "dup_rows", "dup_conflict")], "dedup_log.csv")

# ============================================================================= categories
ct <- tolower(d$case_type_raw)
d$case_class <- ifelse(ct %in% splitv(opt$`confirmed-values`), "confirmed",
                ifelse(ct %in% splitv(opt$`suspected-values`), "suspected",
                ifelse(ct %in% splitv(opt$`notcase-values`), "not_a_case", NA)))
add_issue(d$row[!is.na(ct) & is.na(d$case_class)], "unrecognised case classification", "excluded from all case populations", "error")
add_issue(d$row[is.na(ct)], "case classification missing", "excluded from all case populations", "error")
recode_outcome <- function(x) { o <- tolower(x); ifelse(o %in% splitv(opt$`died-values`), "died", ifelse(o %in% splitv(opt$`recovered-values`), "recovered", NA)) }
d$outcome <- recode_outcome(d$outcome_raw); d$outcome0 <- recode_outcome(d$outcome_raw0)
unk_oc <- !is.na(d$outcome_raw) & is.na(d$outcome)
add_issue(d$row[unk_oc], "unrecognised outcome value", "treated as outcome unknown", "error")
bad_age <- !is.na(d$age) & (d$age < 0 | d$age > 120)
add_issue(d$row[bad_age], "impossible age (<0 or >120)", "age set to missing", "error"); d$age[bad_age] <- NA
tabstr <- function(x) { t <- table(x, useNA = "ifany"); paste(names(t), t, sep = "=", collapse = ", ") }
say("Values: case classification ", tabstr(d$case_type_raw), "; outcome ", tabstr(d$outcome_raw), "; ",
    sum(!is.na(ct) & is.na(d$case_class)), " unrecognised classifications, ", sum(unk_oc), " unrecognised outcomes, ", sum(bad_age), " impossible ages.")
is_case <- d$case_class %in% c("confirmed", "suspected")

# ============================================================================= date validity
early_lim <- censor_date - 365
nz <- function(x) !is.na(x)
d$onset_ok <- nz(d$onset) & d$onset <= censor_date & d$onset >= early_lim
add_issue(d$row[nz(d$onset) & d$onset > censor_date], "onset after extract window end", "onset invalid (excluded; imputation sensitivity)", "error")
add_issue(d$row[nz(d$onset) & d$onset < early_lim], "onset more than 1 year before extract window end", "onset invalid (excluded; imputation sensitivity)", "error")
d$doc_ok <- nz(d$date_outcome) & d$date_outcome <= censor_date & d$date_outcome >= early_lim
add_issue(d$row[nz(d$date_outcome) & d$date_outcome > censor_date], "outcome date after extract window end", "outcome date invalid (missing)", "error")
add_issue(d$row[nz(d$date_outcome) & d$date_outcome < early_lim], "outcome date more than 1 year before extract window end", "outcome date invalid (missing)", "error")
d$delay <- as.numeric(d$date_outcome - d$onset)
add_issue(d$row[d$onset_ok & d$doc_ok & d$delay < 0], "outcome date before onset date", "excluded from time-to-event analysis", "error")
add_issue(d$row[d$onset_ok & d$doc_ok & d$delay > max_delay], paste0("onset-to-outcome delay > ", max_delay, " days"), "excluded from primary; sensitivity keeps those with an outcome", "error")
if (has("reporting")) {
  add_issue(d$row[nz(d$reporting) & nz(d$onset) & d$reporting < d$onset], "reporting date before onset", "reported only", "warning")
  add_issue(d$row[nz(d$reporting) & d$reporting > censor_date], "reporting date after extract window end", "reported only", "warning")
}
has_adm <- has("admission")
if (has_adm) {
  add_issue(d$row[nz(d$admission) & nz(d$onset) & d$admission < d$onset], "admission before onset", "excluded from hospital pathway", "warning")
  add_issue(d$row[nz(d$admission) & nz(d$date_outcome) & d$admission > d$date_outcome], "admission after outcome date", "excluded from hospital pathway", "warning")
  add_issue(d$row[nz(d$admission) & d$admission > censor_date], "admission after extract window end", "excluded from hospital pathway", "warning")
}
add_issue(d$row[!is.na(d$outcome) & !d$doc_ok], "outcome recorded without (valid) outcome date", "excluded from primary; sensitivity bounds", "warning")
add_issue(d$row[is.na(d$outcome) & d$doc_ok], "outcome date recorded without outcome", "excluded from primary; sensitivity bounds", "warning")
add_issue(d$row[!nz(d$onset)], "onset date missing", "excluded from primary; imputation sensitivity", "warning")

# early onsets: before --start-date, or isolated early onsets separated from the epidemic by a gap
d$early <- FALSE
run_section("early onsets", {
  if (!is.na(start_date)) d$early <- is_case & d$onset_ok & d$onset < start_date
  od <- sort(unique(d$onset[is_case & d$onset_ok])); iso_n <- 0
  if (length(od) > 2) {
    gaps <- diff(as.numeric(od)); ncum <- sapply(od, function(x) sum(is_case & d$onset_ok & d$onset <= x))
    cut_i <- which(gaps >= 14 & ncum[-length(ncum)] <= 0.01 * sum(is_case & d$onset_ok))
    if (length(cut_i)) {
      lim <- od[max(cut_i) + 1]; iso <- is_case & d$onset_ok & d$onset < lim
      iso_n <- sum(iso & !d$early); d$early <- d$early | iso
      add_issue(d$row[iso], paste0("isolated early onset (before a gap of >= 14 days with no case onsets; main epidemic from ", lim, ")"), "excluded from primary; sensitivity includes", "error")
    }
  }
  if (!is.na(start_date)) add_issue(d$row[is_case & d$onset_ok & d$onset < start_date], paste0("onset before stated outbreak start ", start_date), "excluded from primary; sensitivity includes", "error")
  add_check("onsets before outbreak start / isolated early onsets (cases)", if (sum(d$early)) "FLAG" else "ok", sum(d$early),
            paste0(sum(d$early), " case onsets excluded from primary", if (is.na(start_date)) " (no --start-date given: only isolated early onsets detected)" else "",
                   if (sum(d$early)) paste0("; dates ", paste(names(sort(table(format(d$onset[d$early], "%Y-%m-%d")), decreasing = TRUE))[1:min(5, length(unique(d$onset[d$early])))], collapse = ", ")) else ""),
            "data_quality_log.csv")
})

# ============================================================================= systematic-problem checks
units_avail <- intersect(c("zone", "place", "facility", "source"), present)
unit_label <- c(zone = colmap[["zone"]], place = colmap[["place"]], facility = colmap[["facility"]], source = colmap[["source"]])
case_sel <- is_case & d$onset_ok   # cross-id copies are removed from case_sel after step (1b)
uval <- function(u, idx) { v <- d[[u]][idx]; ifelse(is.na(v), "(missing)", v) }

# ---- (1) day/month transposition in stored dates ----------------------------------------
d$tr_onset <- FALSE; d$onset_swap <- as.Date(NA); d$tr_outcome <- FALSE; d$outcome_swap <- as.Date(NA)
swapdm <- function(x) { dd_ <- as.integer(format(x, "%d")); mm <- as.integer(format(x, "%m")); yy <- format(x, "%Y")
  out <- as.Date(rep(NA_real_, length(x)), origin = "1970-01-01"); ok <- !is.na(x) & dd_ <= 12 & dd_ != mm
  out[ok] <- as.Date(sprintf("%s-%02d-%02d", yy[ok], dd_[ok], mm[ok])); out }
run_section("day/month transposition check", {
  anchor <- if (has("reporting")) d$reporting else if (has_adm) d$admission else as.Date(rep(NA, nrow(d)))
  anchor_nm <- if (has("reporting")) colmap[["reporting"]] else if (has_adm) colmap[["admission"]] else "(no reporting or admission date: only out-of-window onsets tested)"
  lo_ok <- if (!is.na(start_date)) start_date else early_lim
  rd <- as.numeric(anchor - d$onset)
  dom <- as.integer(format(d$onset, "%d")); mon <- as.integer(format(d$onset, "%m"))
  ref <- rd[case_sel & !d$early & !is.na(rd) & (dom > 12 | dom == mon)]
  hi <- if (length(ref) >= 20) max(14, quantile(ref, 0.995)) else 30; lo <- if (length(ref) >= 20) min(-2, quantile(ref, 0.005)) else -7
  bad_on <- is_case & nz(d$onset) & (!d$onset_ok | d$early | (!is.na(rd) & (rd > hi | rd < lo)))
  sw <- swapdm(d$onset); rds <- as.numeric(anchor - sw)
  sw_ok <- nz(sw) & sw <= censor_date & sw >= lo_ok & !is.na(rds) & rds >= lo & rds <= hi &
    (!d$doc_ok | (d$date_outcome >= sw & as.numeric(d$date_outcome - sw) <= max_delay)) & (is.na(d$admission) | d$admission >= sw)
  d$tr_onset <- bad_on & sw_ok; d$onset_swap[d$tr_onset] <- sw[d$tr_onset]
  # outcome date: abnormal (future, before onset, too long) and swap gives 0..max_delay
  ds <- swapdm(d$date_outcome); dls <- as.numeric(ds - d$onset)
  bad_oc <- is_case & d$onset_ok & nz(d$date_outcome) & (!d$doc_ok | d$delay < 0 | d$delay > max_delay)
  d$tr_outcome <- bad_oc & nz(ds) & ds <= censor_date & !is.na(dls) & dls >= 0 & dls <= max_delay
  d$outcome_swap[d$tr_outcome] <- ds[d$tr_outcome]
  # day-of-month signature among records with an abnormal onset
  ab <- bad_on & nz(dom); tab_ab <- tabulate(dom[ab], 31); tab_all <- tabulate(dom[is_case & nz(dom)], 31)
  dm_tab <- data.frame(day_of_month = 1:31, n_abnormal_onset = tab_ab, n_all_case_onsets = tab_all,
                       pct_of_abnormal = round(100 * tab_ab / max(1, sum(tab_ab)), 1), pct_of_all = round(100 * tab_all / max(1, sum(tab_all)), 1))
  wcsv(dm_tab, "check_onset_day_of_month.csv")
  rec <- d[d$tr_onset | d$tr_outcome, c("row", "id", "case_class", "onset", "onset_swap", "reporting", "admission", "date_outcome", "outcome_swap", "outcome")]
  wcsv(rec, "check_daymonth_transposition.csv")
  add_issue(d$row[d$tr_onset], paste0("onset probably day/month transposed (abnormal onset or onset-to-", anchor_nm, " delay; swapping day and month gives a plausible date)"),
            "onset treated as invalid in primary; sensitivity uses swapped date", "error")
  add_issue(d$row[d$tr_outcome], "outcome date probably day/month transposed (swap gives a plausible delay)", "outcome date invalid in primary; sensitivity uses swapped date", "error")
  add_issue(d$row[is_case & !d$tr_onset & !is.na(rd) & d$onset_ok & (rd > hi | rd < lo)],
            paste0("onset-to-", anchor_nm, " delay outside ", round(lo), "..", round(hi), " days (0.5-99.5% range)"), "kept; review", "warning")
  st <- if (sum(d$tr_onset) + sum(d$tr_outcome) > 0) "FLAG" else "ok"
  add_check("day/month transposition (stored dates)", st, sum(d$tr_onset) + sum(d$tr_outcome),
            paste0(sum(d$tr_onset), " onsets and ", sum(d$tr_outcome), " outcome dates fixed by swapping day and month; ", sum(bad_on), " case records with abnormal onset or onset-to-", anchor_nm,
                   " delay (> ", round(hi), " d or < ", round(lo), " d); ", sum(bad_on & nz(sw)), " of them have day <= 12 (swappable)"), "check_daymonth_transposition.csv; check_onset_day_of_month.csv")
})

# ---- (1b) cross-id duplicates (dedup steps 4-5; after the transposition check so the kept copy has a plausible onset)
norm_name <- function(x) {
  y <- suppressWarnings(iconv(x, to = "ASCII//TRANSLIT")); y[is.na(y)] <- x[is.na(y)]
  y <- gsub("[^a-z ]", " ", tolower(y))
  vapply(strsplit(trimws(y), " +"), function(t) paste(sort(t[nzchar(t)]), collapse = " "), "")
}
d$nname <- ifelse(is.na(d$name), NA, norm_name(d$name))
d$xdup_drop <- FALSE; d$xdup_kept <- FALSE; d$possible_dup <- FALSE
xdup_pairs <- data.frame()
run_section("cross-id duplicate search", {
  person <- ifelse(is.na(d$nname) | d$nname == "" | is.na(d$place) | (is.na(d$sex) & is.na(d$age)), NA, paste(d$nname, d$sex, d$age, d$place, sep = "|"))
  keys <- list(outcome_date = ifelse(is.na(person) | is.na(d$date_outcome), NA, paste(person, d$date_outcome)),
               admission_date = ifelse(is.na(person) | is.na(d$admission), NA, paste(person, d$admission)))
  # union-find over the two keys
  par <- seq_len(nrow(d)); fnd <- function(i) { while (par[i] != i) i <- par[i]; i }
  via <- rep("", nrow(d))
  for (kn in names(keys)) {
    k <- keys[[kn]]; ok <- !is.na(k) & (duplicated(k) | duplicated(k, fromLast = TRUE))
    for (g in split(which(ok), k[ok])) {
      if (length(unique(d$grp[g])) < 2) next
      r <- fnd(g[1]); for (j in g[-1]) { rj <- fnd(j); if (rj != r) par[rj] <- r }
      via[g] <- ifelse(via[g] == "", kn, paste(via[g], kn, sep = "+"))
    }
  }
  roots <- vapply(seq_len(nrow(d)), fnd, 1L)
  grp_x <- split(seq_len(nrow(d)), roots); grp_x <- grp_x[lengths(grp_x) > 1]
  for (g in grp_x) {
    eff <- ifelse(d$tr_onset[g], d$onset_swap[g], d$onset[g]); plaus <- (d$onset_ok[g] & !d$early[g]) | d$tr_onset[g]
    keep <- g[order(!plaus, is.na(eff), eff, d$row[g])][1]; drop <- setdiff(g, keep)
    for (cc in c("outcome_raw", "date_outcome", "admission", "reporting")) {
      if (is.na(d[[cc]][keep])) { v <- d[[cc]][drop]; v <- v[!is.na(v)]; if (length(v)) d[[cc]][keep] <- v[1] }
    }
    d$xdup_drop[drop] <- TRUE; d$xdup_kept[keep] <- TRUE
    xdup_pairs <- rbind(xdup_pairs, data.frame(kept_row = d$row[keep], dropped_row = d$row[drop], matched_on = via[drop],
      name = d$name[keep], sex = d$sex[keep], age = d$age[keep], place = d$place[keep],
      kept_id = d$id[keep], dropped_id = d$id[drop], kept_onset = as.character(d$onset[keep]), dropped_onset = as.character(d$onset[drop]),
      dropped_admission = as.character(d$admission[drop]), dropped_reporting = as.character(d$reporting[drop]),
      dropped_outcome = d$outcome_raw0[drop], dropped_outcome_date = as.character(d$date_outcome0[drop])))
  }
  d$outcome <- recode_outcome(d$outcome_raw); d$doc_ok <- nz(d$date_outcome) & d$date_outcome <= censor_date & d$date_outcome >= early_lim
  d$delay <- as.numeric(d$date_outcome - d$onset)
  add_issue(d$row[d$xdup_drop], "cross-id duplicate (same name, sex, age, place and same outcome or admission date; different id)",
            "copy with later or implausible onset removed from primary; earliest plausible onset kept; sensitivity keeps both", "error")
  # possible duplicates (same person key, different ids, nothing shared)
  ok <- !is.na(person) & !d$xdup_drop
  pk <- ifelse(ok, person, NA); pdup <- !is.na(pk) & (duplicated(pk) | duplicated(pk, fromLast = TRUE))
  d$possible_dup <- pdup & !d$xdup_kept
  add_issue(d$row[d$possible_dup], "possible duplicate (same name, sex, age, place; different ids; no shared outcome/admission date)", "kept; review; sensitivity removes", "warning")
  wcsv(xdup_pairs, "check_crossid_duplicates.csv")
  add_check("cross-id duplicates (new id from another reporting stream)", if (nrow(xdup_pairs)) "FLAG" else "ok", nrow(xdup_pairs),
            if (nrow(xdup_pairs)) paste0(nrow(xdup_pairs), " copies removed from primary (kept copy = earliest plausible onset); ",
                                         sum(xdup_pairs$dropped_outcome %in% splitv(opt$`died-values`)), " of the removed copies carry a death") else "none found",
            "check_crossid_duplicates.csv")
})
say("Deduplication: ", nrow(d), " records (from ", n0, " rows); ", sum(d$xdup_drop), " cross-id duplicate copies removed from primary; ",
    sum(d$possible_dup), " records are unmerged possible duplicates.")
case_sel <- is_case & d$onset_ok & !d$xdup_drop

# ---- (2) outcome recording by place / facility / source ---------------------------------
d$unit_cdate <- as.Date(NA); d$unit_suspect <- FALSE; flagged_units <- data.frame(unit_type = character(), unit = character(), last_date = as.Date(character()))
run_section("outcome recording by unit", {
  if (!length(units_avail)) { add_check("outcome recording by place/facility/source", "not run", NA, "no zone/place/facility/source column mapped"); skip("no unit columns") }
  cs <- which(case_sel); rec_lo <- censor_date - 42; rec_hi <- censor_date - 7
  rows <- list()
  for (u in units_avail) {
    v <- uval(u, cs); keep <- if (u == "facility") v != "(missing)" else rep(TRUE, length(v)); idx <- cs[keep]; v <- v[keep]
    if (length(unique(v)) < 2) next
    recent <- d$onset[idx] >= rec_lo & d$onset[idx] <= rec_hi
    share <- tapply(recent, v, sum) / max(1, sum(recent))
    w <- d$onset[idx] >= censor_date - 21 & d$onset[idx] <= censor_date - 14
    pend <- is.na(d$outcome[idx]) & !d$doc_ok[idx]
    for (un in names(share)) {
      iu <- v == un; r <- data.frame(unit_type = unit_label[[u]], unit = un, n_cases = sum(iu), n_recent_onsets = sum(recent & iu), share_recent_onsets = round(share[[un]], 4))
      for (ty in c("any", "died", "recovered")) {
        isE <- d$doc_ok[idx] & (if (ty == "any") !is.na(d$outcome[idx]) else d$outcome[idx] %in% ty)
        od <- d$date_outcome[idx]
        last <- if (any(isE & iu)) max(od[isE & iu]) else as.Date(NA)
        o7 <- sum(isE & iu & od > censor_date - 7); o14 <- sum(isE & iu & od > censor_date - 14)
        e7 <- sum(isE & od > censor_date - 7) * share[[un]]; e14 <- sum(isE & od > censor_date - 14) * share[[un]]
        egap <- if (!is.na(last)) sum(isE & !iu & od > last) * share[[un]] / max(1e-9, 1 - share[[un]]) else NA
        p7 <- ppois(o7, e7); p14 <- ppois(o14, e14); pg <- if (!is.na(egap)) ppois(0, egap) else NA
        r[[paste0("last_", ty, "_date")]] <- as.character(last); r[[paste0("days_since_last_", ty)]] <- as.numeric(censor_date - last)
        r[[paste0(ty, "_last7")]] <- o7; r[[paste0(ty, "_last7_expected")]] <- round(e7, 1)
        r[[paste0(ty, "_last14")]] <- o14; r[[paste0(ty, "_last14_expected")]] <- round(e14, 1)
        r[[paste0(ty, "_expected_after_last")]] <- round(egap, 1)
        fl <- c(if (e7 >= 5 && p7 < 0.001 && o7 < 0.6 * e7) paste0(ty, " outcomes in last 7 d: ", o7, " vs ", round(e7, 1), " expected"),
                if (e14 >= 5 && p14 < 0.001 && o14 < 0.6 * e14) paste0(ty, " outcomes in last 14 d: ", o14, " vs ", round(e14, 1), " expected"),
                if (!is.na(pg) && egap >= 5 && pg < 0.001) paste0("no ", ty, " outcome after ", last, " (", round(egap, 1), " expected)"))
        r[[paste0("flag_", ty)]] <- paste(fl, collapse = "; ")
      }
      nw <- sum(w & iu); pw <- sum(w & iu & pend); po <- sum(w & !iu & pend) / max(1, sum(w & !iu))
      r$n_onset_14_21d_before_censor <- nw; r$pct_pending_onset_14_21d <- if (nw) round(100 * pw / nw, 1) else NA
      r$pct_pending_onset_14_21d_other_units <- round(100 * po, 1)
      ppend <- if (nw >= 10) pbinom(pw - 1, nw, min(max(po, 0.01), 0.99), lower.tail = FALSE) else NA
      r$flag_pending <- if (!is.na(ppend) && ppend < 0.001 && pw / nw - po > 0.2) paste0("pending share for onsets 14-21 d before censor ", round(100 * pw / nw), "% vs ", round(100 * po), "% elsewhere") else ""
      r$flag <- paste(Filter(nzchar, c(r$flag_any, r$flag_died, r$flag_recovered, r$flag_pending)), collapse = "; ")
      rows[[length(rows) + 1]] <- r
    }
  }
  rt <- bind_rows(rows); wcsv(rt, "check_outcome_recording_by_unit.csv")
  fl <- rt[rt$flag != "", ]
  for (k in seq_len(nrow(fl))) {
    u <- names(unit_label)[unit_label == fl$unit_type[k]][1]
    lds <- as.Date(c(if (fl$flag_any[k] != "") fl$last_any_date[k], if (fl$flag_died[k] != "") fl$last_died_date[k],
                     if (fl$flag_recovered[k] != "") fl$last_recovered_date[k], if (fl$flag_pending[k] != "") fl$last_any_date[k]))
    ld <- suppressWarnings(min(lds, na.rm = TRUE)); if (!is.finite(ld)) ld <- censor_date
    flagged_units <- rbind(flagged_units, data.frame(unit_type = u, unit = fl$unit[k], last_date = ld))
    m <- uval(u, seq_len(nrow(d))) == fl$unit[k]
    d$unit_cdate[m] <- pmin(d$unit_cdate[m], ld, na.rm = TRUE)
    add_issue(d$row[m & case_sel], paste0("in ", fl$unit_type[k], " '", fl$unit[k], "' with an outcome-recording gap (", fl$flag[k], ")"),
              "kept in primary; sensitivity: unit-specific censor date, and unit excluded", "warning")
  }
  add_check("outcome recording by place/facility/source (gaps, stopped recording)", if (nrow(fl)) "FLAG" else "ok", nrow(fl),
            if (nrow(fl)) paste0(paste0(fl$unit_type, " '", fl$unit, "': ", fl$flag), collapse = " | ") else
              paste0("no unit with fewer recent outcomes or more pending cases than expected (units: ", paste(unit_label[units_avail], collapse = ", "), ")"),
            "check_outcome_recording_by_unit.csv")
})

# ---- (3) heaping of outcome dates (batch entry) --------------------------------------------
d$heap <- FALSE; heap_days <- data.frame()
daily_spikes <- function(dates) {
  dates <- dates[!is.na(dates)]; if (length(dates) < 20) return(NULL)
  from <- max(min(dates), censor_date - 365); days <- seq(from, censor_date, by = "day")
  cnt <- tabulate(as.integer(dates[dates >= from] - from) + 1, length(days))
  # baseline = the higher of the medians of the 7 days before and the 7 days after (so the edge of a recording gap is not a spike)
  nd <- length(days)
  base <- vapply(seq_len(nd), function(i) max(if (i > 1) median(cnt[max(1, i - 7):(i - 1)]) else NA, if (i < nd) median(cnt[(i + 1):min(nd, i + 7)]) else NA, na.rm = TRUE), 0)
  lam <- pmax(base, 0.5); p <- ppois(cnt - 1, lam, lower.tail = FALSE)
  data.frame(date = days, n = cnt, baseline = base, ratio = round(cnt / lam, 1), p = p)[cnt >= 5 & cnt > 3 * lam & p < 1e-4, ]
}
run_section("outcome date heaping", {
  cs <- which(case_sel & d$doc_ok & !is.na(d$outcome)); rows <- list(); conc <- list()
  scopes <- c(list(all = list(type = "all records", v = rep("all", length(cs)))),
              setNames(lapply(units_avail, function(u) list(type = unit_label[[u]], v = uval(u, cs))), units_avail))
  for (sc in names(scopes)) {
    v <- scopes[[sc]]$v
    for (ty in c("died", "recovered")) for (un in unique(v)) {
      if (sc == "facility" && un == "(missing)") next
      ii <- cs[v == un & d$outcome[cs] == ty]
      sp <- daily_spikes(d$date_outcome[ii])
      if (!is.null(sp) && nrow(sp)) {
        rows[[length(rows) + 1]] <- data.frame(scope = scopes[[sc]]$type, unit = un, outcome = ty, sp, reason = "daily count far above neighbouring days")
        d$heap[ii[d$date_outcome[ii] %in% sp$date]] <- TRUE
      }
      # concentration: many outcomes on 1-2 dates although onsets are spread out
      if (length(ii) >= 6) {
        tb <- sort(table(d$date_outcome[ii]), decreasing = TRUE); top2 <- sum(tb[1:min(2, length(tb))]) / length(ii)
        iqr_on <- IQR(as.numeric(d$onset[ii])); iqr_oc <- IQR(as.numeric(d$date_outcome[ii]))
        lam1 <- length(ii) / max(7, diff(range(as.numeric(d$onset[ii]))) + 1)
        pt <- ppois(tb[[1]] - 1, lam1, lower.tail = FALSE) * max(7, diff(range(as.numeric(d$onset[ii]))) + 1)
        fl <- tb[[1]] >= 4 && iqr_on >= 5 && ((top2 >= 0.4 && pt < 0.001) || (length(ii) >= 8 && iqr_oc < 0.25 * iqr_on))
        conc[[length(conc) + 1]] <- data.frame(scope = scopes[[sc]]$type, unit = un, outcome = ty, n = length(ii), top_date = names(tb)[1], n_top_date = tb[[1]],
          pct_on_top2_dates = round(100 * top2), onset_iqr_days = iqr_on, outcome_date_iqr_days = iqr_oc, flag = fl)
        if (fl) { topd <- as.Date(names(tb)[1:min(2, length(tb))]); topd <- topd[tb[1:length(topd)] >= 3] }
        if (fl && length(topd)) {
          d$heap[ii[d$date_outcome[ii] %in% topd]] <- TRUE
          rows[[length(rows) + 1]] <- data.frame(scope = scopes[[sc]]$type, unit = un, outcome = ty, date = topd, n = as.integer(tb[as.character(topd)]),
            baseline = NA, ratio = NA, p = pt, reason = paste0(round(100 * top2), "% of ", length(ii), " outcomes on top-2 dates although onset IQR is ", iqr_on, " d")) }
      }
    }
  }
  heap_days <- bind_rows(rows); conc_t <- bind_rows(conc)
  wcsv(heap_days, "check_outcome_date_heaping.csv"); wcsv(conc_t, "check_outcome_date_concentration.csv")
  od_all <- d[case_sel & d$doc_ok & !is.na(d$outcome), ] %>% count(date_outcome, outcome)
  wcsv(od_all, "outcome_dates_by_day.csv")
  add_issue(d$row[d$heap], "outcome date on a heaped day (batch entry suspected)", "kept as given in primary; sensitivity: date imputed (midpoint / earliest) and record dropped", "warning")
  add_check("heaping of outcome dates (batch entry, data-entry dates)", if (sum(d$heap)) "FLAG" else "ok", sum(d$heap),
            if (nrow(heap_days)) paste0(sum(d$heap), " case outcomes on flagged dates: ", paste(head(unique(paste0(heap_days$scope, " ", heap_days$unit, " ", heap_days$outcome, " ", heap_days$date, " (n=", heap_days$n, ")")), 8), collapse = "; ")) else "no outcome-date spikes or concentrations",
            "check_outcome_date_heaping.csv; check_outcome_date_concentration.csv")
})

# ---- (4) delays and date equalities by unit --------------------------------------------------
run_section("delays and date equalities by unit", {
  if (!length(units_avail)) { add_check("delays and date equalities by place/facility/source", "not run", NA, "no unit columns mapped"); skip("no unit columns") }
  cs <- which(case_sel); rows <- list()
  dl <- list(`onset to death` = function(i) ifelse(d$outcome[i] %in% "died" & d$doc_ok[i], d$delay[i], NA),
             `onset to recovery` = function(i) ifelse(d$outcome[i] %in% "recovered" & d$doc_ok[i], d$delay[i], NA))
  if (has("reporting")) dl[[paste0("onset to ", colmap[["reporting"]])]] <- function(i) as.numeric(d$reporting[i] - d$onset[i])
  if (has_adm) { dl[["admission to death"]] <- function(i) ifelse(d$outcome[i] %in% "died" & d$doc_ok[i], as.numeric(d$date_outcome[i] - d$admission[i]), NA)
                 dl[["admission to recovery"]] <- function(i) ifelse(d$outcome[i] %in% "recovered" & d$doc_ok[i], as.numeric(d$date_outcome[i] - d$admission[i]), NA) }
  for (u in units_avail) { v <- uval(u, cs)
    for (nm in names(dl)) { x <- dl[[nm]](cs); x[!is.na(x) & (x < -30 | x > 365)] <- NA
      for (un in unique(v)) { a <- x[v == un & !is.na(x)]; b <- x[v != un & !is.na(x)]
        if (length(a) < 10 || length(b) < 10) next
        p <- suppressWarnings(wilcox.test(a, b)$p.value); dm <- median(a) - median(b)
        rows[[length(rows) + 1]] <- data.frame(unit_type = unit_label[[u]], unit = un, delay = nm, n = length(a), median = median(a), p25 = quantile(a, .25), p75 = quantile(a, .75),
          p99 = quantile(a, .99), median_other_units = median(b), p = signif(p, 3), flag = abs(dm) >= max(3, 0.5 * median(b)) && p < 0.001)
      } } }
  dt <- bind_rows(rows); wcsv(dt, "check_delay_by_unit.csv")
  # date equalities (data-entry dates, notification-generated records)
  dc <- c(onset = "onset", reporting = "reporting", admission = "admission", outcome_date = "date_outcome")
  dc <- dc[c(TRUE, has("reporting"), has_adm, TRUE)]
  prs <- combn(names(dc), 2, simplify = FALSE); er <- list()
  for (pr in prs) { a <- d[[dc[pr[1]]]][cs]; b <- d[[dc[pr[2]]]][cs]; okp <- !is.na(a) & !is.na(b); eq <- okp & a == b
    if (sum(okp) < 20) next; ov <- sum(eq) / sum(okp)
    for (u in c("all", units_avail)) { v <- if (u == "all") rep("all", length(cs)) else uval(u, cs)
      for (un in unique(v)) { m <- v == un & okp; if (sum(m) < 20) next; s <- sum(eq & m) / sum(m)
        p <- pbinom(sum(eq & m) - 1, sum(m), max(ov, 0.005), lower.tail = FALSE)
        er[[length(er) + 1]] <- data.frame(pair = paste(pr, collapse = " = "), unit_type = if (u == "all") "all" else unit_label[[u]], unit = un, n_both_dates = sum(m),
          pct_equal = round(100 * s, 1), pct_equal_overall = round(100 * ov, 1), flag = u != "all" && s - ov > 0.25 && s > 2 * ov && p < 0.001) } } }
  et <- bind_rows(er); wcsv(et, "check_date_equalities_by_unit.csv")
  # records in flagged units: unit-exclusion sensitivity; outcome dates equal to an entry date are suspect (like heaped dates)
  mark_unit <- function(ut, un) { u <- names(unit_label)[unit_label == ut][1]; m <- uval(u, seq_len(nrow(d))) == un & case_sel; d$unit_suspect[m] <<- TRUE; m }
  for (k in which(dt$flag & !grepl(paste0("^onset to ", colmap[["reporting"]], "$"), dt$delay))) {
    m <- mark_unit(dt$unit_type[k], dt$unit[k]); add_issue(d$row[m], paste0("in ", dt$unit_type[k], " '", dt$unit[k], "' whose ", dt$delay[k], " delay differs from other units"), "kept; sensitivity excludes the unit", "warning") }
  for (k in which(et$flag & et$pair != "reporting = admission")) {
    m <- mark_unit(et$unit_type[k], et$unit[k]); pr <- strsplit(et$pair[k], " = ")[[1]]
    add_issue(d$row[m], paste0("in ", et$unit_type[k], " '", et$unit[k], "' with excess records where ", et$pair[k]), "kept; sensitivity excludes the unit", "warning")
    if ("outcome_date" %in% pr) { other <- dc[[setdiff(pr, "outcome_date")]]; s2 <- m & d$doc_ok & !is.na(d[[other]]) & d$date_outcome == d[[other]]; s2[is.na(s2)] <- FALSE
      d$heap[s2] <- TRUE; add_issue(d$row[s2], paste0("outcome date equals ", other, " in a unit where this is far more common than elsewhere (entry date used as outcome date?)"), "kept as given in primary; sensitivity: date imputed and record dropped", "warning") } }
  # notification-generated signature: onset == admission AND reporting == outcome date
  sig <- if (has_adm && has("reporting")) case_sel & nz(d$admission) & d$onset == d$admission & nz(d$reporting) & d$doc_ok & d$reporting == d$date_outcome else rep(FALSE, nrow(d))
  sig[is.na(sig)] <- FALSE; d$notif_sig <- sig
  add_issue(d$row[sig], "notification-generated signature (onset = admission date and reporting date = outcome date)", "kept; sensitivity removes; check for a community copy", "warning")
  nf <- sum(dt$flag) + sum(et$flag)
  add_check("delays and date equalities by place/facility/source", if (nf || sum(sig) >= 5) "FLAG" else "ok", nf,
            paste0(sum(dt$flag), " unit delay outliers (", paste(head(paste0(dt$unit_type, " '", dt$unit, "' ", dt$delay, " median ", dt$median, " vs ", dt$median_other_units)[dt$flag], 5), collapse = "; "), "); ",
                   sum(et$flag), " units with excess equal dates (", paste(head(paste0(et$unit_type, " '", et$unit, "' ", et$pair, " ", et$pct_equal, "% vs ", et$pct_equal_overall, "%")[et$flag], 5), collapse = "; "), "); ",
                   sum(sig), " case records with the notification signature"), "check_delay_by_unit.csv; check_date_equalities_by_unit.csv")
})
if (is.null(d$notif_sig)) d$notif_sig <- FALSE

# ---- (5) stale pending cases ---------------------------------------------------------------------
d$stale <- FALSE
run_section("stale pending", {
  ev <- d$delay[case_sel & !is.na(d$outcome) & d$doc_ok & d$delay >= 0 & d$delay <= max_delay]
  lim <- max(28, ceiling(quantile(ev, 0.99)) * 2)
  d$stale <- case_sel & is.na(d$outcome) & !d$doc_ok & as.numeric(censor_date - d$onset) > lim
  add_issue(d$row[d$stale], paste0("still pending more than ", lim, " days after onset (2 x p99 of observed delays): probably an unrecorded outcome"), "kept (censored at censor date); sensitivity censors at last known date", "warning")
  add_check("stale pending cases (outcome probably never recorded)", if (sum(d$stale) > max(5, 0.01 * sum(case_sel))) "FLAG" else "ok", sum(d$stale),
            paste0(sum(d$stale), " case records pending > ", lim, " days after onset"))
})

# ---- (6) reconciliation with official totals -----------------------------------------------------
recon <- data.frame()
run_section("reconciliation with official counts", {
  cnt <- c(records_after_exact_dedup = n0 - n_exact, records = nrow(d) - sum(d$xdup_drop),
           confirmed = sum(d$case_class %in% "confirmed" & !d$xdup_drop), suspected = sum(d$case_class %in% "suspected" & !d$xdup_drop),
           not_a_case = sum(d$case_class %in% "not_a_case" & !d$xdup_drop), unclassified = sum(is.na(d$case_class)),
           deaths_confirmed = sum(d$case_class %in% "confirmed" & d$outcome %in% "died" & !d$xdup_drop),
           deaths_suspected = sum(d$case_class %in% "suspected" & d$outcome %in% "died" & !d$xdup_drop),
           deaths_confirmed_suspected = sum(is_case & d$outcome %in% "died" & !d$xdup_drop),
           deaths_not_a_case = sum(d$case_class %in% "not_a_case" & d$outcome %in% "died" & !d$xdup_drop),
           deaths_all = sum(d$outcome %in% "died" & !d$xdup_drop),
           deaths_confirmed_suspected_incl_crossid_copies = sum(is_case & d$outcome0 %in% "died"))
  oc <- if (nzchar(opt$`official-counts`)) { kv <- strsplit(strsplit(opt$`official-counts`, ",")[[1]], "=")
    setNames(as.numeric(sapply(kv, `[`, 2)), trimws(sapply(kv, `[`, 1))) } else numeric()
  recon <- data.frame(quantity = names(cnt), this_run = as.numeric(cnt), official = as.numeric(oc[names(cnt)]))
  recon$difference <- recon$this_run - recon$official
  wcsv(recon, "reconciliation.csv")
  if (!length(oc)) { add_check("reconciliation with official totals", "not run", NA, "no --official-counts given: compare reconciliation.csv with the documented totals by hand", "reconciliation.csv")
  } else {
    unk <- setdiff(names(oc), names(cnt)); if (length(unk)) say("WARNING: unknown --official-counts keys ignored: ", paste(unk, collapse = ", "))
    bad <- recon[!is.na(recon$official) & abs(recon$difference) > pmax(2, 0.005 * recon$official), ]
    dexc <- recon[grepl("^deaths", recon$quantity) & !is.na(recon$official) & recon$difference > 0, ]
    add_check("reconciliation with official totals", if (nrow(dexc)) "STOP" else if (nrow(bad)) "FLAG" else "ok", nrow(bad),
              paste0(if (nrow(bad)) paste0(bad$quantity, " ", bad$this_run, " vs official ", bad$official, collapse = "; ") else "all within tolerance",
                     paste0("; deaths among cases as given incl. cross-id copies: ", cnt[["deaths_confirmed_suspected_incl_crossid_copies"]]), if (nrow(dexc)) " -- MORE deaths than official: search for cross-id duplicates (check_crossid_duplicates.csv) and death notifications registered as new records" else ""),
              "reconciliation.csv")
  }
})

# ============================================================================= analysis records
# One function builds the time-to-event data for every scenario, so the primary analysis and all
# sensitivity analyses apply the same rules. Primary settings = S0.
S0 <- list(keep_early = FALSE, swap_onset = FALSE, impute_onset = FALSE, keep_crossid = FALSE, swap_outcome = FALSE,
           nodate = "exclude", nooutcome = "exclude", keep_long = FALSE, heap = "asis", admin_units = FALSE,
           exclude_units = FALSE, stale = "asis", drop = NULL)
scn <- function(...) modifyList(S0, list(...))
rd_med <- { r <- as.numeric(d$reporting - d$onset)[case_sel & !d$early]; r <- r[!is.na(r) & r >= 0]; if (length(r) >= min_n) round(median(r)) else NA }
build <- function(sel, s) {
  x <- d[sel, ]
  if (s$keep_crossid) { x$outcome <- x$outcome0; x$date_outcome <- x$date_outcome0
    x$doc_ok <- nz(x$date_outcome) & x$date_outcome <= censor_date & x$date_outcome >= early_lim }
  on <- x$onset; onv <- x$onset_ok
  if (s$swap_onset) { i <- x$tr_onset; on[i] <- x$onset_swap[i]; onv[i] <- TRUE }
  cat <- rep("pending", nrow(x))
  if (s$impute_onset && !is.na(rd_med)) { i <- (!onv | (x$tr_onset & !s$swap_onset)) & nz(x$reporting); on[i] <- x$reporting[i] - rd_med; onv[i] <- TRUE
    x$tr_onset[i] <- FALSE; x$early[i] <- FALSE }
  doc <- x$date_outcome; docv <- x$doc_ok
  if (s$swap_outcome) { i <- x$tr_outcome; doc[i] <- x$outcome_swap[i]; docv[i] <- TRUE }
  cdate <- rep(censor_date, nrow(x))
  if (s$admin_units) cdate <- pmin(cdate, x$unit_cdate, na.rm = TRUE)
  if (s$stale == "lastinfo") { last <- pmax(on, x$reporting, x$admission, na.rm = TRUE); cdate[x$stale] <- pmin(cdate[x$stale], last[x$stale]) }
  oc <- x$outcome; ho <- !is.na(oc)
  cat[ho & docv] <- "event"; cat[ho & !docv] <- "no_date"; cat[!ho & docv] <- "no_outcome"
  if (s$heap %in% c("midpoint", "earliest")) { i <- x$heap & cat == "event"
    lo <- pmax(on[i], if (has_adm) x$admission[i] else on[i], na.rm = TRUE); lo <- pmin(lo, doc[i])
    doc[i] <- if (s$heap == "earliest") lo else lo + floor(as.numeric(doc[i] - lo) / 2) }
  if (s$nodate != "exclude") { i <- cat == "no_date"
    doc[i] <- if (s$nodate == "censor") cdate[i] else pmax(on[i], x$reporting[i], if (has_adm) x$admission[i] else on[i], na.rm = TRUE); cat[i] <- "event" }
  if (s$nooutcome %in% c("died", "recovered")) { i <- cat == "no_outcome"; oc[i] <- s$nooutcome; cat[i] <- "event" }
  delay <- as.numeric(doc - on)
  cat[cat == "event" & !is.na(delay) & delay < 0] <- "date_order"
  if (!s$keep_long) cat[cat == "event" & !is.na(delay) & delay > max_delay] <- "too_long"
  if (s$nooutcome == "censor") { i <- cat == "no_outcome" & !is.na(delay) & delay >= 0; cat[i] <- "pending"; cdate[i] <- pmin(cdate[i], doc[i]) }
  cat[!onv & !nz(x$onset)] <- "no_onset"; cat[!onv & nz(x$onset)] <- "invalid_onset"
  if (!s$keep_early) cat[x$early & !(x$tr_onset & s$swap_onset)] <- "early_onset"
  if (!s$swap_onset) cat[x$tr_onset & cat != "no_onset"] <- "transposed_onset"
  if (!s$swap_outcome) cat[x$tr_outcome & cat %in% c("event", "date_order", "too_long", "no_date")] <- "transposed_outcome_date"
  if (s$heap == "drop") cat[x$heap & cat == "event"] <- "heaped_date_dropped"
  if (!s$keep_crossid) cat[x$xdup_drop] <- "crossid_duplicate"
  if (s$exclude_units) cat[!is.na(x$unit_cdate) | x$unit_suspect] <- "unit_excluded"
  if (!is.null(s$drop)) cat[s$drop[x$row]] <- "removed_in_scenario"
  # events after a unit-specific censor date become censored
  i <- cat == "event" & doc > cdate; cat[i] <- "pending"
  fu <- as.numeric(cdate - on)
  cat[cat == "pending" & !is.na(fu) & fu < 0] <- "after_unit_censor_date"
  x$cat <- cat; x$onset_use <- on; x$fu <- fu; x$delay_use <- delay; x$outcome_use <- oc
  x$time <- ifelse(cat == "event", delay, fu); x$ev <- ifelse(cat == "event", oc, "censor")
  x
}
pops <- list(confirmed = d$case_class %in% "confirmed", confirmed_suspected = is_case)
prim_all <- build(rep(TRUE, nrow(d)), S0)
d$cat <- prim_all$cat[match(d$row, prim_all$row)]
d$cat[!d$case_class %in% c("confirmed", "suspected")] <- ifelse(d$xdup_drop, "crossid_duplicate", d$cat)[!d$case_class %in% c("confirmed", "suspected")]
cat_lv <- c("event", "pending", "no_date", "no_outcome", "no_onset", "invalid_onset", "transposed_onset", "transposed_outcome_date", "early_onset", "date_order", "too_long", "crossid_duplicate")
cat_tab <- as.data.frame.matrix(table(factor(d$case_class, levels = c("confirmed", "suspected", "not_a_case")), factor(d$cat, levels = cat_lv)))
cat_tab <- cbind(case_class = rownames(cat_tab), cat_tab, n = rowSums(cat_tab))
wcsv(cat_tab, "record_categories_by_class.csv")
nac_deaths <- sum(d$case_class %in% "not_a_case" & d$outcome %in% "died" & !d$xdup_drop)
say("Population: confirmed n=", sum(pops$confirmed & !d$xdup_drop), ", suspected n=", sum(d$case_class %in% "suspected" & !d$xdup_drop),
    ", not a case n=", sum(d$case_class %in% "not_a_case" & !d$xdup_drop), " (", nac_deaths, " deaths among 'not a case' excluded: other illnesses), unclassified n=", sum(is.na(d$case_class)), ".")
say("Primary categories, confirmed: ", paste(names(table(d$cat[pops$confirmed])), table(d$cat[pops$confirmed]), sep = "=", collapse = ", "))

# ============================================================================= write data-quality outputs (early)
results <- list(settings = c(list(command = cmd_line, argv = args, script = script_path, r_version = R.version.string, run_time = format(Sys.time())),
                             lapply(opt, function(v) if (is.na(v[1])) NULL else v),
                             list(column_mapping = as.list(colmap[present]), columns_absent = absent, bootstrap_replicates_all_estimates = B)))
write_dq <- function(final = FALSE) {
  iss <- if (length(issues)) do.call(rbind, issues) else data.frame(row = integer(), issue = character(), action = character(), severity = character())
  sp <- strsplit(d$dup_rows, ";")
  rmap <- data.frame(row = as.integer(unlist(sp)), id = rep(d$id, lengths(sp)), case_class = rep(d$case_class, lengths(sp)))
  rmap <- rmap[!duplicated(rmap$row), ]
  iss <- merge(iss, rmap, by = "row", all.x = TRUE); names(iss)[names(iss) == "row"] <- "source_row_number"
  iss <- iss[order(iss$severity, iss$issue, iss$source_row_number), ]
  wcsv(iss, "data_quality_log.csv")
  iss_sum <- iss %>% group_by(severity, issue, action) %>%
    summarise(n_rows = n(), n_confirmed = sum(case_class %in% "confirmed"), n_suspected = sum(case_class %in% "suspected"), .groups = "drop") %>% arrange(severity, desc(n_rows))
  wcsv(iss_sum, "data_quality_summary.csv")
  bad <- section_status[section_status$status != "ok", ]
  ck <- if (nrow(bad)) rbind(checks, data.frame(check = paste0("script section: ", bad$section), status = bad$status, n_flagged = NA_integer_,
                                                detail = bad$message, file = "")) else checks
  ck <- ck[order(match(ck$status, c("STOP", "FAILED", "FLAG", "not run", "skipped", "ok"))), ]
  wcsv(ck, "checks_summary.csv")
  results$dedup <<- list(rows_read = n0, exact_duplicates = n_exact, rows_merged = n_merged_rows, records = nrow(d),
                         conflicting_merged_records = nrow(conf_recs), ambiguous_unmerged = n_ambig,
                         crossid_copies_removed = sum(d$xdup_drop), possible_duplicates_unmerged = sum(d$possible_dup))
  results$population_counts <<- list(confirmed = sum(pops$confirmed & !d$xdup_drop), suspected = sum(d$case_class %in% "suspected" & !d$xdup_drop),
                                     not_a_case = sum(d$case_class %in% "not_a_case" & !d$xdup_drop), unclassified = sum(is.na(d$case_class)),
                                     deaths_not_a_case_excluded = nac_deaths)
  results$categories_by_class <<- cat_tab; results$checks <<- ck; results$sections <<- section_status
  results$unparsed_dates <<- n_unparsed; results$date_format_notes <<- date_format_notes
  results$complete <<- final; results$log <<- log_lines
  write_json(results, file.path(outdir, "results.json"), auto_unbox = TRUE, pretty = TRUE, digits = 6, na = "null")
}
run_section("write data-quality outputs (early)", write_dq(FALSE))
say("Data-quality outputs written (checks_summary.csv, data_quality_summary.csv, data_quality_log.csv). Starting analyses.")

# ============================================================================= estimators
qfun <- function(x, p) if (length(x) >= min_n) unname(quantile(x, p, type = 7)) else rep(NA_real_, length(p))
aj_curve <- function(time, ev) {
  f <- unclass(survfit(Surv(time, factor(ev, levels = c("censor", "died", "recovered"))) ~ 1)); s <- f$states
  g <- function(m, st) if (st %in% s) m[, match(st, s)] else rep(0, length(f$time))
  data.frame(time = f$time, n_risk = f$n.risk[, 1], died = g(f$pstate, "died"), died_lo = g(f$lower, "died"), died_hi = g(f$upper, "died"),
             recovered = g(f$pstate, "recovered"), rec_lo = g(f$lower, "recovered"), rec_hi = g(f$upper, "recovered"))
}
at_time <- function(cur, t) { i <- findInterval(t, cur$time); if (i == 0) cur[NA_integer_, ][1, ] else cur[i, ] }
cond_q <- function(cur, state, p, tau) {
  ci <- cur[[state]][cur$time <= tau]; tt <- cur$time[cur$time <= tau]
  if (!length(ci) || max(ci) <= 0) return(rep(NA_real_, length(p)))
  Fc <- ci / max(ci); sapply(p, function(pp) tt[which(Fc >= pp - 1e-12)[1]])
}
tau_of <- function(cur) { ok <- cur$time[cur$n_risk >= tau_risk]; if (length(ok)) max(ok) else max(cur$time) }
P <- c(0.05, 0.25, 0.5, 0.75, 0.95)
estimate <- function(td, tau = NULL) {
  td <- td[!is.na(td$time) & !is.na(td$ev), ]
  cur <- aj_curve(td$time, td$ev); if (is.null(tau)) tau <- tau_of(cur)
  nd <- sum(td$ev == "died", na.rm = TRUE); nr <- sum(td$ev == "recovered", na.rm = TRUE)
  qd <- if (nd >= min_n) cond_q(cur, "died", P, tau) else rep(NA_real_, length(P))
  qr <- if (nr >= min_n) cond_q(cur, "recovered", P, tau) else rep(NA_real_, length(P))
  ft <- at_time(cur, tau)
  list(cur = cur, tau = tau, qd = qd, qr = qr, cif_d = ft$died, cif_r = ft$recovered, nd = nd, nr = nr)
}
boot_est <- function(td, B, tau) {
  if (B <= 0) return(NULL)
  t(replicate(B, { e <- estimate(td[sample.int(nrow(td), replace = TRUE), ], tau); c(e$qd, e$qr, e$cif_d, e$cif_r) }))
}
ci_str <- function(est, lo, hi, digits = 1) ifelse(is.na(est), "", sprintf(paste0("%.", digits, "f-%.", digits, "f"), lo, hi))
tdf <- function(x) x[x$cat %in% c("event", "pending"), ]

# ============================================================================= primary analysis
main_rows <- list(); E <- list()
for (pn in names(pops)) run_section(paste0("primary AJ analysis: ", pn), {
  sub <- tdf(build(pops[[pn]], S0))
  if (sum(sub$cat == "event") < min_n) { say("Population ", pn, ": fewer than ", min_n, " events; time-to-event analysis not done."); stop("too few events") }
  e <- estimate(sub); bt <- boot_est(sub, B, e$tau); k <- length(P)
  lo <- if (!is.null(bt)) apply(bt, 2, quantile, 0.025, na.rm = TRUE) else rep(NA, 2 * k + 2)
  hi <- if (!is.null(bt)) apply(bt, 2, quantile, 0.975, na.rm = TRUE) else rep(NA, 2 * k + 2)
  for (oc in c("died", "recovered")) {
    j <- if (oc == "died") 0 else k; est <- if (oc == "died") e$qd else e$qr
    x <- sub$delay_use[sub$cat == "event" & sub$outcome_use == oc]
    cif <- if (oc == "died") e$cif_d else e$cif_r; jc <- 2 * k + if (oc == "died") 1 else 2
    main_rows[[length(main_rows) + 1]] <- data.frame(population = pn, outcome = oc,
      method = c("naive complete-case (biased short)", "Aalen-Johansen, pending censored"),
      n_events = length(x), n_pending_censored = sum(sub$cat == "pending"),
      p05 = c(qfun(x, .05), est[1]), p05_ci = c("", ci_str(est[1], lo[j + 1], hi[j + 1])),
      p25 = c(qfun(x, .25), est[2]), p25_ci = c("", ci_str(est[2], lo[j + 2], hi[j + 2])),
      median = c(qfun(x, .5), est[3]), median_ci = c("", ci_str(est[3], lo[j + 3], hi[j + 3])),
      p75 = c(qfun(x, .75), est[4]), p75_ci = c("", ci_str(est[4], lo[j + 4], hi[j + 4])),
      p95 = c(qfun(x, .95), est[5]), p95_ci = c("", ci_str(est[5], lo[j + 5], hi[j + 5])),
      mean = c(if (length(x) >= min_n) mean(x) else NA, NA),
      cum_incidence_pct_at_tau = c(NA, 100 * cif), cum_incidence_ci = c("", ci_str(cif, 100 * lo[jc], 100 * hi[jc], 2)),
      tau_days = c(NA, e$tau), n_boot = c(NA, B),
      note = c("", "quantiles conditional on the outcome occurring by tau; tau fixed in bootstrap"))
  }
  hz <- do.call(rbind, lapply(horizons, function(h) { r <- at_time(e$cur, h); data.frame(population = pn, day = h, n_at_risk = r$n_risk,
    cif_died_pct = 100 * r$died, died_lo = 100 * r$died_lo, died_hi = 100 * r$died_hi,
    cif_recovered_pct = 100 * r$recovered, rec_lo = 100 * r$rec_lo, rec_hi = 100 * r$rec_hi) }))
  hz$note <- ifelse(is.na(hz$n_at_risk) | hz$n_at_risk < tau_risk | hz$day > e$tau, paste0("beyond tau (fewer than ", tau_risk, " at risk); unreliable"), "")
  wcsv(hz, paste0("cumulative_incidence_", pn, ".csv")); wcsv(e$cur, paste0("aj_curve_", pn, ".csv"))
  km <- survfit(Surv(sub$time, sub$ev != "censor") ~ 1); kq <- quantile(km, c(.25, .5, .75))
  results[[pn]] <- list(n_records = sum(pops[[pn]] & !d$xdup_drop), n_analysed = nrow(sub), n_died = e$nd, n_recovered = e$nr,
                         n_pending = sum(sub$cat == "pending"), tau = e$tau, cif_died_at_tau = e$cif_d, cif_recovered_at_tau = e$cif_r,
                         km_time_to_any_outcome = list(median = unname(kq$quantile[2]), lower = unname(kq$lower[2]), upper = unname(kq$upper[2])))
  E[[pn]] <- list(e = e, sub = sub, lo = lo, hi = hi)
  say("Population ", pn, ": ", nrow(sub), " analysed (", e$nd, " died, ", e$nr, " recovered, ", sum(sub$cat == "pending"),
      " pending censored); AJ conditional median onset->death ", e$qd[3], " d, onset->recovery ", e$qr[3], " d; tau=", e$tau, " d.")
})
main_tab <- bind_rows(main_rows); wcsv(main_tab, "delay_summary.csv")
sub_main <- if (!is.null(E$confirmed)) E$confirmed$sub else NULL

# ============================================================================= completeness by onset week (every record)
run_section("completeness by onset week", {
  x <- d[pops$confirmed, ]
  wk_date <- ifelse(x$onset_ok, as.numeric(x$onset), ifelse(nz(x$reporting), as.numeric(x$reporting), NA))
  x$week <- as.Date(cut(as.Date(wk_date, origin = "1970-01-01"), "week"))
  x$status <- x$cat; x$status[x$cat == "event"] <- x$outcome[x$cat == "event"]
  x$status[!x$onset_ok] <- paste0(x$cat[!x$onset_ok], " (placed by reporting week)")
  wk <- x %>% group_by(week) %>% summarise(n = n(), died = sum(status == "died"), recovered = sum(status == "recovered"), pending = sum(status == "pending"),
    outcome_without_date = sum(cat == "no_date"), date_without_outcome = sum(cat == "no_outcome"), onset_missing_or_invalid = sum(!onset_ok),
    other_excluded = n - died - recovered - pending - outcome_without_date - date_without_outcome - onset_missing_or_invalid,
    pct_outcome_known = round(100 * mean(!is.na(outcome)), 1),
    naive_median_death = if (sum(cat == "event" & outcome %in% "died") >= min_n) median(delay[cat == "event" & outcome %in% "died"]) else NA,
    n_death_delays = sum(cat == "event" & outcome %in% "died"),
    naive_median_recovery = if (sum(cat == "event" & outcome %in% "recovered") >= min_n) median(delay[cat == "event" & outcome %in% "recovered"]) else NA,
    n_recovery_delays = sum(cat == "event" & outcome %in% "recovered"), .groups = "drop") %>% rename(onset_week = week)
  wcsv(wk, "completeness_by_onset_week.csv")
  wl <- x %>% count(week, status) %>% filter(!is.na(week))
  p3 <- ggplot(wl, aes(week, n, fill = status)) + geom_col(position = "fill") +
    geom_text(data = wk[!is.na(wk$onset_week), ], aes(onset_week, 1.03, label = paste0("n=", n)), inherit.aes = FALSE, size = 2.6) +
    scale_y_continuous(labels = function(v) paste0(100 * v, "%")) +
    labs(x = "Week of symptom onset (Monday); records without a valid onset placed by reporting week", y = "Share of confirmed records", fill = "Status",
         title = "Outcome completeness by onset week, every confirmed record", subtitle = paste0("Extract covers to ", censor_date)) + theme_minimal(base_size = 10)
  ggsave(file.path(outdir, "figures", "outcome_completeness_by_week.png"), p3, width = 11, height = 5, dpi = 150)
})

# ============================================================================= complete-follow-up cohort and W
W <- NA; flagged_rows <- unique(unlist(lapply(issues, function(z) z$row[z$severity %in% "error" | grepl("^outcome date on a heaped day|^outcome date equals|^onset-to-", z$issue)])))
run_section("complete-follow-up window", {
  ev <- sub_main[sub_main$cat == "event" & !sub_main$row %in% flagged_rows, ]
  W <- if (!is.na(opt$`followup-days`)) as.numeric(opt$`followup-days`) else min(60, max(28, ceiling(as.numeric(quantile(ev$delay_use, 0.99)))))
  coh <- sub_main[sub_main$fu >= W, ]
  results$complete_followup_cohort <- list(window_days = W, onset_cutoff = as.character(censor_date - W), n = nrow(coh),
    n_died = sum(coh$ev == "died"), n_recovered = sum(coh$ev == "recovered"), n_pending = sum(coh$cat == "pending"),
    pct_flagged_records = round(100 * mean(coh$row %in% flagged_rows), 1))
  say("Complete-follow-up cohort (onset <= ", censor_date - W, ", W = ", W, " d from p99 of unflagged delays, bounded 28-60): n=", nrow(coh), ", ",
      sum(coh$cat == "pending"), " pending, ", round(100 * mean(coh$row %in% flagged_rows), 1), "% flagged records.")
})

# ============================================================================= parametric fits
dists <- list(
  gamma   = list(p = function(x, a, b) pgamma(x, shape = exp(a), rate = exp(b)), lab = c("shape", "rate"), tr = function(a, b) c(exp(a), exp(b)),
                 q = function(pp, a, b) qgamma(pp, shape = exp(a), rate = exp(b)), m = function(a, b) exp(a) / exp(b),
                 st = function(x) { m <- mean(x); v <- var(x); c(log(m^2 / v), log(m / v)) }),
  lnorm   = list(p = function(x, a, b) plnorm(x, a, exp(b)), lab = c("meanlog", "sdlog"), tr = function(a, b) c(a, exp(b)),
                 q = function(pp, a, b) qlnorm(pp, a, exp(b)), m = function(a, b) exp(a + exp(b)^2 / 2),
                 st = function(x) c(mean(log(x)), log(sd(log(x))))),
  weibull = list(p = function(x, a, b) pweibull(x, shape = exp(a), scale = exp(b)), lab = c("shape", "scale"), tr = function(a, b) c(exp(a), exp(b)),
                 q = function(pp, a, b) qweibull(pp, shape = exp(a), scale = exp(b)), m = function(a, b) exp(b) * gamma(1 + 1 / exp(a)),
                 st = function(x) c(log(1.5), log(mean(x) * 1.1))))
# likelihood term [F(d+1)-F(d)] / F(T+1), T = censor date - onset (right truncation), aggregated over (d, T)
fit_trunc <- function(x, Tm, dz) {
  k <- x * 100000 + Tm; w <- rowsum(rep(1, length(k)), k); kk <- as.numeric(rownames(w)); xx <- kk %/% 100000; TT <- kk %% 100000; w <- as.vector(w)
  nll <- function(th) { pr <- dz$p(xx + 1, th[1], th[2]) - dz$p(xx, th[1], th[2]); den <- dz$p(TT + 1, th[1], th[2])
    v <- -sum(w * (log(pmax(pr, 1e-300)) - log(pmax(den, 1e-300)))); if (is.finite(v)) v else 1e300 }
  st <- tryCatch(dz$st(x + 0.5), error = function(e) c(1, 1)); st[!is.finite(st)] <- 0
  o <- tryCatch(optim(st, nll, method = "Nelder-Mead", control = list(maxit = 2000)), error = function(e) NULL)
  if (is.null(o) || o$convergence != 0) return(NULL)
  list(th = o$par, aic = 2 * o$value + 4)
}
fit_tab <- data.frame()
run_section("parametric fits", {
  evs <- sub_main[sub_main$cat == "event", ]; rows <- list()
  for (oc in c("died", "recovered")) {
    x <- evs$delay_use[evs$outcome_use == oc]; Tm <- evs$fu[evs$outcome_use == oc]
    if (length(x) < max(min_n, 20)) { say("Parametric fit for ", oc, ": n=", length(x), " (< ", max(min_n, 20), "); not fitted."); next }
    for (dn in names(dists)) {
      dz <- dists[[dn]]; f <- fit_trunc(x, Tm, dz)
      if (is.null(f)) { say("Parametric fit ", dn, " for ", oc, " did not converge."); next }
      summ <- function(th) c(dz$tr(th[1], th[2]), dz$m(th[1], th[2]), dz$q(c(.5, .95), th[1], th[2]))
      pt <- summ(f$th)
      bs <- if (B > 0) t(replicate(B, { k <- sample.int(length(x), replace = TRUE); g <- fit_trunc(x[k], Tm[k], dz); if (is.null(g)) rep(NA, 5) else summ(g$th) })) else NULL
      ci <- function(j) if (is.null(bs)) "" else sprintf("%.2f-%.2f", quantile(bs[, j], .025, na.rm = TRUE), quantile(bs[, j], .975, na.rm = TRUE))
      hi97 <- function(j) if (is.null(bs)) NA else quantile(bs[, j], .975, na.rm = TRUE)
      rows[[length(rows) + 1]] <- data.frame(outcome = oc, n = length(x), max_observed_delay = max(x), distribution = dn, aic = f$aic,
        param1 = dz$lab[1], value1 = pt[1], ci1 = ci(1), param2 = dz$lab[2], value2 = pt[2], ci2 = ci(2),
        mean = pt[3], mean_ci = ci(3), median = pt[4], median_ci = ci(4), p95 = pt[5], p95_ci = ci(5),
        mean_ci_upper = hi97(3), median_ci_upper = hi97(4), n_boot = B, n_boot_converged = if (is.null(bs)) 0 else sum(!is.na(bs[, 1])),
        method = "right-truncation-adjusted, daily interval-censored MLE; bootstrap CI")
    }
  }
  fit_tab <- bind_rows(rows)
  if (nrow(fit_tab)) fit_tab <- fit_tab %>% group_by(outcome) %>% mutate(delta_aic = aic - min(aic)) %>% ungroup() %>% as.data.frame()
  wcsv(fit_tab, "parametric_fits.csv")
})

# ============================================================================= by age group
run_section("by age group", {
  s0 <- sub_main; s0$age_grp <- cut(s0$age, age_breaks, right = FALSE); rows <- list()
  for (ag in c(levels(s0$age_grp), "missing")) {
    s <- if (ag == "missing") s0[is.na(s0$age_grp), ] else s0[s0$age_grp %in% ag, ]
    if (!nrow(s)) next
    nd <- sum(s$ev == "died"); e2 <- if (sum(s$ev != "censor") > 0) estimate(s) else NULL
    rows[[length(rows) + 1]] <- data.frame(age_group = ag, n = nrow(s), died = nd, recovered = sum(s$ev == "recovered"), pending = sum(s$ev == "censor"),
      cif_died_pct_at_tau = if (!is.null(e2)) round(100 * e2$cif_d, 2) else NA, tau = if (!is.null(e2)) e2$tau else NA,
      median_onset_death = if (!is.null(e2)) e2$qd[3] else NA, median_onset_recovery = if (!is.null(e2)) e2$qr[3] else NA,
      note = ifelse(nd < min_n, paste0("deaths < ", min_n, ": death-delay quantiles not estimated"), ""))
  }
  wcsv(bind_rows(rows), "by_age_group_confirmed.csv")
})

# ============================================================================= delay by onset period (time trend)
run_section("delay by onset period", {
  s <- sub_main; brk <- seq(censor_date + 1, min(s$onset_use) - 14, by = "-14 days")
  s$period <- cut(as.numeric(s$onset_use), sort(as.numeric(brk)), right = FALSE, labels = FALSE)
  rows <- list(); lv <- sort(as.numeric(brk))
  for (pi in sort(unique(s$period))) { x <- s[s$period == pi, ]; if (nrow(x) < 30) next
    st <- as.Date(lv[pi], origin = "1970-01-01"); e2 <- estimate(x); km <- survfit(Surv(x$time, x$ev != "censor") ~ 1); kq <- quantile(km, .5)
    c14 <- at_time(e2$cur, 14)
    rows[[length(rows) + 1]] <- data.frame(onset_from = st, onset_to = st + 13, n = nrow(x), died = e2$nd, recovered = e2$nr, pending = sum(x$ev == "censor"),
      min_followup_days = min(x$fu), km_median_time_to_any_outcome = unname(kq$quantile), km_ci = paste0(unname(kq$lower), "-", unname(kq$upper)),
      cif_recovered_pct_day14 = if (min(x$fu) >= 14) round(100 * c14$recovered, 1) else NA, cif_died_pct_day14 = if (min(x$fu) >= 14) round(100 * c14$died, 2) else NA,
      aj_median_recovery = e2$qr[3], aj_median_death = e2$qd[3], tau = e2$tau,
      note = if (min(x$fu) < 28) "incomplete follow-up: medians conditional on short tau" else "") }
  pt <- bind_rows(rows); wcsv(pt, "delay_by_onset_period.csv")
  full <- pt[!is.na(pt$cif_recovered_pct_day14) & pt$n >= 50, ]
  rng <- if (nrow(full) >= 2) diff(range(full$cif_recovered_pct_day14)) else NA
  add_check("change in delay over time (onset periods)", if (!is.na(rng) && rng > 20) "FLAG" else if (is.na(rng)) "not run" else "ok", NA,
            if (is.na(rng)) "fewer than 2 periods with >= 14 d follow-up" else paste0("recovery CIF at day 14 ranges ", round(min(full$cif_recovered_pct_day14)), "-", round(max(full$cif_recovered_pct_day14)), "% across onset periods"),
            "delay_by_onset_period.csv")
})

# ============================================================================= sensitivity analyses
sens_rows <- list()
sens <- function(label, sel, s, note = "") {
  r <- tryCatch({
    x <- build(sel, s); sub <- tdf(x)
    if (sum(sub$cat == "event") < min_n) stop("fewer than min-n events")
    e <- estimate(sub)
    data.frame(scenario = label, n_analysed = nrow(sub), died = e$nd, recovered = e$nr, pending = sum(sub$ev == "censor"),
               median_onset_death = e$qd[3], p25_death = e$qd[2], p75_death = e$qd[4], p95_death = e$qd[5],
               median_onset_recovery = e$qr[3], p25_recovery = e$qr[2], p75_recovery = e$qr[4], p95_recovery = e$qr[5],
               cif_died_pct_at_tau = round(100 * e$cif_d, 3), cif_recovered_pct_at_tau = round(100 * e$cif_r, 2), tau = e$tau, note = note)
  }, error = function(err) { say("Sensitivity scenario failed: ", label, ": ", conditionMessage(err)); data.frame(scenario = label, note = paste("FAILED:", conditionMessage(err))) })
  sens_rows[[length(sens_rows) + 1]] <<- r
}
run_section("sensitivity analyses", {
  C <- pops$confirmed; cc <- d$cat[C]
  sens("Primary: confirmed, AJ, pending censored", C, S0)
  sens("Complete cases only (pending dropped; biased)", C & d$cat == "event" & !d$xdup_drop, S0, "pending cases dropped")
  if (!is.na(W)) sens(paste0("Complete-follow-up cohort (onset <= censor - ", W, " d)"), C & d$onset_ok & as.numeric(censor_date - d$onset) >= W, S0)
  if (any(cc == "no_date")) { sens(paste0("+ ", sum(cc == "no_date"), " outcome-without-date, date = earliest known date"), C, scn(nodate = "earliest"))
                              sens(paste0("+ ", sum(cc == "no_date"), " outcome-without-date, date = censor date"), C, scn(nodate = "censor")) }
  if (any(cc == "no_outcome")) { n_ <- sum(cc == "no_outcome")
    sens(paste0("+ ", n_, " date-without-outcome, censored at that date"), C, scn(nooutcome = "censor"))
    sens(paste0("+ ", n_, " date-without-outcome, all recovered"), C, scn(nooutcome = "recovered"))
    sens(paste0("+ ", n_, " date-without-outcome, all died (extreme bound)"), C, scn(nooutcome = "died")) }
  if (any(cc %in% c("no_onset", "invalid_onset", "transposed_onset")) && !is.na(rd_med))
    sens(paste0("+ missing/invalid onset imputed as reporting - ", rd_med, " d (median reporting delay)"), C, scn(impute_onset = TRUE))
  if (any(cc == "too_long")) sens(paste0("+ ", sum(cc == "too_long"), " delays > ", max_delay, " d kept (recognised outcomes only)"), C, scn(keep_long = TRUE))
  if (any(cc == "early_onset")) sens(paste0("+ ", sum(cc == "early_onset"), " early onsets (before start / isolated) included"), C, scn(keep_early = TRUE))
  if (any(d$tr_onset[C])) sens(paste0("Transposed onsets corrected by swapping day/month (", sum(d$tr_onset[C]), ")"), C, scn(swap_onset = TRUE))
  if (any(d$tr_outcome[C])) sens(paste0("Transposed outcome dates corrected (", sum(d$tr_outcome[C]), ")"), C, scn(swap_outcome = TRUE))
  if (any(d$xdup_drop[C] | d$xdup_kept[C])) sens(paste0("Cross-id duplicates kept as given (", sum(d$xdup_drop[C]), " extra copies)"), C, scn(keep_crossid = TRUE), "as-given data")
  if (any(d$heap[C])) { n_ <- sum(d$heap[C] & cc == "event")
    sens(paste0("Suspect outcome dates (heaped / = entry date) (", n_, ") set to midpoint of earliest possible date and recorded date"), C, scn(heap = "midpoint"))
    sens(paste0("Suspect outcome dates (heaped / = entry date) (", n_, ") set to earliest possible date (onset/admission)"), C, scn(heap = "earliest"))
    sens(paste0("Suspect-date records (", n_, ") dropped (biases death CIF low)"), C, scn(heap = "drop")) }
  if (any(!is.na(d$unit_cdate[C]))) {
    sens(paste0("Units with recording gaps: unit-specific censor date (", paste(paste0(flagged_units$unit, " ", flagged_units$last_date), collapse = ", "), ")"), C, scn(admin_units = TRUE))
  }
  if (any(!is.na(d$unit_cdate[C]) | d$unit_suspect[C])) sens(paste0("Flagged units (recording gaps, delay or date-equality outliers) excluded (", sum(!is.na(d$unit_cdate[C]) | d$unit_suspect[C]), " records)"), C, scn(exclude_units = TRUE))
  if (any(d$stale[C])) sens(paste0("Stale pending (", sum(d$stale[C]), ") censored at last known date"), C, scn(stale = "lastinfo"))
  if (any(d$notif_sig[C])) sens(paste0("- ", sum(d$notif_sig[C]), " records with notification signature removed"), C, scn(drop = seq_len(n0) %in% d$row[d$notif_sig]))
  if (any(d$dup_conflict_flag[C])) sens(paste0("- ", sum(d$dup_conflict_flag[C]), " merged duplicates with conflicting values removed"), C, scn(drop = seq_len(n0) %in% d$row[d$dup_conflict_flag]))
  if (any(d$possible_dup[C])) sens(paste0("- ", sum(d$possible_dup[C]), " unmerged possible duplicates removed"), C, scn(drop = seq_len(n0) %in% d$row[d$possible_dup]))
  flg <- any(d$tr_onset[C] | d$tr_outcome[C] | d$heap[C] | !is.na(d$unit_cdate[C]) | d$stale[C])
  if (flg) sens("All flagged problems corrected together (swaps, heaped dates midpoint, unit censor dates, stale pending)", C,
                scn(swap_onset = TRUE, swap_outcome = TRUE, heap = "midpoint", admin_units = TRUE, stale = "lastinfo"))
  sens("Confirmed + suspected", pops$confirmed_suspected, S0)
})
sens_tab <- bind_rows(sens_rows); run_section("write sensitivity table", wcsv(sens_tab, "sensitivity_analyses.csv"))

# ============================================================================= excluded vs analysed
run_section("excluded vs analysed", {
  x <- d[pops$confirmed, ]; x$group <- ifelse(x$cat %in% c("event", "pending"), paste0("analysed: ", x$cat), paste0("excluded: ", x$cat))
  ex <- x %>% group_by(group) %>% summarise(n = n(), median_age = median(age, na.rm = TRUE), pct_age_under15 = round(100 * mean(age < 15, na.rm = TRUE), 1),
    pct_female = round(100 * mean(sex %in% c("f", "female", "woman"), na.rm = TRUE), 1), median_onset = as.character(median(onset[onset_ok])),
    median_reporting = as.character(median(reporting, na.rm = TRUE)), pct_died = round(100 * mean(outcome %in% "died"), 2),
    pct_admitted = round(100 * mean(!is.na(admission)), 1), .groups = "drop")
  wcsv(ex, "excluded_vs_analysed_confirmed.csv")
  if (length(units_avail)) {
    u <- if ("zone" %in% units_avail) "zone" else units_avail[1]
    x$unit <- uval(u, which(pops$confirmed))
    cu <- x %>% group_by(unit) %>% summarise(n = n(), analysed = sum(cat %in% c("event", "pending")), pct_excluded = round(100 * mean(!cat %in% c("event", "pending")), 1),
      no_date = sum(cat == "no_date"), no_outcome = sum(cat == "no_outcome"), no_or_invalid_onset = sum(cat %in% c("no_onset", "invalid_onset", "transposed_onset", "early_onset")),
      crossid_duplicate = sum(cat == "crossid_duplicate"), pct_pending = round(100 * mean(cat == "pending"), 1), .groups = "drop")
    names(cu)[1] <- unit_label[[u]]; wcsv(cu, "categories_by_unit_confirmed.csv")
  }
})

# ============================================================================= hospital pathway (optional)
if (has_adm) run_section("hospital pathway", {
  conf <- d[pops$confirmed & !d$xdup_drop, ]
  h <- conf[conf$onset_ok & !conf$early & !conf$tr_onset & !is.na(conf$admission) & conf$admission >= conf$onset & conf$admission <= censor_date &
            !(conf$doc_ok & conf$admission > conf$date_outcome), ]
  oa <- as.numeric(h$admission - h$onset)
  hosp <- list(n_admitted_valid = nrow(h), onset_to_admission = list(n = length(oa), median = qfun(oa, .5), p25 = qfun(oa, .25), p75 = qfun(oa, .75)),
               deaths_total = sum(conf$outcome %in% "died"), deaths_without_admission = sum(conf$outcome %in% "died" & is.na(conf$admission)))
  hh <- h[h$cat %in% c("event", "pending"), ]
  if (sum(hh$cat == "event") >= min_n) {
    td_h <- data.frame(time = ifelse(hh$cat == "event", as.numeric(hh$date_outcome - hh$admission), as.numeric(censor_date - hh$admission)),
                       ev = ifelse(hh$cat == "event", hh$outcome, "censor"))
    eh <- estimate(td_h)
    hosp$admission_to_outcome_AJ <- list(n = nrow(hh), died = eh$nd, recovered = eh$nr, median_death = eh$qd[3], p25_death = eh$qd[2], p75_death = eh$qd[4],
                                         median_recovery = eh$qr[3], cif_died_pct_at_tau = 100 * eh$cif_d, tau = eh$tau)
  }
  results$hospital_pathway_confirmed <- hosp
  say("Hospital pathway (confirmed): ", nrow(h), " valid admissions; ", hosp$deaths_without_admission, " of ", hosp$deaths_total, " deaths had no admission date.")
})

# ============================================================================= cross-checks and sanity bounds
cross <- data.frame()
run_section("cross-checks and sanity bounds", {
  e <- E$confirmed$e; sub <- sub_main
  first_on <- if (!is.na(start_date)) start_date else min(sub$onset_use)
  span <- as.numeric(censor_date - first_on)
  if (isTRUE(e$tau > span)) add_check("sanity: tau within outbreak span", "STOP", NA, paste0("tau ", e$tau, " d > ", span, " d from first onset to censor date: delays longer than the outbreak itself -> date errors"))
  else add_check("sanity: tau within outbreak span", "ok", NA, paste0("tau ", e$tau, " d; span ", span, " d"))
  coh <- results$complete_followup_cohort
  if (!is.null(coh)) add_check("sanity: complete-follow-up cohort not driven by flagged records", if (isTRUE(coh$pct_flagged_records > 25)) "STOP" else "ok", NA,
                               paste0(coh$pct_flagged_records, "% of the ", coh$n, " cohort records carry a warning or error; W = ", coh$window_days, " d"))
  for (oc in c("died", "recovered")) {
    aj <- if (oc == "died") e$qd[3] else e$qr[3]
    f <- fit_tab[fit_tab$outcome == oc, ]; best <- if (nrow(f)) f[which.min(f$aic), ] else NULL
    coh_d <- if (!is.na(W)) { cs <- sub[sub$fu >= W & sub$cat == "event" & sub$outcome_use == oc, ]; qfun(cs$delay_use, .5) } else NA
    early <- { cs <- sub[sub$cat == "event" & sub$outcome_use == oc & as.numeric(sub$onset_use) <= quantile(as.numeric(sub$onset_use), 0.25), ]; qfun(cs$delay_use, .5) }
    dis <- !is.null(best) && !is.na(aj) && !is.na(best$median) && abs(best$median - aj) > max(3, 0.3 * aj)
    cross <- rbind(cross, data.frame(outcome = oc, aj_median = aj, fit_best = if (is.null(best)) NA else best$distribution, fit_median = if (is.null(best)) NA else round(best$median, 1),
      fit_mean = if (is.null(best)) NA else round(best$mean, 1), complete_followup_naive_median = coh_d, earliest_quarter_onsets_naive_median = early,
      max_observed_delay = max(c(-Inf, sub$delay_use[sub$cat == "event" & sub$outcome_use == oc])), disagreement = dis))
    if (!is.null(best)) {
      add_check(paste0("cross-check AJ vs truncation fit (", oc, ")"), if (isTRUE(dis)) "STOP" else "ok", NA,
                paste0("AJ median ", aj, " d vs ", best$distribution, " fit median ", round(best$median, 1), " d",
                       if (isTRUE(dis)) " -- disagree: run the diagnostic list in SKILL.md step 5 before interpreting" else ""), "crosscheck.csv")
      big <- best$mean > max(cross$max_observed_delay[cross$outcome == oc]) || best$median > max(cross$max_observed_delay[cross$outcome == oc])
      add_check(paste0("sanity: fitted mean/median below longest observed delay (", oc, ")"), if (isTRUE(big)) "STOP" else "ok", NA,
                paste0("fit mean ", round(best$mean, 1), ", median ", round(best$median, 1), "; longest observed ", max(cross$max_observed_delay[cross$outcome == oc])))
      wide <- c(best$mean_ci_upper / best$mean, best$median_ci_upper / best$median)
      add_check(paste0("sanity: bootstrap upper limits < 10x estimate (fit, ", oc, ")"), if (any(wide > 10, na.rm = TRUE)) "STOP" else "ok", NA,
                paste0("upper/estimate ratio: mean ", round(wide[1], 1), ", median ", round(wide[2], 1)))
    }
  }
  rk <- main_tab[main_tab$population == "confirmed" & grepl("Aalen", main_tab$method), ]
  ratio <- c(); for (j in seq_len(nrow(rk))) for (q in c("p05", "p25", "median", "p75", "p95")) { v <- rk[[q]][j]; ci <- rk[[paste0(q, "_ci")]][j]
    if (!is.na(v) && v > 0 && nzchar(ci)) ratio <- c(ratio, as.numeric(sub("^.*-", "", ci)) / v) }
  add_check("sanity: AJ bootstrap upper limits < 10x estimate", if (any(ratio > 10, na.rm = TRUE)) "STOP" else "ok", NA, paste0("max upper/estimate ratio ", round(max(c(0, ratio), na.rm = TRUE), 1)))
  wcsv(cross, "crosscheck.csv")
})

# ============================================================================= figures
run_section("figures", {
  th <- theme_minimal(base_size = 11); e <- E$confirmed$e; cur <- e$cur
  cl <- rbind(data.frame(time = 0, est = 0, lo = 0, hi = 0, outcome = c("died", "recovered")),
              data.frame(time = cur$time, est = cur$died, lo = cur$died_lo, hi = cur$died_hi, outcome = "died"),
              data.frame(time = cur$time, est = cur$recovered, lo = cur$rec_lo, hi = cur$rec_hi, outcome = "recovered"))
  cl <- cl[cl$time <= e$tau, ]
  risk_t <- seq(0, e$tau, by = 7); risk_lab <- sapply(risk_t, function(t) { r <- at_time(cur, t); ifelse(is.na(r$n_risk), 0, r$n_risk) })
  p1 <- ggplot(cl, aes(time, 100 * est)) + geom_step() + geom_step(aes(y = 100 * lo), linetype = 3) + geom_step(aes(y = 100 * hi), linetype = 3) +
    facet_wrap(~outcome, scales = "free_y", labeller = labeller(outcome = c(died = paste0("Death (n events = ", e$nd, ")"), recovered = paste0("Recovery (n events = ", e$nr, ")")))) +
    scale_x_continuous(breaks = risk_t, labels = paste0(risk_t, "\n[", risk_lab, "]")) +
    labs(x = "Days since symptom onset\n[number still at risk]", y = "Cumulative incidence (%)",
         title = "Onset to outcome, confirmed cases: Aalen-Johansen cumulative incidence (95% CI dotted)",
         subtitle = paste0("Pending censored at ", censor_date, "; curves stop at tau = ", e$tau, " d (last day with >= ", tau_risk, " at risk)")) + th
  ggsave(file.path(outdir, "figures", "cumulative_incidence_confirmed.png"), p1, width = 10, height = 4.5, dpi = 150)
  ev <- sub_main[sub_main$cat == "event", ]
  labs_n <- c(died = paste0("Died (n = ", sum(ev$outcome_use == "died"), ")"), recovered = paste0("Recovered (n = ", sum(ev$outcome_use == "recovered"), ")"))
  p2 <- ggplot(ev, aes(delay_use)) + geom_histogram(binwidth = 1, boundary = -0.5) + facet_wrap(~outcome_use, scales = "free_y", labeller = labeller(outcome_use = labs_n)) +
    labs(x = "Observed days from onset to outcome", y = "Number of cases", title = "Observed onset-to-outcome delays, confirmed cases (complete records only)",
         subtitle = "Not adjusted for right-censoring: long delays under-represented for recent onsets") + th
  ggsave(file.path(outdir, "figures", "observed_delays_confirmed.png"), p2, width = 10, height = 4.5, dpi = 150)
  # observed delay vs onset date with the maximum observable delay line
  ev$heap <- d$heap[match(ev$row, d$row)]
  rngx <- range(ev$onset_use)
  p4 <- ggplot(ev, aes(onset_use, delay_use, colour = heap)) + geom_jitter(width = 0.3, height = 0.3, size = 0.6, alpha = 0.5) +
    geom_line(data = data.frame(x = seq(rngx[1], censor_date, by = "day")), aes(x, as.numeric(censor_date - x)), inherit.aes = FALSE, linetype = 2) +
    facet_wrap(~outcome_use, scales = "free_y", labeller = labeller(outcome_use = labs_n)) + scale_colour_manual(values = c(`FALSE` = "grey30", `TRUE` = "red"), name = "Heaped date") +
    labs(x = "Onset date", y = "Observed delay (days)", title = "Observed delay by onset date; dashed = longest observable delay (censor date - onset)",
         subtitle = "Points piling up on the dashed line = outcome dates set to a recent entry date") + th
  ggsave(file.path(outdir, "figures", "delay_vs_onset_date.png"), p4, width = 11, height = 5, dpi = 150)
  # outcome dates by calendar day
  od <- d[case_sel & d$doc_ok & !is.na(d$outcome), ] %>% count(date_outcome, outcome)
  p5 <- ggplot(od, aes(date_outcome, n)) + geom_col(width = 1) + facet_wrap(~outcome, ncol = 1, scales = "free_y") +
    { if (nrow(heap_days)) geom_point(data = heap_days[heap_days$scope == "all records", , drop = FALSE], aes(date, n), colour = "red", inherit.aes = FALSE) } +
    labs(x = "Outcome date", y = "Outcomes per day (cases)", title = "Outcome dates by calendar day (spikes = batch entry?)") + th
  ggsave(file.path(outdir, "figures", "outcome_dates_by_day.png"), p5, width = 10, height = 5, dpi = 150)
})

# ============================================================================= final outputs
run_section("write final outputs", write_dq(TRUE))
n_stop <- sum(checks$status == "STOP"); n_flag <- sum(checks$status == "FLAG"); n_fail <- sum(section_status$status == "FAILED")
say("SUMMARY: ", n_stop, " STOP, ", n_flag, " FLAG, ", n_fail, " failed sections. Read checks_summary.csv first.")
write_dq(TRUE)
cat("\nOutputs written to ", normalizePath(outdir), "\n", sep = "")
