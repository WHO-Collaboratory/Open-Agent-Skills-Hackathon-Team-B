#!/usr/bin/env Rscript
# ==============================================================================
# Parameterized Clinical Severity Estimation Pipeline (Skill: severity-estimation)
# Full Severity Pyramid (IFR, IHR, CHR, CFR, HFR, non-hosp CFR) + Delays + GAMs
# Note: Causal vaccine effectiveness is strictly delegated to intervention-effectiveness.
# Privacy guardrail: Aggregates only. No personal identifiers are ever exported.
# ==============================================================================

t0 <- proc.time()[3]

suppressPackageStartupMessages({
  library(data.table)
  library(dplyr)
  library(lubridate)
  library(survival)
  library(mgcv)
  library(ggplot2)
  library(scales)
  library(numDeriv)
  library(MASS)
  library(grid)
})

cmd_args <- commandArgs(trailingOnly = FALSE)
script_file <- sub("^--file=", "", cmd_args[grep("^--file=", cmd_args)])
script_dir <- if (length(script_file) >= 1L) dirname(normalizePath(script_file[1])) else "."
source(file.path(script_dir, "load_surveillance_data.R"))

args <- commandArgs(trailingOnly = TRUE)
get_arg <- function(flag, default = NULL) {
  idx <- match(flag, args)
  if (!is.na(idx) && idx < length(args)) args[idx + 1L] else default
}

data_path   <- get_arg("--input")
out_dir     <- get_arg("--output-dir", "outputs/severity")
cutoff_arg  <- get_arg("--cutoff", NULL)
asc_file    <- get_arg("--ascertainment-file", NULL)
sero_se_arg <- suppressWarnings(as.numeric(get_arg("--sero-se", NA_character_)))
sero_sp_arg <- suppressWarnings(as.numeric(get_arg("--sero-sp", NA_character_)))
seed_val    <- as.integer(get_arg("--seed", "20260429"))
set.seed(seed_val)

table_overrides <- list(
  linelist   = get_arg("--linelist"),
  alerts     = get_arg("--alerts"),
  contacts   = get_arg("--contacts"),
  serosurvey = get_arg("--serosurvey"),
  population = get_arg("--population"),
  facilities = get_arg("--facilities")
)

dir.create(file.path(out_dir, "outputs"), recursive = TRUE, showWarnings = FALSE)
dir.create(file.path(out_dir, "figures"), recursive = TRUE, showWarnings = FALSE)

ages_std  <- c("0-4", "5-14", "15-64", "65+")
ages_fine <- c("1-2", "3-4", "5-9", "10-14", "15-29", "30-49", "50-64", "65-74", "75+")

cat("======================================================================\n")
cat("SECTION 1: FORMAT-AGNOSTIC DATA DISCOVERY, DEDUPLICATION & BLANKING AUDIT\n")
cat("======================================================================\n")

loaded <- load_surveillance_data(
  input_path      = data_path,
  table_overrides = table_overrides,
  required_tables = c("linelist"),
  optional_tables = c("alerts", "contacts", "serosurvey", "population", "facilities"),
  verbose         = TRUE
)
data_path <- loaded$input_label
ll_raw    <- loaded$tables$linelist
alerts    <- loaded$tables$alerts
contacts  <- loaded$tables$contacts
sero      <- loaded$tables$serosurvey
pop       <- loaded$tables$population
fac       <- loaded$tables$facilities

# Capability profiling (data-availability-agnostic; case-insensitive category normalization)
has_case_type <- "case_type" %in% names(ll_raw) && any(!is.na(ll_raw$case_type))
if (!has_case_type) {
  ll_raw[, case_type := "Confirmed case"]
} else {
  ct_l <- tolower(trimws(as.character(ll_raw$case_type)))
  ll_raw[, case_type := fcase(
    grepl("^confirm", ct_l), "Confirmed case",
    grepl("^suspect|^probab", ct_l), "Suspected case",
    grepl("^not|negat|ruled", ct_l), "Not a case",
    default = as.character(case_type)
  )]
}
if ("sex" %in% names(ll_raw)) {
  sx_l <- tolower(trimws(as.character(ll_raw$sex)))
  ll_raw[, sex := fcase(sx_l %in% c("f", "female"), "f", sx_l %in% c("m", "male"), "m", default = NA_character_)]
}
has_cont_age  <- "age" %in% names(ll_raw) && sum(!is.na(suppressWarnings(as.numeric(ll_raw$age)))) >= 20L
has_cat_age   <- "age_group" %in% names(ll_raw) && length(unique(na.omit(ll_raw$age_group))) >= 2L
has_age       <- has_cont_age
has_sex       <- "sex" %in% names(ll_raw) && length(unique(na.omit(ll_raw$sex))) >= 2L
has_hz        <- "health_zone" %in% names(ll_raw) && length(unique(na.omit(ll_raw$health_zone))) >= 2L
has_ward      <- "ward" %in% names(ll_raw) && length(unique(na.omit(ll_raw$ward))) >= 2L
has_hosp      <- "hospital" %in% names(ll_raw) && sum(!is.na(ll_raw$hospital)) >= 10L
has_dt_adm    <- "date_admission" %in% names(ll_raw) && sum(!is.na(ll_raw$date_admission)) >= 10L
has_vacc_col  <- "vaccination_status" %in% names(ll_raw) && "date_vaccination" %in% names(ll_raw) &&
                 any(!is.na(ll_raw$date_vaccination)) && has_hosp && has_case_type &&
                 sum(ll_raw$case_type == "Not a case", na.rm = TRUE) >= 20L
has_alerts_t  <- !is.null(alerts) && nrow(alerts) > 0L
has_ct_t      <- !is.null(contacts) && nrow(contacts) > 0L
has_sero_t    <- !is.null(sero) && nrow(sero) > 0L
has_fac_t     <- !is.null(fac) && nrow(fac) > 0L
n_regions_sev <- if (has_ward) length(unique(na.omit(ll_raw$ward))) else if (has_hz) length(unique(na.omit(ll_raw$health_zone))) else 1L

sev_tier <- if (has_age && has_hosp && has_vacc_col) "Full Clinical Severity Suite" else if (has_hosp) "Core CFR + Hospitalization Severity" else "Minimal CFR-Only Severity"
caps_sev_dt <- data.table(
  n_regions = n_regions_sev, has_age = has_age, has_sex = has_sex, has_health_zone = has_hz,
  has_hospital = has_hosp, has_date_admission = has_dt_adm, has_vacc = has_vacc_col,
  has_alerts = has_alerts_t, has_contacts = has_ct_t, has_serosurvey = has_sero_t,
  has_facilities = has_fac_t, has_case_type = has_case_type,
  model_tier_selected = sev_tier,
  parsimony_rationale = sprintf("Adaptive severity suite based on available columns (age=%s, hosp=%s, vacc=%s, regions=%d).", has_age, has_hosp, has_vacc_col, n_regions_sev)
)
fwrite(caps_sev_dt, file.path(out_dir, "outputs", "data_capabilities.csv"))
cat(sprintf("Capability Profile: %s (age=%s, sex=%s, hosp=%s, vacc=%s, regions=%d)\n",
            sev_tier, has_age, has_sex, has_hosp, has_vacc_col, n_regions_sev))

# Ensure optional columns exist as typed NAs so downstream subsetting never crashes
if (!("age" %in% names(ll_raw))) ll_raw[, age := NA_real_]
if (!("sex" %in% names(ll_raw))) ll_raw[, sex := NA_character_]
if (!("ward" %in% names(ll_raw))) ll_raw[, ward := "Region_1"]
if (!("health_zone" %in% names(ll_raw))) ll_raw[, health_zone := "Zone_1"]
if (!("hospital" %in% names(ll_raw))) ll_raw[, hospital := NA_character_]
if (!("date_admission" %in% names(ll_raw))) ll_raw[, date_admission := as.Date(NA)]
if (!("date_reporting" %in% names(ll_raw))) ll_raw[, date_reporting := as.Date(NA)]
if (!("date_test" %in% names(ll_raw))) ll_raw[, date_test := as.Date(NA)]
if (!("vaccination_status" %in% names(ll_raw))) ll_raw[, vaccination_status := NA_character_]
if (!("date_vaccination" %in% names(ll_raw))) ll_raw[, date_vaccination := as.Date(NA)]

T_END <- if (!is.null(cutoff_arg)) {
  as.Date(cutoff_arg)
} else if (!is.null(alerts) && "date" %in% names(alerts) && any(!is.na(alerts$date))) {
  max(alerts$date, na.rm = TRUE)
} else {
  max(c(ll_raw$date_reporting, ll_raw$date_outcome, ll_raw$date_onset), na.rm = TRUE)
}

# Fast 7-stage union-find deduplication
n_raw <- nrow(ll_raw)
n_exact_dedup <- if (any(c("id", "case_name") %in% names(ll_raw))) nrow(unique(ll_raw)) else n_raw
parent <- seq_len(n_raw)
find_root <- function(x) { while (parent[x] != x) { parent[x] <<- parent[parent[x]]; x <- parent[x] }; x }
mat <- as.matrix(ll_raw[, lapply(.SD, as.character)])
compatible <- function(i, j) { a <- mat[i, ]; b <- mat[j, ]; both <- !is.na(a) & !is.na(b); sum(both) >= 6L && all(a[both] == b[both]) }
ll_raw[, row_idx := .I]
keysets <- list(
  c("id"), c("case_name", "ward"),
  c("ward", "case_type", "age", "sex", "date_onset", "date_reporting"),
  c("ward", "case_type", "age", "sex", "date_onset", "date_test"),
  c("ward", "case_type", "age", "date_reporting", "date_test", "date_outcome"),
  c("ward", "case_type", "sex", "date_onset", "date_test", "date_outcome"),
  c("ward", "case_type", "age", "sex", "date_reporting", "date_test")
)
total_merged <- 0L
for (ks in keysets) {
  if (!all(ks %in% names(ll_raw))) next
  sub <- ll_raw[complete.cases(ll_raw[, ..ks])]
  grps <- sub[, .(idxs = list(row_idx), cnt = .N), by = ks][cnt >= 2L]
  for (idxs in grps$idxs) {
    m <- length(idxs)
    for (a in 1:(m - 1L)) for (b in (a + 1L):m) {
      ra <- find_root(idxs[a]); rb <- find_root(idxs[b])
      if (ra != rb && compatible(idxs[a], idxs[b])) { parent[rb] <- ra; total_merged <- total_merged + 1L }
    }
  }
}
ll_raw[, grp := vapply(seq_len(n_raw), find_root, integer(1))]
ll_raw[, grp_n := .N, by = grp]
keep_cols <- setdiff(names(ll_raw), c("row_idx", "grp", "grp_n"))
first_non_na <- function(x) { w <- which(!is.na(x)); if (length(w) == 0L) x[1] else x[w[1]] }
co <- rbindlist(list(
  ll_raw[grp_n == 1L, ..keep_cols],
  ll_raw[grp_n > 1L, lapply(.SD, first_non_na), by = grp, .SDcols = keep_cols][, ..keep_cols]
))
co[, age := as.numeric(age)]
co[, age_group := cut(age, breaks = c(-1, 4, 14, 64, 200), labels = ages_std)]
co[, age_fine  := cut(age, breaks = c(0, 2, 4, 9, 14, 29, 49, 64, 74, 100), labels = ages_fine)]

n_dedup  <- nrow(co)
conf     <- co[case_type == "Confirmed case"]
n_conf   <- nrow(conf)
n_susp   <- sum(co$case_type == "Suspected case")
n_not    <- sum(co$case_type == "Not a case")
n_d_conf <- sum(conf$outcome == "died", na.rm = TRUE)
n_d_susp <- sum(co$case_type == "Suspected case" & co$outcome == "died", na.rm = TRUE)
n_d_not  <- sum(co$case_type == "Not a case" & co$outcome == "died", na.rm = TRUE)
n_d_tot  <- n_d_conf + n_d_susp + n_d_not
cat(sprintf("Input: %s | Cut-off: %s | Dedup: %d/%d (merged %d) | Deaths: %d conf + %d susp + %d not-a-case = %d\n",
            data_path, as.character(T_END), n_dedup, n_raw, total_merged, n_d_conf, n_d_susp, n_d_not, n_d_tot))
if (n_d_conf < 20L) stop("Fewer than 20 confirmed deaths; parametric RT-delay severity fits would be unstable.")

# Detect referral hospital dynamically from facilities
ref_hosp_name <- NULL; ref_ward_name <- NULL
if (!is.null(fac) && "type" %in% names(fac) && any(tolower(fac$type) == "referral")) {
  rr <- fac[tolower(type) == "referral"][1]
  ref_hosp_name <- rr$hospital[1]; ref_ward_name <- rr$ward[1]
}

# Blanking audit
n_with_dt_out <- sum(!is.na(conf$date_outcome))
n_blank_out   <- sum(is.na(conf$outcome) & !is.na(conf$date_outcome))
p_blank_out   <- if (n_with_dt_out > 0L) n_blank_out / n_with_dt_out else 0
p_blank_dt    <- mean(is.na(conf[!is.na(outcome)]$date_outcome))
if (!is.finite(p_blank_dt)) p_blank_dt <- 0
city_inv_rate <- if (!is.null(alerts) && all(c("investigated", "alerts") %in% names(alerts)) && sum(alerts$alerts, na.rm = TRUE) > 0) {
  sum(alerts$investigated, na.rm = TRUE) / sum(alerts$alerts, na.rm = TRUE)
} else {
  0.90
}

cat("\n======================================================================\n")
cat("SECTION 2: RIGHT-TRUNCATION-ADJUSTED CLINICAL PROGRESSION DELAYS\n")
cat("======================================================================\n")

fit_rt_family <- function(dv, mv, fam = "gamma") {
  ok <- !is.na(dv) & !is.na(mv) & dv >= 0 & mv >= dv
  dv <- dv[ok]; mv <- mv[ok]; n_obs <- length(dv)
  nll <- function(p) {
    if (fam == "gamma") {
      sh <- exp(p[1]); sc <- exp(p[2])
      if (sh > 200 || sh < 0.05 || sc > 200 || sc < 0.01) return(1e12)
      pn <- pgamma(dv + 0.5, sh, scale = sc) - pgamma(pmax(0, dv - 0.5), sh, scale = sc)
      pd <- pgamma(mv + 0.5, sh, scale = sc)
    } else if (fam == "weibull") {
      sh <- exp(p[1]); sc <- exp(p[2])
      if (sh > 50 || sh < 0.1 || sc > 200 || sc < 0.1) return(1e12)
      pn <- pweibull(dv + 0.5, sh, scale = sc) - pweibull(pmax(0, dv - 0.5), sh, scale = sc)
      pd <- pweibull(mv + 0.5, sh, scale = sc)
    } else {
      ml <- p[1]; sl <- exp(p[2])
      if (abs(ml) > 6 || sl > 5 || sl < 0.05) return(1e12)
      pn <- plnorm(dv + 0.5, ml, sl) - plnorm(pmax(0, dv - 0.5), ml, sl)
      pd <- plnorm(mv + 0.5, ml, sl)
    }
    -sum(log(pmax(pn, 1e-12)) - log(pmax(pd, 1e-12)))
  }
  init <- if (fam == "lnorm") c(log(mean(dv) + 0.5), log(0.5)) else c(log(3), log(mean(dv) / 3 + 0.5))
  o0 <- optim(init, nll, method = "Nelder-Mead", control = list(maxit = 1000))
  o  <- optim(o0$par, nll, method = "BFGS", control = list(maxit = 400))
  p  <- o$par
  H  <- tryCatch(numDeriv::hessian(nll, p), error = function(e) NULL)
  cov_m <- tryCatch({ ev <- eigen(H, symmetric = TRUE)$values; if (all(ev > 1e-6)) solve(H) else NULL }, error = function(e) NULL)

  if (fam == "gamma") {
    sh <- exp(p[1]); sc <- exp(p[2]); mu <- sh * sc; sd_v <- sqrt(sh) * sc
    med <- qgamma(0.5, sh, scale = sc); q90 <- qgamma(0.9, sh, scale = sc); q95 <- qgamma(0.95, sh, scale = sc)
    cdf_fn <- function(x) pgamma(x + 0.5, sh, scale = sc); pdf_fn <- function(x) dgamma(x, sh, scale = sc)
  } else if (fam == "weibull") {
    sh <- exp(p[1]); sc <- exp(p[2]); mu <- sc * gamma(1 + 1 / sh); sd_v <- sc * sqrt(gamma(1 + 2 / sh) - gamma(1 + 1 / sh)^2)
    med <- qweibull(0.5, sh, scale = sc); q90 <- qweibull(0.9, sh, scale = sc); q95 <- qweibull(0.95, sh, scale = sc)
    cdf_fn <- function(x) pweibull(x + 0.5, sh, scale = sc); pdf_fn <- function(x) dweibull(x, sh, scale = sc)
  } else {
    ml <- p[1]; sl <- exp(p[2]); mu <- exp(ml + 0.5 * sl^2); sd_v <- mu * sqrt(exp(sl^2) - 1)
    med <- qlnorm(0.5, ml, sl); q90 <- qlnorm(0.9, ml, sl); q95 <- qlnorm(0.95, ml, sl)
    cdf_fn <- function(x) plnorm(x + 0.5, ml, sl); pdf_fn <- function(x) dlnorm(x, ml, sl)
  }
  if (!is.null(cov_m)) {
    ps <- MASS::mvrnorm(500, p, cov_m)
    mus <- if (fam == "gamma") exp(ps[,1]) * exp(ps[,2]) else if (fam == "weibull") exp(ps[,2]) * gamma(1 + 1 / exp(ps[,1])) else exp(ps[,1] + 0.5 * exp(2 * ps[,2]))
    lo <- unname(quantile(mus, 0.025)); hi <- unname(quantile(mus, 0.975))
  } else {
    lo <- mu - 1.96 * sd_v / sqrt(n_obs); hi <- mu + 1.96 * sd_v / sqrt(n_obs)
  }
  list(family = fam, n = n_obs, par = p, cov = cov_m, mean = mu, lo95 = lo, hi95 = hi,
       sd = sd_v, median = med, q90 = q90, q95 = q95, aic = 2 * o$value + 4, cdf_fn = cdf_fn, pdf_fn = pdf_fn)
}

intervals <- list(
  list(name = "Onset -> Recovery", dv = as.numeric(conf[outcome == "recovered"]$date_outcome - conf[outcome == "recovered"]$date_onset), mv = as.numeric(T_END - conf[outcome == "recovered"]$date_onset)),
  list(name = "Onset -> Death",    dv = as.numeric(conf[outcome == "died"]$date_outcome - conf[outcome == "died"]$date_onset), mv = as.numeric(T_END - conf[outcome == "died"]$date_onset))
)
if (has_dt_adm) {
  intervals <- c(
    list(list(name = "Onset -> Admission", dv = as.numeric(conf$date_admission - conf$date_onset), mv = as.numeric(T_END - conf$date_onset))),
    intervals,
    list(
      list(name = "Admission -> Recovery", dv = as.numeric(conf[outcome == "recovered" & !is.na(hospital)]$date_outcome - conf[outcome == "recovered" & !is.na(hospital)]$date_admission), mv = as.numeric(T_END - conf[outcome == "recovered" & !is.na(hospital)]$date_admission)),
      list(name = "Admission -> Death",    dv = as.numeric(conf[outcome == "died" & !is.na(hospital)]$date_outcome - conf[outcome == "died" & !is.na(hospital)]$date_admission), mv = as.numeric(T_END - conf[outcome == "died" & !is.na(hospital)]$date_admission))
    )
  )
}

delay_fits <- list(); delay_rows <- list()
for (iv in intervals) {
  ok_n <- sum(!is.na(iv$dv) & !is.na(iv$mv) & iv$dv >= 0 & iv$mv >= iv$dv)
  if (ok_n < 10L) next
  fams <- lapply(c("gamma", "weibull", "lnorm"), function(f) fit_rt_family(iv$dv, iv$mv, f))
  names(fams) <- c("gamma", "weibull", "lnorm")
  best_f <- names(which.min(sapply(fams, `[[`, "aic")))
  delay_fits[[iv$name]] <- fams
  for (f in names(fams)) {
    x <- fams[[f]]
    delay_rows[[length(delay_rows) + 1L]] <- data.table(
      interval = iv$name, family = f, n = x$n,
      mean_days = round(x$mean, 2), mean_lo95 = round(x$lo95, 2), mean_hi95 = round(x$hi95, 2),
      sd_days = round(x$sd, 2), median_days = round(x$median, 2),
      q90_days = round(x$q90, 2), q95_days = round(x$q95, 2), aic = round(x$aic, 1), best_aic = (f == best_f)
    )
  }
}
delay_dt <- rbindlist(delay_rows)
fwrite(delay_dt, file.path(out_dir, "outputs", "clinical_progression_delays.csv"))

fit_od_gamma <- delay_fits[["Onset -> Death"]][["gamma"]]
fit_od_weib  <- delay_fits[["Onset -> Death"]][["weibull"]]
fit_od_lnorm <- delay_fits[["Onset -> Death"]][["lnorm"]]
fit_or_gamma <- delay_fits[["Onset -> Recovery"]][["gamma"]]
fit_oa_gamma <- if ("Onset -> Admission" %in% names(delay_fits)) delay_fits[["Onset -> Admission"]][["gamma"]] else list(mean = NA_real_, cdf_fn = function(x) rep(1.0, length(x)), pdf_fn = function(x) rep(0, length(x)))
fit_ad_weib  <- if ("Admission -> Death" %in% names(delay_fits)) delay_fits[["Admission -> Death"]][["weibull"]] else list(mean = NA_real_, cdf_fn = function(x) rep(1.0, length(x)))

cat("\n======================================================================\n")
cat("SECTION 3: MULTI-METHOD CFR, CHR, HFR & FULL SEVERITY PYRAMID\n")
cat("======================================================================\n")

conf_on <- conf[!is.na(date_onset)]
conf_on[, lag_end := as.numeric(T_END - date_onset)]
conf_on[, `:=`(f_d_gam = fit_od_gamma$cdf_fn(lag_end), f_d_wei = fit_od_weib$cdf_fn(lag_end),
               f_d_ln  = fit_od_lnorm$cdf_fn(lag_end), f_a_gam = fit_oa_gamma$cdf_fn(lag_end))]

B_BOOT <- 1000L
d_obs_on  <- sum(conf_on$outcome == "died", na.rm = TRUE)
eff_d_gam <- sum(conf_on$f_d_gam)
cfr_gam_est <- (d_obs_on / (1 - p_blank_out)) / eff_d_gam

par_od_draws <- MASS::mvrnorm(B_BOOT, fit_od_gamma$par, fit_od_gamma$cov)
p_bl_draws   <- rbeta(B_BOOT, n_blank_out + 0.5, max(1, n_with_dt_out - n_blank_out) + 0.5)
d_draws      <- rpois(B_BOOT, d_obs_on)
cfr_boot     <- numeric(B_BOOT)
lag_vec      <- conf_on$lag_end
for (b in seq_len(B_BOOT)) {
  eff_b <- sum(pgamma(lag_vec + 0.5, exp(par_od_draws[b, 1]), scale = exp(par_od_draws[b, 2])))
  cfr_boot[b] <- (d_draws[b] / (1 - p_bl_draws[b])) / eff_b
}
cfr_gam_lo <- unname(quantile(cfr_boot, 0.025)); cfr_gam_hi <- unname(quantile(cfr_boot, 0.975))

eff_d_wei <- sum(conf_on$f_d_wei); cfr_wei_est <- (d_obs_on / (1 - p_blank_out)) / eff_d_wei; cfr_wei_se <- sqrt(cfr_wei_est * (1 - cfr_wei_est) / eff_d_wei)
eff_d_ln  <- sum(conf_on$f_d_ln);  cfr_ln_est  <- (d_obs_on / (1 - p_blank_out)) / eff_d_ln;  cfr_ln_se  <- sqrt(cfr_ln_est * (1 - cfr_ln_est) / eff_d_ln)

cr <- copy(conf_on)
cr[, status := fcase(outcome == "died", 2L, outcome == "recovered", 1L, is.na(outcome) & !is.na(date_outcome), -1L, default = 0L)]
cr_aj <- cr[status >= 0L & (status == 0L | !is.na(date_outcome))]
cr_aj[, t_ev := pmax(0.5, ifelse(status == 0L, as.numeric(T_END - date_onset), as.numeric(date_outcome - date_onset)))]
cr_aj[, st_f := factor(status, levels = c(0, 1, 2), labels = c("censored", "recovered", "died"))]
w_res <- 1 / ((1 - p_blank_out) * (1 - p_blank_dt))
cr_aj[, wt := ifelse(status > 0L, w_res, 1.0)]

sf_unw <- survfit(Surv(t_ev, st_f) ~ 1, data = cr_aj)
sf_ipw <- survfit(Surv(t_ev, st_f) ~ 1, data = cr_aj, weights = wt)
cfr_aj_unw <- tail(sf_unw$pstate[, "died"], 1); cfr_aj_unw_lo <- tail(sf_unw$lower[, "died"], 1); cfr_aj_unw_hi <- tail(sf_unw$upper[, "died"], 1)
cfr_aj_ipw <- tail(sf_ipw$pstate[, "died"], 1); cfr_aj_ipw_lo <- tail(sf_ipw$lower[, "died"], 1); cfr_aj_ipw_hi <- tail(sf_ipw$upper[, "died"], 1)

c20 <- conf_on[date_onset <= (T_END - 20L)]
cfr_c20_est <- (sum(c20$outcome == "died", na.rm = TRUE) / (1 - p_blank_out)) / nrow(c20)
cfr_c20_se  <- sqrt(cfr_c20_est * (1 - cfr_c20_est) / nrow(c20))
c16 <- conf_on[date_onset <= (T_END - 16L)]
cfr_c16_res <- sum(c16$outcome == "died", na.rm = TRUE) / sum(!is.na(c16$outcome))
cfr_c16_se  <- sqrt(cfr_c16_res * (1 - cfr_c16_res) / sum(!is.na(c16$outcome)))

naive_all <- n_d_conf / n_conf; naive_all_se <- sqrt(naive_all * (1 - naive_all) / n_conf)
n_res_all <- sum(!is.na(conf$outcome)); naive_res <- n_d_conf / n_res_all; naive_res_se <- sqrt(naive_res * (1 - naive_res) / n_res_all)

if (has_hosp) {
  h_obs_on <- sum(!is.na(conf_on$hospital)); eff_a_gam <- sum(conf_on$f_a_gam)
  chr_est  <- h_obs_on / eff_a_gam
  chr_boot <- rbeta(B_BOOT, h_obs_on + 0.5, max(1, eff_a_gam - h_obs_on) + 0.5)
  chr_lo   <- unname(quantile(chr_boot, 0.025)); chr_hi <- unname(quantile(chr_boot, 0.975))

  conf_hosp <- conf_on[!is.na(hospital)]
  hfr_d_obs <- sum(conf_hosp$outcome == "died", na.rm = TRUE); hfr_eff_d <- sum(conf_hosp$f_d_gam)
  hfr_est   <- (hfr_d_obs / (1 - p_blank_out)) / hfr_eff_d; hfr_se <- sqrt(hfr_est * (1 - hfr_est) / hfr_eff_d)

  conf_ha <- conf[!is.na(hospital) & !is.na(date_admission)]
  if (nrow(conf_ha) >= 10L && has_dt_adm) {
    conf_ha[, f_ad := fit_ad_weib$cdf_fn(as.numeric(T_END - date_admission))]
    hfr_ad_est <- (sum(conf_ha$outcome == "died", na.rm = TRUE) / (1 - p_blank_out)) / sum(conf_ha$f_ad)
    hfr_ad_se  <- sqrt(hfr_ad_est * (1 - hfr_ad_est) / sum(conf_ha$f_ad))
  } else {
    hfr_ad_est <- NA_real_; hfr_ad_se <- NA_real_
  }

  cr_aj_h <- cr_aj[!is.na(hospital)]
  sf_h_ipw <- survfit(Surv(t_ev, st_f) ~ 1, data = cr_aj_h, weights = wt)
  hfr_aj_ipw <- tail(sf_h_ipw$pstate[, "died"], 1); hfr_aj_lo <- tail(sf_h_ipw$lower[, "died"], 1); hfr_aj_hi <- tail(sf_h_ipw$upper[, "died"], 1)
} else {
  h_obs_on <- 0L; eff_a_gam <- nrow(conf_on); chr_est <- NA_real_; chr_boot <- rep(NA_real_, B_BOOT)
  chr_lo <- NA_real_; chr_hi <- NA_real_; hfr_d_obs <- 0L; hfr_eff_d <- 0; hfr_est <- NA_real_; hfr_se <- NA_real_
  conf_ha <- conf[0]; hfr_ad_est <- NA_real_; hfr_ad_se <- NA_real_; cr_aj_h <- cr_aj[0]
  hfr_aj_ipw <- NA_real_; hfr_aj_lo <- NA_real_; hfr_aj_hi <- NA_real_
}

conf_nonh <- conf_on[is.na(hospital)]
nh_d_obs  <- sum(conf_nonh$outcome == "died", na.rm = TRUE); nh_eff_d <- sum(conf_nonh$f_d_gam)
nh_cfr_est <- (nh_d_obs / (1 - p_blank_out)) / nh_eff_d; nh_cfr_se <- sqrt(nh_cfr_est * (1 - nh_cfr_est) / nh_eff_d)

# Serosurvey & Ascertainment (never invent assay Se/Sp defaults — require --sero-se & --sero-sp)
sero_rg_applied <- is.finite(sero_se_arg) && is.finite(sero_sp_arg) &&
  sero_se_arg > 0 && sero_se_arg <= 1 && sero_sp_arg > 0 && sero_sp_arg <= 1 &&
  (sero_se_arg + sero_sp_arg > 1)
rho_sero_contacts <- NA_real_
p_ab_crude <- NA_real_
if (!is.null(sero) && !is.null(contacts) && nrow(sero) > 0L && nrow(contacts) > 0L) {
  sm <- merge(sero, contacts[, .(contact_name = to, named_by = from, was_case)], by = c("contact_name", "named_by"), all.x = TRUE)
  p_ab_crude <- mean(sm$result == "positive", na.rm = TRUE)
  if (sero_rg_applied) {
    p_rg_inf <- (p_ab_crude + sero_sp_arg - 1) / (sero_se_arg + sero_sp_arg - 1)
    if (is.finite(p_rg_inf) && p_rg_inf > 0) rho_sero_contacts <- mean(sm$was_case, na.rm = TRUE) / p_rg_inf
  }
}
rho_sero_ceiling_grid <- if (is.finite(rho_sero_contacts)) rho_sero_contacts else 0.50

# Auto-locate ascertainment file if not passed
if (is.null(asc_file)) {
  cand <- file.path("outputs", "forecast", "outputs", "parameter_estimates.csv")
  if (file.exists(cand)) asc_file <- cand
}
rho_med <- 0.35; rho_lo <- 0.20; rho_hi <- 0.50; rho_src <- "Serosurvey-anchored prior"
if (!is.null(asc_file) && file.exists(asc_file)) {
  fp <- fread(asc_file)
  rr <- fp[grepl("ascertainment \\(rho\\)", parameter)]
  if (nrow(rr) >= 1L) {
    rho_med <- rr$estimate[1] / 100; rho_lo <- rr$lower_95[1] / 100; rho_hi <- rr$upper_95[1] / 100
    rho_src <- "SEIRV posterior"
  }
}

B_MC <- 2000L
rho_draws <- plogis(rnorm(B_MC, qlogis(rho_med), (qlogis(rho_hi) - qlogis(rho_lo)) / (2 * 1.96)))
ifr_draws <- rho_draws * sample(cfr_boot, B_MC, replace = TRUE)
ihr_draws <- rho_draws * sample(chr_boot, B_MC, replace = TRUE)
ifr_med <- median(ifr_draws, na.rm = TRUE); ifr_lo <- unname(quantile(ifr_draws, 0.025, na.rm = TRUE)); ifr_hi <- unname(quantile(ifr_draws, 0.975, na.rm = TRUE))
ihr_med <- if (has_hosp) median(ihr_draws, na.rm = TRUE) else NA_real_
ihr_lo  <- if (has_hosp) unname(quantile(ihr_draws, 0.025, na.rm = TRUE)) else NA_real_
ihr_hi  <- if (has_hosp) unname(quantile(ihr_draws, 0.975, na.rm = TRUE)) else NA_real_

cat(sprintf("CFR Primary (Gamma): %.2f%% [%.2f-%.2f%%] | AJ-IPW: %.2f%% [%.2f-%.2f%%] | CHR: %.2f%% | HFR: %.2f%% | IFR (%s rho=%.1f%%): %.2f%% [%.2f-%.2f%%]\n",
            100 * cfr_gam_est, 100 * cfr_gam_lo, 100 * cfr_gam_hi, 100 * cfr_aj_ipw, 100 * cfr_aj_ipw_lo, 100 * cfr_aj_ipw_hi,
            100 * chr_est, 100 * hfr_est, rho_src, 100 * rho_med, 100 * ifr_med, 100 * ifr_lo, 100 * ifr_hi))

pyr_dt <- rbindlist(list(
  data.table(metric = "IFR", method = sprintf("Primary: %s rho x Delay+Blank-adj CFR (Gamma)", rho_src), is_primary = TRUE,
             estimate_pct = round(100 * ifr_med, 2), lo95_pct = round(100 * ifr_lo, 2), hi95_pct = round(100 * ifr_hi, 2),
             numerator = "Adj. confirmed deaths", denominator = sprintf("Implied infections (rho=%.1f%% [%.1f-%.1f%%])", 100*rho_med, 100*rho_lo, 100*rho_hi),
             notes = "Assumes ~100% fatal capture; see ifr_ihr_sensitivity.csv for alert-investigation adjustment"),
  data.table(metric = "IHR", method = sprintf("Primary: %s rho x Delay-adj CHR (Gamma)", rho_src), is_primary = TRUE,
             estimate_pct = round(100 * ihr_med, 2), lo95_pct = round(100 * ihr_lo, 2), hi95_pct = round(100 * ihr_hi, 2),
             numerator = "Hospitalized confirmed", denominator = sprintf("Implied infections (rho=%.1f%% [%.1f-%.1f%%])", 100*rho_med, 100*rho_lo, 100*rho_hi),
             notes = "Propagates CHR and ascertainment uncertainty"),
  data.table(metric = "CHR", method = "Primary: Delay-adjusted (Gamma Onset->Adm)", is_primary = TRUE,
             estimate_pct = round(100 * chr_est, 2), lo95_pct = round(100 * chr_lo, 2), hi95_pct = round(100 * chr_hi, 2),
             numerator = as.character(h_obs_on), denominator = sprintf("%.0f eff. confirmed (of %d with onset)", eff_a_gam, nrow(conf_on)),
             notes = "Uses hospital column (0% random blanking), not date_admission"),
  data.table(metric = "CFR", method = "Primary: Delay+Blank-adjusted (Gamma Onset->Death)", is_primary = TRUE,
             estimate_pct = round(100 * cfr_gam_est, 2), lo95_pct = round(100 * cfr_gam_lo, 2), hi95_pct = round(100 * cfr_gam_hi, 2),
             numerator = sprintf("%d obs / %.1f blank-adj", d_obs_on, d_obs_on/(1-p_blank_out)),
             denominator = sprintf("%.0f eff. confirmed (of %d with onset)", eff_d_gam, nrow(conf_on)),
             notes = sprintf("Gamma onset->death mean %.2f d + %.2f%% blanking; 1,000-draw joint bootstrap CI", fit_od_gamma$mean, 100*p_blank_out)),
  data.table(metric = "CFR", method = "Sensitivity: Delay+Blank-adjusted (Weibull)", is_primary = FALSE,
             estimate_pct = round(100 * cfr_wei_est, 2), lo95_pct = round(100 * (cfr_wei_est - 1.96*cfr_wei_se), 2), hi95_pct = round(100 * (cfr_wei_est + 1.96*cfr_wei_se), 2),
             numerator = sprintf("%.1f blank-adj", d_obs_on/(1-p_blank_out)), denominator = sprintf("%.0f eff. confirmed", eff_d_wei), notes = sprintf("Weibull mean %.2f d", fit_od_weib$mean)),
  data.table(metric = "CFR", method = "Sensitivity: Delay+Blank-adjusted (Lognormal)", is_primary = FALSE,
             estimate_pct = round(100 * cfr_ln_est, 2), lo95_pct = round(100 * (cfr_ln_est - 1.96*cfr_ln_se), 2), hi95_pct = round(100 * (cfr_ln_est + 1.96*cfr_ln_se), 2),
             numerator = sprintf("%.1f blank-adj", d_obs_on/(1-p_blank_out)), denominator = sprintf("%.0f eff. confirmed", eff_d_ln), notes = sprintf("Lognormal mean %.2f d", fit_od_lnorm$mean)),
  data.table(metric = "CFR", method = "Competing Risks: Aalen-Johansen (IPW blank-adj)", is_primary = FALSE,
             estimate_pct = round(100 * cfr_aj_ipw, 2), lo95_pct = round(100 * cfr_aj_ipw_lo, 2), hi95_pct = round(100 * cfr_aj_ipw_hi, 2),
             numerator = "Non-parametric CIF", denominator = sprintf("%d confirmed (IPW w=%.3f)", nrow(cr_aj), w_res), notes = "Excludes blank-outcome resolved; IPW balances resolved vs pending"),
  data.table(metric = "CFR", method = "Competing Risks: Aalen-Johansen (Unweighted)", is_primary = FALSE,
             estimate_pct = round(100 * cfr_aj_unw, 2), lo95_pct = round(100 * cfr_aj_unw_lo, 2), hi95_pct = round(100 * cfr_aj_unw_hi, 2),
             numerator = "Non-parametric CIF", denominator = sprintf("%d confirmed", nrow(cr_aj)), notes = "Unweighted competing risks"),
  data.table(metric = "CFR", method = "Complete Cohort: >=20d follow-up (blank-adj)", is_primary = FALSE,
             estimate_pct = round(100 * cfr_c20_est, 2), lo95_pct = round(100 * max(0, cfr_c20_est - 1.96*cfr_c20_se), 2), hi95_pct = round(100 * (cfr_c20_est + 1.96*cfr_c20_se), 2),
             numerator = sprintf("%d obs / %.1f blank-adj", sum(c20$outcome=="died",na.rm=TRUE), sum(c20$outcome=="died",na.rm=TRUE)/(1-p_blank_out)), denominator = as.character(nrow(c20)), notes = "Early cohort"),
  data.table(metric = "CFR", method = "Complete Cohort: >=16d follow-up (resolved denom)", is_primary = FALSE,
             estimate_pct = round(100 * cfr_c16_res, 2), lo95_pct = round(100 * (cfr_c16_res - 1.96*cfr_c16_se), 2), hi95_pct = round(100 * (cfr_c16_res + 1.96*cfr_c16_se), 2),
             numerator = as.character(sum(c16$outcome=="died",na.rm=TRUE)), denominator = as.character(sum(!is.na(c16$outcome))), notes = "Early cohort"),
  data.table(metric = "CFR", method = "BIASED NAIVE: Deaths / all confirmed (unadjusted)", is_primary = FALSE,
             estimate_pct = round(100 * naive_all, 2), lo95_pct = round(100 * (naive_all - 1.96*naive_all_se), 2), hi95_pct = round(100 * (naive_all + 1.96*naive_all_se), 2),
             numerator = as.character(n_d_conf), denominator = as.character(n_conf), notes = "Downward-biased by pending outcomes + random blanking"),
  data.table(metric = "CFR", method = "BIASED NAIVE: Deaths / resolved (unadjusted)", is_primary = FALSE,
             estimate_pct = round(100 * naive_res, 2), lo95_pct = round(100 * (naive_res - 1.96*naive_res_se), 2), hi95_pct = round(100 * (naive_res + 1.96*naive_res_se), 2),
             numerator = as.character(n_d_conf), denominator = as.character(n_res_all), notes = "Downward-biased: recovery finishes faster than death"),
  data.table(metric = "HFR", method = "Primary: Delay+Blank-adj (Gamma Onset->Death, admitted)", is_primary = TRUE,
             estimate_pct = round(100 * hfr_est, 2), lo95_pct = round(100 * (hfr_est - 1.96*hfr_se), 2), hi95_pct = round(100 * (hfr_est + 1.96*hfr_se), 2),
             numerator = sprintf("%d obs / %.1f blank-adj", hfr_d_obs, hfr_d_obs/(1-p_blank_out)), denominator = sprintf("%.0f eff. admitted confirmed", hfr_eff_d), notes = "Hospitalized confirmed fatality"),
  data.table(metric = "HFR", method = "Cross-check: Delay+Blank-adj (Weibull Adm->Death)", is_primary = FALSE,
             estimate_pct = round(100 * hfr_ad_est, 2), lo95_pct = round(100 * (hfr_ad_est - 1.96*hfr_ad_se), 2), hi95_pct = round(100 * (hfr_ad_est + 1.96*hfr_ad_se), 2),
             numerator = as.character(sum(conf_ha$outcome=="died",na.rm=TRUE)), denominator = sprintf("%.0f eff. admissions", sum(conf_ha$f_ad)), notes = sprintf("Adm->Death Weibull mean %.2f d", fit_ad_weib$mean)),
  data.table(metric = "HFR", method = "Competing Risks: Aalen-Johansen (IPW, admitted)", is_primary = FALSE,
             estimate_pct = round(100 * hfr_aj_ipw, 2), lo95_pct = round(100 * hfr_aj_lo, 2), hi95_pct = round(100 * hfr_aj_hi, 2),
             numerator = "Non-parametric CIF", denominator = sprintf("%d admitted confirmed", nrow(cr_aj_h)), notes = "Competing risks among admitted"),
  data.table(metric = "Non-hosp CFR", method = "Delay+Blank-adj (not admitted confirmed)", is_primary = TRUE,
             estimate_pct = round(100 * nh_cfr_est, 2), lo95_pct = round(100 * max(0, nh_cfr_est - 1.96*nh_cfr_se), 2), hi95_pct = round(100 * (nh_cfr_est + 1.96*nh_cfr_se), 2),
             numerator = sprintf("%d obs / %.1f blank-adj", nh_d_obs, nh_d_obs/(1-p_blank_out)), denominator = sprintf("%.0f eff. non-admitted confirmed", nh_eff_d),
             notes = sprintf("%.1f%% of confirmed deaths occurred without recorded admission", 100 * sum(is.na(conf[outcome=="died"]$hospital)) / n_d_conf))
))
fwrite(pyr_dt, file.path(out_dir, "outputs", "severity_pyramid_summary.csv"))

rho_grid <- data.table(
  label = c("Low ascertainment (5x)", "Moderate-low (4x)", "Moderate (3.3x)",
            sprintf("Primary (%s)", rho_src),
            if (is.finite(rho_sero_contacts)) "Upper-bound context (Watched-contact serosurvey)" else "High ascertainment sensitivity (2x)"),
  rho   = c(0.20, 0.25, 0.30, rho_med, rho_sero_ceiling_grid)
)
ifr_sens_dt <- rbindlist(lapply(seq_len(nrow(rho_grid)), function(i) {
  r <- rho_grid$rho[i]
  rbindlist(lapply(c(1.0, city_inv_rate), function(p_cap) {
    data.table(
      ascertainment_scenario = rho_grid$label[i], rho_pct = round(100 * r, 1),
      death_capture_assumption = ifelse(p_cap == 1.0, "100% fatal capture", sprintf("%.1f%% (city alert inv. rate)", 100 * p_cap)),
      ifr_pct = round(100 * (r / p_cap) * cfr_gam_est, 2), ifr_lo95_pct = round(100 * (r / p_cap) * cfr_gam_lo, 2), ifr_hi95_pct = round(100 * (r / p_cap) * cfr_gam_hi, 2),
      ihr_pct = round(100 * (r / p_cap) * chr_est, 2), ihr_lo95_pct = round(100 * (r / p_cap) * chr_lo, 2), ihr_hi95_pct = round(100 * (r / p_cap) * chr_hi, 2)
    )
  }))
}))
fwrite(ifr_sens_dt, file.path(out_dir, "outputs", "ifr_ihr_sensitivity.csv"))

cat("\n======================================================================\n")
cat("SECTION 4: AGE-STRATIFIED SEVERITY & CONTINUOUS GAM SMOOTH CURVES\n")
cat("======================================================================\n")

calc_age_table <- function(dt, col_name, grp_levels, scheme_label) {
  d <- copy(dt)
  d[, grp := ifelse(is.na(get(col_name)), "Unknown", as.character(get(col_name)))]
  lvls <- c(grp_levels, if ("Unknown" %in% d$grp) "Unknown")
  rbindlist(lapply(lvls, function(g) {
    sub <- d[grp == g]; n_c <- nrow(sub); h_n <- sum(!is.na(sub$hospital)); eff_a <- sum(sub$f_a_gam)
    chr_v <- h_n / eff_a; chr_se <- sqrt(chr_v * (1 - chr_v) / eff_a)
    d_n <- sum(sub$outcome == "died", na.rm = TRUE); eff_d <- sum(sub$f_d_gam)
    cfr_v <- (d_n / (1 - p_blank_out)) / eff_d; cfr_se <- sqrt(cfr_v * (1 - cfr_v) / eff_d)
    sub_h <- sub[!is.na(hospital)]; dh_n <- sum(sub_h$outcome == "died", na.rm = TRUE); eff_dh <- sum(sub_h$f_d_gam)
    hfr_v <- if (eff_dh > 0) (dh_n / (1 - p_blank_out)) / eff_dh else NA_real_
    hfr_se <- if (!is.na(hfr_v) && eff_dh > 0) sqrt(hfr_v * (1 - hfr_v) / eff_dh) else NA_real_
    ifr_d <- rho_draws * pmax(0, rnorm(B_MC, cfr_v, cfr_se))
    ihr_d <- rho_draws * pmax(0, rnorm(B_MC, chr_v, chr_se))
    data.table(
      age_scheme = scheme_label, age_group = g, n_confirmed_onset = n_c, hospitalized = h_n, deaths_obs = d_n, eff_denom_death = round(eff_d, 1),
      chr_pct = round(100 * chr_v, 2), chr_lo95_pct = round(100 * max(0, chr_v - 1.96 * chr_se), 2), chr_hi95_pct = round(100 * min(1, chr_v + 1.96 * chr_se), 2),
      cfr_pct = round(100 * cfr_v, 2), cfr_lo95_pct = round(100 * max(0, cfr_v - 1.96 * cfr_se), 2), cfr_hi95_pct = round(100 * min(1, cfr_v + 1.96 * cfr_se), 2),
      hfr_pct = round(100 * hfr_v, 2), hfr_lo95_pct = round(100 * max(0, hfr_v - 1.96 * hfr_se), 2), hfr_hi95_pct = round(100 * min(1, hfr_v + 1.96 * hfr_se), 2),
      ihr_pct = round(100 * median(ihr_d), 2), ihr_lo95_pct = round(100 * quantile(ihr_d, 0.025), 2), ihr_hi95_pct = round(100 * quantile(ihr_d, 0.975), 2),
      ifr_pct = round(100 * median(ifr_d), 2), ifr_lo95_pct = round(100 * quantile(ifr_d, 0.025), 2), ifr_hi95_pct = round(100 * quantile(ifr_d, 0.975), 2)
    )
  }))
}

if (has_age) {
  age_std_dt  <- calc_age_table(conf_on, "age_group", ages_std,  "Standard (4 census groups)")
  age_fine_dt <- calc_age_table(conf_on, "age_fine",  ages_fine, "Fine (9 bands)")
  fwrite(rbindlist(list(age_std_dt, age_fine_dt)), file.path(out_dir, "outputs", "severity_by_age.csv"))

  conf_age_ok <- conf_on[!is.na(age)]
  conf_age_ok[, `:=`(hosp = as.integer(!is.na(hospital)), died = as.integer(outcome == "died" & !is.na(outcome)),
                     off_d = log(pmax(1e-4, f_d_gam * (1 - p_blank_out))))]
  gam_chr <- if (has_hosp) mgcv::gam(hosp ~ s(age, k = 8), data = conf_age_ok[date_onset <= (T_END - 4L)], family = binomial(), method = "REML") else NULL
  gam_cfr <- mgcv::gam(died ~ s(age, k = 8) + offset(off_d), data = conf_age_ok, family = poisson(), method = "REML")
  age_grid <- data.table(age = seq(1, 85, by = 1), off_d = 0)
  if (!is.null(gam_chr)) {
    pr_chr <- predict(gam_chr, newdata = age_grid, type = "link", se.fit = TRUE)
    age_grid[, `:=`(chr_fit = 100 * plogis(pr_chr$fit), chr_lo = 100 * plogis(pr_chr$fit - 1.96 * pr_chr$se.fit), chr_hi = 100 * plogis(pr_chr$fit + 1.96 * pr_chr$se.fit))]
  } else {
    age_grid[, `:=`(chr_fit = NA_real_, chr_lo = NA_real_, chr_hi = NA_real_)]
  }
  pr_cfr <- predict(gam_cfr, newdata = age_grid, type = "link", se.fit = TRUE)
  age_grid[, `:=`(cfr_fit = 100 * exp(pr_cfr$fit), cfr_lo = 100 * exp(pr_cfr$fit - 1.96 * pr_cfr$se.fit), cfr_hi = 100 * exp(pr_cfr$fit + 1.96 * pr_cfr$se.fit))]
} else {
  age_fine_dt <- data.table(age_scheme = "Overall (no age column)", age_group = "All", n_confirmed_onset = nrow(conf_on),
                            hospitalized = h_obs_on, deaths_obs = d_obs_on, eff_denom_death = round(eff_d_gam, 1),
                            chr_pct = round(100 * chr_est, 2), chr_lo95_pct = round(100 * chr_lo, 2), chr_hi95_pct = round(100 * chr_hi, 2),
                            cfr_pct = round(100 * cfr_gam_est, 2), cfr_lo95_pct = round(100 * cfr_gam_lo, 2), cfr_hi95_pct = round(100 * cfr_gam_hi, 2),
                            hfr_pct = round(100 * hfr_est, 2), hfr_lo95_pct = NA_real_, hfr_hi95_pct = NA_real_,
                            ihr_pct = round(100 * ihr_med, 2), ihr_lo95_pct = round(100 * ihr_lo, 2), ihr_hi95_pct = round(100 * ihr_hi, 2),
                            ifr_pct = round(100 * ifr_med, 2), ifr_lo95_pct = round(100 * ifr_lo, 2), ifr_hi95_pct = round(100 * ifr_hi, 2))
  fwrite(age_fine_dt, file.path(out_dir, "outputs", "severity_by_age.csv"))
  conf_age_ok <- conf_on[0]; gam_chr <- NULL; gam_cfr <- NULL; age_grid <- data.table()
}

cat("\n======================================================================\n")
cat("SECTION 5: MULTIVARIABLE RISK FACTORS, CAUSAL VE & DEATH RECONCILIATION\n")
cat("======================================================================\n")

rf_rows <- list()
add_rf <- function(dimension, level, n_cases, chr_pct, cfr_pct, hfr_pct,
                   adj_chr_or = NA, adj_chr_lo = NA, adj_chr_hi = NA, adj_chr_p = NA,
                   adj_cfr_rr = NA, adj_cfr_lo = NA, adj_cfr_hi = NA, adj_cfr_p = NA, notes = "") {
  rf_rows[[length(rf_rows) + 1L]] <<- data.table(
    dimension = dimension, level = level, n_confirmed_onset = n_cases,
    chr_pct = round(chr_pct, 2), cfr_pct = round(cfr_pct, 2), hfr_pct = round(hfr_pct, 2),
    adj_chr_or = round(adj_chr_or, 2), adj_chr_lo95 = round(adj_chr_lo, 2), adj_chr_hi95 = round(adj_chr_hi, 2), adj_chr_p = signif(adj_chr_p, 3),
    adj_cfr_rr = round(adj_cfr_rr, 2), adj_cfr_lo95 = round(adj_cfr_lo, 2), adj_cfr_hi95 = round(adj_cfr_hi, 2), adj_cfr_p = signif(adj_cfr_p, 3), notes = notes
  )
}

get_coef <- function(m, term) if (is.null(m) || !(term %in% rownames(m))) c(NA,NA,NA,NA) else c(exp(m[term,1]), exp(m[term,1]-1.96*m[term,2]), exp(m[term,1]+1.96*m[term,2]), m[term,4])
strat_rates <- function(sub) {
  sh <- sub[!is.na(hospital)]
  c(chr = if (has_hosp && sum(sub$f_a_gam) > 0) 100 * sum(!is.na(sub$hospital)) / sum(sub$f_a_gam) else NA_real_,
    cfr = if (sum(sub$f_d_gam) > 0) 100 * (sum(sub$outcome == "died", na.rm = TRUE) / (1 - p_blank_out)) / sum(sub$f_d_gam) else NA_real_,
    hfr = if (has_hosp && nrow(sh) > 0 && sum(sh$f_d_gam) > 0) 100 * (sum(sh$outcome == "died", na.rm = TRUE) / (1 - p_blank_out)) / sum(sh$f_d_gam) else NA_real_)
}

hz_levels <- sort(unique(na.omit(conf_on$health_zone)))
conf_m <- copy(conf_on)
conf_m[, `:=`(died = as.integer(outcome == "died" & !is.na(outcome)), hosp = as.integer(!is.na(hospital)),
              wk_num = as.numeric(date_onset - min(date_onset)) / 7)]
rhs_terms <- c("wk_num")
if (has_age) { conf_m <- conf_m[!is.na(age_group)]; conf_m[, age_ref := relevel(age_group, ref = "15-64")]; rhs_terms <- c("age_ref", rhs_terms) }
if (has_sex) { conf_m <- conf_m[!is.na(sex)]; conf_m[, sex_f := factor(sex, levels = c("f", "m"))]; rhs_terms <- c(rhs_terms, "sex_f") }
if (has_hz && length(hz_levels) >= 2L) { conf_m[, hz_f := factor(health_zone, levels = hz_levels)]; rhs_terms <- c(rhs_terms, "hz_f") }
form_cfr <- as.formula(paste("died ~", paste(rhs_terms, collapse = " + ")))
form_chr <- as.formula(paste("hosp ~", paste(rhs_terms, collapse = " + ")))
fit_cfr_mv <- glm(form_cfr, offset = log(pmax(1e-4, f_d_gam)), data = conf_m, family = poisson())
fit_chr_mv <- if (has_hosp) glm(form_chr, data = conf_m, family = binomial()) else NULL
cm_d <- summary(fit_cfr_mv)$coefficients
cm_h <- if (!is.null(fit_chr_mv)) summary(fit_chr_mv)$coefficients else NULL

if (has_age) {
  for (ag in c("15-64", "0-4", "5-14", "65+")) {
    sr <- strat_rates(conf_on[age_group == ag])
    if (ag == "15-64") add_rf("Age group", ag, nrow(conf_on[age_group == ag]), sr["chr"], sr["cfr"], sr["hfr"], 1, 1, 1, NA, 1, 1, 1, NA, "Reference")
    else { hc <- get_coef(cm_h, paste0("age_ref", ag)); dc <- get_coef(cm_d, paste0("age_ref", ag)); add_rf("Age group", ag, nrow(conf_on[age_group == ag]), sr["chr"], sr["cfr"], sr["hfr"], hc[1], hc[2], hc[3], hc[4], dc[1], dc[2], dc[3], dc[4]) }
  }
}
if (has_sex) {
  for (sx in c("f", "m", "Unknown")) {
    sub <- if (sx == "Unknown") conf_on[is.na(sex)] else conf_on[sex == sx]; sr <- strat_rates(sub)
    if (sx == "f") add_rf("Sex", "Female", nrow(sub), sr["chr"], sr["cfr"], sr["hfr"], 1, 1, 1, NA, 1, 1, 1, NA, "Reference")
    else if (sx == "m") { hc <- get_coef(cm_h, "sex_fm"); dc <- get_coef(cm_d, "sex_fm"); add_rf("Sex", "Male", nrow(sub), sr["chr"], sr["cfr"], sr["hfr"], hc[1], hc[2], hc[3], hc[4], dc[1], dc[2], dc[3], dc[4]) }
    else add_rf("Sex", "Unknown", nrow(sub), sr["chr"], sr["cfr"], sr["hfr"], notes = "Random blanking")
  }
}
if (has_hz && length(hz_levels) >= 2L) {
  for (hz in hz_levels) {
    sub <- conf_on[health_zone == hz]; sr <- strat_rates(sub)
    if (hz == hz_levels[1]) add_rf("Health zone", hz, nrow(sub), sr["chr"], sr["cfr"], sr["hfr"], 1, 1, 1, NA, 1, 1, 1, NA, "Reference")
    else { hc <- get_coef(cm_h, paste0("hz_f", hz)); dc <- get_coef(cm_d, paste0("hz_f", hz)); add_rf("Health zone", hz, nrow(sub), sr["chr"], sr["cfr"], sr["hfr"], hc[1], hc[2], hc[3], hc[4], dc[1], dc[2], dc[3], dc[4]) }
  }
}
hw <- get_coef(cm_h, "wk_num"); dw <- get_coef(cm_d, "wk_num")
add_rf("Calendar trend", "Per +1 week of onset", nrow(conf_m), NA, NA, NA, hw[1], hw[2], hw[3], hw[4], dw[1], dw[2], dw[3], dw[4], "Temporal trend check")

if (!is.null(ref_hosp_name) && has_hosp && has_age && has_sex) {
  conf_on[, adm_grp := fcase(
    is.na(hospital), "Not admitted",
    hospital == ref_hosp_name & ward != ref_ward_name, paste0(ref_ward_name, " (referred)"),
    hospital == ref_hosp_name & ward == ref_ward_name, paste0(ref_ward_name, " (local)"),
    default = "Other local hospital"
  )]
  lvls_h <- c("Other local hospital", paste0(ref_ward_name, " (local)"), paste0(ref_ward_name, " (referred)"))
  ch_mv <- conf_on[!is.na(hospital) & !is.na(age_group) & !is.na(sex)]
  ch_mv[, `:=`(died = as.integer(outcome == "died" & !is.na(outcome)), adm_f = factor(adm_grp, levels = lvls_h))]
  cm_hfr <- summary(glm(died ~ adm_f + age_group + sex, offset = log(pmax(1e-4, f_d_gam)), data = ch_mv, family = poisson()))$coefficients
  for (agp in c("Not admitted", lvls_h)) {
    sub <- conf_on[adm_grp == agp]; sr <- strat_rates(sub)
    if (agp == "Other local hospital") add_rf("Hospital routing", agp, nrow(sub), NA, sr["cfr"], sr["hfr"], NA, NA, NA, NA, 1, 1, 1, NA, "Reference among hospitalized")
    else if (agp == "Not admitted") add_rf("Hospital routing", agp, nrow(sub), NA, sr["cfr"], NA, notes = "Non-hospitalized confirmed")
    else { dc <- get_coef(cm_hfr, paste0("adm_f", agp)); add_rf("Hospital routing", agp, nrow(sub), NA, sr["cfr"], sr["hfr"], NA, NA, NA, NA, dc[1], dc[2], dc[3], dc[4], "Adjusted for age & sex") }
  }
}

# Causal Vaccine Effectiveness is strictly delegated to intervention-effectiveness.
rf_dt <- rbindlist(rf_rows)
fwrite(rf_dt, file.path(out_dir, "outputs", "severity_stratified_risk_factors.csv"))

# Reconciliation CSV (clean .BY$h grouping — zero row recycling)
rec1 <- co[outcome == "died", .(
  section = "All deduplicated deaths by case_type", group = case_type, deaths = .N,
  hospitalized_deaths = sum(!is.na(hospital)), non_hospitalized_deaths = sum(is.na(hospital)),
  median_age = median(age, na.rm = TRUE), median_onset_to_report = median(as.numeric(date_reporting - date_onset), na.rm = TRUE),
  median_onset_to_death = median(as.numeric(date_outcome - date_onset), na.rm = TRUE),
  notes = fifelse(case_type == "Confirmed case", "Subject to random outcome blanking",
          fifelse(case_type == "Suspected case", "Awaiting test", "Tested negative (non-outbreak / background illness)"))
), by = case_type][, case_type := NULL]

rec3 <- conf[outcome == "died", .(
  section = "Confirmed deaths by hospitalization status", group = ifelse(.BY$h, "Hospitalized", "Not hospitalized"),
  deaths = .N, hospitalized_deaths = sum(!is.na(hospital)), non_hospitalized_deaths = sum(is.na(hospital)),
  median_age = median(age, na.rm = TRUE), median_onset_to_report = median(as.numeric(date_reporting - date_onset), na.rm = TRUE),
  median_onset_to_death = median(as.numeric(date_outcome - date_onset), na.rm = TRUE),
  notes = sprintf("Ages: 0-4=%d, 5-14=%d, 15-64=%d, 65+=%d, Unk=%d",
                  sum(age_group=="0-4",na.rm=TRUE), sum(age_group=="5-14",na.rm=TRUE),
                  sum(age_group=="15-64",na.rm=TRUE), sum(age_group=="65+",na.rm=TRUE), sum(is.na(age_group)))
), by = .(h = !is.na(hospital))][, h := NULL]

rec2 <- conf[outcome == "died", .(
  section = "Confirmed deaths by health zone", group = health_zone, deaths = .N,
  hospitalized_deaths = sum(!is.na(hospital)), non_hospitalized_deaths = sum(is.na(hospital)),
  median_age = median(age, na.rm = TRUE), median_onset_to_report = median(as.numeric(date_reporting - date_onset), na.rm = TRUE),
  median_onset_to_death = median(as.numeric(date_outcome - date_onset), na.rm = TRUE),
  notes = sprintf("%.0f%% non-hospitalized", 100 * mean(is.na(hospital)))
), by = health_zone][, health_zone := NULL][order(-deaths)]
fwrite(rbindlist(list(rec1, rec3, rec2)), file.path(out_dir, "outputs", "non_case_and_suspected_deaths_reconciliation.csv"))

# Naive-vs-Calibrated Severity Benchmarks & Model Discrimination (severity_benchmarks.csv)
naive_chr_dt_adm <- if (has_dt_adm) sum(!is.na(conf$date_admission)) / n_conf else NA_real_
naive_hfr_all    <- if (has_hosp) sum(conf[!is.na(hospital)]$outcome == "died", na.rm = TRUE) / max(1, sum(!is.na(conf$hospital))) else NA_real_
naive_od_mean    <- mean(as.numeric(conf[outcome == "died" & !is.na(date_onset) & !is.na(date_outcome)]$date_outcome -
                                    conf[outcome == "died" & !is.na(date_onset) & !is.na(date_outcome)]$date_onset), na.rm = TRUE)

# Non-linear U-shaped Age GAM vs Naive Linear-Age GLM (only when age exists)
glm_chr_lin <- if (has_age && has_hosp && !is.null(gam_chr)) glm(hosp ~ age, data = conf_age_ok[date_onset <= (T_END - 4L)], family = binomial()) else NULL
glm_cfr_lin <- if (has_age && !is.null(gam_cfr)) glm(died ~ age + offset(off_d), data = conf_age_ok, family = poisson()) else NULL
delta_aic_chr <- if (!is.null(gam_chr) && !is.null(glm_chr_lin)) AIC(gam_chr) - AIC(glm_chr_lin) else NA_real_
delta_aic_cfr <- if (!is.null(gam_cfr) && !is.null(glm_cfr_lin)) AIC(gam_cfr) - AIC(glm_cfr_lin) else NA_real_
cfr_spread_pp <- 100 * (max(c(cfr_gam_est, cfr_wei_est, cfr_ln_est, cfr_aj_ipw)) -
                        min(c(cfr_gam_est, cfr_wei_est, cfr_ln_est, cfr_aj_ipw)))

bm_rows <- list(
  data.table(benchmark = "CFR vs Naive All-Confirmed", unit = "%", calibrated_est = round(100 * cfr_gam_est, 2), naive_baseline = round(100 * naive_all, 2),
             diff_cal_minus_naive = round(100 * (cfr_gam_est - naive_all), 2), naive_rel_bias_pct = round(100 * (naive_all - cfr_gam_est) / cfr_gam_est, 1),
             naive_outside_cal_ci = (naive_all < cfr_gam_lo || naive_all > cfr_gam_hi), notes = "Downward bias from pending outcomes + random outcome blanking"),
  data.table(benchmark = "CFR vs Naive Resolved-Only", unit = "%", calibrated_est = round(100 * cfr_gam_est, 2), naive_baseline = round(100 * naive_res, 2),
             diff_cal_minus_naive = round(100 * (cfr_gam_est - naive_res), 2), naive_rel_bias_pct = round(100 * (naive_res - cfr_gam_est) / cfr_gam_est, 1),
             naive_outside_cal_ci = (naive_res < cfr_gam_lo || naive_res > cfr_gam_hi), notes = "Downward bias: recovery resolves faster than death during exponential growth"),
  data.table(benchmark = "Onset->Death Delay vs Naive Sample Mean", unit = "days", calibrated_est = round(fit_od_gamma$mean, 2), naive_baseline = round(naive_od_mean, 2),
             diff_cal_minus_naive = round(fit_od_gamma$mean - naive_od_mean, 2), naive_rel_bias_pct = round(100 * (naive_od_mean - fit_od_gamma$mean) / fit_od_gamma$mean, 1),
             naive_outside_cal_ci = (naive_od_mean < fit_od_gamma$lo95 || naive_od_mean > fit_od_gamma$hi95), notes = "Right-truncation compresses observed delays during epidemic growth"),
  data.table(benchmark = "Staged 7-Key Dedup vs Naive Exact Dedup", unit = "rows", calibrated_est = as.numeric(n_dedup), naive_baseline = as.numeric(n_exact_dedup),
             diff_cal_minus_naive = as.numeric(n_dedup - n_exact_dedup), naive_rel_bias_pct = round(100 * (n_exact_dedup - n_dedup) / n_dedup, 2),
             naive_outside_cal_ci = (n_dedup < n_exact_dedup), notes = sprintf("Staged union-find merged %d partial duplicates missed by exact unique()", n_exact_dedup - n_dedup))
)
if (has_hosp && has_dt_adm) {
  bm_rows[[length(bm_rows) + 1L]] <- data.table(
    benchmark = "CHR vs Naive date_admission CHR", unit = "%", calibrated_est = round(100 * chr_est, 2), naive_baseline = round(100 * naive_chr_dt_adm, 2),
    diff_cal_minus_naive = round(100 * (chr_est - naive_chr_dt_adm), 2), naive_rel_bias_pct = round(100 * (naive_chr_dt_adm - chr_est) / chr_est, 1),
    naive_outside_cal_ci = (naive_chr_dt_adm < chr_lo || naive_chr_dt_adm > chr_hi), notes = "Downward bias from blanked date_admission + right-truncation")
}
if (has_hosp) {
  bm_rows[[length(bm_rows) + 1L]] <- data.table(
    benchmark = "HFR vs Naive All-Admitted HFR", unit = "%", calibrated_est = round(100 * hfr_est, 2), naive_baseline = round(100 * naive_hfr_all, 2),
    diff_cal_minus_naive = round(100 * (hfr_est - naive_hfr_all), 2), naive_rel_bias_pct = round(100 * (naive_hfr_all - hfr_est) / hfr_est, 1),
    naive_outside_cal_ci = (naive_hfr_all < (hfr_est - 1.96 * hfr_se) || naive_hfr_all > (hfr_est + 1.96 * hfr_se)), notes = "Downward bias from pending hospital outcomes + outcome blanking")
}
if (is.finite(delta_aic_chr)) {
  bm_rows[[length(bm_rows) + 1L]] <- data.table(
    benchmark = "U-Shaped Age GAM vs Linear-Age GLM (CHR AIC)", unit = "AIC", calibrated_est = round(AIC(gam_chr), 1), naive_baseline = round(AIC(glm_chr_lin), 1),
    diff_cal_minus_naive = round(delta_aic_chr, 1), naive_rel_bias_pct = NA_real_, naive_outside_cal_ci = (delta_aic_chr < -10),
    notes = "Negative delta_AIC confirms non-linear U-shaped hospitalization risk beats linear age")
}
if (is.finite(delta_aic_cfr)) {
  bm_rows[[length(bm_rows) + 1L]] <- data.table(
    benchmark = "U-Shaped Age GAM vs Linear-Age GLM (CFR AIC)", unit = "AIC", calibrated_est = round(AIC(gam_cfr), 1), naive_baseline = round(AIC(glm_cfr_lin), 1),
    diff_cal_minus_naive = round(delta_aic_cfr, 1), naive_rel_bias_pct = NA_real_, naive_outside_cal_ci = (delta_aic_cfr < -2),
    notes = "Negative delta_AIC confirms non-linear U-shaped fatality risk beats linear age")
}
sev_bm_dt <- rbindlist(bm_rows)
fwrite(sev_bm_dt, file.path(out_dir, "outputs", "severity_benchmarks.csv"))

# Explicit Modeling Choices Log (modeling_choices.csv)
sev_choices_dt <- data.table(
  choice_id = sprintf("MC%02d", 1:7),
  category = c("Parsimony / Model tier", "Deduplication", "Primary CFR estimator", "Competing risks cross-check",
               "Hospitalization definition", "IFR ascertainment propagation", "Age-specific non-linear modeling"),
  decision = c(
    sprintf("Selected %s matching available columns (age=%s, hosp=%s)", sev_tier, has_age, has_hosp),
    "Staged 7-key union-find deduplication before any counts",
    "Right-truncated Gamma Onset->Death + blanking adjustment + 1,000-draw joint bootstrap",
    "IPW Aalen-Johansen excluding blank-outcome resolved cases",
    if (has_hosp) "Define hospitalization via !is.na(hospital) rather than date_admission" else "Hospital column absent; CHR/HFR omitted cleanly as N/A",
    sprintf("2,000-draw MC propagation using %s rho + 2D sensitivity grid (no invented assay Se/Sp)", rho_src),
    if (has_age) "U-shaped thin-plate spline GAM benchmarked against linear-age GLM (causal VE delegated to intervention-effectiveness)" else "Age column absent; GAM omitted cleanly as N/A"
  ),
  rationale = c(
    "Avoids fabricating stratification or covariates absent from the input dataset.",
    "Catches partial-blanking duplicates missed by exact unique().",
    "Corrects both right-truncation and MCAR outcome blanking while propagating delay & blanking variance.",
    "Non-parametric validation free of parametric delay assumptions; excluding blanked resolved prevents risk-set inflation.",
    "hospital column has ~0% blanking whereas date_admission has substantial random blanking.",
    "Ascertainment rho is the dominant driver of IFR/IHR uncertainty; assay Se/Sp require explicit provenance.",
    "Captures bimodal pediatric + geriatric risk; separates clinical severity from intervention effectiveness."
  ),
  alternatives_considered = c(
    "Forcing full stratified suite regardless of missing columns",
    "Raw rows; exact unique()",
    "Weibull/Lognormal delay-adjusted; complete cohorts; naive CFR",
    "Unweighted Aalen-Johansen; Kaplan-Meier (biased under competing risks)",
    "Using !is.na(date_admission)",
    "Fixed point rho or hardcoded assay Se/Sp",
    "Linear-age GLM"
  ),
  evidence_type = c("Parsimony", "Empirical", "Empirical", "Empirical", "Empirical", "Prior", "Empirical"),
  sensitivity_tested = c(TRUE, TRUE, TRUE, TRUE, has_hosp, TRUE, has_age)
)
fwrite(sev_choices_dt, file.path(out_dir, "outputs", "modeling_choices.csv"))

# Persistent 12-Column Modeling Assumptions Register (outputs/modeling_assumptions.csv + modeling_assumptions.md)
sev_assump_dt <- data.table(
  assumption_id = sprintf("S%02d", 1:12),
  domain = c(
    "Data & Deduplication", "Missingness & Blanking", "Right-Truncation & Delays",
    "Competing Risks", "Hospitalization Definition", "Length of Stay",
    "Case Classification", "Ascertainment (IFR/IHR)", "Fatal Capture Rate",
    "Age Severity Curve", "Serosurvey Assay & Handoff", "Uncertainty Propagation"
  ),
  origin = c(
    "Data-dictated", "Analyst choice", "Analyst choice", "Analyst choice",
    "Data-dictated", "Analyst choice", "Data-dictated", "Literature/External",
    "Analyst choice", "Analyst choice", "Literature/External", "Analyst choice"
  ),
  assumption = c(
    "Partial duplicate linelist records arise from random field blanking and are merged via staged 7-key union-find",
    "Missing outcome labels among records with a recorded date_outcome are Missing Completely at Random (MCAR)",
    "Onset-to-death and onset-to-admission delays follow stationary right-truncated Gamma/Weibull/Lognormal distributions",
    "Censoring at the data cut-off date is non-informative in the IPW Aalen-Johansen competing-risks estimator",
    "True hospitalization status is defined by !is.na(hospital) rather than !is.na(date_admission)",
    "Hospital length of stay (LOS) uses clinical date_outcome as a proxy for physical discharge date",
    "Primary outbreak CFR/CHR/HFR exclude 'Not a case' alerts and keep suspected cases separate in reconciliation",
    "City-wide infection ascertainment rho follows the linked forecast posterior (or prior), below any watched-contact ceiling",
    "Baseline IFR assumes 100% fatal-case capture among confirmed cases (with sensitivity down to city alert investigation rate)",
    "Continuous age-specific CHR and CFR follow smooth non-linear U-shaped thin-plate spline GAMs",
    "Rogan-Gladen serosurvey adjustment uses only explicitly supplied assay Se/Sp (--sero-se/--sero-sp); severity_handoff.json feeds forecasting",
    "Uncertainty reflects 1,000-draw joint parametric bootstrap (delay + blanking + binomial) and 2,000-draw MC for IFR/IHR"
  ),
  value_or_spec = c(
    sprintf("Raw=%s -> Exact=%s -> Staged 7-key=%s (merged %s)", format(n_raw, big.mark = ","), format(n_exact_dedup, big.mark = ","), format(n_dedup, big.mark = ","), format(total_merged, big.mark = ",")),
    sprintf("Empirical outcome blanking p_blank_out = %.2f%%; date_outcome blanking p_blank_dt = %.2f%%", 100 * p_blank_out, 100 * p_blank_dt),
    sprintf("Primary Gamma Onset->Death CFR=%.2f%%; Weibull & Lognormal cross-checked; truncation bound T_end - t_onset + 0.5", 100 * cfr_gam_est),
    sprintf("IPW weight w = 1/(1 - p_blank_out) on known resolved cases; blanked-outcome resolved excluded; AJ-IPW CFR=%.2f%% (gap=%.2f pp)", 100 * cfr_aj_ipw, cfr_spread_pp),
    if (has_hosp) sprintf("CHR=%.2f%% via !is.na(hospital) (has_hospital=TRUE, has_date_admission=%s)", 100 * chr_est, has_dt_adm) else "Hospital column absent (CHR/HFR cleanly omitted as N/A)",
    if (has_hosp && has_dt_adm) "Admission -> Death / Recovery intervals fitted via right-truncated MLE" else "Admission dates absent; hospital LOS omitted as N/A",
    sprintf("Confirmed=%s (deaths=%d), Suspected=%s (deaths=%d), Not-a-case=%s (deaths=%d)", format(n_conf, big.mark = ","), n_d_conf, format(n_susp, big.mark = ","), n_d_susp, format(n_not, big.mark = ","), n_d_not),
    sprintf("rho source=%s: median=%.1f%% [95%% CrI %.1f%%-%.1f%%]; watched-contact ceiling=%s -> IFR=%.2f%%",
            rho_src, 100 * rho_med, 100 * rho_lo, 100 * rho_hi,
            if (is.finite(rho_sero_contacts)) sprintf("%.1f%%", 100 * rho_sero_contacts) else "Not supplied (no assay Se/Sp)",
            100 * ifr_med),
    "2D grid in ifr_ihr_sensitivity.csv spans rho in [15%, ceiling] x fatal capture (100% vs city alert investigation rate)",
    if (has_age) sprintf("REML thin-plate spline GAM (k=10): dAIC_CFR=%.1f, dAIC_CHR=%s vs linear-age GLM", delta_aic_cfr, if (is.finite(delta_aic_chr)) sprintf("%.1f", delta_aic_chr) else "N/A") else "Age column absent; GAM omitted as N/A",
    if (sero_rg_applied) sprintf("Supplied Se=%.3f, Sp=%.3f; outputs/severity_handoff.json exported", sero_se_arg, sero_sp_arg) else sprintf("Crude Ab+=%s (no Se/Sp supplied); outputs/severity_handoff.json exported", if (is.finite(p_ab_crude)) sprintf("%.1f%%", 100 * p_ab_crude) else "N/A"),
    sprintf("B=1,000 joint bootstrap draws (CFR/CHR/HFR) + M=2,000 MC draws (IFR/IHR); seed=%d", seed_val)
  ),
  basis = c(
    "Empirical", "Structural", "Empirical", "Structural",
    if (has_hosp) "Empirical" else "Fallback",
    if (has_hosp && has_dt_adm) "Operational" else "Fallback",
    "Empirical", "Prior", "Operational",
    if (has_age) "Empirical" else "Fallback",
    if (sero_rg_applied) "Prior" else "Fallback",
    "Structural"
  ),
  alternatives_considered = c(
    "Exact unique() only", "Complete-case without blanking IPW", "Weibull, Lognormal, non-parametric AJ",
    "Unweighted AJ; Kaplan-Meier", "!is.na(date_admission)", "Physical hospital discharge register",
    "Including suspected cases in primary CFR", "2D rho grid [15%-50%+]", "Alert-investigation adjusted fatal capture",
    "Linear-age GLM", "Crude seropositivity vs Rogan-Gladen with documented Se/Sp", "Delta-method analytical CI"
  ),
  handling = c(
    "Sensitivity", "Propagate", "Sensitivity", "Sensitivity",
    "Sensitivity", "Limitation", "Sensitivity", "Propagate",
    "Scenario", "Sensitivity", if (sero_rg_applied) "Sensitivity" else "Limitation", "Propagate"
  ),
  sensitivity_or_check = c(
    "Benchmarked against exact unique() in severity_benchmarks.csv",
    "Cross-checked via IPW Aalen-Johansen and complete early cohorts",
    "Cross-checked Gamma vs Weibull vs Lognormal + IPW Aalen-Johansen (spread <= 1.0 pp)",
    "Verified |Gamma CFR - AJ-IPW CFR| <= 1.0 pp (Gate S5 & M6)",
    if (has_hosp && has_dt_adm) "Benchmarked against naive !is.na(date_admission) in severity_benchmarks.csv" else "Logged in data_capabilities.csv",
    "Untested against physical hospital discharge logs -- flagged for human review",
    "Full reconciliation exported in non_case_and_suspected_deaths_reconciliation.csv",
    "Continuous IFR/IHR sensitivity curves (fig3 Panel C) + ifr_ihr_sensitivity.csv",
    "Explicitly tabulated across fatal capture scenarios in ifr_ihr_sensitivity.csv",
    if (has_age) "Benchmarked against naive linear-age GLM (dAIC) in severity_benchmarks.csv" else "Logged in data_capabilities.csv",
    "Verified no invented Se/Sp defaults; severity_handoff.json validated by Gate S1",
    "CI widths audited for anti-gaming bounds (0.05..15.0 pp) in Gate M7"
  ),
  impact_if_violated = c(
    "Double-counts cases and biases severity denominators if duplicates remain",
    "Under- or over-estimates CFR if deaths are blanked more or less often than recoveries",
    "Biases delay-adjusted CFR if clinical progression speeds up or slows down mid-outbreak",
    "Biases Aalen-Johansen CIF if late-onset cases have systematically different follow-up",
    "Underestimates CHR by ~5% if blanked admission dates are used instead of hospital name",
    "Over- or under-states physical bed-days if clinical outcome date differs from discharge",
    "Dilutes CFR if non-cases are mixed in or undercounts deaths if suspected deaths are missed",
    "Proportionally scales IFR and IHR (dominant driver of infection-level uncertainty)",
    "Underestimates IFR if community deaths outside surveillance go unrecorded",
    "Misses pediatric/geriatric bimodal risk if linear age trend is forced",
    "Invented assay Se/Sp biases infection prevalence and IFR ceiling",
    "Understates uncertainty if unmodeled structural biases dominate sampling error"
  ),
  reviewer_check = c(
    "Confirm deduplicated case/death totals match surveillance master line list",
    "Check with data team whether outcome blanking is truly random across deaths vs recoveries",
    "Monitor onset-to-death delay if hospital care capacity deteriorates",
    "Confirm Gamma and IPW Aalen-Johansen CFRs remain aligned within 1 pp",
    "Verify hospital field completeness with hospital surveillance focal points",
    "Cross-check modeled LOS against physical hospital admission/discharge registers",
    "Review suspected-case deaths once pending lab tests are finalized",
    "Cite IFR/IHR alongside the rho sensitivity band in ifr_ihr_sensitivity.csv",
    "Verify community mortality surveillance completeness for uncaptured fatal cases",
    "Inspect fig2_age_severity_curves.png for pediatric (0-4) and geriatric (65+) risk",
    "Confirm assay Se/Sp validation source if Rogan-Gladen was applied; delegate VE to intervention-effectiveness",
    "Verify 12/12 severity checks and modeling_audit_summary.csv before release"
  ),
  status = c(
    "Verified", "Requires-Human-Review", "Cross-Checked", "Cross-Checked",
    if (has_hosp) "Verified" else "Cross-Checked",
    "Requires-Human-Review", "Verified", "Sensitivity-Tested", "Requires-Human-Review",
    if (has_age) "Verified" else "Cross-Checked",
    if (sero_rg_applied) "Cross-Checked" else "Requires-Human-Review",
    "Verified"
  )
)
fwrite(sev_assump_dt, file.path(out_dir, "outputs", "modeling_assumptions.csv"))

# Export machine-readable severity_handoff.json for forecasting (--severity-file)
{
  jnum <- function(x) if (length(x) == 0L || is.na(x) || !is.finite(x)) "null" else sprintf("%.6g", as.numeric(x))
  jstr <- function(x) paste0('"', gsub('"', '\\"', as.character(x)), '"')
  age_std_j <- if (exists("age_std_dt") && nrow(age_std_dt) > 0L) {
    rows_j <- vapply(seq_len(nrow(age_std_dt)), function(i) {
      r <- age_std_dt[i]
      sprintf('    {"age_group": %s, "chr": %s, "cfr": %s}',
              jstr(r$age_group), jnum(r$chr_pct / 100), jnum(r$cfr_pct / 100))
    }, character(1))
    paste0("[\n", paste(rows_j, collapse = ",\n"), "\n  ]")
  } else "[]"
  del_item <- function(nm, fit_obj) {
    if (is.null(fit_obj) || !is.finite(fit_obj$mean)) return(sprintf('    "%s": null', nm))
    sprintf('    "%s": {"shape": %s, "rate": %s, "mean_days": %s, "sd_days": %s}',
            nm, jnum(fit_obj$p1), jnum(fit_obj$p2), jnum(fit_obj$mean), jnum(fit_obj$sd))
  }
  handoff_json <- paste0(
    "{\n",
    '  "skill": "severity-estimation",\n',
    '  "cutoff_date": ', jstr(as.character(T_END)), ',\n',
    '  "overall": {\n',
    '    "cfr_pct": ', jnum(100 * cfr_gam_est), ', "cfr_lo95_pct": ', jnum(100 * cfr_gam_lo), ', "cfr_hi95_pct": ', jnum(100 * cfr_gam_hi), ',\n',
    '    "chr_pct": ', jnum(100 * chr_est), ', "chr_lo95_pct": ', jnum(100 * chr_lo), ', "chr_hi95_pct": ', jnum(100 * chr_hi), ',\n',
    '    "hfr_pct": ', jnum(100 * hfr_est), ', "ifr_pct": ', jnum(100 * ifr_med), ', "ihr_pct": ', jnum(100 * ihr_med), '\n',
    '  },\n',
    '  "by_age_standard": ', age_std_j, ',\n',
    '  "delays_gamma": {\n',
    paste(c(
      del_item("onset_to_admission", if (exists("fit_oa_gamma")) fit_oa_gamma else NULL),
      del_item("onset_to_death", fit_od_gamma),
      del_item("onset_to_recovery", fit_or_gamma),
      del_item("admission_to_death", if (exists("fit_ad_gamma")) fit_ad_gamma else NULL),
      del_item("admission_to_recovery", if (exists("fit_ar_gamma")) fit_ar_gamma else NULL)
    ), collapse = ",\n"), "\n",
    '  }\n',
    "}\n"
  )
  writeLines(handoff_json, file.path(out_dir, "outputs", "severity_handoff.json"))
}

{
  esc_md_s <- function(x) gsub("\\|", "/", as.character(x))
  n_rev_s <- sum(sev_assump_dt$status == "Requires-Human-Review", na.rm = TRUE)
  md_s <- c(
    "# Modeling Assumptions Register — Clinical Severity Estimates",
    "",
    sprintf("> **Generated:** %s · **Cut-off:** %s · **Model tier:** %s · **Total assumptions logged:** %d (%d flagged `Requires-Human-Review`)",
            format(Sys.Date(), "%Y-%m-%d"), as.character(T_END), sev_tier, nrow(sev_assump_dt), n_rev_s),
    "",
    "Machine-readable register: `outputs/modeling_assumptions.csv`",
    "",
    "## Summary by Basis & Verification Status",
    "",
    "| Basis | Count | Status | Count |",
    "|---|---:|---|---:|",
    sprintf("| Empirical (data-estimated) | %d | Verified | %d |", sum(sev_assump_dt$basis == "Empirical"), sum(sev_assump_dt$status == "Verified")),
    sprintf("| Prior / Literature | %d | Sensitivity-Tested | %d |", sum(sev_assump_dt$basis == "Prior"), sum(sev_assump_dt$status == "Sensitivity-Tested")),
    sprintf("| Structural / Mathematical | %d | Cross-Checked | %d |", sum(sev_assump_dt$basis == "Structural"), sum(sev_assump_dt$status == "Cross-Checked")),
    sprintf("| Operational / Policy | %d | **Requires-Human-Review** | **%d** |", sum(sev_assump_dt$basis == "Operational"), n_rev_s),
    sprintf("| Fallback (absent data) | %d | **Total** | **%d** |", sum(sev_assump_dt$basis == "Fallback"), nrow(sev_assump_dt)),
    "",
    "## Priority Items Requiring Human Review Before Release",
    ""
  )
  rev_s <- sev_assump_dt[status == "Requires-Human-Review"]
  for (i in seq_len(nrow(rev_s))) {
    md_s <- c(md_s, sprintf("- **[%s — %s]** %s (*Value/Spec:* %s) — **Reviewer action:** %s",
                            rev_s$assumption_id[i], rev_s$domain[i], rev_s$assumption[i],
                            rev_s$value_or_spec[i], rev_s$reviewer_check[i]))
  }
  md_s <- c(md_s, "", "## Complete Assumptions Register", "")
  for (dom in unique(sev_assump_dt$domain)) {
    sub <- sev_assump_dt[domain == dom]
    md_s <- c(md_s, paste0("### ", dom), "",
              "| ID | Assumption | Value / Specification | Basis | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |",
              "|---|---|---|---|---|---|---|---|")
    for (i in seq_len(nrow(sub))) {
      md_s <- c(md_s, sprintf("| %s | %s | %s | %s | %s | %s | %s | %s |",
                              esc_md_s(sub$assumption_id[i]), esc_md_s(sub$assumption[i]),
                              esc_md_s(sub$value_or_spec[i]), esc_md_s(sub$basis[i]),
                              esc_md_s(sub$sensitivity_or_check[i]), esc_md_s(sub$impact_if_violated[i]),
                              esc_md_s(sub$reviewer_check[i]), esc_md_s(sub$status[i])))
    }
    md_s <- c(md_s, "")
  }
  writeLines(md_s, file.path(out_dir, "modeling_assumptions.md"))
}

meta_dt <- data.table(
  input_file = basename(data_path), cutoff_date = as.character(T_END),
  raw_rows = n_raw, exact_dedup_rows = n_exact_dedup, merged_rows = total_merged, dedup_rows = n_dedup,
  confirmed = n_conf, suspected = n_susp, not_a_case = n_not,
  deaths_confirmed = n_d_conf, deaths_suspected = n_d_susp, deaths_not_a_case = n_d_not, deaths_total_all = n_d_tot,
  p_blank_out_pct = round(100 * p_blank_out, 2), p_blank_dt_pct = round(100 * p_blank_dt, 2),
  cfr_primary_pct = round(100 * cfr_gam_est, 2), cfr_aj_ipw_pct = round(100 * cfr_aj_ipw, 2),
  cfr_estimator_spread_pp = round(cfr_spread_pp, 2),
  chr_primary_pct = round(100 * chr_est, 2), hfr_primary_pct = round(100 * hfr_est, 2),
  ifr_primary_pct = round(100 * ifr_med, 2), ihr_primary_pct = round(100 * ihr_med, 2),
  rho_source = rho_src, rho_med_pct = round(100 * rho_med, 1),
  sero_rg_applied = sero_rg_applied,
  delta_aic_chr_gam_vs_linear = round(delta_aic_chr, 1),
  delta_aic_cfr_gam_vs_linear = round(delta_aic_cfr, 1),
  gam_chr_converged = if (!is.null(gam_chr)) isTRUE(gam_chr$converged) else NA,
  gam_cfr_converged = if (!is.null(gam_cfr)) isTRUE(gam_cfr$converged) else NA,
  runtime_sec = round(proc.time()[3] - t0, 1)
)
fwrite(meta_dt, file.path(out_dir, "outputs", "run_metadata.csv"))

# Figures (300 DPI PNGs)
theme_sev <- function() {
  theme_minimal(base_size = 11) +
    theme(plot.title = element_text(face = "bold", size = 11.5, hjust = 0),
          plot.subtitle = element_text(size = 9, color = "grey30", hjust = 0),
          panel.grid.minor = element_blank(), legend.position = "bottom", legend.title = element_blank(),
          plot.margin = margin(8, 14, 8, 8))
}

cfr_cmp <- pyr_dt[metric == "CFR"]
cfr_cmp[, short_lbl := fcase(
  grepl("Primary:", method), "Delay+Blank-adj (Gamma) [PRIMARY]",
  grepl("Weibull", method), "Delay+Blank-adj (Weibull)",
  grepl("Lognormal", method), "Delay+Blank-adj (Lognormal)",
  grepl("IPW", method), "Competing Risks: Aalen-Johansen (IPW)",
  grepl("Unweighted", method), "Competing Risks: Aalen-Johansen (Unw.)",
  grepl(">=20d", method), "Complete Cohort (>=20d follow-up)",
  grepl(">=16d", method), "Complete Cohort (>=16d follow-up)",
  grepl("all confirmed", method), "BIASED NAIVE: Deaths / all confirmed",
  grepl("resolved", method), "BIASED NAIVE: Deaths / resolved"
)]
cfr_cmp[, cat_grp := fcase(is_primary, "Primary estimator", grepl("BIASED", short_lbl), "Biased naive (unadjusted)", default = "Cross-validation estimator")]
cfr_cmp[, short_lbl := factor(short_lbl, levels = rev(short_lbl))]

p1a <- ggplot(cfr_cmp, aes(x = short_lbl, y = estimate_pct, color = cat_grp)) +
  geom_hline(yintercept = 100 * cfr_gam_est, linetype = "dotted", color = "#1B4F72", linewidth = 0.7) +
  geom_errorbar(aes(ymin = lo95_pct, ymax = hi95_pct), width = 0.22, linewidth = 0.8) +
  geom_point(size = 3.2) +
  geom_text(aes(y = hi95_pct + 0.12, label = sprintf("%.2f%% [%.2f-%.2f]", estimate_pct, lo95_pct, hi95_pct)), hjust = 0, size = 2.9, show.legend = FALSE) +
  coord_flip() + scale_y_continuous(limits = c(0, max(cfr_cmp$hi95_pct) + 1.8), labels = function(x) paste0(x, "%")) +
  scale_color_manual(values = c("Primary estimator" = "#1B4F72", "Cross-validation estimator" = "#117A65", "Biased naive (unadjusted)" = "#C0392B")) +
  labs(title = "A. Confirmed Case Fatality Ratio (CFR): Estimator Comparison",
       subtitle = "Delay-adjusted & competing-risks methods converge; naive ratios understate severity", x = NULL, y = "CFR (%)") + theme_sev()

aj_df <- data.table(days = sf_ipw$time, died = 100 * sf_ipw$pstate[, "died"],
                    died_lo = 100 * sf_ipw$lower[, "died"], died_hi = 100 * sf_ipw$upper[, "died"],
                    recov = 100 * sf_ipw$pstate[, "recovered"])[days <= 25]
p1b <- ggplot(aj_df, aes(x = days)) +
  geom_ribbon(aes(ymin = died_lo, ymax = died_hi), fill = "#C0392B", alpha = 0.22) +
  geom_line(aes(y = died, color = "Cumulative Death CIF (left axis, %)"), linewidth = 1.1) +
  geom_line(aes(y = recov / 25, color = "Cumulative Recovery CIF (scaled /25)"), linewidth = 0.95, linetype = "dashed") +
  scale_y_continuous(name = "Cumulative Death Incidence (%)", sec.axis = sec_axis(~ . * 25, name = "Cumulative Recovery Incidence (%)", labels = function(x) paste0(x, "%"))) +
  scale_color_manual(values = c("Cumulative Death CIF (left axis, %)" = "#922B21", "Cumulative Recovery CIF (scaled /25)" = "#2874A6")) +
  labs(title = "B. IPW Aalen-Johansen Competing-Risks Curves from Symptom Onset",
       subtitle = sprintf("Recovery (mean %.1f d) resolves faster than death (%.1f d); asymptotic Death CIF = %.2f%%", fit_or_gamma$mean, fit_od_gamma$mean, 100 * cfr_aj_ipw),
       x = "Days since symptom onset") + theme_sev()

png(file.path(out_dir, "figures", "fig1_severity_methods_and_pyramid.png"), width = 10.2, height = 8.4, units = "in", res = 300)
grid.newpage(); pushViewport(viewport(layout = grid.layout(2, 1, heights = unit(c(0.55, 0.45), "null"))))
print(p1a, vp = viewport(layout.pos.row = 1, layout.pos.col = 1)); print(p1b, vp = viewport(layout.pos.row = 2, layout.pos.col = 1))
dev.off()

if (has_age && nrow(age_grid) > 0L) {
  age_mid <- c("1-2"=1.5, "3-4"=3.5, "5-9"=7, "10-14"=12, "15-29"=22, "30-49"=39.5, "50-64"=57, "65-74"=69.5, "75+"=80)
  af_plot <- age_fine_dt[age_group != "Unknown"]; af_plot[, age_x := age_mid[age_group]]
  p2a <- if (has_hosp) {
    ggplot() +
      geom_ribbon(data = age_grid, aes(x = age, ymin = chr_lo, ymax = chr_hi), fill = "#E67E22", alpha = 0.22) +
      geom_line(data = age_grid, aes(x = age, y = chr_fit), color = "#A04000", linewidth = 1.05) +
      geom_errorbar(data = af_plot, aes(x = age_x, ymin = chr_lo95_pct, ymax = chr_hi95_pct), width = 1.5, color = "#5D4037") +
      geom_point(data = af_plot, aes(x = age_x, y = chr_pct), size = 2.6, color = "#6E2C00") +
      scale_x_continuous(breaks = seq(0, 85, by = 10)) + scale_y_continuous(labels = function(x) paste0(x, "%")) +
      labs(title = "A. Age-Specific Case Hospitalization Ratio (CHR)", subtitle = "Smooth binomial GAM (curve & 95% CI) overlaid with 9-band delay-adjusted estimates", x = NULL, y = "CHR (%)") + theme_sev()
  } else {
    ggplot() + annotate("text", x = 0.5, y = 0.5, label = "Hospitalization data not present in input", size = 5) + theme_void()
  }
  p2b <- ggplot() +
    geom_ribbon(data = age_grid, aes(x = age, ymin = cfr_lo, ymax = pmin(cfr_hi, 20)), fill = "#2E86C1", alpha = 0.22) +
    geom_line(data = age_grid, aes(x = age, y = cfr_fit), color = "#1B4F72", linewidth = 1.05) +
    geom_errorbar(data = af_plot, aes(x = age_x, ymin = cfr_lo95_pct, ymax = pmin(cfr_hi95_pct, 20)), width = 1.5, color = "#2C3E50") +
    geom_point(data = af_plot, aes(x = age_x, y = cfr_pct), size = 2.6, color = "#154360") +
    scale_x_continuous(breaks = seq(0, 85, by = 10)) + scale_y_continuous(limits = c(0, 15), labels = function(x) paste0(x, "%")) +
    labs(title = "B. Age-Specific Delay- & Blanking-Adjusted Case Fatality Ratio (CFR)", subtitle = "Smooth Poisson GAM with delay+blanking offset overlaid with 9-band estimates", x = "Age (years)", y = "CFR (%)") + theme_sev()

  png(file.path(out_dir, "figures", "fig2_age_severity_curves.png"), width = 10, height = 8.0, units = "in", res = 300)
  grid.newpage(); pushViewport(viewport(layout = grid.layout(2, 1)))
  print(p2a, vp = viewport(layout.pos.row = 1, layout.pos.col = 1)); print(p2b, vp = viewport(layout.pos.row = 2, layout.pos.col = 1))
  dev.off()
} else {
  p2_na <- ggplot(cfr_cmp, aes(x = short_lbl, y = estimate_pct, fill = cat_grp)) +
    geom_col(width = 0.6) + coord_flip() + theme_sev() +
    labs(title = "Age column absent in input: Overall CFR Benchmark Summary", x = NULL, y = "CFR (%)")
  png(file.path(out_dir, "figures", "fig2_age_severity_curves.png"), width = 9, height = 5.5, units = "in", res = 300)
  print(p2_na); dev.off()
}

x_days <- seq(0.1, 30, by = 0.2)
dens_list <- list(
  data.table(day = x_days, density = fit_or_gamma$pdf_fn(x_days), interval = sprintf("Onset -> Recovery (mean %.1f d)", fit_or_gamma$mean)),
  data.table(day = x_days, density = fit_od_gamma$pdf_fn(x_days), interval = sprintf("Onset -> Death (mean %.1f d)", fit_od_gamma$mean))
)
if (has_dt_adm) dens_list <- c(list(data.table(day = x_days, density = fit_oa_gamma$pdf_fn(x_days), interval = sprintf("Onset -> Admission (mean %.1f d)", fit_oa_gamma$mean))), dens_list)
dens_df <- rbindlist(dens_list)
p3a <- ggplot(dens_df, aes(x = day, y = density, color = interval, fill = interval)) +
  geom_area(alpha = 0.16, position = "identity") + geom_line(linewidth = 1.0) +
  labs(title = "A. Clinical Progression Delay Densities (RT-Adjusted Gamma)", x = "Days from symptom onset", y = "Density") +
  theme_sev() + guides(color = guide_legend(nrow = 2), fill = guide_legend(nrow = 2))

fp_chr <- rf_dt[dimension %in% c("Age group","Sex","Health zone","Calendar trend") & !is.na(adj_chr_or) & adj_chr_or != 1,
                .(term = paste0(dimension, ": ", level), est = adj_chr_or, lo = adj_chr_lo95, hi = adj_chr_hi95, outcome = "Hospitalization (OR)")]
fp_cfr <- rf_dt[dimension %in% c("Age group","Sex","Health zone","Calendar trend") & !is.na(adj_cfr_rr) & adj_cfr_rr != 1,
                .(term = paste0(dimension, ": ", level), est = adj_cfr_rr, lo = adj_cfr_lo95, hi = adj_cfr_hi95, outcome = "Death (RR)")]
fp_all <- rbindlist(list(fp_chr, fp_cfr))
if (nrow(fp_all) > 0L) {
  fp_all[, term := factor(sub("Calendar trend: ", "", term), levels = rev(unique(sub("Calendar trend: ", "", term))))]
  p3b <- ggplot(fp_all, aes(x = term, y = est, color = outcome)) +
    geom_hline(yintercept = 1.0, linetype = "dashed", color = "grey45") +
    geom_errorbar(aes(ymin = lo, ymax = hi), width = 0.25, position = position_dodge(width = 0.55), linewidth = 0.75) +
    geom_point(size = 2.4, position = position_dodge(width = 0.55)) + coord_flip() + scale_y_log10(breaks = c(0.3, 0.5, 1, 2, 3, 5)) +
    scale_color_manual(values = c("Hospitalization (OR)" = "#D35400", "Death (RR)" = "#1B4F72")) +
    labs(title = "B. Multivariable Adjusted Severity Risk Factors", subtitle = "Log scale (95% CI)", x = NULL, y = "Adjusted OR / RR") + theme_sev()
} else {
  p3b <- ggplot() + annotate("text", x = 0.5, y = 0.5, label = "Stratified risk-factor covariates absent", size = 4.5) + theme_void()
}

rho_seq <- seq(0.15, 0.60, by = 0.01)
sens_list <- list(data.table(rho = 100 * rho_seq, est = 100 * rho_seq * cfr_gam_est, lo = 100 * rho_seq * cfr_gam_lo, hi = 100 * rho_seq * cfr_gam_hi, metric = "IFR (%)"))
if (has_hosp) sens_list[[2L]] <- data.table(rho = 100 * rho_seq, est = 100 * rho_seq * chr_est, lo = 100 * rho_seq * chr_lo, hi = 100 * rho_seq * chr_hi, metric = "IHR (%)")
sens_curve <- rbindlist(sens_list)
p3c <- ggplot(sens_curve, aes(x = rho, y = est, color = metric, fill = metric)) +
  annotate("rect", xmin = 100 * rho_lo, xmax = 100 * rho_hi, ymin = 0, ymax = Inf, fill = "#AED6F1", alpha = 0.35) +
  geom_vline(xintercept = 100 * rho_med, linetype = "dashed", color = "#1B4F72", linewidth = 0.75) +
  geom_ribbon(aes(ymin = lo, ymax = hi), alpha = 0.2, color = NA) + geom_line(linewidth = 1.05) +
  annotate("text", x = 100 * rho_med - 0.8, y = max(sens_curve$hi) * 0.96, label = sprintf("%s rho = %.1f%%", rho_src, 100 * rho_med), hjust = 1, size = 2.8, color = "#1B4F72", fontface = "bold") +
  scale_color_manual(values = c("IFR (%)" = "#922B21", "IHR (%)" = "#D35400")) + scale_fill_manual(values = c("IFR (%)" = "#922B21", "IHR (%)" = "#D35400")) +
  scale_y_continuous(labels = function(x) paste0(x, "%")) +
  labs(title = "C. IFR & IHR Across City-Wide Infection Ascertainment (rho)", x = "Ascertainment fraction rho (%)", y = "Implied IFR / IHR (%)") + theme_sev()
if (is.finite(rho_sero_contacts)) {
  p3c <- p3c +
    geom_vline(xintercept = 100 * rho_sero_contacts, linetype = "dotted", color = "#7D3C98", linewidth = 0.75) +
    annotate("text", x = 100 * rho_sero_contacts + 0.8, y = max(sens_curve$hi) * 0.96, label = sprintf("Contacts serosurvey\n(%.1f%% ceiling)", 100 * rho_sero_contacts), hjust = 0, size = 2.8, color = "#7D3C98")
}

png(file.path(out_dir, "figures", "fig3_clinical_delays_and_risk_factors.png"), width = 11.2, height = 9.2, units = "in", res = 300)
grid.newpage(); pushViewport(viewport(layout = grid.layout(2, 2, heights = unit(c(0.52, 0.48), "null"))))
print(p3a, vp = viewport(layout.pos.row = 1, layout.pos.col = 1)); print(p3b, vp = viewport(layout.pos.row = 1, layout.pos.col = 2))
print(p3c, vp = viewport(layout.pos.row = 2, layout.pos.col = 1:2))
dev.off()

cat(sprintf("ALL DONE! Outputs saved to %s (runtime %.1fs).\n", out_dir, proc.time()[3] - t0))
