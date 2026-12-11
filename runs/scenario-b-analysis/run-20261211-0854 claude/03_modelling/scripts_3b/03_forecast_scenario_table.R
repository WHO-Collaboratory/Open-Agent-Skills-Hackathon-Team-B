#!/usr/bin/env Rscript
# Stage 3b - Forecast scenario table (2 / 4 weeks) vs bed capacity + line-list bed occupancy check. Run from repo root.
suppressPackageStartupMessages({ library(data.table); library(readxl) })
RUN <- "runs/scenario-b-analysis/run-20261211-0854/03_modelling"
f <- "data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx"
co_date <- as.Date("2026-04-28")
hz <- fread(file.path(RUN, "forecast/outputs/scenario_horizon_summary.csv"))
fac <- as.data.table(read_excel(f, "facilities")); cap <- sum(fac$beds)
wide <- dcast(hz, scenario ~ metric, value.var = c("median", "lo95", "hi95"))
fmt <- function(m, l, h) sprintf("%s (%s-%s)", format(m, big.mark = ","), format(l, big.mark = ","), format(h, big.mark = ","))
tab <- hz[, .(value_95UI = fmt(median, lo95, hi95), prob_exceed_capacity), by = .(scenario, metric)]
tab[, bed_capacity := fifelse(grepl("beds", metric), cap, NA_integer_)]
fwrite(tab, file.path(RUN, "forecast/scenario_table_2wk_4wk.csv"))
# Line-list occupancy at cut-off (exact-duplicate removal only -> approximate; date_admission partly blanked -> lower bound)
ll <- as.data.table(read_excel(f, "linelist", guess_max = 1e5))
for (c in grep("^date", names(ll), value = TRUE)) set(ll, j = c, value = as.Date(ll[[c]]))
ll <- unique(ll)
occ <- ll[!is.na(hospital) & !is.na(date_admission) & date_admission <= co_date & (is.na(date_outcome) | date_outcome > co_date), .N, by = case_type]
occ <- rbind(occ, data.table(case_type = "Total (lower bound)", N = sum(occ$N)))
occ[, bed_capacity := cap]
fwrite(occ, file.path(RUN, "forecast/linelist_bed_occupancy_at_cutoff.csv"))
print(tab); print(occ)
