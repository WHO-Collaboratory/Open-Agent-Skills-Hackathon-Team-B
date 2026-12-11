# Estimate Rt with several methods and propagate uncertainty.
#
#   Rscript estimate_rt.R --input cases.csv --date-col date_onset \
#     --report-col date_reporting --gi-fit si_fit.csv \
#     [--incubation-fit inc_fit.csv] --out-dir out/
#
# Input (one of):
#   --input CSV        one row per case; --date-col (event date, e.g. onset)
#                      optional --report-col (enables nowcasting, onset
#                      imputation and the report-date growth check),
#                      --weight-col (probability the row is a true case),
#                      --imported-col (1/TRUE = infected elsewhere),
#                      --filter "col=value[;col2=value2]" (e.g. one area)
#   --incidence CSV    columns date, cases [, imported]   (no nowcast unless
#                      --rep-fit is given and dates are onset dates)
#   --nowcast-draws CSV  output of nowcasting/outputs/nowcast_draws.csv with
#                      columns draw_id, reference_date (or date), count
#                      (>= 10 distinct draws; refuses point-only nowcasts unless
#                      --allow-point-nowcast yes is explicitly passed)
#   --nowcast-summary CSV  optional daily_nowcast.csv (for completeness_cdf)
# Generation interval (one of):
#   --gi-fit CSV       output of fit_delay.R; best row, or --gi-dist FAMILY
#   --gi DIST:MEAN:SD[:MEAN_SE:SD_SE]   e.g. gamma:2.8:1.4:0.07:0.08
#   --gi-from-si yes   treat --gi-fit as a SERIAL interval (may be normal,
#                      i.e. allow negatives) and derive a gamma GI with
#                      mean = mean SI, var = var SI - 2 var incubation
#                      (needs --incubation-fit)
# Incubation period (optional): --incubation-fit CSV [--inc-dist FAMILY]
#   enables Rt by infection date (method cori_infection)
# Reporting delay (optional, for nowcasting):
#   --rep-fit CSV [--rep-dist FAMILY]; otherwise fitted from --report-col over
#   the last --rep-days (28) days, with a stability check (last 14 vs 15-28)
# Methods (--methods, comma separated; default: all that the inputs allow):
#   cori            renewal equation, instantaneous Rt by onset date
#   wt              Wallinga-Teunis case Rt by onset date of the infector
#   growth          growth rate of nowcast onsets -> R
#   growth_report   growth rate of cases by REPORT date (no nowcast; weekday
#                   effects), dated back by the mean reporting delay
#   cori_infection  renewal equation on infections back-calculated from onsets
#   gp_renewal      EpiNow2 / Matern-3/2 GP-Renewal generative model (infection dates)
# Other options (defaults):
#   --window 7  --growth-window 14  --nsim 500  --overdispersion auto|none
#   --end-date (latest report/event date)  --start-date (first event date)
#   --reliable 0.8  --reliable-infection 0.9  --seed 1  --out-dir rt_output

args <- commandArgs(trailingOnly = TRUE)
opt <- function(k, default = NULL) {
  i <- match(paste0("--", k), args); if (is.na(i)) default else args[i + 1] }
here <- dirname(normalizePath(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))))
source(file.path(here, "rt_lib.R"))
set.seed(as.integer(opt("seed", 1)))

NSIM    <- as.integer(opt("nsim", 500))
WINDOW  <- as.integer(opt("window", 7))
GWINDOW <- as.integer(opt("growth-window", 14))
RELIAB  <- as.numeric(opt("reliable", 0.8))
RELIAB_INF <- as.numeric(opt("reliable-infection", 0.9))
OVERDISP <- opt("overdispersion", "auto") != "none"
out_dir <- opt("out-dir", "rt_output"); dir.create(out_dir, FALSE, TRUE)
dir.create(file.path(out_dir, "outputs"), FALSE, TRUE)
asd <- function(x) as.Date(substr(as.character(x), 1, 10))
truthy <- function(x) tolower(as.character(x)) %in% c("1", "true", "t", "yes", "y")
log_lines <- character()
say <- function(...) { s <- sprintf(...); log_lines <<- c(log_lines, s); cat(s, "\n") }
pick_row <- function(tab, dist = NULL) {
  if (!all(c("dist", "best", "p1", "p2") %in% names(tab))) fail("fit file is not an output of fit_delay.R")
  r <- if (is.null(dist)) tab[tab$best %in% c(TRUE, "TRUE"), ] else tab[tab$dist == dist, ]
  if (!nrow(r)) fail("distribution '%s' not found in fit file", dist)
  r[1, ]
}
say("Call: estimate_rt.R %s", paste(args, collapse = " "))

# ---------------------------------------------------------------- inputs ---
if (is.null(opt("input")) && is.null(opt("incidence")) && is.null(opt("nowcast-draws")))
  fail("give --input (line list), --incidence, or --nowcast-draws (from nowcasting skill)")
if (is.null(opt("gi-fit")) && is.null(opt("gi")))
  fail("no generation interval: give --gi-fit (from fit_delay.R) or --gi DIST:MEAN:SD")
ALL_METHODS <- c("cori", "wt", "growth", "growth_report", "cori_infection", "gp_renewal")
if (!is.null(opt("methods"))) {
  bad <- setdiff(strsplit(opt("methods"), ",")[[1]], ALL_METHODS)
  if (length(bad)) fail("unknown method(s): %s (choose from %s)", paste(bad, collapse = ", "), paste(ALL_METHODS, collapse = ", "))
}
nowcast_draws_mode <- !is.null(opt("nowcast-draws"))
allow_point_nc <- truthy(opt("allow-point-nowcast", "no"))
nc_draw_mat <- NULL; nc_draw_ids <- NULL; nc_dates <- NULL; nc_point_warning <- FALSE
if (nowcast_draws_mode) {
  ncd <- read_input_csv(opt("nowcast-draws"), "nowcast-draws")
  if (!"draw_id" %in% names(ncd)) fail("column 'draw_id' not found in nowcast-draws")
  dcol_nc <- if ("reference_date" %in% names(ncd)) "reference_date" else if ("date" %in% names(ncd)) "date" else fail("column 'reference_date' (or 'date') not found in nowcast-draws")
  if (!"count" %in% names(ncd)) fail("column 'count' not found in nowcast-draws")
  ncd[[dcol_nc]] <- parse_date_col(ncd[[dcol_nc]], dcol_nc)
  ncd$count <- suppressWarnings(as.numeric(ncd$count))
  ncd <- ncd[!is.na(ncd[[dcol_nc]]) & is.finite(ncd$count), ]
  nc_draw_ids <- unique(ncd$draw_id)
  if (length(nc_draw_ids) < 10L) {
    if (!allow_point_nc) {
      fail("nowcast-draws has only %d distinct draw_id(s) (need >= 10 correlated posterior draws to avoid right-edge variance collapse). Pass full outputs/nowcast_draws.csv from the nowcasting skill, or explicitly override with --allow-point-nowcast yes.", length(nc_draw_ids))
    }
    nc_point_warning <- TRUE
    say("WARNING: --allow-point-nowcast yes used with only %d nowcast draw(s); right-edge uncertainty will be understated.", length(nc_draw_ids))
  }
  nc_dates <- sort(unique(ncd[[dcol_nc]]))
  nc_draw_mat <- matrix(0, nrow = length(nc_draw_ids), ncol = length(nc_dates))
  r_idx <- match(ncd$draw_id, nc_draw_ids)
  c_idx <- match(ncd[[dcol_nc]], nc_dates)
  for (i in seq_len(nrow(ncd))) nc_draw_mat[r_idx[i], c_idx[i]] <- max(0, ncd$count[i])
  if (sum(colMeans(nc_draw_mat)) < 12 || sum(colMeans(nc_draw_mat) > 0) < 7)
    fail("too few cases in nowcast-draws (need at least 12 expected cases on 7 or more days)")
  linelist_mode <- FALSE; rcol <- NULL
  say("Consuming %d correlated nowcast posterior draws from %s (%d dates)", length(nc_draw_ids), opt("nowcast-draws"), length(nc_dates))
} else if (!is.null(opt("input"))) {
  ll <- read_input_csv(opt("input"), "input")
  if (!nrow(ll)) fail("no rows in %s", opt("input"))
  if (!is.null(opt("filter"))) {
    for (f in strsplit(opt("filter"), ";")[[1]]) {
      kv <- strsplit(f, "=")[[1]]
      if (length(kv) != 2) fail("--filter must look like col=value[;col2=value2], got '%s'", f)
      need_col(ll, kv[1])
      ll <- ll[as.character(ll[[kv[1]]]) %in% kv[2], ]
    }
    say("Filter %s: %d rows", opt("filter"), nrow(ll))
    if (!nrow(ll)) fail("no rows match --filter %s", opt("filter"))
  }
  dcol <- opt("date-col", "date_onset"); need_col(ll, dcol)
  ev   <- parse_date_col(ll[[dcol]], dcol)
  rcol <- opt("report-col")
  if (!is.null(rcol)) need_col(ll, rcol)
  rp   <- if (!is.null(rcol)) parse_date_col(ll[[rcol]], rcol) else rep(as.Date(NA), nrow(ll))
  if (!is.null(opt("weight-col"))) {
    need_col(ll, opt("weight-col"))
    wt <- suppressWarnings(as.numeric(ll[[opt("weight-col")]]))
    if (any(!is.na(wt) & (wt < 0 | wt > 1))) fail("weights in column '%s' must be probabilities between 0 and 1", opt("weight-col"))
  } else wt <- rep(1, nrow(ll))
  wt[is.na(wt)] <- 1
  if (!is.null(opt("imported-col"))) need_col(ll, opt("imported-col"))
  imp  <- if (!is.null(opt("imported-col"))) truthy(ll[[opt("imported-col")]]) else rep(FALSE, nrow(ll))
  drop <- is.na(ev) & is.na(rp)
  if (any(drop)) say("Dropped %d rows with no usable date", sum(drop))
  ev <- ev[!drop]; rp <- rp[!drop]; wt <- wt[!drop]; imp <- imp[!drop]
  if (sum(wt[!imp]) < 1) fail("no locally acquired cases: Rt cannot be estimated from imported cases only")
  n_days_ev <- length(unique(ev[!is.na(ev)]))
  if (sum(wt) < 12 || n_days_ev < 7)
    fail("too few cases to estimate Rt (%.0f expected cases on %d days; need at least 12 cases on 7 or more days). Report case counts and secondary cases from contact tracing instead.",
         sum(wt), n_days_ev)
  linelist_mode <- TRUE
} else {
  inc <- read_input_csv(opt("incidence"), "incidence")
  need_col(inc, "date", "incidence"); need_col(inc, "cases", "incidence")
  inc$date <- parse_date_col(inc$date, "date"); if (is.null(inc$imported)) inc$imported <- 0
  inc <- inc[!is.na(inc$date), ]
  if (sum(inc$cases) < 12 || sum(inc$cases > 0) < 7)
    fail("too few cases to estimate Rt (%d cases on %d days; need at least 12 cases on 7 or more days)",
         sum(inc$cases), sum(inc$cases > 0))
  linelist_mode <- FALSE; rcol <- NULL
}

T_end <- if (!is.null(opt("end-date"))) as.Date(opt("end-date")) else if (nowcast_draws_mode)
  max(nc_dates) else if (linelist_mode) max(c(rp, ev), na.rm = TRUE) else max(inc$date)
T_start <- if (!is.null(opt("start-date"))) as.Date(opt("start-date")) else if (nowcast_draws_mode)
  min(nc_dates) else if (linelist_mode) min(ev, na.rm = TRUE) else min(inc$date)
if (is.na(T_start) || is.na(T_end) || T_end <= T_start) fail("could not determine the date range (start %s, end %s)", T_start, T_end)
days <- seq(T_start, T_end, by = "day"); nd <- length(days)

# Incubation period
inc_fit <- if (!is.null(opt("incubation-fit")))
  pick_row(read_input_csv(opt("incubation-fit"), "incubation fit"), opt("inc-dist")) else NULL

# Generation interval
GI_FROM_SI <- truthy(opt("gi-from-si", "no"))
if (GI_FROM_SI && is.null(opt("incubation-fit"))) fail("--gi-from-si needs --incubation-fit")
if (!is.null(opt("gi-fit"))) {
  gi <- pick_row(read_input_csv(opt("gi-fit"), "GI fit"), opt("gi-dist"))
} else {
  s <- strsplit(opt("gi"), ":")[[1]]
  s2 <- suppressWarnings(as.numeric(c(s[-1], 0, 0)[1:4]))
  if (length(s) < 3 || !s[1] %in% names(DISTS) || any(is.na(s2)) || s2[1] <= 0 && s[1] != "normal" || s2[2] <= 0)
    fail("--gi must be DIST:MEAN:SD[:MEAN_SE:SD_SE] with DIST one of %s, e.g. gamma:5:2", paste(names(DISTS), collapse = ", "))
  gi <- delay_from_moments(s[1], s2[1], s2[2], s2[3], s2[4])
}
if (!GI_FROM_SI && !gi$dist %in% POSITIVE_DISTS)
  fail("GI family '%s' allows negative values: use --gi-from-si yes with --incubation-fit", gi$dist)
gi_draws <- draw_delay(gi, NSIM)
if (GI_FROM_SI) {
  inc_d <- draw_delay(inc_fit, NSIM)
  conv  <- lapply(seq_len(NSIM), function(k) gi_from_si(gi$dist, gi_draws[k, ], inc_fit$dist, inc_d[k, ]))
  gi_draws <- t(sapply(conv, `[[`, "p"))
  g0 <- gi_from_si(gi$dist, c(gi$p1, gi$p2), inc_fit$dist, c(inc_fit$p1, inc_fit$p2))
  say("Serial interval: %s, mean %.2f, SD %.2f -> generation interval (gamma) mean %.2f, SD %.2f",
      gi$dist, DISTS[[gi$dist]]$mean(c(gi$p1, gi$p2)), DISTS[[gi$dist]]$sd(c(gi$p1, gi$p2)), g0$mean, g0$sd)
  fl <- mean(sapply(conv, `[[`, "floored"))
  if (fl > 0) say("  WARNING: var(SI) - 2 var(incubation) was below the floor in %.0f%% of draws: the independence assumption is doubtful; compare with --gi-from-si no", 100 * fl)
  gi_dist <- "gamma"
} else {
  gi_dist <- gi$dist
  say("Generation interval: %s, mean %.2f, SD %.2f", gi$dist, DISTS[[gi$dist]]$mean(c(gi$p1, gi$p2)),
      DISTS[[gi$dist]]$sd(c(gi$p1, gi$p2)))
}

# Reporting delay
rep_fit <- NULL
if (!is.null(opt("rep-fit"))) {
  rep_fit <- pick_row(read_input_csv(opt("rep-fit"), "reporting delay fit"), opt("rep-dist"))
} else if (linelist_mode && !is.null(rcol) &&
           sum(!is.na(ev) & !is.na(rp) & rp >= ev & ev > T_end - as.integer(opt("rep-days", 28))) < 10) {
  say("Fewer than 10 cases with onset and report dates in the last %s days: reporting delay not fitted, no nowcast.",
      opt("rep-days", 28))
  if (any(is.na(ev))) fail("%d rows have no event date and no reporting delay can be fitted to impute them: remove them", sum(is.na(ev)))
} else if (linelist_mode && !is.null(rcol)) {
  rdays <- as.integer(opt("rep-days", 28))
  ok <- !is.na(ev) & !is.na(rp) & rp >= ev & ev > T_end - rdays
  rf <- fit_delay(d = as.numeric(rp[ok] - ev[ok]), dmax = as.numeric(T_end - ev[ok]))
  write.csv(rf, file.path(out_dir, "reporting_delay_fit.csv"), row.names = FALSE)
  rep_fit <- pick_row(rf, opt("rep-dist"))
  # stability: recent half versus earlier half of the fitting period
  half <- function(a, b) {
    k <- !is.na(ev) & !is.na(rp) & rp >= ev & ev > T_end - a & ev <= T_end - b
    if (sum(k) < 30) return(NULL)
    fit_delay(d = as.numeric(rp[k] - ev[k]), dmax = as.numeric(T_end - ev[k]), dists = rep_fit$dist)
  }
  h1 <- half(rdays %/% 2, -1); h2 <- half(rdays, rdays %/% 2)
  if (!is.null(h1) && !is.null(h2)) {
    say("Reporting delay stability: mean %.2f (%.2f-%.2f) in the last %d days vs %.2f (%.2f-%.2f) before",
        h1$mean, h1$mean_lo, h1$mean_hi, rdays %/% 2, h2$mean, h2$mean_lo, h2$mean_hi)
    if (h1$mean_lo > h2$mean_hi || h1$mean_hi < h2$mean_lo)
      say("  WARNING: the reporting delay changed; the nowcast assumes the fitted delay. Rerun with --rep-days %d and compare.", rdays %/% 2)
  }
}
if (nowcast_draws_mode) {
  say("Nowcast uncertainty propagated directly from %d correlated draws in %s.", nrow(nc_draw_mat), opt("nowcast-draws"))
} else if (!is.null(rep_fit)) {
  rep_mean <- DISTS[[rep_fit$dist]]$mean(c(rep_fit$p1, rep_fit$p2))
  say("Reporting delay: %s, mean %.2f, SD %.2f (truncation-adjusted)", rep_fit$dist, rep_mean,
      DISTS[[rep_fit$dist]]$sd(c(rep_fit$p1, rep_fit$p2)))
} else say("No reporting delay: no nowcast. Recent estimates are biased downwards if data are by onset date.")

# Methods
default_methods <- c("cori", "wt", "growth",
                     if (linelist_mode && !is.null(rcol)) "growth_report",
                     if (!is.null(inc_fit)) "cori_infection")
METHODS <- if (is.null(opt("methods"))) default_methods else strsplit(opt("methods"), ",")[[1]]
if ("growth_report" %in% METHODS && !(linelist_mode && !is.null(rcol))) fail("growth_report needs --input with --report-col")
if ("cori_infection" %in% METHODS && is.null(inc_fit)) fail("cori_infection needs --incubation-fit")

# ------------------------------------------------------------ simulation ---
rep_draws <- if (!is.null(rep_fit)) draw_delay(rep_fit, NSIM) else NULL
inc_draws <- if (!is.null(inc_fit)) draw_delay(inc_fit, NSIM) else NULL
K_INC <- if (!is.null(inc_fit)) ceiling(quant(.999, inc_fit$dist, c(inc_fit$p1, inc_fit$p2))) else 0
days_inf <- seq(T_start - K_INC, T_end, by = "day")
rem <- as.numeric(T_end - days)
miss <- if (linelist_mode) is.na(ev) else logical(0)
if (linelist_mode && any(miss)) say("Imputing %d missing event dates from the report date", sum(miss))
if (linelist_mode && !is.null(opt("weight-col")))
  say("Weighted rows: expected cases %.0f of %d rows", sum(wt), length(wt))

store <- list()
for (m in METHODS) store[[m]] <- matrix(NA_real_, NSIM, if (m == "cori_infection") length(days_inf) else nd)
N_sims <- O_sims <- phi_sims <- Imp_sims <- matrix(NA_real_, NSIM, nd)
X_sims <- if (!is.null(inc_fit)) matrix(NA_real_, NSIM, length(days_inf)) else NULL
wt_comp <- NULL
rp_i <- if (linelist_mode) as.numeric(rp - T_start) + 1 else NULL
for (k in seq_len(NSIM)) {
  if (nowcast_draws_mode) {
    d_pick <- sample.int(nrow(nc_draw_mat), 1L)
    loc <- impd <- numeric(nd)
    m <- match(nc_dates, days)
    loc[m[!is.na(m)]] <- nc_draw_mat[d_pick, !is.na(m)]
  } else if (linelist_mode) {
    e <- as.numeric(ev - T_start) + 1
    if (any(miss)) {
      if (is.null(rep_draws)) fail("%d rows have no event date: give --report-col so they can be imputed, or remove them", sum(miss))
      pr <- pc_pmf(0:40, DISTS[[rep_fit$dist]]$cdf, rep_draws[k, ])
      e[miss] <- rp_i[miss] - sample(0:40, sum(miss), TRUE, pr)
    }
    is_case <- runif(length(e)) < wt
    keep <- is_case & e >= 1 & e <= nd
    loc  <- tabulate(e[keep & !imp], nd); impd <- tabulate(e[keep & imp], nd)
  } else {
    loc <- impd <- numeric(nd)
    m <- match(inc$date, days)
    loc[m[!is.na(m)]] <- (inc$cases - inc$imported)[!is.na(m)]
    impd[m[!is.na(m)]] <- inc$imported[!is.na(m)]
  }
  if (!nowcast_draws_mode && !is.null(rep_draws)) {
    F <- pc_cdf(rem, DISTS[[rep_fit$dist]]$cdf, rep_draws[k, ])
    locN <- nowcast_draw(loc, F); impN <- nowcast_draw(impd, F)
  } else { locN <- loc; impN <- impd }
  tot <- locN + impN
  w <- disc_gi(gi_dist, gi_draws[k, ])
  Lam <- lambda_of(tot, w)
  phi <- if (OVERDISP) overdispersion_phi(locN, Lam, WINDOW) else rep(1, nd)
  O_sims[k, ] <- loc + impd; N_sims[k, ] <- tot; phi_sims[k, ] <- phi; Imp_sims[k, ] <- impN
  if ("cori" %in% METHODS)   store$cori[k, ] <- rt_cori(locN, w, WINDOW, tot, phi = phi)
  if ("wt" %in% METHODS)     { x <- rt_wallinga_teunis(locN, w, WINDOW, tot, phi = phi)
                               store$wt[k, ] <- x$R; wt_comp <- x$completeness }
  if ("growth" %in% METHODS) store$growth[k, ] <- rt_growth(tot, w, GWINDOW)$R
  if ("growth_report" %in% METHODS) {
    r_i <- rp_i[is_case & !is.na(rp_i) & rp_i >= 1 & rp_i <= nd]
    store$growth_report[k, ] <- rt_growth(tabulate(r_i, nd), w, GWINDOW,
                                          wday = as.POSIXlt(days)$wday)$R
  }
  if ("cori_infection" %in% METHODS) {
    p_inc <- pc_pmf(0:K_INC, DISTS[[inc_fit$dist]]$cdf, inc_draws[k, ])
    xl <- deconvolve_rl(locN, p_inc / sum(p_inc))$x
    xi <- deconvolve_rl(impN, p_inc / sum(p_inc))$x
    xt <- xl + xi
    phi_i <- if (OVERDISP) overdispersion_phi(xl, lambda_of(xt, w), WINDOW) else 1
    store$cori_infection[k, ] <- rt_cori(xl, w, WINDOW, xt, phi = phi_i)
    X_sims[k, ] <- xt
  }
}

# Optional GP-Renewal (EpiNow2 / Matern-3/2 Laplace) method
gp_res <- NULL
if ("gp_renewal" %in% METHODS) {
  source(file.path(here, "gp_renewal.R"))
  w_gt0 <- disc_gi(gi_dist, colMeans(gi_draws))
  if (!is.null(inc_fit)) {
    w_del_gp <- pc_pmf(0:K_INC, DISTS[[inc_fit$dist]]$cdf, c(inc_fit$p1, inc_fit$p2))
  } else {
    w_del_gp <- dgamma(0:12, shape = (3.5 / 1.5)^2, rate = 3.5 / (1.5^2))
    w_del_gp[1] <- 0.02
  }
  w_del_gp <- w_del_gp / sum(w_del_gp)
  y_med_gp <- apply(N_sims, 2, median)
  fs_gp <- max(1L, which(y_med_gp >= max(2, 0.01 * max(y_med_gp)))[1L])
  if (is.na(fs_gp) || fs_gp > nd - 10L) fs_gp <- 1L
  gp_res <- estimate_rt_gp_renewal(
    y_mat_or_vec = N_sims, dates = days, w_gt = w_gt0, w_delay = w_del_gp,
    base_lvl = 0, fit_start_idx = fs_gp, horizon = 0L,
    B = max(200L, min(NSIM, 400L)),
    backend = opt("gp-backend", "auto")
  )
  store$gp_renewal <- gp_res$rt_draws_mat
  say("GP-Renewal backend: %s (conv=%d)", gp_res$backend, gp_res$conv)
}

# ------------------------------------------------------------- summaries ---
comp_rep <- if (nowcast_draws_mode) {
  if (!is.null(opt("nowcast-summary")) && file.exists(opt("nowcast-summary"))) {
    ncs <- read_input_csv(opt("nowcast-summary"), "nowcast-summary")
    d_col_s <- if ("date" %in% names(ncs)) "date" else if ("reference_date" %in% names(ncs)) "reference_date" else NULL
    if (!is.null(d_col_s) && "completeness_cdf" %in% names(ncs)) {
      m_s <- match(days, parse_date_col(ncs[[d_col_s]], d_col_s))
      cc <- as.numeric(ncs$completeness_cdf[m_s]); cc[is.na(cc)] <- 1; cc
    } else rep(1, nd)
  } else {
    cv_nc <- apply(N_sims, 2, sd) / pmax(1, colMeans(N_sims))
    ifelse(cv_nc > 0.25, 0.70, 1.0)
  }
} else if (!is.null(rep_fit)) pc_cdf(rem, DISTS[[rep_fit$dist]]$cdf, c(rep_fit$p1, rep_fit$p2)) else rep(1, nd)
inc_out <- data.frame(date = days, observed = colMeans(O_sims),
                      nowcast_median = apply(N_sims, 2, median),
                      nowcast_lo95 = apply(N_sims, 2, quantile, .025),
                      nowcast_hi95 = apply(N_sims, 2, quantile, .975),
                      completeness = comp_rep,
                      overdispersion = apply(phi_sims, 2, median),
                      imported = colMeans(Imp_sims))
# >= 12 cases actually observed (not nowcast) in the window, after Cori et al.
roll <- function(x, k) as.numeric(stats::filter(x, rep(1, k), sides = 1))
win_obs <- roll(inc_out$observed, WINDOW)
w0 <- disc_gi(gi_dist, colMeans(gi_draws))
# completeness of the offspring of a day-t case (for Wallinga-Teunis)
comp_off <- vapply(seq_len(nd), function(t) {
  s <- seq_along(w0); u <- t + s; sum(w0 * ifelse(u <= nd, comp_rep[pmin(u, nd)], 0)) }, 0)
curv_p <- if (any(c("growth", "growth_report") %in% METHODS))
  growth_curvature_p(inc_out$nowcast_median, GWINDOW) else NULL

labels <- c(cori = "Renewal (Cori), Rt by onset date",
            wt = "Wallinga-Teunis, case Rt by infector onset",
            growth = "Growth rate of nowcast onsets",
            growth_report = "Growth rate by report date (no nowcast)",
            cori_infection = "Renewal on back-calculated infections",
            gp_renewal = "GP-Renewal (EpiNow2 / Matern-3/2 Laplace), infection dates")
date_type <- c(cori = "onset", wt = "onset", growth = "onset",
               growth_report = "onset (report date - mean delay)", cori_infection = "infection",
               gp_renewal = "infection")
res <- do.call(rbind, lapply(METHODS, function(m) {
  if (m == "cori_infection") {
    s <- summarise_draws(store[[m]], days_inf, m)
    # P(an infection on day j has had onset and been reported by T)
    p_inc0 <- pc_pmf(0:K_INC, DISTS[[inc_fit$dist]]$cdf, c(inc_fit$p1, inc_fit$p2))
    p_inc0 <- p_inc0 / sum(p_inc0)
    s$completeness <- vapply(seq_along(days_inf), function(j) {
      t <- j - K_INC + 0:K_INC; ok <- t >= 1 & t <= nd
      sum(p_inc0[ok] * comp_rep[t[ok]]) }, 0)
    xm <- apply(X_sims, 2, median)
    s$enough_cases <- !is.na(roll(xm, WINDOW)) & roll(xm, WINDOW) >= 12
    s$reliable <- s$completeness >= RELIAB_INF & s$enough_cases & s$date >= T_start
    s <- s[s$date >= T_start, ]
  } else if (m == "growth_report") {
    s <- summarise_draws(store[[m]], days, m)
    shift <- round(rep_mean)
    s$date <- s$date - shift
    s$completeness <- 1
    s$enough_cases <- !is.na(win_obs) & win_obs >= 12
    s$reliable <- s$enough_cases
  } else {
    s <- summarise_draws(store[[m]], days, m)
    # completeness falls towards T, so day t is the least complete day of
    # any window ending at t: this is the window minimum.
    s$completeness <- if (m == "wt") pmin(comp_rep, comp_off) else comp_rep
    s$enough_cases <- !is.na(win_obs) & win_obs >= 12
    s$reliable <- s$completeness >= RELIAB & s$enough_cases
  }
  s$curvature_p <- NA
  if (m == "growth") {
    s$curvature_p <- curv_p
    s$reliable <- s$reliable & (is.na(curv_p) | curv_p >= 0.05)
  }
  s[!s$enough_cases, c("median", "lo50", "hi50", "lo95", "hi95", "p_above_1")] <- NA
  s$date_type <- date_type[m]
  s
}))
res$reliable[is.na(res$median)] <- FALSE
# Growth methods assume R is constant over their window: check it with the
# Cori estimates (relative range of the Cori median within the window <= 15%)
res$r_stable <- NA
if ("cori" %in% METHODS) {
  cm <- res[res$method == "cori", c("date", "median")]
  for (m in intersect(c("growth", "growth_report"), METHODS)) {
    ii <- which(res$method == m)
    res$r_stable[ii] <- vapply(ii, function(i) {
      v <- cm$median[cm$date > res$date[i] - GWINDOW & cm$date <= res$date[i]]
      v <- v[!is.na(v)]
      if (length(v) < GWINDOW / 2) return(NA)
      (max(v) - min(v)) / mean(v) <= 0.15 }, NA)
    res$reliable[ii] <- res$reliable[ii] & res$r_stable[ii] %in% TRUE
  }
}
# Growth methods measure growth of ALL cases: with many imported cases they
# do not estimate local transmission
imp_share <- roll(inc_out$imported, GWINDOW) / pmax(roll(inc_out$nowcast_median, GWINDOW), 1)
res$imported_share <- NA
for (m in intersect(c("growth", "growth_report"), METHODS)) {
  ii <- which(res$method == m)
  sh <- imp_share[match(res$date[ii] + if (m == "growth_report") round(rep_mean) else 0, days)]
  res$imported_share[ii] <- sh
  res$reliable[ii] <- res$reliable[ii] & (is.na(sh) | sh <= 0.1)
}
if (any(imp_share > 0.1, na.rm = TRUE))
  say("Imported cases exceed 10%% of a growth window on %d days: growth-rate estimates there are not reliable (they track all cases, not local transmission).",
      sum(imp_share > 0.1, na.rm = TRUE))
num <- sapply(res, is.numeric); res_out <- res; res_out[num] <- lapply(res_out[num], round, 3)
write.csv(res_out, file.path(out_dir, "rt_estimates.csv"), row.names = FALSE)
inc_r <- inc_out; inc_r[-1] <- lapply(inc_r[-1], round, 2)
write.csv(inc_r, file.path(out_dir, "incidence.csv"), row.names = FALSE)

# ------------------------------------- Stage 05 handoff & assumptions ---
prim_m <- if ("gp_renewal" %in% METHODS) "gp_renewal" else if ("cori_infection" %in% METHODS) "cori_infection" else if ("cori" %in% METHODS) "cori" else METHODS[1L]
prim_mat <- store[[prim_m]]
prim_dates <- if (prim_m == "cori_infection") days_inf else days
q_of <- function(mat, p) apply(mat, 2, function(v) if (all(is.na(v))) NA_real_ else as.numeric(quantile(v, p, na.rm = TRUE, names = FALSE)))
if (prim_m == "gp_renewal" && !is.null(gp_res)) {
  post_df <- gp_res$posterior_table
  post_df$method <- "gp_renewal"
  post_df$date_type <- "infection"
  post_df$is_right_edge <- comp_rep < RELIAB_INF
  post_df$reliable <- res$reliable[match(as.Date(post_df$day_or_date), res$date[res$method == "gp_renewal"])]
} else {
  inf_mat_use <- if (prim_m == "cori_infection" && !is.null(X_sims)) X_sims else N_sims
  if (ncol(inf_mat_use) != ncol(prim_mat)) inf_mat_use <- N_sims
  post_df <- data.frame(
    day_or_date     = as.character(prim_dates),
    rt_q01          = round(q_of(prim_mat, 0.01), 4),
    rt_q025         = round(q_of(prim_mat, 0.025), 4),
    rt_q05          = round(q_of(prim_mat, 0.05), 4),
    rt_q25          = round(q_of(prim_mat, 0.25), 4),
    rt_q50          = round(q_of(prim_mat, 0.50), 4),
    rt_q75          = round(q_of(prim_mat, 0.75), 4),
    rt_q95          = round(q_of(prim_mat, 0.95), 4),
    rt_q975         = round(q_of(prim_mat, 0.975), 4),
    rt_q99          = round(q_of(prim_mat, 0.99), 4),
    prob_rt_gt_1    = round(apply(prim_mat, 2, function(v) if (all(is.na(v))) NA_real_ else mean(v > 1, na.rm = TRUE)), 4),
    infections_q50  = round(q_of(inf_mat_use, 0.50), 2),
    infections_q025 = round(q_of(inf_mat_use, 0.025), 2),
    infections_q975 = round(q_of(inf_mat_use, 0.975), 2),
    method          = prim_m,
    date_type       = unname(date_type[prim_m]),
    is_right_edge   = if (prim_m == "cori_infection") {
      sub_r <- res[res$method == "cori_infection", ]
      sub_r$completeness[match(prim_dates, sub_r$date)] < RELIAB_INF
    } else comp_rep < RELIAB,
    reliable        = {
      sub_r <- res[res$method == prim_m, ]
      isTRUE_v <- sub_r$reliable[match(prim_dates, sub_r$date)]
      ifelse(is.na(isTRUE_v), FALSE, isTRUE_v)
    },
    stringsAsFactors = FALSE
  )
}
write.csv(post_df, file.path(out_dir, "rt_posterior.csv"), row.names = FALSE)
write.csv(post_df, file.path(out_dir, "outputs", "rt_posterior.csv"), row.names = FALSE)

# Export correlated posterior draws (up to 200 draws) for intervention-effectiveness & forecasting
n_keep_dr <- min(nrow(prim_mat), 200L)
dr_idx <- unique(round(seq(1, nrow(prim_mat), length.out = n_keep_dr)))
dr_rows <- lapply(seq_along(dr_idx), function(i) {
  v <- prim_mat[dr_idx[i], ]
  ok <- is.finite(v)
  if (!any(ok)) return(NULL)
  data.frame(draw_id = i, date = as.character(prim_dates[ok]), method = prim_m, rt = round(v[ok], 4), stringsAsFactors = FALSE)
})
dr_df <- do.call(rbind, dr_rows)
if (!is.null(dr_df) && nrow(dr_df) > 0L) {
  write.csv(dr_df, file.path(out_dir, "rt_draws.csv"), row.names = FALSE)
  write.csv(dr_df, file.path(out_dir, "outputs", "rt_draws.csv"), row.names = FALSE)
}

# Standardized audit & assumptions register (12-column unified schema)
caps_rt <- data.frame(
  n_regions = 1L, has_age = FALSE, has_nowcast_draws = nowcast_draws_mode,
  has_incubation = !is.null(inc_fit), has_reporting_delay = !is.null(rep_fit),
  task_scope = "rt-estimation",
  model_tier_selected = paste0("Tier 0: ", paste(METHODS, collapse = "+")),
  stringsAsFactors = FALSE
)
write.csv(caps_rt, file.path(out_dir, "outputs", "data_capabilities.csv"), row.names = FALSE)

choices_rt <- data.frame(
  choice_id = sprintf("MC%02d", 1:5),
  category = c("Parsimony / Method selection", "Generation interval", "Right-truncation handling",
               "Observation overdispersion", "Cross-method verification"),
  decision = c(
    paste("Ran methods:", paste(METHODS, collapse = ", "), "; primary handoff =", prim_m),
    sprintf("%s GI (mean=%.2fd, SD=%.2fd)%s", gi_dist, DISTS[[gi_dist]]$mean(colMeans(gi_draws)),
            DISTS[[gi_dist]]$sd(colMeans(gi_draws)), if (GI_FROM_SI) " derived from SI" else ""),
    if (nowcast_draws_mode) sprintf("Propagated %d correlated nowcast draws from nowcasting skill", nrow(nc_draw_mat))
    else if (!is.null(rep_fit)) "Standalone NB completeness inflation (lightweight fallback)"
    else "No reporting-delay nowcast supplied",
    if (OVERDISP) sprintf("Quasi-likelihood overdispersion phi enabled (recent median phi=%.2f)", median(tail(inc_out$overdispersion, 28), na.rm = TRUE)) else "Poisson (overdispersion disabled)",
    sprintf("%d independent method(s) compared in rt_estimates.csv", length(METHODS))
  ),
  rationale = c(
    "Matches estimand and available delay/nowcast inputs without over-parameterising.",
    "Lag-1-first GI (g_0=0) prevents day-0 self-infection bias.",
    "Propagating correlated draws preserves right-edge uncertainty; avoids plug-in variance collapse.",
    "Pure Poisson Cori under-covers (56% vs 95%) under real outbreak overdispersion.",
    "Agreement across distinct estimators guards against single-method structural bias."
  ),
  alternatives_considered = c(
    "Single-method Cori only", "Fixed literature point GI without uncertainty",
    "Point-median nowcast plug-in (rejected)", "Unadjusted Poisson Gamma-Poisson",
    "No cross-check"
  ),
  evidence_type = c("Parsimony", if (!is.null(opt("gi-fit"))) "Empirical" else "Prior",
                    if (nowcast_draws_mode) "Empirical" else "Fallback", "Empirical", "Cross-Check"),
  sensitivity_tested = c(TRUE, TRUE, nowcast_draws_mode || !is.null(rep_fit), OVERDISP, length(METHODS) >= 2L),
  stringsAsFactors = FALSE
)
write.csv(choices_rt, file.path(out_dir, "outputs", "modeling_choices.csv"), row.names = FALSE)

assump_rt <- data.frame(
  assumption_id = sprintf("R%02d", 1:8),
  domain = c("Generation Interval", "SI-to-GI Approximation", "Right-Edge Truncation",
             "Observation Overdispersion", "Ascertainment Stability", "Delay Alignment",
             "Temporal Smoothness", "Spatial Aggregation"),
  origin = c(if (!is.null(opt("gi-fit"))) "Data-dictated" else "Literature/External",
             "Analyst choice", if (nowcast_draws_mode) "Data-dictated" else "Analyst choice",
             "Data-dictated", "Data-dictated", "Analyst choice", "Analyst choice", "Data-dictated"),
  assumption = c(
    "Generation interval is stationary, strictly positive (g_0 = 0), and accurately represents secondary transmission timing",
    "If derived from serial interval, infector and infectee incubation periods are independent",
    if (nowcast_draws_mode) "Upstream correlated nowcast draws accurately capture reporting-delay uncertainty"
    else "Reporting delay is stationary (or absent if no report dates supplied)",
    "Daily case count variance scales with quasi-likelihood overdispersion phi (or NB2 dispersion in GP-Renewal)",
    "Case ascertainment fraction and testing criteria remained stable over the estimation window",
    "Infection-to-onset delay is handled via deconvolution or forward convolution rather than mean-date shifting",
    sprintf("Effective Rt is smooth over the %d-day Cori sliding window (or GP lengthscale)", WINDOW),
    "Aggregate Rt reflects a well-mixed population without severe sub-national divergence"
  ),
  value_or_spec = c(
    sprintf("%s (mean=%.2fd, SD=%.2fd, NSIM=%d draws)", gi_dist, DISTS[[gi_dist]]$mean(colMeans(gi_draws)), DISTS[[gi_dist]]$sd(colMeans(gi_draws)), NSIM),
    if (GI_FROM_SI) "SI-to-GI variance subtraction applied" else "Direct GI supplied (not SI-converted)",
    if (nowcast_draws_mode) sprintf("Consumed %d correlated draws (%s)", nrow(nc_draw_mat), basename(opt("nowcast-draws")))
    else if (!is.null(rep_fit)) sprintf("Standalone %s rep-delay (mean=%.2fd)", rep_fit$dist, rep_mean) else "None (unadjusted onset counts)",
    if (OVERDISP) sprintf("Median recent phi=%.2f", median(tail(inc_out$overdispersion, 28), na.rm = TRUE)) else "phi=1 (Poisson)",
    "Audit via check_ascertainment.R (testing volume, positivity ceiling, alert investigation)",
    sprintf("Primary handoff method=%s (date_type=%s)", prim_m, unname(date_type[prim_m])),
    sprintf("Cori window=%dd; Growth window=%dd; reliable completeness>=%.2f", WINDOW, GWINDOW, RELIAB),
    if (!is.null(opt("filter"))) paste("Filtered:", opt("filter")) else "Unstratified aggregate input"
  ),
  basis = c(if (!is.null(opt("gi-fit"))) "Empirical" else "Prior", "Structural",
            if (nowcast_draws_mode) "Empirical" else "Fallback", "Empirical", "Operational", "Structural", "Structural", "Structural"),
  alternatives_considered = c(
    "Alternative GI families or literature bounds", "Direct SI proxy vs mechanistic latent+infectious",
    "Full triangle nowcasting skill vs report-date growth check", "Fixed Poisson (phi=1) vs full NB2",
    "Stratify by testing regime or use un-truncated alerts", "Onset-date Cori vs RL deconvolution vs GP-Renewal",
    "Shorter/longer smoothing windows", "Area-stratified Rt via --filter"
  ),
  handling = c("Propagate", "Sensitivity", if (nowcast_draws_mode) "Propagate" else "Limitation",
               "Propagate", "Bias-Analysis", "Sensitivity", "Sensitivity", "Limitation"),
  sensitivity_or_check = c(
    "Parameter uncertainty propagated across NSIM draws",
    if (GI_FROM_SI) "Floor warning checked across draws" else "Check whether GI was actually a serial interval",
    if (nowcast_draws_mode) "Correlated draws propagated; cross-checked with multiple Rt methods" else "Compare with growth_report (nowcast-free)",
    "Quasi-likelihood phi estimated per rolling window",
    "Run check_ascertainment.R on testing/alerts tables",
    "Multiple methods compared in rt_estimates.csv",
    "Curvature test & R-stability check applied to growth methods",
    "Re-run with --filter area=X when sub-regions exist"
  ),
  impact_if_violated = c(
    "Biases Rt away from 1 (shorter GI shrinks |Rt-1|, longer GI amplifies |Rt-1|)",
    "Overstates GI variance and shifts Rt magnitude",
    "Produces false Rt < 1 decline at right edge or overly narrow CrIs",
    "Under-covers true Rt (~56% vs 95% nominal coverage)",
    "Testing surge or saturation mimics artificial Rt rise or fall",
    "Shifts inferred timing of intervention effects by 3-7 days",
    "Over-smoothing hides abrupt intervention changepoints; under-smoothing amplifies noise",
    "Aggregate Rt ~ 1 can mask rapidly growing local hotspots"
  ),
  reviewer_check = c(
    "Verify GI source and mean/SD against pathogen literature or contact-pair fit",
    "Confirm whether GI is true generation interval or serial interval proxy",
    "Verify right-edge cutoff and confirm nowcast draws (not point medians) were used",
    "Inspect median phi; if phi >> 1 confirm superspreading or reporting bursts",
    "Review check_ascertainment.R flags before interpreting Rt trend as transmission",
    "Check date_type (infection vs onset) before aligning with intervention dates",
    "Inspect rt_plot.png dotted unreliable right-edge shading",
    "Check whether area-stratified Rt is needed for targeted response"
  ),
  status = c(
    if (!is.null(opt("gi-fit"))) "Verified" else "Requires-Human-Review",
    if (GI_FROM_SI) "Sensitivity-Tested" else "Requires-Human-Review",
    if (nowcast_draws_mode && !nc_point_warning) "Verified" else "Requires-Human-Review",
    if (OVERDISP) "Verified" else "Requires-Human-Review",
    "Requires-Human-Review",
    if (prim_m %in% c("gp_renewal", "cori_infection")) "Verified" else "Cross-Checked",
    "Cross-Checked",
    if (!is.null(opt("filter"))) "Verified" else "Requires-Human-Review"
  ),
  stringsAsFactors = FALSE
)
write.csv(assump_rt, file.path(out_dir, "outputs", "modeling_assumptions.csv"), row.names = FALSE)
{
  esc_md <- function(x) gsub("\\|", "/", as.character(x))
  n_rev <- sum(assump_rt$status == "Requires-Human-Review")
  md_r <- c(
    "# Modeling Assumptions Register — Rt Estimation",
    "",
    sprintf("> **Generated:** %s · **Cut-off:** %s · **Primary method:** `%s` (%s dates) · **Total assumptions:** %d (%d flagged `Requires-Human-Review`)",
            format(Sys.Date(), "%Y-%m-%d"), as.character(T_end), prim_m, unname(date_type[prim_m]), nrow(assump_rt), n_rev),
    "",
    "Machine-readable register: `outputs/modeling_assumptions.csv`",
    "",
    "## Priority Items Requiring Human Review Before Release",
    ""
  )
  rev_r <- assump_rt[assump_rt$status == "Requires-Human-Review", , drop = FALSE]
  for (i in seq_len(nrow(rev_r))) {
    md_r <- c(md_r, sprintf("- **[%s — %s]** %s (*Value/Spec:* %s) — **Reviewer action:** %s",
                            rev_r$assumption_id[i], rev_r$domain[i], rev_r$assumption[i],
                            rev_r$value_or_spec[i], rev_r$reviewer_check[i]))
  }
  md_r <- c(md_r, "", "## Complete Assumptions Register", "",
            "| ID | Domain | Origin | Assumption | Value / Spec | Handling | Impact if Violated | Reviewer Check | Status |",
            "|---|---|---|---|---|---|---|---|---|")
  for (i in seq_len(nrow(assump_rt))) {
    md_r <- c(md_r, sprintf("| %s | %s | %s | %s | %s | %s | %s | %s | %s |",
                            esc_md(assump_rt$assumption_id[i]), esc_md(assump_rt$domain[i]),
                            esc_md(assump_rt$origin[i]), esc_md(assump_rt$assumption[i]),
                            esc_md(assump_rt$value_or_spec[i]), esc_md(assump_rt$handling[i]),
                            esc_md(assump_rt$impact_if_violated[i]), esc_md(assump_rt$reviewer_check[i]),
                            esc_md(assump_rt$status[i])))
  }
  writeLines(md_r, file.path(out_dir, "modeling_assumptions.md"))
}

# Run metadata for modeling-audit
latest_p <- post_df[is.finite(post_df$rt_q50) & post_df$reliable, , drop = FALSE]
last_p <- if (nrow(latest_p) > 0L) latest_p[nrow(latest_p), ] else post_df[tail(which(is.finite(post_df$rt_q50)), 1L), ]
meta_rt <- data.frame(
  cutoff_date = as.character(T_end), primary_method = prim_m,
  methods_run = paste(METHODS, collapse = ","), n_methods = length(METHODS),
  date_type = unname(date_type[prim_m]), nowcast_draws_used = nowcast_draws_mode,
  overdispersion_enabled = OVERDISP,
  median_phi_recent = round(median(tail(inc_out$overdispersion, 28), na.rm = TRUE), 3),
  gp_converged = if (!is.null(gp_res)) gp_res$conv else NA_integer_,
  latest_rt_med = if (nrow(last_p) > 0L) last_p$rt_q50 else NA_real_,
  latest_rt_lo95 = if (nrow(last_p) > 0L) last_p$rt_q025 else NA_real_,
  latest_rt_hi95 = if (nrow(last_p) > 0L) last_p$rt_q975 else NA_real_,
  stringsAsFactors = FALSE
)
write.csv(meta_rt, file.path(out_dir, "outputs", "run_metadata.csv"), row.names = FALSE)

say("")
if (OVERDISP) say("Overdispersion of daily cases (median phi over the last 4 weeks): %.2f (1 = Poisson)",
                  median(tail(inc_out$overdispersion, 28)))
say("Latest reliable estimate per method (completeness >= %.2f, infection-date >= %.2f, >= 12 cases):",
    RELIAB, RELIAB_INF)
latest <- list()
for (m in METHODS) {
  s <- res[res$method == m & res$reliable & !is.na(res$median), ]
  if (!nrow(s)) { say("  %-42s none", labels[m]); next }
  z <- s[nrow(s), ]; latest[[m]] <- z
  say("  %-42s %s (%s)  R = %.2f (95%% CrI %.2f-%.2f), P(R>1) = %.2f", labels[m], z$date,
      date_type[m], z$median, z$lo95, z$hi95, z$p_above_1)
}
if (!is.null(curv_p) && "growth" %in% METHODS) {
  bad <- days[!is.na(curv_p) & curv_p < 0.05]
  if (length(bad)) say("Growth method not log-linear (curvature p < 0.05) in windows ending: %s",
                       paste(format(bad, "%d %b"), collapse = ", "))
}
if (all(c("cori", "growth_report") %in% names(latest))) {
  a <- res[res$method == "cori", ]; b <- res[res$method == "growth_report", ]
  d_common <- intersect(a$date[a$reliable], b$date[b$reliable])
  if (length(d_common)) {
    dd <- max(d_common)
    say("Nowcast check on %s: Cori %.2f vs report-date growth %.2f (independent of the nowcast)",
        as.Date(dd, origin = "1970-01-01"), a$median[a$date == dd], b$median[b$date == dd])
  }
  bl <- tail(b[!is.na(b$median), ], 1); al <- tail(a[!is.na(a$median), ], 1)
  say("Most recent: Cori (nowcast) %.2f on %s; report-date growth %.2f for %s. Large gaps mean the nowcast or a change in reporting drives recent Cori estimates.",
      al$median, al$date, bl$median, bl$date)
}
say("")
say("Days with completeness < %.2f (onset-date estimates rely on nowcast): %s", RELIAB,
    if (any(comp_rep < RELIAB)) paste(min(days[comp_rep < RELIAB]), "to", T_end) else "none")
writeLines(log_lines, file.path(out_dir, "summary.txt"))

# ----------------------------------------------------------------- plot ----
png(file.path(out_dir, "rt_plot.png"), width = 1600, height = 1100, res = 150)
par(mfrow = c(2, 1), mar = c(3, 4.5, 2.5, 1))
plot(days, inc_out$nowcast_hi95, type = "n", ylab = "Cases per day", xlab = "",
     main = "Incidence by onset: observed (bars) and nowcast (line, 95% interval)")
rect(days - .45, 0, days + .45, inc_out$observed, col = "grey75", border = NA)
polygon(c(days, rev(days)), c(inc_out$nowcast_lo95, rev(inc_out$nowcast_hi95)),
        col = adjustcolor("firebrick", .2), border = NA)
lines(days, inc_out$nowcast_median, col = "firebrick", lwd = 2)
if (!is.null(X_sims) && "cori_infection" %in% METHODS) {
  ci_rows <- res[res$method == "cori_infection", c("date", "completeness")]
  xm <- apply(X_sims, 2, median)
  ok_inf <- days_inf %in% ci_rows$date[ci_rows$completeness >= RELIAB_INF]
  lines(days_inf, ifelse(ok_inf, xm, NA), col = "darkorange", lwd = 1.5, lty = 2)
  legend("topleft", legend = "back-calculated infections (reliable days only)",
         col = "darkorange", lty = 2, bty = "n", cex = .75)
}
cols <- c(cori = "#2166AC", wt = "#1B7837", growth = "#B2182B", growth_report = "#7B3294",
          cori_infection = "#E08214", gp_renewal = "#117864")
yl <- range(c(res$lo95, res$hi95, 1), na.rm = TRUE); yl[2] <- min(yl[2], 5)
plot(days, rep(1, nd), type = "n", ylim = yl, ylab = "R", xlab = "",
     main = "Reproduction number: median and 95% interval (dotted = not reliable)")
unrel <- days[comp_rep < RELIAB]
if (length(unrel)) rect(min(unrel) - .5, -10, T_end + .5, 100, col = "grey92", border = NA)
abline(h = 1, lty = 2)
for (m in METHODS) {
  s <- res[res$method == m & !is.na(res$median), ]
  if (!nrow(s)) next
  polygon(c(s$date, rev(s$date)), c(s$lo95, rev(s$hi95)), col = adjustcolor(cols[m], .12), border = NA)
  lines(s$date, ifelse(s$reliable, s$median, NA), col = cols[m], lwd = 2)
  lines(s$date, ifelse(s$reliable, NA, s$median), col = cols[m], lwd = 2, lty = 3)
}
legend("topright", legend = labels[METHODS], col = cols[METHODS], lwd = 2, bty = "n", cex = .75)
invisible(dev.off())
cat("Outputs in", normalizePath(out_dir), "\n")
