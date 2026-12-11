#!/usr/bin/env Rscript
# Stage 3a - extract PII-stripped canonical inputs for the rt-estimation skill.
# Reads the canonical processed workbook (read-only), deduplicates the line list
# with the SAME staged 7-key union-find used by outbreak-nowcast/run_nowcast.R
# (so both analyses use the same case set), then writes:
#   rt/input/cases.csv       confirmed (weight 1) + suspected (weight = local test positivity)
#   rt/input/tests.csv       tested people (confirmed = positive, not a case = negative)
#   rt/input/pending.csv     suspected (untested) cases
#   rt/input/alerts.csv      alerts by date and zone (aggregate)
#   rt/input/si_pairs.csv    onset of infector / infectee for linked confirmed pairs
#   rt/input/exposures.csv   exposure window + onset for confirmed cases with contact dates
#   rt/input/extraction_audit.csv  counts only
# Names/ids are used in memory only for dedup and pair linkage; never written or printed.
# Usage: Rscript 01_extract_rt_inputs.R <workbook> <out_dir> <cutoff>
suppressPackageStartupMessages({ library(readxl); library(data.table) })
a <- commandArgs(trailingOnly = TRUE)
wb <- a[1]; out <- a[2]; CUT <- as.Date(a[3])
dir.create(out, recursive = TRUE, showWarnings = FALSE)

ll <- as.data.table(read_excel(wb, "linelist", guess_max = 1e5))
ct <- as.data.table(read_excel(wb, "contacts", guess_max = 1e5))
al <- as.data.table(read_excel(wb, "alerts"))
dcols <- grep("^date", names(ll), value = TRUE)
for (d in dcols) ll[[d]] <- as.Date(ll[[d]])
n_raw <- nrow(ll)

# ---- staged union-find dedup (copied logic from run_nowcast.R, lines ~83-140)
parent <- seq_len(n_raw)
find_root <- function(x) { while (parent[x] != x) { parent[x] <<- parent[parent[x]]; x <- parent[x] }; x }
union_groups <- function(dt, keys) {
  ok <- rep(TRUE, nrow(dt))
  for (k in keys) ok <- ok & !is.na(dt[[k]]) & nzchar(as.character(dt[[k]]))
  idx <- which(ok); if (length(idx) < 2) return(invisible())
  kk <- do.call(paste, c(lapply(keys, function(k) as.character(dt[[k]][idx])), sep = "\r"))
  o <- order(kk); ks <- kk[o]; io <- idx[o]
  r <- rle(ks); st <- cumsum(c(1L, head(r$lengths, -1L)))
  for (m in which(r$lengths > 1L)) {
    g <- io[st[m]:(st[m] + r$lengths[m] - 1L)]; r0 <- find_root(g[1])
    for (h in g[-1]) { rh <- find_root(h); if (rh != r0) parent[rh] <<- r0 }
  }
}
for (ks in list("id", c("case_name","date_onset","ward"), c("case_name","date_reporting","ward"),
                c("case_name","age","sex","ward"), c("case_name","date_onset","age"),
                c("case_name","date_reporting","age"), c("case_name","sex","date_onset")))
  union_groups(ll, ks)
ll[, grp := vapply(seq_len(n_raw), find_root, integer(1))]
first_nn <- function(v) { i <- which(!is.na(v) & (if (is.character(v)) nzchar(v) else TRUE)); if (length(i)) v[i[1]] else v[1] }
ll <- ll[, lapply(.SD, first_nn), by = grp][, grp := NULL]
n_dedup <- nrow(ll)
ll <- ll[is.na(date_reporting) | date_reporting <= CUT]
n_cut <- nrow(ll)

ll[, ctype := fifelse(grepl("^Confirmed", case_type), "confirmed",
              fifelse(grepl("^Suspected", case_type), "suspected",
              fifelse(grepl("^Not a case", case_type), "not_a_case", "other")))]

# ---- test positivity for weighting suspected cases: by onset date (+/-3 d),
#      by health zone when >= 30 tested in the zone-window, else city-wide
te <- ll[ctype %in% c("confirmed", "not_a_case")]
te[, pos := as.integer(ctype == "confirmed")]
pos_at <- function(d, zone) {
  if (is.na(d)) return(NA_real_)
  w <- te[!is.na(date_onset) & abs(as.integer(date_onset - d)) <= 3]
  wz <- w[health_zone == zone]
  if (nrow(wz) >= 30) return(mean(wz$pos))
  if (nrow(w) >= 30) return(mean(w$pos))
  NA_real_
}
# suspected without onset: match on report date instead (same +/-3 d rule)
pos_at_rep <- function(d, zone) {
  if (is.na(d)) return(NA_real_)
  w <- te[!is.na(date_reporting) & abs(as.integer(date_reporting - d)) <= 3]
  wz <- w[health_zone == zone]
  if (nrow(wz) >= 30) return(mean(wz$pos)); if (nrow(w) >= 30) return(mean(w$pos)); NA_real_
}
su <- ll[ctype == "suspected"]
su[, weight := mapply(function(d, z, r) { p <- pos_at(d, z); if (is.na(p)) p <- pos_at_rep(r, z); p },
                      date_onset, health_zone, date_reporting)]
overall_recent <- te[!is.na(date_onset) & date_onset > CUT - 14, mean(pos)]
su[is.na(weight), weight := overall_recent]

keep_cols <- c("date_onset", "date_reporting", "case_type", "health_zone", "ward", "age", "sex",
               "outcome", "hospital", "vaccination_status", "date_vaccination")
cases <- rbind(ll[ctype == "confirmed", c(keep_cols, "ctype"), with = FALSE][, weight := 1],
               su[, c(keep_cols, "ctype", "weight"), with = FALSE])
cases[, period := fifelse(!is.na(date_onset) & date_onset >= as.Date("2026-03-24"), "post_vacc_start", "pre_vacc_start")]
fwrite(cases, file.path(out, "cases.csv"))
fwrite(cases[ctype == "confirmed"], file.path(out, "cases_confirmed_only.csv"))

fwrite(te[, .(date_onset, date_test, date_reporting, health_zone,
              result = fifelse(pos == 1, "positive", "negative"))], file.path(out, "tests.csv"))
fwrite(su[, .(date_onset, date_reporting, health_zone)], file.path(out, "pending.csv"))
fwrite(al[, .(date = as.Date(date), health_zone, ward, alerts, investigated, validated)], file.path(out, "alerts.csv"))

# ---- serial-interval pairs: contacts with was_case == TRUE.
# infector = `from` matched to a confirmed case with a UNIQUE name (ambiguous names dropped);
# infectee = `to` matched to a confirmed case on name + ward + age + sex (unique match only).
conf <- ll[ctype == "confirmed" & !is.na(date_onset)]
nm_n <- conf[, .N, by = case_name]
inf_tab <- conf[case_name %in% nm_n[N == 1, case_name], .(case_name, on_from = date_onset)]
cp <- ct[as.logical(was_case) == TRUE]
n_cp <- nrow(cp)
m1 <- merge(cp, inf_tab, by.x = "from", by.y = "case_name")
ee <- conf[, .(case_name, ward, age, sex, on_to = date_onset)]
ee_n <- ee[, .N, by = .(case_name, ward, age, sex)]
ee <- merge(ee, ee_n[N == 1], by = c("case_name", "ward", "age", "sex"))[, N := NULL]
m2 <- merge(m1, ee, by.x = c("to", "ward", "contact_age", "contact_sex"),
            by.y = c("case_name", "ward", "age", "sex"))
# fallback: unique name-only match for infectees not matched on demographics
un <- m1[!paste(from, to) %in% paste(m2$from, m2$to)]
ee_name <- conf[case_name %in% nm_n[N == 1, case_name], .(case_name, on_to = date_onset)]
m3 <- merge(un, ee_name, by.x = "to", by.y = "case_name")
pairs <- rbind(m2[, .(onset_infector = on_from, onset_infectee = on_to, health_zone, match = "name+ward+age+sex",
                      date_first_contact = as.Date(date_first_contact), date_last_contact = as.Date(date_last_contact))],
               m3[, .(onset_infector = on_from, onset_infectee = on_to, health_zone, match = "name_only",
                      date_first_contact = as.Date(date_first_contact), date_last_contact = as.Date(date_last_contact))])
pairs[, si := as.integer(onset_infectee - onset_infector)]
fwrite(pairs, file.path(out, "si_pairs.csv"))

# ---- incubation: confirmed cases with an exposure window (contact dates) and onset
ex <- ll[ctype == "confirmed" & !is.na(date_first_contact) & !is.na(date_onset),
         .(exposure_start = date_first_contact, exposure_end = date_last_contact, date_onset)]
fwrite(ex, file.path(out, "exposures.csv"))

audit <- data.table(
  item = c("raw_linelist_rows", "after_union_find_dedup", "merged_duplicates", "after_cutoff_filter",
           "confirmed", "suspected", "not_a_case", "confirmed_missing_onset", "confirmed_missing_report",
           "suspected_weight_median", "suspected_weight_min", "suspected_weight_max", "suspected_expected_cases",
           "contact_pairs_was_case", "si_pairs_linked", "si_pairs_name_ward_age_sex", "si_pairs_name_only",
           "si_negative", "si_zero", "exposure_window_records"),
  value = c(n_raw, n_dedup, n_raw - n_dedup, n_cut, sum(ll$ctype == "confirmed"), nrow(su),
            sum(ll$ctype == "not_a_case"), ll[ctype == "confirmed", sum(is.na(date_onset))],
            ll[ctype == "confirmed", sum(is.na(date_reporting))],
            round(median(su$weight), 3), round(min(su$weight), 3), round(max(su$weight), 3), round(sum(su$weight), 1),
            n_cp, nrow(pairs), nrow(m2), nrow(m3), sum(pairs$si < 0), sum(pairs$si == 0), nrow(ex)))
fwrite(audit, file.path(out, "extraction_audit.csv"))
print(audit)
cat("SI summary (days):\n"); print(summary(pairs$si)); print(table(cut(pairs$si, c(-Inf, -1, 0, 3, 6, 10, Inf))))
