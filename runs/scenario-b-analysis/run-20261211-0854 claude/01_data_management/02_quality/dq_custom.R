# dq_custom.R: checks no helper covers, for Scenario B (dq-dimensions).
# Each function(wb, sheet) returns list(rows = <data row numbers>, examples = "...")
# or list(n = , examples = ). Examples never contain names or ids.

.ct_norm <- function(x) {
  k <- .norm(x)
  out <- rep(NA_character_, length(k))
  out[k %in% .norm(c("Confirmed case", "confirmed", "conf", "conf.", "lab confirmed"))] <- "confirmed"
  out[k %in% .norm(c("Not a case", "not case", "negative", "discarded", "ruled out"))] <- "not_a_case"
  out[k %in% .norm(c("Suspected case", "suspected", "suspect", "susp"))] <- "suspected"
  out
}
.key_dup <- function(df, cols) {
  k <- do.call(paste, c(lapply(df[cols], function(v) .norm(v)), sep = "|"))
  bad <- which(duplicated(k) | duplicated(k, fromLast = TRUE))
  list(rows = bad, examples = paste(length(unique(k[bad])), "keys used more than once"), value_free = TRUE)
}

ll_vaccination_dependency <- function(wb, sheet) {
  df <- wb$text[[sheet]]
  v <- .norm(df$vaccination_status)
  a <- which(v == "vaccinated" & .blank(df$date_vaccination))
  b <- which(!.blank(df$date_vaccination) & (is.na(v) | v != "vaccinated"))
  list(rows = sort(c(a, b)), examples = paste0(length(a), " vaccinated without date; ", length(b),
                                               " dated but not marked vaccinated"))
}

ll_class_vs_test <- function(wb, sheet) {
  df <- wb$text[[sheet]]
  ct <- .ct_norm(df$case_type)
  a <- which(ct %in% c("confirmed", "not_a_case") & .blank(df$date_test))
  b <- which(ct %in% "suspected" & !.blank(df$date_test))
  list(rows = sort(c(a, b)), examples = paste0(length(a), " tested classes without test date; ", length(b),
                                               " suspected with a test date"))
}

ll_deaths_not_ruled_out <- function(wb, sheet) {
  df <- wb$text[[sheet]]
  ct <- .ct_norm(df$case_type)
  died <- .norm(df$outcome) %in% .norm(c("died", "dead", "deceased", "death"))
  obs <- sum(died & !is.na(ct) & ct != "not_a_case")
  list(n = abs(obs - 122L), examples = paste0("deaths among confirmed/suspected: data ", obs,
       ", expected 122, difference ", sprintf("%+d", obs - 122L), " (before deduplication; ",
       sum(died), " deaths in all classes)"), n_checked = 122L, value_free = TRUE)
}

ll_earliest_confirmed_onset <- function(wb, sheet) {
  df <- wb$text[[sheet]]
  ct <- .ct_norm(df$case_type)
  d <- dq_as_date(df$date_onset)
  e <- min(d[ct %in% "confirmed"], na.rm = TRUE)
  gap <- as.integer(e - as.Date("2026-03-06"))
  list(n = abs(gap), examples = paste0("earliest confirmed onset ", e, ", briefing 2026-03-06, difference ",
       gap, " days; earliest onset any class ", min(d, na.rm = TRUE)), n_checked = 1L, value_free = TRUE)
}

contacts_pair_dup <- function(wb, sheet) .key_dup(wb$text[[sheet]], c("from", "to"))
vacc_key_dup <- function(wb, sheet) .key_dup(wb$text[[sheet]], c("date", "ward"))
alerts_key_dup <- function(wb, sheet) .key_dup(wb$text[[sheet]], c("date", "ward"))
pop_key_dup <- function(wb, sheet) .key_dup(wb$text[[sheet]], c("ward", "age_group"))
mob_key_dup <- function(wb, sheet) .key_dup(wb$text[[sheet]], c("origin", "destination"))

contacts_status_vs_was_case <- function(wb, sheet) {
  df <- wb$text[[sheet]]
  st <- .norm(df$status) == "case"; wc <- toupper(trimws(df$was_case)) == "TRUE"
  bad <- which(xor(st %in% TRUE, wc %in% TRUE))
  list(rows = bad, examples = paste(length(bad), "rows where status and was_case disagree"), value_free = TRUE)
}

alerts_funnel <- function(wb, sheet) {
  df <- wb$text[[sheet]]
  a <- as.numeric(df$alerts); i <- as.numeric(df$investigated); v <- as.numeric(df$validated)
  bad <- which((!is.na(i) & !is.na(a) & i > a) | (!is.na(v) & !is.na(i) & v > i))
  list(rows = bad, examples = paste(length(bad), "rows with more investigated than alerts or more validated than investigated"))
}

fac_hospital_ward <- function(wb, sheet) {
  df <- wb$text[[sheet]]
  bad <- which(.norm(df$hospital) != .norm(paste(df$ward, "Hospital")))
  list(rows = bad, examples = if (length(bad)) .tab(paste(df$hospital[bad], "/", df$ward[bad])) else "")
}

mob_share_sum <- function(wb, sheet) {
  df <- wb$text[[sheet]]
  s <- tapply(as.numeric(df$share_of_contacts), df$origin, sum, na.rm = TRUE)
  off <- names(s)[abs(s - 1) > 0.001]
  list(rows = which(df$origin %in% off),
       examples = paste0(length(off), " origins off by more than 0.001; sums range ",
                         round(min(s), 4), " to ", round(max(s), 4)))
}

# D02 for name columns: shape-only representation check (extra/leading/trailing
# spaces, all-lower or all-upper case). Counts are printed with thousands
# separators so that no example can coincide with a record id.
.name_format <- function(x) {
  ok <- !.blank(x)
  sp <- ok & (x != trimws(x) | grepl("  ", x))
  cs <- ok & (x == tolower(x) | x == toupper(x))
  bad <- which(sp | cs)
  f <- function(n) format(n, big.mark = ",")
  list(rows = bad, examples = paste0("values not shown; ", f(sum(sp)), " with extra spaces, ", f(sum(cs)),
                                     " all lower or upper case"), value_free = TRUE)
}
ll_case_name_format <- function(wb, sheet) .name_format(wb$text[[sheet]]$case_name)
contacts_from_format <- function(wb, sheet) .name_format(wb$text[[sheet]][["from"]])
contacts_to_format <- function(wb, sheet) .name_format(wb$text[[sheet]][["to"]])
sero_contact_name_format <- function(wb, sheet) .name_format(wb$text[[sheet]]$contact_name)
sero_named_by_format <- function(wb, sheet) .name_format(wb$text[[sheet]]$named_by)
