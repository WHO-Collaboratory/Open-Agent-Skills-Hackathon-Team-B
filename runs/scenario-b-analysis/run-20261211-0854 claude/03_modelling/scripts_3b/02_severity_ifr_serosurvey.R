#!/usr/bin/env Rscript
# Stage 3b - Data-anchored IFR / IHR (replaces the outbreak-severity skill's uncited default rho prior 35% [20-50%])
# and infant/outcome-handling audit. Run from repo root.
# PRIVACY: names used in memory for serosurvey -> contacts linkage only; never written.
suppressPackageStartupMessages({ library(data.table); library(readxl) })
set.seed(20260429)
f   <- "data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx"
RUN <- "runs/scenario-b-analysis/run-20261211-0854/03_modelling"
Se <- 0.873; Sp <- 0.989   # data dictionary (serosurvey assay validation)
B <- 5000L
sero <- as.data.table(read_excel(f, "serosurvey")); ct <- as.data.table(read_excel(f, "contacts"))
ctk <- ct[, .(k = paste(to, from, sep = "\u0001"), was_case)][, if (.N == 1L) .SD, by = k]
sero[, k := paste(contact_name, named_by, sep = "\u0001")]
sm <- merge(sero[, .(k, result)], ctk, by = "k", all.x = TRUE)[, k := NULL]
linked <- sm[!is.na(was_case)]
rg <- function(p) (p + Sp - 1) / (Se + Sp - 1)
rho_fun <- function(d) mean(d$was_case) / rg(mean(d$result == "positive"))
rho_pt <- rho_fun(linked)
rho_bs <- replicate(B, rho_fun(linked[sample(.N, replace = TRUE)]))
rho_bs <- pmin(rho_bs, 1)

sev <- fread(file.path(RUN, "severity/outputs/severity_pyramid_summary.csv"))
get_p <- function(m) sev[metric == m & is_primary == TRUE][1]
lnorm_draw <- function(r) { mu <- log(r$estimate_pct); s <- (log(r$hi95_pct) - log(r$lo95_pct)) / (2 * 1.96); exp(rnorm(B, mu, s)) }
cfr_d <- lnorm_draw(get_p("CFR")); chr_d <- lnorm_draw(get_p("CHR"))

par <- fread(file.path(RUN, "forecast/outputs/parameter_estimates.csv"))
rr <- par[grepl("ascertainment \\(rho\\)", parameter)]
rho_fc <- plogis(rnorm(B, qlogis(rr$estimate / 100), (qlogis(rr$upper_95 / 100) - qlogis(rr$lower_95 / 100)) / (2 * 1.96)))

q <- function(x) round(c(median(x), quantile(x, c(.025, .975))), 2)
out <- rbindlist(list(
  data.table(quantity = "Ascertainment rho (serosurvey contacts: notified / RG-corrected infected)", source = "Serosurvey x contacts (this run)",
             t(q(100 * rho_bs))),
  data.table(quantity = "IFR (%) = CFR x rho_sero", source = "Serosurvey-anchored (contacts; likely UPPER bound on rho -> upper-bound IFR)", t(q(cfr_d * rho_bs))),
  data.table(quantity = "IHR (%) = CHR x rho_sero", source = "Serosurvey-anchored (contacts; upper-bound)", t(q(chr_d * rho_bs))),
  data.table(quantity = "Ascertainment rho (forecast SEIRV posterior)", source = "outbreak-forecast posterior (Beta(7,13) prior + alerts/case fit)", t(q(100 * rho_fc))),
  data.table(quantity = "IFR (%) = CFR x rho_SEIRV", source = "Transmission-model anchored", t(q(cfr_d * rho_fc))),
  data.table(quantity = "IHR (%) = CHR x rho_SEIRV", source = "Transmission-model anchored", t(q(chr_d * rho_fc))),
  data.table(quantity = "IFR (%) skill default", source = "outbreak-severity skill primary row: uncited default prior rho=35% [20-50%] - NOT used as headline",
             t(round(unlist(get_p("IFR")[, .(estimate_pct, lo95_pct, hi95_pct)]), 2)))
), use.names = FALSE)
setnames(out, c("quantity", "source", "estimate", "lo95", "hi95"))
out[, n_sero_linked := nrow(linked)]; out[, n_sero_total := nrow(sm)]
out[, note := "CFR/CHR uncertainty propagated as log-normal from skill 95% CI; rho_sero bootstrap over participants (5,000); assay Se 87.3%/Sp 98.9% from data dictionary"]
fwrite(out, file.path(RUN, "severity/ifr_ihr_data_anchored.csv"))
print(out[, 1:5])
cat(sprintf("linked %d/%d sero participants; crude Ab+ %.1f%%; RG prev %.1f%%; notified share %.1f%%\n",
            nrow(linked), nrow(sm), 100 * mean(linked$result == "positive"), 100 * rg(mean(linked$result == "positive")), 100 * mean(linked$was_case)))

# ---- Infant / outcome handling audit ----
ll <- as.data.table(read_excel(f, "linelist", guess_max = 1e5))
raw_age <- as.data.table(read_excel("data-scenario-B/raw/outbreak_data_2026-04-29.xlsx", "linelist", col_types = "text"))$age
audit <- data.table(
  check = c("Processed linelist: records with age == 0", "Processed linelist: records with 0 < age < 1", "Processed linelist: minimum age",
            "Processed linelist: age missing", "Raw linelist: age strings indicating months/<1 (e.g. 'mo', 'month', '<1', '0')",
            "Processed outcome values not already lower-case/trimmed", "Skill age_group cut (breaks -1,4,14,64,200) includes age 0",
            "Skill age_fine cut (breaks 0,2,...) includes age 0", "Patched vs unpatched severity outputs (all primary CSVs)"),
  result = c(sum(ll$age == 0, na.rm = TRUE), sum(ll$age > 0 & ll$age < 1, na.rm = TRUE), min(ll$age, na.rm = TRUE), sum(is.na(ll$age)),
             sum(grepl("mo|month|<\\s*1|^\\s*0(\\.|\\s|$)", raw_age, ignore.case = TRUE)),
             sum(!is.na(ll$outcome) & ll$outcome != tolower(trimws(ll$outcome))),
             "yes", "NO - latent bug (age 0 would fall outside fine bands); patched copy uses -1", "identical (0 records affected)"))
fwrite(audit, file.path(RUN, "severity/infant_and_outcome_handling_audit.csv"))
print(audit)
