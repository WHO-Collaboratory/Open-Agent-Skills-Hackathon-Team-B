# Skill epi-curve (part b, R): plots daily epicurves with incidence2 from AGGREGATED counts
# written by 02a_epicurve_aggregate.py (no individual records). Run from repo root or anywhere.
suppressPackageStartupMessages({library(incidence2); library(ggplot2); library(dplyr)})
invisible(Sys.setlocale("LC_TIME", "C"))
args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("--file=", "", args[grep("--file=", args)])))
out <- normalizePath(file.path(here, "..", "epi_curve"))
cnt <- read.csv(file.path(out, "epicurve_summary_counts.csv"), stringsAsFactors = FALSE)
cnt$date <- as.Date(cnt$date)
tr <- read.csv(file.path(out, "truncation_window.csv"))
miss <- read.csv(file.path(out, "missing_by_graph.csv"))
cutoff <- as.Date("2026-04-28"); vax <- as.Date("2026-03-24")
s90 <- as.Date(tr$shade90_start); s95 <- as.Date(tr$shade95_start)
sw <- sprintf("R %s; incidence2 %s; ggplot2 %s", paste(R.version$major, R.version$minor, sep = "."),
              packageVersion("incidence2"), packageVersion("ggplot2"))
src <- "Source: outbreak_data_processed_2026-04-29.xlsx, sheet linelist (processed; Stage 1 fallback), de-duplicated in memory (51,684 records)."
okabe <- c("#E69F00", "#56B4E9", "#009E73", "#F0E442", "#0072B2", "#D55E00", "#CC79A7", "#000000")
mk_inc <- function(dt, strat, groups = "stratum") {
  d <- cnt[cnt$date_type == dt & cnt$stratifier == strat, ]
  d <- d %>% group_by(date, stratum) %>% summarise(count = sum(count), .groups = "drop")
  incidence(d, date_index = "date", groups = groups, counts = "count", interval = "day", complete_dates = TRUE)
}
mcap <- function(dt) { m <- miss[miss$date_type == dt, ]
  sprintf("Missing %s date: %d of %d eligible (%.1f%%) not plotted.", dt, m$n_missing_date, m$n_eligible, m$pct_missing) }
shade <- function(p, label = TRUE) {
  p <- p + annotate("rect", xmin = s95 - 0.5, xmax = cutoff + 0.5, ymin = -Inf, ymax = Inf, alpha = 0.12, fill = "grey30") +
    annotate("rect", xmin = s90 - 0.5, xmax = cutoff + 0.5, ymin = -Inf, ymax = Inf, alpha = 0.18, fill = "grey30") +
    geom_vline(xintercept = vax, linetype = "dashed", colour = "grey20")
  if (label) p <- p + annotate("text", x = s95 - 1, y = Inf, vjust = 1.5, hjust = 1, size = 3,
                               label = sprintf("Shaded: right-truncated onsets\n(<95%% reported from %s; <90%% from %s)\nNOT a decline", format(s95, "%d %b"), format(s90, "%d %b"))) +
    annotate("text", x = vax + 0.5, y = Inf, vjust = 4.5, hjust = 0, size = 3, label = "Vaccination\nstarts 24 Mar")
  p
}
xsc <- scale_x_date(date_breaks = "1 week", date_labels = "%d %b", expand = expansion(add = 1))
theme_e <- list(xsc, theme_minimal(base_size = 11) + theme(legend.position = "top", plot.caption = element_text(hjust = 0, size = 7.5),
                                                 panel.grid.minor = element_blank()))
capfun <- function(dt, extra = "") paste0(src, "\n", mcap(dt), " 41,114 'Not a case' records excluded. Data cut-off 2026-04-28; onset->report delay median ",
  tr$median, " d (IQR ", tr$q25, "-", tr$q75, "; p90 ", tr$p90, ", p95 ", tr$p95, " d; untruncated cohort n=", tr$n_untruncated_cohort, ").", if (nchar(extra)) paste0("\n", trimws(extra)) else "", "\n", sw)
# 1 onset by case type
i1 <- mk_inc("onset", "case_type")
p1 <- ggplot(as.data.frame(i1), aes(x = as.Date(date_index), y = count, fill = stratum)) + geom_col(width = 1) +
  scale_fill_manual(values = c(Confirmed = okabe[5], Suspected = okabe[1]), name = "Case type") + theme_e
p1 <- shade(p1) + labs(title = "Daily cases by date of symptom onset, Kirmi City (confirmed + suspected)",
  subtitle = "Stacked by case type; most recent onsets are incomplete because of the onset-to-reporting delay",
  x = "Date of symptom onset", y = "Cases per day", caption = capfun("onset"))
ggsave(file.path(out, "epicurve_01_overall_onset_daily.png"), p1, width = 11, height = 6.5, dpi = 300, bg = "white")
# 2 reporting by case type
i2 <- mk_inc("reporting", "case_type")
p2 <- ggplot(as.data.frame(i2), aes(x = as.Date(date_index), y = count, fill = stratum)) + geom_col(width = 1) +
  scale_fill_manual(values = c(Confirmed = okabe[5], Suspected = okabe[1]), name = "Case type") + theme_e +
  geom_vline(xintercept = vax, linetype = "dashed", colour = "grey20") +
  annotate("rect", xmin = cutoff - 2.5, xmax = cutoff + 0.5, ymin = -Inf, ymax = Inf, alpha = 0.15, fill = "grey30") +
  annotate("text", x = cutoff - 3, y = Inf, vjust = 1.5, hjust = 1, size = 3, label = "Last days: entry backlog possible;\nsuspected awaiting test concentrate here") +
  labs(title = "Daily cases by date of reporting (investigation and entry), Kirmi City", subtitle = "Stacked by case type; dashed line = vaccination campaign start (24 Mar 2026)",
       x = "Date of reporting", y = "Cases per day", caption = capfun("reporting", " Reporting-date curve lags onset by the reporting delay."))
ggsave(file.path(out, "epicurve_02_overall_reporting_daily.png"), p2, width = 11, height = 6.5, dpi = 300, bg = "white")
# 3 onset by health zone (fixed scales)
i3 <- mk_inc("onset", "health_zone")
p3 <- ggplot(as.data.frame(i3), aes(x = as.Date(date_index), y = count, fill = stratum)) + geom_col(width = 1) +
  facet_wrap(~stratum, ncol = 1) + scale_fill_manual(values = okabe[c(1, 2, 3, 5, 6)], guide = "none") + theme_e
p3 <- shade(p3, label = FALSE) + labs(title = "Daily cases (confirmed + suspected) by onset date and health zone",
  subtitle = sprintf("Fixed y-axis scales across zones; shaded = right-truncated onsets (<95%% expected reported from %s)", format(s95, "%d %b")),
  x = "Date of symptom onset", y = "Cases per day", caption = capfun("onset"))
ggsave(file.path(out, "epicurve_03_by_health_zone_onset.png"), p3, width = 11, height = 10, dpi = 300, bg = "white")
# 4 onset by outcome
i4 <- mk_inc("onset", "outcome2")
p4 <- ggplot(as.data.frame(i4), aes(x = as.Date(date_index), y = count, fill = stratum)) + geom_col(width = 1) +
  facet_wrap(~stratum, ncol = 1, scales = "free_y") + scale_fill_manual(values = c(died = okabe[6], pending = "grey60", recovered = okabe[3]), guide = "none") + theme_e
p4 <- shade(p4, label = FALSE) + labs(title = "Daily cases by onset date and recorded outcome (confirmed + suspected)",
  subtitle = "FREE y-axis scales (deaths are few). Pending outcomes are right-censored: recent deaths/recoveries not yet observed",
  x = "Date of symptom onset", y = "Cases per day", caption = capfun("onset"))
ggsave(file.path(out, "epicurve_04_by_outcome_onset.png"), p4, width = 11, height = 9, dpi = 300, bg = "white")
# 5 deaths by date of death
d5 <- cnt[cnt$date_type == "outcome" & cnt$stratum == "died", ] %>% group_by(date, case_type) %>% summarise(count = sum(count), .groups = "drop")
i5 <- incidence(d5, date_index = "date", groups = "case_type", counts = "count", interval = "day", complete_dates = TRUE)
p5 <- ggplot(as.data.frame(i5), aes(x = as.Date(date_index), y = count, fill = case_type)) + geom_col(width = 1) +
  scale_fill_manual(values = c(Confirmed = okabe[6], Suspected = okabe[1]), name = "Case type") + theme_e +
  geom_vline(xintercept = vax, linetype = "dashed", colour = "grey20") +
  labs(title = sprintf("Deaths by date of death, confirmed + suspected cases (n = %d)", sum(d5$count)),
       subtitle = "Deaths lag onset by ~12 days (see onset_to_outcome); recent deaths may be under-recorded",
       x = "Date of death", y = "Deaths per day", caption = capfun("outcome", " 46 deaths among 'Not a case' excluded."))
ggsave(file.path(out, "epicurve_05_deaths_by_date_of_death.png"), p5, width = 11, height = 5.5, dpi = 300, bg = "white")
writeLines(c(sw, paste("incidence2 available: TRUE; EpiCurve:", requireNamespace("EpiCurve", quietly = TRUE))), file.path(out, "software_versions.txt"))
cat("done\n")
