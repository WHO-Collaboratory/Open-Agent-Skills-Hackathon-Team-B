#!/usr/bin/env Rscript
# Stage 3b - Vaccine effectiveness & campaign impact (Scenario B, pandemic influenza A(H5N12), Kirmi City)
# Follows .agents/skills/vaccine-effectiveness/SKILL.md (no bundled scripts; own implementation).
# Run from repo root:
#   Rscript runs/scenario-b-analysis/run-20261211-0854/03_modelling/scripts_3b/01_ve_analysis.R
# PRIVACY: names / ids are used only in memory for de-duplication and record linkage.
#          No name/id column or value is ever written to disk or printed.

suppressPackageStartupMessages({
  library(data.table); library(readxl); library(ggplot2); library(sandwich); library(lmtest); library(EpiEstim)
})

# ------------------------------- CONFIG -------------------------------------
CFG <- list(
  data_file   = "data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx",
  out_dir     = "runs/scenario-b-analysis/run-20261211-0854/03_modelling/ve",
  sev_dir     = "runs/scenario-b-analysis/run-20261211-0854/03_modelling/severity",
  fc_dir      = "runs/scenario-b-analysis/run-20261211-0854/03_modelling/forecast",
  cutoff      = as.Date("2026-04-28"),       # data cut-off (briefing)
  vacc_start  = as.Date("2026-03-24"),       # campaign start (briefing; = first date with doses > 0)
  lag         = 14L,                         # protection lag, inactivated/pandemic influenza (skill references/parameters.md; I-MOVE / US Flu VE Network convention)
  lag_sens    = c(10L, 21L),                 # skill rule: lag -4 and +7 days
  se_sero     = 0.873, sp_sero = 0.989,      # serosurvey assay accuracy (data dictionary)
  expected_n  = 51673L,                      # briefing record count
  seed        = 20260429L,
  B           = 2000L
)
set.seed(CFG$seed)
dir.create(file.path(CFG$out_dir, "figures"), recursive = TRUE, showWarnings = FALSE)
log_rows <- list()
dlog <- function(item, observed, rule, choice, alternative, source) {
  log_rows[[length(log_rows) + 1L]] <<- data.table(date = as.character(Sys.Date()), item, observed, rule, choice, alternative_rejected = alternative, source)
}
fmt <- function(x, d = 1) formatC(x, format = "f", digits = d)
ve_ci <- function(b, se) c(ve = 100 * (1 - exp(b)), lo = 100 * (1 - exp(b + 1.96 * se)), hi = 100 * (1 - exp(b - 1.96 * se)))

# ------------------------------- LOAD ---------------------------------------
rd <- function(s) as.data.table(read_excel(CFG$data_file, s, guess_max = 1e5))
ll  <- rd("linelist"); ct <- rd("contacts"); vx <- rd("vaccinations"); sero <- rd("serosurvey")
pop <- rd("population"); al <- rd("alerts")
for (d in list(ll, ct, vx, sero, al)) for (c in names(d)) if (inherits(d[[c]], "POSIXct")) set(d, j = c, value = as.Date(d[[c]]))
for (d in list(ll, ct, vx, sero, pop, al)) if ("ward" %in% names(d)) set(d, j = "ward", value = trimws(d$ward))
ll[, outcome := tolower(trimws(outcome))]; ll[, vaccination_status := tolower(trimws(vaccination_status))]
n_raw <- nrow(ll)

# ------------------------------- DEDUP (skill step 4.1) ---------------------
# Union-find over blocking keys; merge when rows agree on all mutually non-missing columns and share >= 6 of them.
ll[, row_idx := .I]
mat <- as.matrix(ll[, lapply(.SD, as.character), .SDcols = setdiff(names(ll), "row_idx")])
parent <- seq_len(n_raw)
find_root <- function(x) { while (parent[x] != x) { parent[x] <<- parent[parent[x]]; x <- parent[x] }; x }
compatible <- function(i, j) { a <- mat[i, ]; b <- mat[j, ]; both <- !is.na(a) & !is.na(b); sum(both) >= 6L && all(a[both] == b[both]) }
keysets <- list(c("id"), c("case_name", "ward"),
  c("ward", "case_type", "age", "sex", "date_onset", "date_reporting"),
  c("ward", "case_type", "age", "sex", "date_onset", "date_test"),
  c("ward", "case_type", "age", "date_reporting", "date_test", "date_outcome"),
  c("ward", "case_type", "sex", "date_onset", "date_test", "date_outcome"),
  c("ward", "case_type", "age", "sex", "date_reporting", "date_test"))
for (ks in keysets) {
  sub <- ll[complete.cases(ll[, ..ks])]
  grps <- sub[, .(idxs = list(row_idx), cnt = .N), by = ks][cnt >= 2L]
  for (idxs in grps$idxs) { m <- length(idxs)
    for (a in 1:(m - 1L)) for (b in (a + 1L):m) { ra <- find_root(idxs[a]); rb <- find_root(idxs[b])
      if (ra != rb && compatible(idxs[a], idxs[b])) parent[rb] <- ra } }
}
ll[, grp := vapply(seq_len(n_raw), find_root, integer(1))]; ll[, grp_n := .N, by = grp]
first_non_na <- function(x) { w <- which(!is.na(x)); if (length(w)) x[w[1]] else x[1] }
kc <- setdiff(names(ll), c("row_idx", "grp", "grp_n"))
co <- rbindlist(list(ll[grp_n == 1L, ..kc], ll[grp_n > 1L, lapply(.SD, first_non_na), by = grp, .SDcols = kc][, ..kc]))
n_dedup <- nrow(co); pct_off <- 100 * abs(n_dedup - CFG$expected_n) / CFG$expected_n
dlog("De-duplication", sprintf("%d raw -> %d unique (%.2f%% removed); briefing %d (%.3f%% off)", n_raw, n_dedup, 100 * (1 - n_dedup / n_raw), CFG$expected_n, pct_off),
     "Stop if >0.1% off briefing or >5% removed", "Proceed", "Exact-duplicate removal only (misses partial duplicates)", "Data + briefing")
co[, age_group := cut(age, c(-Inf, 4, 14, 64, Inf), labels = c("0-4", "5-14", "15-64", "65+"))]
co[, age_group := factor(fifelse(is.na(age_group), "unknown", as.character(age_group)), levels = c("15-64", "0-4", "5-14", "65+", "unknown"))]
co[, sex_f := factor(fifelse(is.na(sex), "unknown", sex))]
cat(sprintf("Dedup: %d -> %d (briefing %d). Age 0 records: %d; min age %s\n", n_raw, n_dedup, CFG$expected_n, sum(co$age == 0, na.rm = TRUE), min(co$age, na.rm = TRUE)))

# ------------------------------- VACCINATION STATUS AT ONSET ----------------
classify <- function(status, dvac, dref, lag) {
  dd <- as.numeric(dref - dvac)
  fcase(is.na(status) & is.na(dvac), "unknown",
        !is.na(dvac) & dd >= lag, "protected",
        !is.na(dvac) & dd >= 0 & dd < lag, "recent",
        !is.na(dvac) & dd < 0, "unvaccinated",            # vaccinated after onset = unvaccinated at onset
        status == "unvaccinated", "unvaccinated",
        status == "vaccinated" & is.na(dvac), "unknown",
        default = "unknown")
}
co[, vstat := classify(vaccination_status, date_vaccination, date_onset, CFG$lag)]
co[, tsv := as.numeric(date_onset - date_vaccination)]
co[, tsv_band := fcase(vstat == "unknown", "unknown", is.na(tsv) | tsv < 0, "unvaccinated",
                       tsv <= 6, "d0_6", tsv <= 13, "d7_13", tsv <= 20, "d14_20", default = "d21plus")]

# Reporting completeness: 95th percentile onset->test among tested
d_ot <- as.numeric(co$date_test - co$date_onset); d95 <- as.integer(ceiling(quantile(d_ot[d_ot >= 0], 0.95, na.rm = TRUE)))
complete_end <- CFG$cutoff - d95
dlog("Reporting-completeness cut-off", sprintf("95th pct onset->test = %d d", d95), "Exclude onsets in last d days", sprintf("Onsets <= %s", complete_end), "Use all onsets to cut-off", "Data")
dlog("Protection lag", sprintf("%d days (sensitivity %d, %d)", CFG$lag, CFG$lag_sens[1], CFG$lag_sens[2]), "Skill parameters.md: inactivated/pandemic influenza vaccine",
     "14 d", "Lag chosen by best VE (forbidden)", "references/parameters.md; I-MOVE and US Flu VE Network protocols; antibody response ~2 weeks (e.g. Cox RJ et al., Scand J Immunol 2004;59:1-15)")

post_onset_vacc <- co[case_type %in% c("Confirmed case", "Not a case") & vaccination_status == "vaccinated" & !is.na(date_onset)]
pct_after <- 100 * mean(post_onset_vacc$date_vaccination > post_onset_vacc$date_onset)
dlog("Vaccinated after onset", sprintf("%.1f%% of 'vaccinated' tested records were vaccinated after onset", pct_after), "Status field without date insufficient", "Classified as unvaccinated at onset", "Drop or treat as vaccinated", "Data")

# ------------------------------- POPULATION / COVERAGE ----------------------
popw <- pop[, .(population = sum(population)), by = ward]
days <- seq(CFG$vacc_start - 21, CFG$cutoff, by = "day")
cov <- CJ(ward = popw$ward, date = days)
cov <- merge(cov, vx[, .(doses = sum(doses)), by = .(ward, date)], by = c("ward", "date"), all.x = TRUE)
cov[is.na(doses), doses := 0]; setorder(cov, ward, date); cov[, cum_doses := cumsum(doses), by = ward]
cov <- merge(cov, popw, by = "ward"); cov[, coverage := cum_doses / population]
cov_lag <- function(w, d) { x <- cov[J(w, d - CFG$lag), on = .(ward, date), coverage]; x[is.na(x)] <- 0; x }
city_cov <- cov[, .(cum_doses = sum(cum_doses), population = sum(population)), by = date][, coverage := cum_doses / population]

# Controls' vaccination share vs register coverage (skill step 4.5)
tn <- co[case_type == "Not a case" & date_onset >= CFG$vacc_start + CFG$lag & date_onset <= complete_end & vstat != "unknown"]
tn[, cov_reg := cov[J(tn$ward, tn$date_onset), on = .(ward, date), coverage]]
ctrl_vs_reg <- tn[, .(share_any_vacc_by_onset = mean(vstat %in% c("protected", "recent")), register_coverage = mean(cov_reg))]
dlog("Controls vs register coverage", sprintf("test-negatives vaccinated by onset %.1f%% vs register coverage on same ward-dates %.1f%%",
     100 * ctrl_vs_reg$share_any_vacc_by_onset, 100 * ctrl_vs_reg$register_coverage), "Close -> controls represent population", "Reported", "-", "Data")

# =============================== M1 TND =====================================
tnd <- co[case_type %in% c("Confirmed case", "Not a case") & !is.na(date_onset) & date_onset >= CFG$vacc_start & date_onset <= complete_end]
tnd[, y := as.integer(case_type == "Confirmed case")]
tnd[, week := format(date_onset, "%G-W%V")]; tnd[, wk_ward := paste(ward, week)]
tnd[, win3 := paste(ward, as.integer(date_onset - CFG$vacc_start) %/% 3L)]
tnd[, hz_week := paste(health_zone, week)]
main <- tnd[vstat != "unknown"]
main[, vstat := factor(vstat, levels = c("unvaccinated", "recent", "protected"))]
strata_ok <- main[, .(nc = sum(y), nn = sum(1 - y), nv = sum(vstat != "unvaccinated")), by = wk_ward][nc > 0 & nn > 0 & nv > 0, wk_ward]
n_prot_strata <- main[wk_ward %in% strata_ok & vstat == "protected", .N]
n_prot_all <- main[vstat == "protected", .N]
pos_unv <- main[vstat == "unvaccinated", .(pos = mean(y), n = .N), by = wk_ward][n >= 10]
dlog("TND strata (ward x ISO week)", sprintf("%d protected in informative strata (of %d protected); test positivity among unvaccinated by ward-week ranges %.0f%%-%.0f%%",
     n_prot_strata, n_prot_all, 100 * min(pos_unv$pos), 100 * max(pos_unv$pos)), ">=50 -> ward x week fixed effects", "Ward x week FE + age group + sex", "Separate ward + week terms", "Skill step 5")

fit_tnd <- function(d, strat = "wk_ward", vvar = "vstat", extra = "+ age_group + sex_f") {
  ok <- d[, .(nc = sum(y), nn = sum(1 - y), nv = sum(get(vvar) != "unvaccinated")), by = c(strat)][nc > 0 & nn > 0 & nv > 0][[strat]]
  dd <- d[get(strat) %in% ok]
  f <- as.formula(sprintf("y ~ %s + factor(%s) %s", vvar, strat, extra))
  m <- glm(f, data = dd, family = binomial())
  cf <- summary(m)$coefficients
  list(m = m, cf = cf, n = nrow(dd), data = dd)
}
row_of <- function(fit, term, label, method, comparison, outcome = "Confirmed illness (detected)", note = "") {
  if (!term %in% rownames(fit$cf)) return(NULL)
  v <- ve_ci(fit$cf[term, 1], fit$cf[term, 2]); dd <- fit$data
  lvl <- sub("^vstat|^tsv_f|^v2", "", term)
  data.table(method, outcome, comparison, label, ve_pct = round(v["ve"], 1), lo95 = round(v["lo"], 1), hi95 = round(v["hi"], 1),
             n_records = fit$n, n_cases_exposed = NA_integer_, note)
}
f_main <- fit_tnd(main)
est <- list()
cnts <- function(d, var, lvl) sprintf("cases %d / controls %d in group; %d records", d[get(var) == lvl & y == 1, .N], d[get(var) == lvl & y == 0, .N], nrow(d))
est[[1]] <- row_of(f_main, "vstatprotected", "Protected (>=14 d before onset) vs unvaccinated", "M1 TND (main)", "protected vs unvaccinated",
                   note = paste("Ward x ISO-week FE + age group + sex;", cnts(f_main$data, "vstat", "protected")))
est[[2]] <- row_of(f_main, "vstatrecent", "Recently vaccinated (0-13 d) vs unvaccinated", "M1 TND (main model)", "recent vs unvaccinated",
                   note = paste("Not protected by definition; analysed separately;", cnts(f_main$data, "vstat", "recent")))
# Crude
crude <- glm(y ~ vstat, data = main, family = binomial()); cc <- summary(crude)$coefficients
v <- ve_ci(cc["vstatprotected", 1], cc["vstatprotected", 2])
est[[3]] <- data.table(method = "M1 TND crude (sensitivity)", outcome = "Confirmed illness (detected)", comparison = "protected vs unvaccinated",
  label = "Unadjusted", ve_pct = round(v[1], 1), lo95 = round(v[2], 1), hi95 = round(v[3], 1), n_records = nrow(main), n_cases_exposed = NA_integer_, note = "No adjustment for ward, time, age")

# Time since vaccination
main[, tsv_f := factor(tsv_band, levels = c("unvaccinated", "d0_6", "d7_13", "d14_20", "d21plus"))]
f_tsv <- fit_tnd(main, vvar = "tsv_f")
tsv_dt <- rbindlist(lapply(c("d0_6", "d7_13", "d14_20", "d21plus"), function(l) {
  t <- paste0("tsv_f", l); v <- ve_ci(f_tsv$cf[t, 1], f_tsv$cf[t, 2])
  data.table(days_since_vaccination = sub("d", "", sub("_", "-", sub("plus", "+", l))), ve_pct = round(v[1], 1), lo95 = round(v[2], 1), hi95 = round(v[3], 1),
             cases = f_tsv$data[tsv_f == l & y == 1, .N], controls = f_tsv$data[tsv_f == l & y == 0, .N])
}))
tsv_dt <- rbind(data.table(days_since_vaccination = "unvaccinated (ref)", ve_pct = 0, lo95 = NA, hi95 = NA,
                           cases = f_tsv$data[tsv_f == "unvaccinated" & y == 1, .N], controls = f_tsv$data[tsv_f == "unvaccinated" & y == 0, .N]), tsv_dt)
# finer bands for lag check (weekly bands scaled)
main[, tsv_fine := factor(fcase(tsv_band %in% c("unvaccinated"), "unvaccinated", tsv <= 6, "0-6", tsv <= 10, "7-10", tsv <= 13, "11-13", tsv <= 17, "14-17", tsv <= 24, "18-24", default = "25+"),
                          levels = c("unvaccinated", "0-6", "7-10", "11-13", "14-17", "18-24", "25+"))]
f_fine <- fit_tnd(main, vvar = "tsv_fine")
fine_dt <- rbindlist(lapply(levels(main$tsv_fine)[-1], function(l) { t <- paste0("tsv_fine", l)
  if (!t %in% rownames(f_fine$cf)) return(NULL); v <- ve_ci(f_fine$cf[t, 1], f_fine$cf[t, 2])
  data.table(days_since_vaccination = l, ve_pct = round(v[1], 1), lo95 = round(v[2], 1), hi95 = round(v[3], 1),
             cases = f_fine$data[tsv_fine == l & y == 1, .N], controls = f_fine$data[tsv_fine == l & y == 0, .N]) }))
tsv_dt[, banding := "Skill bands (0-6, 7-13, 14-20, 21+)"]; fine_dt[, banding := "Fine bands (lag check)"]
fwrite(rbind(tsv_dt, fine_dt, fill = TRUE), file.path(CFG$out_dir, "ve_by_time_since_vaccination.csv"))

# By age group (protected vs unvaccinated, within-age models)
age_dt <- rbindlist(lapply(c("0-4", "5-14", "15-64", "65+"), function(a) {
  d <- main[age_group == a]
  r <- tryCatch({ f <- fit_tnd(d, extra = "+ sex_f"); v <- ve_ci(f$cf["vstatprotected", 1], f$cf["vstatprotected", 2])
    data.table(age_group = a, ve_pct = round(v[1], 1), lo95 = round(v[2], 1), hi95 = round(v[3], 1), n_records = f$n,
               protected_cases = f$data[vstat == "protected" & y == 1, .N], protected_controls = f$data[vstat == "protected" & y == 0, .N]) },
    error = function(e) data.table(age_group = a, ve_pct = NA, lo95 = NA, hi95 = NA, n_records = nrow(d), protected_cases = NA, protected_controls = NA))
  r }))
fwrite(age_dt, file.path(CFG$out_dir, "ve_by_age.csv"))

# Sensitivity analyses
sens <- list()
addsens <- function(name, fit, term = "vstatprotected", note = "") {
  v <- ve_ci(fit$cf[term, 1], fit$cf[term, 2])
  sens[[length(sens) + 1L]] <<- data.table(analysis = name, ve_pct = round(v[1], 1), lo95 = round(v[2], 1), hi95 = round(v[3], 1), n_records = fit$n, note = note)
}
addsens("Main: ward x ISO week FE + age + sex, lag 14 d", f_main)
addsens("Ward x 3-day window FE", fit_tnd(main, strat = "win3"))
addsens("Coarser: health zone x week FE", fit_tnd(main, strat = "hz_week"))
addsens("Ward + onset-day as separate terms (skill-severity/forecast style)", {
  m <- glm(y ~ vstat + factor(date_onset) + ward + age_group + sex_f, data = main, family = binomial()); list(cf = summary(m)$coefficients, n = nrow(main)) })
for (lg in CFG$lag_sens) {
  d <- copy(tnd)[, vstat := classify(vaccination_status, date_vaccination, date_onset, lg)][vstat != "unknown"]
  d[, vstat := factor(vstat, levels = c("unvaccinated", "recent", "protected"))]
  addsens(sprintf("Protection lag %d d", lg), fit_tnd(d))
}
d_unk <- copy(tnd)[, vstat := factor(fifelse(vstat == "unknown", "unvaccinated", vstat), levels = c("unvaccinated", "recent", "protected"))]
addsens("Unknown status counted as unvaccinated", fit_tnd(d_unk))
d18 <- copy(tnd)[, vstat := classify(vaccination_status, date_vaccination, date_onset, 18L)][vstat != "unknown"]
d18[, vstat := factor(vstat, levels = c("unvaccinated", "recent", "protected"))]
addsens("Lag 18 d before onset (= 14 d before infection + ~3-4 d incubation; matches severity/forecast skills)", fit_tnd(d18))
d_all <- co[case_type %in% c("Confirmed case", "Not a case") & !is.na(date_onset) & date_onset >= CFG$vacc_start & date_onset <= CFG$cutoff & vstat != "unknown"]
d_all[, `:=`(y = as.integer(case_type == "Confirmed case"), wk_ward = paste(ward, format(date_onset, "%G-W%V")), vstat = factor(vstat, levels = c("unvaccinated", "recent", "protected")))]
addsens("No completeness cut-off (onsets to 2026-04-28)", fit_tnd(d_all))
addsens("Crude (no adjustment)", list(cf = cc, n = nrow(main)))
sens_dt <- rbindlist(sens); fwrite(sens_dt, file.path(CFG$out_dir, "ve_sensitivity.csv"))

# =============================== M5 severity given illness ==================
cases <- co[case_type == "Confirmed case" & !is.na(date_onset) & date_onset >= CFG$vacc_start & date_onset <= complete_end & vstat %in% c("unvaccinated", "protected")]
cases[, `:=`(hosp = as.integer(!is.na(hospital)), died = as.integer(outcome %in% "died"), vprot = as.integer(vstat == "protected"))]
n_sev_prot <- cases[vprot == 1, sum(hosp)]
m5 <- glm(hosp ~ vprot + age_group + factor(format(date_onset, "%G-W%V")), data = cases, family = binomial()); c5 <- summary(m5)$coefficients
v5 <- ve_ci(c5["vprot", 1], c5["vprot", 2])
est[[length(est) + 1L]] <- data.table(method = "M5 Severity given illness", outcome = "Hospital admission | confirmed illness", comparison = "protected vs unvaccinated cases",
  label = "Adjusted for age group + onset week", ve_pct = round(v5[1], 1), lo95 = round(v5[2], 1), hi95 = round(v5[3], 1), n_records = nrow(cases), n_cases_exposed = n_sev_prot,
  note = sprintf("%d admissions among %d protected cases; conditional on illness, not overall VE vs severe disease", n_sev_prot, cases[vprot == 1, .N]))
n_death_prot <- cases[vprot == 1, sum(died)]
# Hospitalised TND (cross-check with severity skill definition, own lag 14 d)
th <- main[(y == 1 & !is.na(hospital)) | y == 0]
f_h <- fit_tnd(th); vh <- ve_ci(f_h$cf["vstatprotected", 1], f_h$cf["vstatprotected", 2])
est[[length(est) + 1L]] <- data.table(method = "M1 TND hospitalised cases", outcome = "Hospitalised confirmed illness", comparison = "protected vs unvaccinated",
  label = "Hospitalised cases vs all test-negatives; ward x week FE + age + sex", ve_pct = round(vh[1], 1), lo95 = round(vh[2], 1), hi95 = round(vh[3], 1),
  n_records = f_h$n, n_cases_exposed = f_h$data[vstat == "protected" & y == 1, .N], note = "VE against hospitalised disease")

# =============================== M2 contacts cohort =========================
ct[, age_group := cut(contact_age, c(-Inf, 4, 14, 64, Inf), labels = c("0-4", "5-14", "15-64", "65+"))]
ct[, age_group := factor(fifelse(is.na(age_group), "unknown", as.character(age_group)), levels = c("15-64", "0-4", "5-14", "65+", "unknown"))]
ct[, dvac := as.numeric(date_first_contact - date_vaccination)]
ct[, cstat := fcase(is.na(date_vaccination), "unvaccinated", dvac >= CFG$lag, "protected", dvac >= 0, "recent", default = "vaccinated_after_exposure")]
n_lost <- ct[status %in% c("lost_to_followup", "unknown"), .N]
coh <- ct[!status %in% c("lost_to_followup", "unknown") & !is.na(date_first_contact) & date_last_contact <= CFG$cutoff - 14 & date_first_contact >= CFG$vacc_start - 30]
coh[, y := as.integer(was_case)]
sar <- coh[, .(contacts = .N, became_case = sum(y), SAR_pct = round(100 * mean(y), 1)), by = cstat][order(cstat)]
sar[, `:=`(SAR_lo95 = round(100 * qbeta(0.025, became_case, contacts - became_case + 1), 1), SAR_hi95 = round(100 * qbeta(0.975, became_case + 1, contacts - became_case), 1))]
n_prot_coh <- coh[cstat == "protected", .N]
cd <- coh[cstat %in% c("protected", "unvaccinated")]; cd[, vp := as.integer(cstat == "protected")]
tab2 <- matrix(c(cd[vp == 1, sum(y)], cd[vp == 1, sum(1 - y)], cd[vp == 0, sum(y)], cd[vp == 0, sum(1 - y)]), 2, byrow = TRUE)
fe2 <- fisher.test(tab2)
rr2 <- (tab2[1, 1] / sum(tab2[1, ])) / (tab2[2, 1] / sum(tab2[2, ]))
n_prot_any_fu <- ct[cstat == "protected", .N]
est[[length(est) + 1L]] <- data.table(method = "M2 Contact cohort (EXPLORATORY: below threshold)", outcome = "Notified case among contacts", comparison = "protected (>=14 d before first contact) vs unvaccinated",
  label = "Crude SAR ratio; CI from Fisher exact OR (not adjusted: too few protected)", ve_pct = round(100 * (1 - rr2), 1), lo95 = round(100 * (1 - fe2$conf.int[2]), 1), hi95 = round(100 * (1 - fe2$conf.int[1]), 1),
  n_records = nrow(cd), n_cases_exposed = tab2[1, 1],
  note = sprintf("Only %d protected contacts with complete follow-up (%d protected contacts in total incl. incomplete follow-up); %d lost/unknown follow-up excluded", n_prot_coh, n_prot_any_fu, n_lost))
fwrite(sar, file.path(CFG$out_dir, "contacts_sar_by_vaccination.csv"))

# =============================== M3 screening ===============================
sc <- co[case_type == "Confirmed case" & !is.na(date_onset) & date_onset >= CFG$vacc_start & date_onset <= complete_end & vstat != "unknown"]
sc[, ppv := cov_lag(ward, date_onset)]
n_zero_cov <- sc[ppv <= 0, .N]; sc <- sc[ppv > 0 & ppv < 1]
sc[, pcv := as.integer(vstat == "protected")]
m3 <- glm(pcv ~ 1 + offset(qlogis(ppv)), data = sc, family = binomial()); c3 <- summary(m3)$coefficients
v3 <- ve_ci(c3[1, 1], c3[1, 2])
est[[length(est) + 1L]] <- data.table(method = "M3 Screening (Farrington)", outcome = "Confirmed illness (detected)", comparison = "proportion of cases protected vs ward coverage 14 d before onset",
  label = "Logistic with offset logit(PPV); doses = people", ve_pct = round(v3[1], 1), lo95 = round(v3[2], 1), hi95 = round(v3[3], 1), n_records = nrow(sc), n_cases_exposed = sc[pcv == 1, .N],
  note = sprintf("%d cases in ward-dates with zero lagged coverage excluded; shares cases with M1 (not independent)", n_zero_cov))

# =============================== M4 serosurvey ==============================
# Link serosurvey to contacts by (contact name, naming case) in memory - unique matches only.
ctk <- ct[, .(k = paste(to, from, sep = "\u0001"), date_vaccination, date_first_contact, date_last_contact, was_case)]
ctk <- ctk[, if (.N == 1L) .SD, by = k]
sero[, k := paste(contact_name, named_by, sep = "\u0001")]
sm <- merge(sero[, .(k, date_sampled, age, result)], ctk, by = "k", all.x = TRUE)
pct_linked <- 100 * mean(!is.na(sm$date_first_contact))
sm[, sstat := fcase(is.na(date_first_contact), "unlinked", is.na(date_vaccination), "unvaccinated",
                    as.numeric(date_first_contact - date_vaccination) >= CFG$lag, "protected", default = "vaccinated_recent_or_after_exposure")]
sm[, k := NULL]
rg <- function(p) pmin(1, pmax(0, (p + CFG$sp_sero - 1) / (CFG$se_sero + CFG$sp_sero - 1)))
sero_tab <- sm[, .(n = .N, positive = sum(result == "positive"), crude_pos_pct = round(100 * mean(result == "positive"), 1)), by = sstat]
sero_tab[, rg_prev_pct := round(100 * rg(positive / n), 1)]
boot_rg <- function(x) { b <- replicate(CFG$B, rg(mean(sample(x, replace = TRUE)))); 100 * quantile(b, c(.025, .975)) }
sero_tab[, c("rg_lo95", "rg_hi95") := as.list(round(boot_rg(sm[sstat == .BY$sstat, result == "positive"]), 1)), by = sstat]
n_prot_sero <- sm[sstat == "protected", .N]
fwrite(sero_tab, file.path(CFG$out_dir, "serosurvey_by_vaccination.csv"))
if (n_prot_sero >= 20) {
  pu <- sm[sstat == "unvaccinated", result == "positive"]; pp <- sm[sstat == "protected", result == "positive"]
  bb <- replicate(CFG$B, 1 - rg(mean(sample(pp, replace = TRUE))) / max(1e-6, rg(mean(sample(pu, replace = TRUE)))))
  v4 <- c(1 - rg(mean(pp)) / rg(mean(pu)), quantile(bb, c(.025, .975))) * 100
  est[[length(est) + 1L]] <- data.table(method = "M4 Serosurvey (Rogan-Gladen)", outcome = "Infection (seropositive)", comparison = "protected vs unvaccinated contacts",
    label = "Ratio of RG-corrected prevalence; bootstrap CI; unadjusted", ve_pct = round(v4[1], 1), lo95 = round(v4[2], 1), hi95 = round(v4[3], 1),
    n_records = length(pu) + length(pp), n_cases_exposed = sum(pp), note = "Assumes assay does not detect vaccine-induced antibodies (cannot be verified here)")
}

ve_est <- rbindlist(est, fill = TRUE)
ve_est[, main_estimate := method == "M1 TND (main)"]
ve_est[, provisional := TRUE]
fwrite(ve_est, file.path(CFG$out_dir, "ve_estimates.csv"))

# =============================== M8 serial interval =========================
nm_count <- co[!is.na(case_name), .N, by = case_name][N == 1L, case_name]
on_map <- co[case_name %in% nm_count & !is.na(date_onset) & case_type != "Not a case", .(case_name, date_onset)]
pairs <- ct[was_case == TRUE, .(from, to)]
pairs <- merge(pairs, on_map[, .(from = case_name, on_from = date_onset)], by = "from")
pairs <- merge(pairs, on_map[, .(to = case_name, on_to = date_onset)], by = "to")
pairs[, si := as.numeric(on_to - on_from)]
pairs <- pairs[on_from <= CFG$cutoff - 16]
si_all <- pairs$si; n_pairs <- length(si_all)
pairs[, c("from", "to") := NULL]
si_pos <- si_all[si_all > 0]
fit_si <- fitdistrplus::fitdist(si_pos, "gamma", method = "mle")
si_mean <- unname(fit_si$estimate["shape"] / fit_si$estimate["rate"]); si_sd <- unname(sqrt(fit_si$estimate["shape"]) / fit_si$estimate["rate"])
bs_si <- replicate(500, { s <- sample(si_pos, replace = TRUE); mean(s) }); si_ci <- quantile(bs_si, c(.025, .975))
si_dt <- data.table(n_pairs_linked = n_pairs, n_pairs_positive_si = length(si_pos), pct_nonpositive = round(100 * mean(si_all <= 0), 1),
  empirical_mean = round(mean(si_all), 2), gamma_mean = round(si_mean, 2), gamma_sd = round(si_sd, 2), mean_lo95 = round(si_ci[1], 2), mean_hi95 = round(si_ci[2], 2),
  literature_comparator = "Influenza: mean 3.6 d, SD 1.6 d (Cowling et al., Epidemiology 2009;20:344-347)")
fwrite(si_dt, file.path(CFG$out_dir, "serial_interval.csv"))
dlog("Serial interval", sprintf("%d linked pairs (unique names, onset_from <= cut-off-16); gamma mean %.2f d SD %.2f d", n_pairs, si_mean, si_sd),
     ">=30 pairs -> estimate from data (M8)", "Data-derived gamma SI (positive intervals)", "Literature value (Cowling 2009, 3.6 d)", "Data")

# =============================== Rt city (Cori) =============================
inc <- co[case_type == "Confirmed case" & !is.na(date_onset), .N, by = date_onset][order(date_onset)]
full <- data.table(date_onset = seq(min(inc$date_onset), complete_end, by = "day")); inc <- merge(full, inc, all.x = TRUE); inc[is.na(N), N := 0]
rt <- estimate_R(inc$N, method = "parametric_si", config = make_config(list(mean_si = si_mean, std_si = si_sd, t_start = 2:(nrow(inc) - 6), t_end = 8:nrow(inc))))
rt_dt <- data.table(date = inc$date_onset[rt$R$t_end], Rt_median = round(rt$R$`Median(R)`, 3), Rt_lo95 = round(rt$R$`Quantile.0.025(R)`, 3), Rt_hi95 = round(rt$R$`Quantile.0.975(R)`, 3))
rt_dt <- merge(rt_dt, city_cov[, .(date = date + CFG$lag, protected_coverage_pct = round(100 * coverage, 2))], by = "date", all.x = TRUE)
rt_dt[is.na(protected_coverage_pct), protected_coverage_pct := 0]
fwrite(rt_dt, file.path(CFG$out_dir, "rt_city.csv"))

# =============================== M6 ward ecological =========================
cw <- co[case_type == "Confirmed case" & !is.na(date_onset) & date_onset <= complete_end, .N, by = .(ward, week = as.Date(cut(date_onset, "week")))]
grid <- CJ(ward = popw$ward, week = sort(unique(cw$week))); cw <- merge(grid, cw, all.x = TRUE); cw[is.na(N), N := 0]
setorder(cw, ward, week); cw[, N_prev := shift(N), by = ward]
cw[, cov_lag := cov_lag(cw$ward, cw$week + 3L)]  # protected coverage at mid-week (doses given >= lag days earlier)
cw <- merge(cw, popw, by = "ward")
# Week must be complete (Mon-Sun within completeness window)
cw <- cw[week + 6 <= complete_end]
cw[, cum_ar_prev := { cs <- cumsum(N); shift(cs, fill = 0) / population }, by = ward]
eco <- cw[!is.na(N_prev) & N_prev > 0]
n_aw10 <- eco[cov_lag > 0.10, .N]
m6 <- glm(N ~ offset(log(N_prev)) + I(10 * cov_lag) + I(100 * cum_ar_prev) + factor(week), data = eco, family = quasipoisson())
c6 <- summary(m6)$coefficients; r6 <- exp(c6["I(10 * cov_lag)", 1] + c(0, -1.96, 1.96) * c6["I(10 * cov_lag)", 2])
eco_dt <- data.table(model = "Ward-week growth: log E[cases_t] = log(cases_t-1) + b*coverage(14d-lagged, mid-week) + cumulative attack rate + week FE (quasi-Poisson)",
  ward_weeks = nrow(eco), ward_weeks_cov_gt10pct = n_aw10, ratio_per_10pp_coverage = round(r6[1], 3), lo95 = round(r6[2], 3), hi95 = round(r6[3], 3),
  interpretation = "Ratio <1 = slower week-on-week growth per +10 percentage points protected coverage; ecological and confounded by targeting (wards chosen because they had cases)")
fwrite(eco_dt, file.path(CFG$out_dir, "ward_ecological_impact.csv"))
cov_area <- cov[date == CFG$cutoff, .(ward, population, cum_doses, coverage_pct = round(100 * coverage, 1))]
first_dose <- vx[doses > 0, .(first_dose_date = min(date)), by = ward]
cov_area <- merge(cov_area, first_dose, by = "ward", all.x = TRUE)
cov_area <- merge(cov_area, cov[date == CFG$cutoff - CFG$lag, .(ward, protected_coverage_pct_14d_lag = round(100 * coverage, 1))], by = "ward")
ar <- co[case_type == "Confirmed case", .N, by = ward]; cov_area <- merge(cov_area, ar, by = "ward", all.x = TRUE)
cov_area[, confirmed_per_1000 := round(1000 * N / population, 1)][, N := NULL]
fwrite(cov_area[order(first_dose_date)], file.path(CFG$out_dir, "coverage_by_area.csv"))
# M7-style descriptive: early vs late start wards
med_start <- median(cov_area$first_dose_date)
cw[, grp := fifelse(ward %in% cov_area[first_dose_date <= med_start, ward], "early-start wards", "late-start wards")]
grp_dt <- cw[, .(cases = sum(N), population = sum(unique(population))), by = .(grp, week)]
grp_dt[, per_100k := round(1e5 * cases / population, 1)]
fwrite(grp_dt, file.path(CFG$out_dir, "rt_by_area_group.csv"))

# =============================== Cases averted (direct) =====================
mve <- ve_est[method == "M1 TND (main)"]
obs_prot <- co[case_type == "Confirmed case" & vstat == "protected" & date_onset <= CFG$cutoff, .N]
avert <- function(ve) obs_prot / (1 - ve / 100) - obs_prot
ca <- data.table(observed_protected_cases = obs_prot, ve_used = mve$ve_pct, cases_averted = round(avert(mve$ve_pct)),
                 lo95 = round(avert(mve$lo95)), hi95 = round(avert(mve$hi95)), note = "Direct effect only among vaccinated (onsets to cut-off); no indirect effects")
fwrite(ca, file.path(CFG$out_dir, "cases_averted.csv"))

# =============================== Eligibility table ==========================
elig <- data.table(
  method = c("M1 TND", "M2 Contact cohort", "M3 Screening", "M4 Serosurvey VE", "M5 Severity given illness", "M6 Area regression", "M7 Early vs late start", "M8 Serial interval"),
  roles_needed = c("R1+R2", "R5", "R2+R3+R4", "R6 + test accuracy", "R7+R2", "R1+R3+R4", "R1+R3", "R8"),
  available = "yes",
  observed = c(n_prot_strata, n_prot_coh, sc[pcv == 1, .N], n_prot_sero, n_sev_prot, n_aw10, nrow(cov_area), n_pairs),
  threshold = c(50, 30, 20, 20, 10, 20, NA, 30))
elig[, decision := fcase(method == "M1 TND", "main", method == "M7 Early vs late start", "run (descriptive; M6 not eligible)",
                         observed >= threshold, "run", default = "exploratory (below threshold)")]
elig[, reason := c(
  sprintf("%d protected records in ward-week strata with a case and a control (>=50)", n_prot_strata),
  sprintf("%d protected contacts with complete follow-up (threshold 30)", n_prot_coh),
  sprintf("%d protected cases (threshold 20)", sc[pcv == 1, .N]),
  sprintf("%d serosurvey participants protected before exposure (threshold 20); %.0f%% linked uniquely to contacts", n_prot_sero, pct_linked),
  sprintf("%d admissions among protected cases (threshold 10)", n_sev_prot),
  sprintf("%d complete ward-weeks with lagged coverage >10%% (threshold 20)", n_aw10),
  "Descriptive; areas were vaccinated because they had cases",
  sprintf("%d linked case-contact pairs with both onsets (threshold 30)", n_pairs))]
fwrite(elig, file.path(CFG$out_dir, "method_eligibility.csv"))

# =============================== Cross-check ================================
xc <- list(data.table(source = "VE skill (this analysis) M1 TND main", definition = "Confirmed vs test-negative, protected >=14 d pre-onset, ward x week FE + age + sex, onsets 03-24 to completeness cut-off",
                      outcome = "Detected illness", ve_pct = mve$ve_pct, lo95 = mve$lo95, hi95 = mve$hi95))
s18 <- sens_dt[grepl("^Lag 18", analysis)]
xc[[2]] <- data.table(source = "VE skill (this analysis) lag-18 sensitivity", definition = "As main but protected >=18 d pre-onset", outcome = "Detected illness", ve_pct = s18$ve_pct, lo95 = s18$lo95, hi95 = s18$hi95)
xc[[3]] <- data.table(source = "VE skill (this analysis) hospitalised TND", definition = "Hospitalised confirmed vs test-negatives, protected >=14 d", outcome = "Hospitalised illness", ve_pct = round(vh[1], 1), lo95 = round(vh[2], 1), hi95 = round(vh[3], 1))
rf <- file.path(CFG$sev_dir, "outputs", "severity_stratified_risk_factors.csv")
if (file.exists(rf)) { r <- fread(rf)[grepl("Vaccination", dimension)]
  xc[[4]] <- data.table(source = "outbreak-severity skill", definition = "Hospitalised confirmed vs test-negatives, vaccinated >=18 d pre-onset; onset-day + ward + age group (unconditional GLM)", outcome = "Hospitalised illness",
                        ve_pct = round(100 * (1 - r$adj_chr_or), 1), lo95 = round(100 * (1 - r$adj_chr_hi95), 1), hi95 = round(100 * (1 - r$adj_chr_lo95), 1)) }
pf <- file.path(CFG$fc_dir, "outputs", "parameter_estimates.csv")
if (file.exists(pf)) { p <- fread(pf);   pr <- p[category == "Vaccination" | grepl("vaccine effectiveness", parameter, ignore.case = TRUE)]
  if (nrow(pr)) xc[[5]] <- data.table(source = "outbreak-forecast skill", definition = paste0(pr$parameter, " [", pr$notes, "]"),
                                      outcome = fifelse(grepl("cohort", pr$parameter), "Notified case among contacts (all contacts, incl. incomplete follow-up)",
                                                fifelse(grepl("Posterior", pr$parameter), "Infection (SEIRV transmission model posterior)", "Detected illness")),
                                      ve_pct = pr$estimate, lo95 = pr$lower_95, hi95 = pr$upper_95) }
xc_dt <- rbindlist(xc, fill = TRUE)
fwrite(xc_dt, file.path(CFG$out_dir, "ve_crosscheck.csv"))

# =============================== Figures ====================================
fp <- ve_est[, .(lab = paste0(method, "\n", comparison), ve_pct, lo95, hi95)]
fp[, lab := factor(lab, levels = rev(lab))]
g1 <- ggplot(fp, aes(y = lab, x = ve_pct, xmin = pmax(lo95, -100), xmax = hi95)) + geom_vline(xintercept = 0, linetype = 2, colour = "grey50") +
  geom_pointrange(colour = "#1f4e79") + coord_cartesian(xlim = c(-100, 100)) + theme_minimal(base_size = 10) +
  labs(x = "Vaccine effectiveness, % (95% CI; lower bound truncated at -100%)", y = NULL, title = "VE estimates by method (Scenario B, onsets 24 Mar - completeness cut-off)")
ggsave(file.path(CFG$out_dir, "figures", "ve_forest.png"), g1, width = 9, height = 5.5, dpi = 200, bg = "white")
tp <- rbind(tsv_dt[-1, .(band = days_since_vaccination, ve_pct, lo95, hi95, banding)], fine_dt[, .(band = days_since_vaccination, ve_pct, lo95, hi95, banding)])
tp[, band := factor(band, levels = unique(c("0-6", "7-10", "7-13", "11-13", "14-17", "14-20", "18-24", "21+", "25+")))]
g2 <- ggplot(tp, aes(x = band, y = ve_pct, ymin = pmax(lo95, -100), ymax = hi95, colour = banding)) + geom_hline(yintercept = 0, linetype = 2) +
  geom_pointrange(position = position_dodge(width = 0.4)) + theme_minimal(base_size = 10) + theme(legend.position = "bottom") +
  labs(x = "Days from vaccination to onset", y = "VE % (95% CI)", colour = NULL, title = "TND VE by time since vaccination (lag check; bias check at 0-6 d)")
ggsave(file.path(CFG$out_dir, "figures", "ve_by_time_since_vaccination.png"), g2, width = 8, height = 4.5, dpi = 200, bg = "white")
sc_f <- max(rt_dt$Rt_hi95, na.rm = TRUE) / max(1, max(rt_dt$protected_coverage_pct))
g3 <- ggplot(rt_dt, aes(date)) + geom_ribbon(aes(ymin = Rt_lo95, ymax = Rt_hi95), fill = "#9ecae1", alpha = .6) + geom_line(aes(y = Rt_median), colour = "#08519c") +
  geom_line(aes(y = protected_coverage_pct * sc_f), colour = "#d95f02", linetype = 2) + geom_hline(yintercept = 1, linetype = 3) +
  scale_y_continuous("Rt (Cori, 7-day window)", sec.axis = sec_axis(~ . / sc_f, name = "City protected coverage % (doses 14 d earlier / population)")) +
  theme_minimal(base_size = 10) + labs(x = "Onset date (to completeness cut-off)", title = sprintf("City Rt (SI gamma mean %.1f d, SD %.1f d, from %d linked pairs) vs protected coverage", si_mean, si_sd, n_pairs))
ggsave(file.path(CFG$out_dir, "figures", "rt_with_coverage.png"), g3, width = 9, height = 4.5, dpi = 200, bg = "white")
g4 <- ggplot(grp_dt, aes(week, per_100k, colour = grp)) + geom_line() + geom_point() + theme_minimal(base_size = 10) + theme(legend.position = "bottom") +
  labs(x = "Onset week (complete weeks only)", y = "Confirmed cases per 100k", colour = NULL, title = sprintf("Early- (first dose <= %s) vs late-start wards (descriptive, confounded)", med_start))
ggsave(file.path(CFG$out_dir, "figures", "area_group_comparison.png"), g4, width = 8, height = 4.5, dpi = 200, bg = "white")

fwrite(rbindlist(log_rows), file.path(CFG$out_dir, "decision_log_raw.csv"))
# Pass key scalars to the report writer
saveRDS(list(n_raw = n_raw, n_dedup = n_dedup, d95 = d95, complete_end = complete_end, pct_after = pct_after, ctrl_vs_reg = ctrl_vs_reg,
             n_prot_strata = n_prot_strata, n_prot_all = n_prot_all, pos_unv_range = range(pos_unv$pos), n_lost = n_lost, n_zero_cov = n_zero_cov,
             pct_linked = pct_linked, n_death_prot = n_death_prot, si = si_dt, sar = sar, eco = eco_dt, sero_tab = sero_tab, med_start = med_start,
             age0 = sum(co$age == 0, na.rm = TRUE), main_n = nrow(main), unknown_n = tnd[vstat == "unknown", .N]),
        file.path(CFG$out_dir, "..", "logs_3b", "ve_scalars.rds"))
cat("\n== VE estimates ==\n"); print(ve_est[, .(method, comparison, ve_pct, lo95, hi95, n_records, n_cases_exposed)])
cat("\n== TSV ==\n"); print(rbind(tsv_dt, fine_dt, fill = TRUE))
cat("\n== Sensitivity ==\n"); print(sens_dt[, .(analysis, ve_pct, lo95, hi95, n_records)])
cat("\n== Age ==\n"); print(age_dt); cat("\n== SAR ==\n"); print(sar); cat("\n== Sero ==\n"); print(sero_tab)
cat("\n== SI ==\n"); print(si_dt); cat("\n== Eco ==\n"); print(eco_dt[, -c("model", "interpretation")]); cat("\n== Elig ==\n"); print(elig[, .(method, observed, threshold, decision)])
cat("\n== Crosscheck ==\n"); print(xc_dt[, .(source, ve_pct, lo95, hi95)]); print(ca); print(ctrl_vs_reg)
cat(sprintf("complete_end %s d95 %d pct_after %.1f\n", complete_end, d95, pct_after))
