#!/usr/bin/env Rscript
# Stage 3a post-processing (aggregates only, no PII):
#  1. rt/rt_comparison.csv       nowcast-skill Cori vs rt-estimation Cori (+ WT, report-date growth)
#  2. rt/growth_rate.csv         exponential growth rate r and doubling time with 95% CI
#                                (quasi-Poisson log-linear, same model as rt_lib.R::rt_growth)
#  3. rt/rt_by_health_zone.csv   latest reliable Rt per zone (rt-estimation --filter runs)
#  4. rt/rt_vaccination_periods.csv  Cori Rt before / after reactive vaccination start (2026-03-24)
#  5. rt/rt_sensitivity_summary.csv  latest reliable + most recent Cori per sensitivity run
# Usage: Rscript 02_compare_growth_summaries.R <stage_dir>   (stage_dir = $RUN/03_modelling)
suppressPackageStartupMessages(library(data.table))
st <- commandArgs(trailingOnly = TRUE)[1]
rt_dir <- file.path(st, "rt"); nc <- file.path(st, "nowcast", "outputs")
CUT <- as.Date("2026-04-28"); VAX <- as.Date("2026-03-24")

main <- fread(file.path(rt_dir, "main", "rt_estimates.csv")); main[, date := as.Date(date)]
ncr  <- fread(file.path(nc, "rt_comparison.csv")); ncr[, date := as.Date(date)]
dn   <- fread(file.path(nc, "daily_nowcast.csv")); dn[, date := as.Date(date)]

# 1. comparison ---------------------------------------------------------------
w <- function(m, p) { x <- main[method == m, .(date, med = median, lo = lo95, hi = hi95, reliable, completeness)]
  setnames(x, c("med", "lo", "hi", "reliable", "completeness"), paste0(p, c("_med", "_lo95", "_hi95", "_reliable", "_completeness"))); x }
cmp <- Reduce(function(a, b) merge(a, b, by = "date", all.x = TRUE), list(
  ncr[, .(date, nowcast_cori_med = cori_rt_med, nowcast_cori_lo95 = cori_rt_lo95, nowcast_cori_hi95 = cori_rt_hi95,
          nowcast_naive_raw_cori_med = naive_raw_cori_rt_med)],
  w("cori", "rtest_cori"),
  main[method == "wt", .(date, rtest_wt_med = median, rtest_wt_lo95 = lo95, rtest_wt_hi95 = hi95)],
  main[method == "growth_report", .(date, rtest_growth_report_med = median, rtest_growth_report_lo95 = lo95, rtest_growth_report_hi95 = hi95)]))
cmp <- cmp[date >= as.Date("2026-03-24") & (date >= as.Date("2026-04-14") | as.integer(date - as.Date("2026-03-24")) %% 7 == 0)]
cmp[, rtest_cori_completeness := NULL]
cmp[, abs_diff_cori := round(abs(nowcast_cori_med - rtest_cori_med), 3)]
cmp[, cri_overlap := nowcast_cori_lo95 <= rtest_cori_hi95 & rtest_cori_lo95 <= nowcast_cori_hi95]
num <- names(cmp)[sapply(cmp, is.numeric)]; cmp[, (num) := lapply(.SD, round, 3), .SDcols = num]
fwrite(cmp, file.path(rt_dir, "rt_comparison.csv"))

# 2. growth rate ----------------------------------------------------------------
fit_r <- function(y, dates, label, series, dow = TRUE) {
  x <- seq_along(y) - 1; df <- data.frame(y = round(y), x = x, wd = factor(weekdays(dates)))
  f <- glm(if (dow) y ~ x + wd else y ~ x, family = quasipoisson(), data = df)
  b <- coef(summary(f))["x", ]; r <- b[1]; se <- b[2]
  lo <- r - 1.96 * se; hi <- r + 1.96 * se
  dt <- function(v) ifelse(v > 0, log(2) / v, NA_real_)
  data.table(series = series, window = label, n_days = length(y), total_cases = round(sum(y)),
             day_of_week_effects = dow, dispersion = round(summary(f)$dispersion, 2),
             r_per_day = round(r, 4), r_lo95 = round(lo, 4), r_hi95 = round(hi, 4),
             doubling_time_days = round(dt(r), 2), doubling_lo95 = round(dt(hi), 2), doubling_hi95 = round(dt(lo), 2))
}
cases <- fread(file.path(rt_dir, "input", "cases.csv"))
cases[, date_reporting := as.Date(date_reporting)]
rep_series <- cases[!is.na(date_reporting), .(n = sum(weight)), by = date_reporting]
d1 <- seq(CUT - 13, CUT, by = "day"); y1 <- rep_series[match(d1, date_reporting), n]; y1[is.na(y1)] <- 0
inc <- fread(file.path(rt_dir, "main", "incidence.csv")); inc[, date := as.Date(date)]
d2 <- seq(as.Date("2026-04-06"), as.Date("2026-04-19"), by = "day")
d3 <- seq(CUT - 13, CUT, by = "day")
gr <- rbind(
  fit_r(y1, d1, paste(min(d1), "to", max(d1)), "Cases by report date (confirmed + weighted suspected; no nowcast, PRIMARY)"),
  fit_r(inc[match(d2, date), nowcast_median], d2, paste(min(d2), "to", max(d2)),
        "rt-estimation nowcast onsets, last 14 days with completeness >= 80%", dow = FALSE),
  fit_r(dn[match(d3, date), nb_gam_med], d3, paste(min(d3), "to", max(d3)),
        "outbreak-nowcast NB-GAM onsets, last 14 days (incl. heavily extrapolated days)", dow = FALSE),
  fit_r(dn[match(d2, date), observed_raw_onset], d2, paste(min(d2), "to", max(d2)),
        "Raw onsets, confirmed only, 2026-04-06..19 (no truncation correction; reference)", dow = FALSE))
fwrite(gr, file.path(rt_dir, "growth_rate.csv"))

# 3. zones ----------------------------------------------------------------------
latest_rel <- function(f, m = "cori") {
  x <- fread(f)[method == m]; x[, date := as.Date(date)]
  r <- x[reliable == TRUE][.N]; l <- x[!is.na(median)][.N]
  data.table(latest_reliable_date = r$date, rt_med = r$median, rt_lo95 = r$lo95, rt_hi95 = r$hi95, p_above_1 = r$p_above_1,
             most_recent_date = l$date, most_recent_med = l$median, most_recent_lo95 = l$lo95, most_recent_hi95 = l$hi95,
             most_recent_completeness = l$completeness)
}
zones <- c("Lifelo", "Mita", "Ostan", "Renna", "Renren")
zt <- rbindlist(lapply(zones, function(z) {
  f <- file.path(rt_dir, "sensitivity", paste0("zone_", z), "rt_estimates.csv")
  cbind(health_zone = z, n_cases_weighted = round(cases[health_zone == z, sum(weight)]), latest_rel(f))
}))
zt <- rbind(cbind(health_zone = "City (all zones)", n_cases_weighted = round(sum(cases$weight)),
                  latest_rel(file.path(rt_dir, "main", "rt_estimates.csv"))), zt)
num <- names(zt)[sapply(zt, is.numeric)]; zt[, (num) := lapply(.SD, round, 3), .SDcols = num]
fwrite(zt, file.path(rt_dir, "rt_by_health_zone.csv"))

# 4. vaccination periods ------------------------------------------------------
co <- main[method == "cori" & !is.na(median)]
co[, period := fifelse(date < VAX, "pre (onset < 2026-03-24)",
               fifelse(reliable, "post (2026-03-24 to last reliable date)", "post, nowcast-dependent (completeness < 80%)"))]
co[, week := as.Date(cut(date, "week"))]
vp <- co[, .(first_date = min(date), last_date = max(date), n_days = .N,
             mean_daily_median_rt = round(mean(median), 3), min_median = round(min(median), 3), max_median = round(max(median), 3)),
         by = period]
wk <- co[, .(period = paste("week starting", week[1]), first_date = min(date), last_date = max(date), n_days = .N,
             mean_daily_median_rt = round(mean(median), 3), min_median = round(min(median), 3), max_median = round(max(median), 3)), by = week][, week := NULL]
pt <- co[date %in% (VAX - 1), .(period = "point estimate on 2026-03-23 (last pre-vaccination day)", first_date = date, last_date = date, n_days = 1L,
                                 mean_daily_median_rt = round(median, 3), min_median = round(lo95, 3), max_median = round(hi95, 3))]
fwrite(rbind(vp, pt, wk), file.path(rt_dir, "rt_vaccination_periods.csv"))

# 5. sensitivity ---------------------------------------------------------------
runs <- c(main = file.path(rt_dir, "main", "rt_estimates.csv"),
          setNames(file.path(list.files(file.path(rt_dir, "sensitivity"), full.names = TRUE), "rt_estimates.csv"),
                   list.files(file.path(rt_dir, "sensitivity"))))
runs <- runs[!grepl("^zone_", names(runs))]
ss <- rbindlist(lapply(names(runs), function(n) cbind(run = n, latest_rel(runs[[n]]))))
num <- names(ss)[sapply(ss, is.numeric)]; ss[, (num) := lapply(.SD, round, 3), .SDcols = num]
fwrite(ss, file.path(rt_dir, "rt_sensitivity_summary.csv"))

print(cmp[, .(date, nowcast_cori_med, nowcast_cori_lo95, nowcast_cori_hi95, rtest_cori_med, rtest_cori_lo95, rtest_cori_hi95, rtest_cori_reliable, abs_diff_cori, cri_overlap)])
print(gr[, .(series, window, r_per_day, r_lo95, r_hi95, doubling_time_days, doubling_lo95, doubling_hi95, dispersion)])
print(zt); print(rbind(vp, pt)); print(ss)
