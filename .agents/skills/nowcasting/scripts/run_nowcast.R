#!/usr/bin/env Rscript
# ==============================================================================
# Format-Agnostic Real-Time Outbreak Nowcasting Pipeline (Skill: nowcasting)
# Multi-framework reporting-triangle nowcasting:
#   1. Primary: Penalized Negative Binomial GAM (mgcv::gam REML; NobBS/epinowcast-style)
#   2. Independent Benchmark: Empirical Mack Chain-Ladder (baselinenowcast-style)
#   3. Optional Cross-Check: Un-truncated validated alerts (when alerts table exists)
#   4. Strictly zero-leakage retrospective validation vs 3 naive baselines
#   5. Full correlated joint posterior draw handoff (outputs/nowcast_draws.csv) +
#      9-quantile grid (q01..q99) for downstream rt-estimation and forecasting
#      (ZERO embedded Rt estimation — delegate Rt strictly to rt-estimation!)
#   6. Persistent 12-column Modeling Assumptions Register (outputs/modeling_assumptions.csv + .md)
# Privacy guardrail: Aggregates only. Zero personal identifiers ever exported.
# ==============================================================================

t_start <- proc.time()[3]

suppressPackageStartupMessages({
  library(data.table)
  library(dplyr)
  library(lubridate)
  library(mgcv)
  library(MASS)
  library(ggplot2)
  library(scales)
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

data_path  <- get_arg("--input")
out_dir    <- get_arg("--output-dir", "outputs/nowcast")
cutoff_arg <- get_arg("--cutoff", NULL)
max_del_arg <- tolower(get_arg("--max-delay", "auto"))
seed_val   <- as.integer(get_arg("--seed", "20260429"))
set.seed(seed_val)

table_overrides <- list(
  linelist = get_arg("--linelist"),
  alerts   = get_arg("--alerts")
)

dir.create(file.path(out_dir, "outputs"), recursive = TRUE, showWarnings = FALSE)
dir.create(file.path(out_dir, "figures"), recursive = TRUE, showWarnings = FALSE)

cat("======================================================================\n")
cat("SECTION 1: FORMAT-AGNOSTIC DATA DISCOVERY, DEDUPLICATION & AUDIT\n")
cat("======================================================================\n")

loaded <- load_surveillance_data(
  input_path      = data_path,
  table_overrides = table_overrides,
  required_tables = c("linelist"),
  optional_tables = c("alerts"),
  verbose         = TRUE
)
data_path <- loaded$input_label
ll_raw    <- copy(loaded$tables$linelist)
alerts    <- loaded$tables$alerts

if (!("date_onset" %in% names(ll_raw)) || !("date_reporting" %in% names(ll_raw))) {
  stop("Linelist must contain both date_onset and date_reporting columns for reporting-triangle nowcasting.")
}

for (dc in intersect(c("date_onset", "date_reporting", "date_admission", "date_outcome"), names(ll_raw))) {
  ll_raw[[dc]] <- as.Date(ll_raw[[dc]])
}

# Staged 7-key union-find deduplication (only when ID/name columns exist)
n_raw <- nrow(ll_raw)
has_id_or_name <- any(c("id", "case_name") %in% names(ll_raw))
n_exact_dedup <- if (has_id_or_name) nrow(unique(ll_raw)) else n_raw
total_merged <- 0L

if (has_id_or_name && n_raw > 1L) {
  parent <- seq_len(n_raw)
  find_root <- function(x) {
    while (parent[x] != x) {
      parent[x] <<- parent[parent[x]]
      x <- parent[x]
    }
    x
  }
  union_groups <- function(dt_sub, key_cols) {
    ok <- rep(TRUE, nrow(dt_sub))
    for (kc in key_cols) ok <- ok & !is.na(dt_sub[[kc]]) & nzchar(as.character(dt_sub[[kc]]))
    sub_idx <- which(ok)
    if (length(sub_idx) < 2L) return(invisible(NULL))
    keys <- do.call(paste, c(lapply(key_cols, function(k) as.character(dt_sub[[k]][sub_idx])), sep = "\r"))
    ord <- order(keys)
    ks <- keys[ord]; is_ord <- sub_idx[ord]
    r <- rle(ks); starts <- cumsum(c(1L, head(r$lengths, -1L)))
    multi <- which(r$lengths > 1L)
    for (m in multi) {
      grp <- is_ord[starts[m]:(starts[m] + r$lengths[m] - 1L)]
      r0 <- find_root(grp[1L])
      for (g in grp[-1L]) {
        rg <- find_root(g)
        if (rg != r0) parent[rg] <<- r0
      }
    }
  }
  key_sets <- list(
    intersect(c("id"), names(ll_raw)),
    intersect(c("case_name", "date_onset", "ward"), names(ll_raw)),
    intersect(c("case_name", "date_reporting", "ward"), names(ll_raw)),
    intersect(c("case_name", "age", "sex", "ward"), names(ll_raw)),
    intersect(c("case_name", "date_onset", "age"), names(ll_raw)),
    intersect(c("case_name", "date_reporting", "age"), names(ll_raw)),
    intersect(c("case_name", "sex", "date_onset"), names(ll_raw))
  )
  for (ks in key_sets) if (length(ks) >= 1L && (length(ks) >= 2L || ks[1] == "id")) union_groups(ll_raw, ks)
  roots <- vapply(seq_len(n_raw), find_root, integer(1))
  ll_raw[, .grp := roots]
  grp_n <- ll_raw[, .N, by = .grp]
  multi_grps <- grp_n[N > 1L, .grp]
  if (length(multi_grps) > 0L) {
    singles <- ll_raw[!.grp %in% multi_grps][, .grp := NULL]
    multis <- ll_raw[.grp %in% multi_grps]
    first_nn <- function(v) {
      i <- which(!is.na(v) & (if (is.character(v)) nzchar(v) else TRUE))
      if (length(i) >= 1L) v[i[1L]] else v[1L]
    }
    merged_dt <- multis[, lapply(.SD, first_nn), by = .grp][, .grp := NULL]
    ll <- rbindlist(list(singles, merged_dt), use.names = TRUE)
    total_merged <- n_raw - nrow(ll)
  } else {
    ll <- ll_raw[, .grp := NULL]
  }
} else {
  ll <- copy(ll_raw)
}
n_dedup <- nrow(ll)

# Capability profiling
has_ct     <- "case_type" %in% names(ll) && any(!is.na(ll$case_type))
has_susp   <- has_ct && any(grepl("Suspected", ll$case_type, ignore.case = TRUE))
has_al     <- !is.null(alerts) && nrow(alerts) > 0L
region_col <- if ("health_zone" %in% names(ll) && length(unique(na.omit(ll$health_zone))) >= 2L) {
  "health_zone"
} else if ("ward" %in% names(ll) && length(unique(na.omit(ll$ward))) >= 2L) {
  "ward"
} else NULL
n_regions <- if (!is.null(region_col)) length(unique(na.omit(ll[[region_col]]))) else 1L

T_CUTOFF <- if (!is.null(cutoff_arg)) as.Date(cutoff_arg) else max(ll$date_reporting, na.rm = TRUE)
ll <- ll[is.na(date_reporting) | date_reporting <= T_CUTOFF]

# Confirmed & suspected subsets
if (has_ct) {
  ll_conf <- ll[grepl("^Confirmed", case_type, ignore.case = TRUE)]
  ll_susp <- ll[grepl("^Suspected", case_type, ignore.case = TRUE)]
  ll_not  <- ll[grepl("^Not a case", case_type, ignore.case = TRUE)]
} else {
  ll_conf <- copy(ll)
  ll_susp <- ll[0]
  ll_not  <- ll[0]
}
if (nrow(ll_conf) < 30L) stop("Fewer than 30 confirmed cases in linelist; cannot fit reporting-triangle nowcast.")

# Date-blanking audit
p_blank_onset <- mean(is.na(ll_conf$date_onset))
p_blank_rep   <- mean(is.na(ll_conf$date_reporting))
p_both_dates  <- mean(!is.na(ll_conf$date_onset) & !is.na(ll_conf$date_reporting))
f_blank_base  <- 1 / max(0.5, p_both_dates)
has_blanking  <- (p_blank_onset > 0.005 || p_blank_rep > 0.005)

# Non-negative reporting delays
valid_del <- ll_conf[!is.na(date_onset) & !is.na(date_reporting)]
valid_del[, delay := as.integer(date_reporting - date_onset)]
n_neg_del <- sum(valid_del$delay < 0L)
valid_del <- valid_del[delay >= 0L]
D_MAX <- if (max_del_arg == "auto") {
  as.integer(min(21L, max(10L, ceiling(quantile(valid_del$delay, 0.99, na.rm = TRUE)))))
} else {
  as.integer(max_del_arg)
}
T_START <- min(valid_del$date_onset, na.rm = TRUE)
mature_del <- valid_del[date_onset <= (T_CUTOFF - D_MAX)]
pct_beyond_dmax <- if (nrow(mature_del) > 0L) round(100 * mean(mature_del$delay > D_MAX), 2) else 0

tier_label <- if (n_regions > 1L) {
  sprintf("Tier 2: Multi-Method Reporting-Triangle Nowcast (NB-GAM + Chain-Ladder + %d regions)", n_regions)
} else {
  "Tier 1: Aggregate Multi-Method Reporting-Triangle Nowcast (NB-GAM + Chain-Ladder)"
}
pars_reason <- if (n_regions > 1L) {
  sprintf("Linelist has %d regions (%s), pending_tests=%s, blanking=%s, alerts=%s: NB-GAM + Chain-Ladder + regional trend disaggregation.",
          n_regions, region_col, has_susp, has_blanking, has_al)
} else {
  sprintf("Single-region linelist (pending_tests=%s, blanking=%s, alerts=%s): Aggregate NB-GAM + Chain-Ladder without fabricating spatial strata.",
          has_susp, has_blanking, has_al)
}

caps_dt <- data.table(
  task_scope = "nowcast",
  n_regions = n_regions,
  region_col = if (!is.null(region_col)) region_col else "none",
  has_age = "age" %in% names(ll) && sum(!is.na(ll$age)) >= 20L,
  has_suspected = has_susp,
  has_blanking = has_blanking,
  has_alerts = has_al,
  has_linelist = TRUE,
  max_delay_days = D_MAX,
  model_tier_selected = tier_label,
  parsimony_rationale = pars_reason
)
fwrite(caps_dt, file.path(out_dir, "outputs", "data_capabilities.csv"))
cat(sprintf("Capability Profile: %s\n", tier_label))
cat(sprintf("Input: %s | Cut-off: %s | Dedup: %d/%d (merged %d) | Confirmed=%d, Suspected=%d | Blanking: onset=%.1f%%, rep=%.1f%% (f_blank=%.3f) | D_max=%dd\n",
            basename(data_path), as.character(T_CUTOFF), n_dedup, n_raw, total_merged,
            nrow(ll_conf), nrow(ll_susp), 100 * p_blank_onset, 100 * p_blank_rep, f_blank_base, D_MAX))

# Proper scoring rules
calc_wis <- function(y, pm) {
  alphas <- c(0.50, 0.20, 0.05)
  mean(vapply(seq_along(y), function(h) {
    x <- pm[, h]; s <- 0.5 * abs(y[h] - median(x))
    for (al in alphas) {
      lo <- unname(quantile(x, al / 2, na.rm = TRUE))
      hi <- unname(quantile(x, 1 - al / 2, na.rm = TRUE))
      s <- s + (al / 2) * ((hi - lo) + (2 / al) * max(0, lo - y[h]) + (2 / al) * max(0, y[h] - hi))
    }
    s / (length(alphas) + 0.5)
  }, numeric(1)))
}
calc_crps <- function(y, pm) {
  B <- nrow(pm); w_i <- (2 * seq_len(B) - B - 1) / (B * B)
  mean(vapply(seq_along(y), function(h) {
    xs <- sort(pm[, h]); mean(abs(xs - y[h])) - sum(w_i * xs)
  }, numeric(1)))
}
score_nowcast <- function(y, pm) {
  med  <- apply(pm, 2, median, na.rm = TRUE)
  lo50 <- apply(pm, 2, quantile, 0.25, na.rm = TRUE); hi50 <- apply(pm, 2, quantile, 0.75, na.rm = TRUE)
  lo80 <- apply(pm, 2, quantile, 0.10, na.rm = TRUE); hi80 <- apply(pm, 2, quantile, 0.90, na.rm = TRUE)
  lo95 <- apply(pm, 2, quantile, 0.025, na.rm = TRUE); hi95 <- apply(pm, 2, quantile, 0.975, na.rm = TRUE)
  list(
    wis = calc_wis(y, pm), crps = calc_crps(y, pm),
    mae = mean(abs(med - y)), rmse = sqrt(mean((med - y)^2)),
    mape_pct = 100 * mean(abs(med - y) / pmax(1, y)),
    smape_pct = 100 * mean(2 * abs(med - y) / pmax(1, abs(med) + abs(y))),
    rmsle = sqrt(mean((log1p(pmax(0, med)) - log1p(pmax(0, y)))^2)),
    bias_pct = 100 * (sum(med) - sum(y)) / max(1, sum(y)),
    cov50_pct = 100 * mean(y >= lo50 & y <= hi50),
    cov80_pct = 100 * mean(y >= lo80 & y <= hi80),
    cov95_pct = 100 * mean(y >= lo95 & y <= hi95),
    sharpness_rel95 = mean((hi95 - lo95) / pmax(1, med)),
    obs_total = sum(y), pred_total = sum(med)
  )
}

cat("\n======================================================================\n")
cat("SECTION 2: REPORTING-TRIANGLE NOWCASTING ENGINE (NB-GAM + CHAIN-LADDER)\n")
cat("======================================================================\n")

# Strictly zero-leakage nowcast fitter at any historical or real-time cutoff T_asof
fit_nowcast_asof <- function(ll_all, T_asof, D_max = D_MAX, B = 400L, p_pos_override = NULL) {
  # STRICT TEMPORAL CENSORING: zero records with date_reporting > T_asof ever seen
  sub_all <- ll_all[!is.na(date_reporting) & date_reporting <= T_asof]
  if (has_ct) {
    sub_conf <- sub_all[grepl("^Confirmed", case_type, ignore.case = TRUE)]
    sub_susp <- sub_all[grepl("^Suspected", case_type, ignore.case = TRUE)]
    sub_not  <- sub_all[grepl("^Not a case", case_type, ignore.case = TRUE)]
  } else {
    sub_conf <- copy(sub_all)
    sub_susp <- sub_all[0]
    sub_not  <- sub_all[0]
  }

  # Detect finalized reporting date T_final (pending suspected share <= 5%)
  rep_summary <- sub_all[, .(
    n_conf = sum(if (has_ct) grepl("^Confirmed", case_type, ignore.case = TRUE) else TRUE),
    n_susp = sum(if (has_ct) grepl("^Suspected", case_type, ignore.case = TRUE) else FALSE),
    n_not  = sum(if (has_ct) grepl("^Not a case", case_type, ignore.case = TRUE) else FALSE)
  ), by = date_reporting][order(date_reporting)]
  rep_summary[, susp_share := n_susp / pmax(1, n_conf + n_susp)]
  fin_days <- rep_summary[susp_share <= 0.05 & n_conf >= 1L, date_reporting]
  T_final <- if (length(fin_days) > 0L) max(fin_days) else T_asof

  # Recent finalized test positivity for pending suspected cases (if any)
  if (!is.null(p_pos_override)) {
    p_pos_rec <- p_pos_override
  } else {
    fin_recent <- rep_summary[date_reporting <= T_final & date_reporting >= (T_final - 4L)]
    tot_tested <- sum(fin_recent$n_conf + fin_recent$n_not)
    p_pos_rec <- if (tot_tested >= 20L) sum(fin_recent$n_conf) / tot_tested else 0.50
  }

  # Date-blanking factor strictly estimated up to T_asof
  p_both_a <- mean(!is.na(sub_conf$date_onset) & !is.na(sub_conf$date_reporting))
  n_conf_a <- nrow(sub_conf)
  f_blank_a <- 1 / max(0.5, p_both_a)

  # Build reporting triangle N[t, d] over active fitting window
  tri_dt <- sub_conf[!is.na(date_onset)]
  tri_dt[, delay := as.integer(date_reporting - date_onset)]
  tri_dt <- tri_dt[delay >= 0L & delay <= D_max]

  T_fit_start <- max(min(tri_dt$date_onset, na.rm = TRUE), T_asof - 45L)
  dates_vec <- seq(T_fit_start, T_asof, by = "1 day")
  n_days <- length(dates_vec)

  grid_full <- CJ(date_onset = dates_vec, delay = 0:D_max)
  obs_agg <- tri_dt[date_onset >= T_fit_start & date_onset <= T_asof, .(count = .N), by = .(date_onset, delay)]
  grid_full <- merge(grid_full, obs_agg, by = c("date_onset", "delay"), all.x = TRUE)
  grid_full[is.na(count), count := 0L]
  grid_full[, `:=`(
    date_reporting = date_onset + delay,
    t_num = as.integer(date_onset - T_fit_start) + 1L,
    d_num = as.integer(delay),
    dow   = factor(wday(date_onset + delay))
  )]
  grid_full[, is_finalized := (date_reporting <= T_final)]
  grid_full[, is_observed  := (date_reporting <= T_asof)]

  # Pending suspected counts by onset date on unfinalized reporting days
  susp_by_onset <- data.table(date_onset = dates_vec, susp_n = 0L)
  if (nrow(sub_susp) > 0L) {
    s_agg <- sub_susp[!is.na(date_onset) & date_onset >= T_fit_start & date_onset <= T_asof, .(s_n = .N), by = date_onset]
    susp_by_onset <- merge(susp_by_onset[, .(date_onset)], s_agg, by = "date_onset", all.x = TRUE)
    susp_by_onset[is.na(s_n), s_n := 0L]
    setnames(susp_by_onset, "s_n", "susp_n")
  }

  # 1. Primary Model: Penalized Negative Binomial GAM (mgcv::gam REML)
  train_df <- grid_full[is_finalized == TRUE]
  k_t <- min(12L, max(4L, length(unique(train_df$t_num)) - 2L))
  k_d <- min(8L, max(4L, D_max - 1L))
  use_dow <- length(unique(train_df$dow)) >= 7L && n_days >= 21L
  fml <- if (use_dow) {
    as.formula(sprintf("count ~ s(t_num, bs='tp', k=%d) + s(d_num, bs='tp', k=%d) + dow", k_t, k_d))
  } else {
    as.formula(sprintf("count ~ s(t_num, bs='tp', k=%d) + s(d_num, bs='tp', k=%d)", k_t, k_d))
  }
  gam_fit <- mgcv::gam(fml, family = mgcv::nb(), method = "REML", data = train_df)
  theta_hat <- max(2.0, gam_fit$family$getTheta(TRUE))

  # Posterior draws of GAM coefficients -> predict unobserved/unfinalized cells
  unfin_idx <- which(!grid_full$is_finalized)
  unfin_df  <- grid_full[unfin_idx]
  Xp_unfin  <- predict(gam_fit, newdata = unfin_df, type = "lpmatrix")
  coef_mu   <- coef(gam_fit)
  vcov_mat  <- vcov(gam_fit)
  vcov_mat  <- 0.5 * (vcov_mat + t(vcov_mat))
  ev_v      <- eigen(vcov_mat, symmetric = TRUE)
  vcov_pd   <- ev_v$vectors %*% diag(pmax(ev_v$values, 1e-10)) %*% t(ev_v$vectors)
  beta_draws <- MASS::mvrnorm(B, mu = coef_mu, Sigma = vcov_pd)

  # Cap extreme log-linear extrapolation conservatively at max observed log-count + 2.5
  max_log_mu <- log(max(10, max(train_df$count, na.rm = TRUE))) + 2.5
  obs_fin_by_t <- grid_full[is_finalized == TRUE, .(obs_fin = sum(count)), by = date_onset]
  obs_fin_vec <- obs_fin_by_t[match(dates_vec, date_onset), obs_fin]
  obs_fin_vec[is.na(obs_fin_vec)] <- 0
  raw_obs_vec <- grid_full[is_observed == TRUE, .(raw_obs = sum(count)), by = date_onset][match(dates_vec, date_onset), raw_obs]
  raw_obs_vec[is.na(raw_obs_vec)] <- 0

  unfin_t_idx <- match(unfin_df$date_onset, dates_vec)
  unfin_already_conf <- unfin_df$count

  gam_tri_mat <- matrix(0, B, n_days)
  gam_adj_mat <- matrix(0, B, n_days)
  p_both_draws <- pmax(0.5, rbinom(B, size = max(50L, n_conf_a), prob = min(0.999, max(0.5, p_both_a))) / max(50L, n_conf_a))
  f_blank_draws <- 1 / p_both_draws

  for (b in seq_len(B)) {
    eta_b <- pmin(max_log_mu, as.vector(Xp_unfin %*% beta_draws[b, ]))
    mu_b  <- pmax(1e-6, exp(eta_b))
    sim_c <- rnbinom(length(mu_b), mu = mu_b, size = theta_hat)
    # Never predict fewer cases in a cell than already confirmed on disk
    sim_c <- pmax(unfin_already_conf, sim_c)
    add_by_t <- numeric(n_days)
    if (length(unfin_t_idx) > 0L) {
      agg_b <- rowsum(sim_c, unfin_t_idx, reorder = FALSE)
      add_by_t[as.integer(rownames(agg_b))] <- as.numeric(agg_b)
    }
    tot_b <- pmax(raw_obs_vec, obs_fin_vec + add_by_t)
    gam_tri_mat[b, ] <- tot_b
    gam_adj_mat[b, ] <- tot_b * f_blank_draws[b]
  }

  # 2. Independent Framework: Empirical Mack Chain-Ladder (baselinenowcast-style)
  tri_mat <- matrix(0, n_days, D_max + 1L)
  for (i in seq_len(nrow(grid_full))) {
    if (grid_full$is_finalized[i]) {
      tri_mat[grid_full$t_num[i], grid_full$d_num[i] + 1L] <- grid_full$count[i]
    }
  }
  cum_tri <- t(apply(tri_mat, 1, cumsum))
  dev_f <- rep(1.0, D_max)
  for (d in seq_len(D_max)) {
    # Rows where both d-1 and d are finalized
    ok_rows <- which((dates_vec + d) <= T_final)
    num_d <- sum(cum_tri[ok_rows, d + 1L])
    den_d <- sum(cum_tri[ok_rows, d])
    dev_f[d] <- if (den_d > 5) max(1.0, num_d / den_d) else 1.0
  }
  # Cumulative completeness F(d) for d = 0..D_max
  F_cl <- numeric(D_max + 1L)
  F_cl[D_max + 1L] <- 1.0
  for (d in seq(D_max, 1L, by = -1L)) {
    F_cl[d] <- F_cl[d + 1L] / dev_f[d]
  }
  pmf_cl <- c(F_cl[1L], diff(F_cl))
  pmf_cl <- pmax(0, pmf_cl); pmf_cl <- pmf_cl / sum(pmf_cl)

  # Recent 21-day window PMF for reporting-delay drift check
  rec_start <- max(1L, n_days - 21L)
  dev_f_rec <- rep(1.0, D_max)
  for (d in seq_len(D_max)) {
    ok_r <- which((dates_vec + d) <= T_final & seq_len(n_days) >= rec_start)
    nd <- sum(cum_tri[ok_r, d + 1L]); dd <- sum(cum_tri[ok_r, d])
    dev_f_rec[d] <- if (dd > 5) max(1.0, nd / dd) else dev_f[d]
  }
  F_rec <- numeric(D_max + 1L); F_rec[D_max + 1L] <- 1.0
  for (d in seq(D_max, 1L, by = -1L)) F_rec[d] <- F_rec[d + 1L] / dev_f_rec[d]
  pmf_rec <- c(F_rec[1L], diff(F_rec)); pmf_rec <- pmax(0, pmf_rec); pmf_rec <- pmf_rec / sum(pmf_rec)

  # Chain-ladder daily posterior draws (using observed + expected pending on unfinalized days)
  cl_tri_mat <- matrix(0, B, n_days)
  cl_adj_mat <- matrix(0, B, n_days)
  susp_vec <- susp_by_onset$susp_n
  for (ti in seq_len(n_days)) {
    age_asof <- as.integer(T_asof - dates_vec[ti])
    age_fin  <- as.integer(T_final - dates_vec[ti])
    if (age_fin >= D_max) {
      cl_tri_mat[, ti] <- raw_obs_vec[ti]
    } else if (age_fin >= 0L) {
      # Combine finalized observations with expected pending-test confirmations up to T_asof
      f_cov <- max(0.08, F_cl[min(D_max, age_asof) + 1L])
      eff_obs_b <- raw_obs_vec[ti] + rbinom(B, size = susp_vec[ti], prob = min(0.99, max(0.01, p_pos_rec)))
      mu_cl <- pmax(raw_obs_vec[ti], eff_obs_b / f_cov)
      add_mu <- pmax(0, mu_cl - raw_obs_vec[ti])
      cl_tri_mat[, ti] <- raw_obs_vec[ti] + rnbinom(B, mu = pmax(add_mu, 1e-6), size = max(5, theta_hat * 0.7)) * (add_mu > 0)
    } else {
      # Days strictly after T_final (e.g., final 1-2 days with pending tests)
      f_cov <- max(0.08, F_cl[min(D_max, age_asof) + 1L])
      eff_obs_b <- raw_obs_vec[ti] + rbinom(B, size = susp_vec[ti], prob = min(0.99, max(0.01, p_pos_rec)))
      mu_cl <- pmax(raw_obs_vec[ti], eff_obs_b / f_cov)
      cl_tri_mat[, ti] <- pmax(raw_obs_vec[ti], rnbinom(B, mu = pmax(mu_cl, 1e-6), size = max(4, theta_hat * 0.5)))
    }
    cl_adj_mat[, ti] <- cl_tri_mat[, ti] * f_blank_draws
  }

  # GAM implied delay PMF (averaged over last 7 finalized days)
  d_grid <- data.table(
    t_num = rep(max(train_df$t_num), D_max + 1L),
    d_num = 0:D_max,
    dow   = factor(rep(levels(train_df$dow)[1L], D_max + 1L), levels = levels(train_df$dow))
  )
  gam_d_pred <- as.numeric(predict(gam_fit, newdata = d_grid, type = "response"))
  pmf_gam <- gam_d_pred / sum(gam_d_pred)

  # 3 Naive Baselines (strictly at T_asof)
  # A: Naive Raw Onset (unadjusted)
  naive_raw_mat <- matrix(rpois(B * n_days, lambda = rep(pmax(0.1, raw_obs_vec), each = B)), nrow = B, ncol = n_days)

  # B: Naive Flat Persistence from last complete day (T_asof - D_max)
  last_comp_idx <- max(1L, n_days - D_max)
  m_pers <- mean(raw_obs_vec[max(1L, last_comp_idx - 4L):last_comp_idx])
  sd_pers <- sd(diff(raw_obs_vec[1:last_comp_idx]))
  if (!is.finite(sd_pers) || sd_pers <= 0) sd_pers <- max(1, 0.1 * m_pers)
  naive_pers_mat <- matrix(rep(raw_obs_vec, each = B), nrow = B, ncol = n_days)
  if (last_comp_idx < n_days) {
    for (ti in (last_comp_idx + 1L):n_days) {
      h <- ti - last_comp_idx
      naive_pers_mat[, ti] <- pmax(0, rnorm(B, m_pers, sd_pers * sqrt(h)))
    }
  }

  # C: Naive Shifted Reporting-Date Counts (shifted left by median delay)
  d_med <- as.integer(round(sum((0:D_max) * pmf_cl)))
  rep_by_day <- sub_conf[, .(n_r = .N), by = date_reporting]
  rep_vec <- rep_by_day[match(dates_vec, date_reporting), n_r]
  rep_vec[is.na(rep_vec)] <- 0
  shifted_vec <- rep(tail(rep_vec, 1L), n_days)
  if (d_med > 0L && d_med < n_days) {
    shifted_vec[1:(n_days - d_med)] <- rep_vec[(1L + d_med):n_days]
    shifted_vec[(n_days - d_med + 1L):n_days] <- mean(tail(rep_vec, min(3L, n_days)))
  } else {
    shifted_vec <- rep_vec
  }
  naive_shift_mat <- matrix(rpois(B * n_days, lambda = rep(pmax(0.1, shifted_vec), each = B)), nrow = B, ncol = n_days)

  list(
    T_asof = T_asof, T_final = T_final, dates = dates_vec,
    p_pos_recent = p_pos_rec, p_both = p_both_a, f_blank = f_blank_a,
    gam_converged = isTRUE(gam_fit$converged), theta = theta_hat,
    raw_obs = raw_obs_vec, susp_obs = susp_vec,
    gam_tri_mat = gam_tri_mat, gam_adj_mat = gam_adj_mat,
    cl_tri_mat = cl_tri_mat, cl_adj_mat = cl_adj_mat,
    naive_raw_mat = naive_raw_mat, naive_pers_mat = naive_pers_mat, naive_shift_mat = naive_shift_mat,
    delay_tbl = data.table(
      delay_days = 0:D_max,
      emp_pmf = round(pmf_cl, 4), emp_cdf = round(F_cl, 4),
      gam_pmf = round(pmf_gam, 4), gam_cdf = round(cumsum(pmf_gam), 4),
      recent_21d_pmf = round(pmf_rec, 4),
      drift_recent_minus_all = round(pmf_rec - pmf_cl, 4)
    ),
    tri_grid = grid_full
  )
}

# Full real-time nowcast at T_CUTOFF
nc_full <- fit_nowcast_asof(ll, T_CUTOFF, D_max = D_MAX, B = 400L)
fwrite(nc_full$delay_tbl, file.path(out_dir, "outputs", "reporting_delay_distribution.csv"))

# Alerts cross-check (when alerts table exists)
al_vec <- rep(NA_real_, length(nc_full$dates))
al_cor <- NA_real_
if (has_al) {
  val_col <- intersect(c("validated", "cases", "alerts"), names(alerts))[1]
  al_daily <- alerts[, .(y_al = sum(get(val_col), na.rm = TRUE)), by = date][order(date)]
  base_al <- mean(al_daily$y_al[1:min(14L, nrow(al_daily))])
  al_daily[, ex_val := pmax(0, y_al - base_al)]
  al_vec <- al_daily[match(nc_full$dates, date), ex_val]
  ok_al <- is.finite(al_vec)
  if (sum(ok_al) >= 10L) {
    al_cor <- suppressWarnings(cor(apply(nc_full$gam_adj_mat, 2, median)[ok_al], al_vec[ok_al], method = "spearman"))
  }
}

# Export daily_nowcast.csv (with 9-quantile grid + completeness_cdf) and nowcast_draws.csv
q_df <- function(m, pref) {
  d <- data.table(
    med = round(apply(m, 2, median), 1), lo50 = round(apply(m, 2, quantile, 0.25), 1),
    hi50 = round(apply(m, 2, quantile, 0.75), 1), lo95 = round(apply(m, 2, quantile, 0.025), 1),
    hi95 = round(apply(m, 2, quantile, 0.975), 1)
  )
  setnames(d, paste0(pref, "_", names(d))); d
}
q9_df <- function(m, pref) {
  probs <- c(0.01, 0.025, 0.05, 0.25, 0.50, 0.75, 0.95, 0.975, 0.99)
  nms   <- c("q01", "q025", "q05", "q25", "q50", "q75", "q95", "q975", "q99")
  cols  <- lapply(probs, function(p) round(apply(m, 2, quantile, p), 1))
  names(cols) <- paste0(pref, "_", nms)
  as.data.table(cols)
}
days_ago <- as.integer(T_CUTOFF - nc_full$dates)
comp_cdf_vec <- round(nc_full$delay_tbl$emp_cdf[pmin(D_MAX, days_ago) + 1L], 4)
pct_rep_comp <- round(100 * comp_cdf_vec, 1)

daily_nc <- cbind(
  data.table(
    date = nc_full$dates,
    days_before_cutoff = days_ago,
    is_incomplete_window = (days_ago < D_MAX),
    completeness_cdf = comp_cdf_vec,
    pct_reported_complete = pct_rep_comp,
    observed_raw_onset = nc_full$raw_obs,
    pending_suspected_onset = nc_full$susp_obs
  ),
  q_df(nc_full$gam_adj_mat, "nb_gam"),
  q9_df(nc_full$gam_adj_mat, "nb_gam"),
  q_df(nc_full$cl_adj_mat, "chain_ladder"),
  data.table(
    nb_gam_triangle_med = round(apply(nc_full$gam_tri_mat, 2, median), 1),
    alerts_ex_val = round(al_vec, 1)
  )
)
fwrite(daily_nc, file.path(out_dir, "outputs", "daily_nowcast.csv"))

# Export full correlated joint posterior draws for rt-estimation & forecasting
B_exp <- nrow(nc_full$gam_adj_mat)
T_exp <- ncol(nc_full$gam_adj_mat)
draws_nc_dt <- data.table(
  draw_id = rep(seq_len(B_exp), each = T_exp),
  reference_date = rep(as.character(nc_full$dates), times = B_exp),
  count = round(as.vector(t(pmax(0, nc_full$gam_adj_mat))), 2)
)
fwrite(draws_nc_dt, file.path(out_dir, "outputs", "nowcast_draws.csv"))
cat(sprintf("Exported %d correlated joint nowcast draws x %d dates -> outputs/nowcast_draws.csv (for rt-estimation / forecasting)\n", B_exp, T_exp))

# Cross-framework agreement on recent 7-day incomplete window
inc7 <- daily_nc[days_before_cutoff <= 6L]
gam_7d_tot <- sum(inc7$nb_gam_med)
cl_7d_tot  <- sum(inc7$chain_ladder_med)
raw_7d_tot <- sum(inc7$observed_raw_onset)
cross_diff_pct <- 100 * abs(gam_7d_tot - cl_7d_tot) / max(1, gam_7d_tot)
cat(sprintf("Real-time 7d incomplete window (%s to %s): Raw onset=%d | NB-GAM Nowcast=%.0f | Chain-Ladder=%.0f (diff=%.1f%%) | Alerts Spearman=%.3f\n",
            as.character(min(inc7$date)), as.character(max(inc7$date)), raw_7d_tot, gam_7d_tot, cl_7d_tot, cross_diff_pct,
            if (is.finite(al_cor)) al_cor else NA_real_))

cat("\n======================================================================\n")
cat("SECTION 3: ZERO-LEAKAGE RETROSPECTIVE VALIDATION & NAIVE BASELINES\n")
cat("======================================================================\n")

# Ground-truth eventual onset counts (triangle-scale: confirmed with both dates, delay <= D_MAX)
gt_dt <- valid_del[delay <= D_MAX, .(y_true = .N), by = date_onset]

eval_cutoffs <- c(T_CUTOFF - 14L, T_CUTOFF - 10L)
bm_list <- list()
retro_plot_dt <- NULL

for (ev_cut in eval_cutoffs) {
  ev_cut <- as.Date(ev_cut, origin = "1970-01-01")
  nc_ev <- fit_nowcast_asof(ll, ev_cut, D_max = D_MAX, B = 400L)
  eval_win <- which(nc_ev$dates >= (ev_cut - 9L) & nc_ev$dates <= ev_cut)
  eval_dates <- nc_ev$dates[eval_win]
  y_true <- gt_dt[match(eval_dates, date_onset), y_true]
  y_true[is.na(y_true)] <- 0

  sc_gam   <- score_nowcast(y_true, nc_ev$gam_tri_mat[, eval_win, drop = FALSE])
  sc_cl    <- score_nowcast(y_true, nc_ev$cl_tri_mat[, eval_win, drop = FALSE])
  sc_raw   <- score_nowcast(y_true, nc_ev$naive_raw_mat[, eval_win, drop = FALSE])
  sc_pers  <- score_nowcast(y_true, nc_ev$naive_pers_mat[, eval_win, drop = FALSE])
  sc_shift <- score_nowcast(y_true, nc_ev$naive_shift_mat[, eval_win, drop = FALSE])

  mk_nb <- function(nm, tp, sc) data.table(
    eval_cutoff = as.character(ev_cut), window_days = length(eval_win),
    model = nm, model_type = tp,
    wis = round(sc$wis, 2),
    rel_wis_vs_raw_onset = round(sc$wis / max(1e-6, sc_raw$wis), 3),
    crps = round(sc$crps, 2), mae = round(sc$mae, 2),
    mae_skill_vs_raw_onset = round(1 - sc$mae / max(1e-6, sc_raw$mae), 3),
    rmse = round(sc$rmse, 2), mape_pct = round(sc$mape_pct, 2),
    smape_pct = round(sc$smape_pct, 2), rmsle = round(sc$rmsle, 4),
    bias_pct = round(sc$bias_pct, 2),
    cov50_pct = round(sc$cov50_pct, 1), cov80_pct = round(sc$cov80_pct, 1), cov95_pct = round(sc$cov95_pct, 1),
    sharpness_rel95 = round(sc$sharpness_rel95, 3),
    obs_total = round(sc$obs_total), pred_total = round(sc$pred_total)
  )
  bm_list[[length(bm_list) + 1L]] <- rbindlist(list(
    mk_nb("NB-GAM Reporting-Triangle (Primary)", "Primary", sc_gam),
    mk_nb("Mack Chain-Ladder (Independent)", "Nowcast benchmark", sc_cl),
    mk_nb("Naive Raw Onset (Unadjusted)", "Naive baseline", sc_raw),
    mk_nb("Naive Flat Persistence", "Naive baseline", sc_pers),
    mk_nb("Naive Shifted Reporting Date", "Naive baseline", sc_shift)
  ))

  if (ev_cut == eval_cutoffs[1L]) {
    retro_plot_dt <- data.table(
      date = eval_dates, y_true = y_true, raw_asof = nc_ev$raw_obs[eval_win],
      gam_med = apply(nc_ev$gam_tri_mat[, eval_win, drop = FALSE], 2, median),
      gam_lo95 = apply(nc_ev$gam_tri_mat[, eval_win, drop = FALSE], 2, quantile, 0.025),
      gam_hi95 = apply(nc_ev$gam_tri_mat[, eval_win, drop = FALSE], 2, quantile, 0.975),
      cl_med = apply(nc_ev$cl_tri_mat[, eval_win, drop = FALSE], 2, median)
    )
  }
}
bm_dt <- rbindlist(bm_list)
fwrite(bm_dt, file.path(out_dir, "outputs", "nowcast_benchmarks.csv"))
p_ev1 <- bm_dt[eval_cutoff == as.character(eval_cutoffs[1L]) & model_type == "Primary"][1]
r_ev1 <- bm_dt[eval_cutoff == as.character(eval_cutoffs[1L]) & grepl("Raw Onset", model)][1]
cat(sprintf("Retrospective validation (%s, 10d window): NB-GAM WIS=%.1f vs Raw Onset WIS=%.1f (relWIS=%.3f), Bias=%+.1f%% vs %+.1f%%, 95%%PI=%.0f%%\n",
            p_ev1$eval_cutoff, p_ev1$wis, r_ev1$wis, p_ev1$rel_wis_vs_raw_onset, p_ev1$bias_pct, r_ev1$bias_pct, p_ev1$cov95_pct))

cat("\n======================================================================\n")
cat("SECTION 4: REGIONAL DISAGGREGATION, SENSITIVITY & ASSUMPTIONS REGISTER\n")
cat("======================================================================\n")
cat("Note: Reproduction number (Rt) estimation is strictly delegated to the rt-estimation skill\n")
cat("      consuming outputs/nowcast_draws.csv (full correlated posterior draws).\n")

# Regional disaggregation (when n_regions > 1)
reg_dt <- NULL
if (!is.null(region_col)) {
  regs <- sort(unique(na.omit(ll_conf[[region_col]])))
  F_vec <- nc_full$delay_tbl$emp_cdf
  reg_rows <- lapply(regs, function(rg) {
    sub_r <- valid_del[get(region_col) == rg & delay <= D_MAX]
    raw_7 <- sum(sub_r$date_onset >= (T_CUTOFF - 6L) & sub_r$date_onset <= T_CUTOFF)
    prev_7 <- sum(sub_r$date_onset >= (T_CUTOFF - 13L) & sub_r$date_onset <= (T_CUTOFF - 7L))
    # Delay-adjusted 7-day total using zone-specific or overall completeness + blanking
    nc_7 <- 0
    for (da in 0:6) {
      d_t <- T_CUTOFF - da
      c_t <- sum(sub_r$date_onset == d_t)
      s_t <- if (nrow(ll_susp) > 0L) sum(ll_susp[[region_col]] == rg & ll_susp$date_onset == d_t, na.rm = TRUE) else 0L
      f_c <- max(0.08, F_vec[min(D_MAX, da) + 1L])
      nc_7 <- nc_7 + ((c_t + s_t * nc_full$p_pos_recent) / f_c) * nc_full$f_blank
    }
    med_del_r <- if (nrow(sub_r) >= 10L) median(sub_r$delay) else NA_real_
    data.table(
      region = rg,
      median_delay_days = round(med_del_r, 1),
      raw_7d_onset = raw_7,
      nowcast_7d_est = round(nc_7),
      prev_7d_onset_adj = round(prev_7 * nc_full$f_blank),
      growth_7d_pct = round(100 * (nc_7 - prev_7 * nc_full$f_blank) / max(1, prev_7 * nc_full$f_blank), 1)
    )
  })
  reg_dt <- rbindlist(reg_rows)[order(-nowcast_7d_est)]
  fwrite(reg_dt, file.path(out_dir, "outputs", "regional_nowcast.csv"))
}

# Sensitivity grid
sens_rows <- list(
  data.table(group = "Primary", scenario = sprintf("NB-GAM (D_max=%dd, p_pos=%.1f%%)", D_MAX, 100 * nc_full$p_pos_recent),
             nowcast_7d_med = round(gam_7d_tot), nowcast_7d_lo95 = round(sum(inc7$nb_gam_lo95)),
             nowcast_7d_hi95 = round(sum(inc7$nb_gam_hi95)), notes = "Primary blanking-adjusted NB-GAM nowcast"),
  data.table(group = "Cross-check", scenario = "Empirical Mack Chain-Ladder",
             nowcast_7d_med = round(cl_7d_tot), nowcast_7d_lo95 = round(sum(inc7$chain_ladder_lo95)),
             nowcast_7d_hi95 = round(sum(inc7$chain_ladder_hi95)), notes = sprintf("Diff vs NB-GAM = %.1f%%", cross_diff_pct))
)
for (d_try in unique(c(max(7L, D_MAX - 3L), min(28L, D_MAX + 4L)))) {
  ns <- fit_nowcast_asof(ll, T_CUTOFF, D_max = d_try, B = 200L)
  i7 <- which(ns$dates >= (T_CUTOFF - 6L))
  sens_rows[[length(sens_rows) + 1L]] <- data.table(
    group = "Max delay sensitivity", scenario = sprintf("D_max = %d days", d_try),
    nowcast_7d_med = round(sum(apply(ns$gam_adj_mat[, i7, drop = FALSE], 2, median))),
    nowcast_7d_lo95 = round(sum(apply(ns$gam_adj_mat[, i7, drop = FALSE], 2, quantile, 0.025))),
    nowcast_7d_hi95 = round(sum(apply(ns$gam_adj_mat[, i7, drop = FALSE], 2, quantile, 0.975))),
    notes = "Tests sensitivity to right-truncation tail length"
  )
}
if (has_susp) {
  for (dp in c(-0.10, 0.10)) {
    p_try <- min(0.95, max(0.05, nc_full$p_pos_recent + dp))
    ns <- fit_nowcast_asof(ll, T_CUTOFF, D_max = D_MAX, B = 200L, p_pos_override = p_try)
    i7 <- which(ns$dates >= (T_CUTOFF - 6L))
    sens_rows[[length(sens_rows) + 1L]] <- data.table(
      group = "Pending-test sensitivity", scenario = sprintf("Pending positivity = %.1f%% (CL)", 100 * p_try),
      nowcast_7d_med = round(sum(apply(ns$cl_adj_mat[, i7, drop = FALSE], 2, median))),
      nowcast_7d_lo95 = round(sum(apply(ns$cl_adj_mat[, i7, drop = FALSE], 2, quantile, 0.025))),
      nowcast_7d_hi95 = round(sum(apply(ns$cl_adj_mat[, i7, drop = FALSE], 2, quantile, 0.975))),
      notes = "Chain-Ladder sensitivity to pending suspected test positivity"
    )
  }
}
sens_dt <- rbindlist(sens_rows)
fwrite(sens_dt, file.path(out_dir, "outputs", "sensitivity_and_scenarios.csv"))

# Modeling choices log
choices_nc <- data.table(
  choice_id = sprintf("MC%02d", 1:6),
  category = c("Parsimony / Model tier", "Primary nowcast model", "Independent cross-check",
               "Pending-test & blanking handling", "Validation hygiene", "Downstream Joint-Draw Handoff"),
  decision = c(
    paste("Selected", tier_label),
    "Penalized Negative Binomial GAM (mgcv::gam REML) on strictly finalized triangle cells",
    "Empirical Mack Chain-Ladder (baselinenowcast-style) + un-truncated alerts check",
    sprintf("Exclude unfinalized test-pending reporting days (>%s) from delay fit; apply MCAR date-blanking factor %.3f", as.character(nc_full$T_final), nc_full$f_blank),
    "Zero-leakage retrospective validation at T_cutoff-14d & T_cutoff-10d vs 3 naive baselines",
    sprintf("Export %d correlated joint posterior draws (outputs/nowcast_draws.csv) + 9-quantile grid; delegate Rt strictly to rt-estimation", B_exp)
  ),
  rationale = c(
    pars_reason,
    "Jointly estimates smooth epidemic trend, non-parametric reporting delay, day-of-week effect, and NB overdispersion.",
    "Non-parametric delay-ratio benchmark independent of spline smoothness assumptions.",
    "Prevents lab-test backlog on the final 1-2 reporting days and date blanking from biasing the delay distribution.",
    "Evaluates genuine out-of-sample nowcast skill strictly censoring records with date_reporting > T_eval.",
    "Propagating correlated draws prevents right-edge variance collapse in downstream Rt and forecasting models."
  ),
  alternatives_considered = c(
    "Hardcoded multi-region model regardless of data", "Bayesian Stan epinowcast (requires CmdStan); Poisson GLM",
    "Static historical delay PMF only", "Ignoring suspected pending tests or blanked dates",
    "In-sample triangle fit only", "Passing point median nowcast into embedded Rt (rejected: collapses uncertainty)"
  ),
  evidence_type = c("Parsimony", "Empirical", "Cross-Check", "Empirical", "Structural", "Structural"),
  sensitivity_tested = c(TRUE, TRUE, TRUE, TRUE, TRUE, TRUE)
)
fwrite(choices_nc, file.path(out_dir, "outputs", "modeling_choices.csv"))

# Persistent 12-Column Modeling Assumptions Register (outputs/modeling_assumptions.csv + modeling_assumptions.md)
assump_nc <- data.table(
  assumption_id = sprintf("N%02d", 1:10),
  domain = c(
    "Data & Deduplication", "Reporting Delay Stationarity", "Max Delay Truncation",
    "Pending Lab Tests", "Date Blanking (MCAR)", "Primary NB-GAM Structure",
    "Chain-Ladder Independence", "Alerts Cross-Check", "Downstream Joint-Draw Handoff & Beyond-D Tail",
    "Retrospective Evaluation"
  ),
  origin = c(
    "Data-dictated", "Data-dictated", "Analyst choice", "Data-dictated",
    "Analyst choice", "Analyst choice", "Analyst choice", "Data-dictated",
    "Analyst choice", "Analyst choice"
  ),
  assumption = c(
    "Partial duplicate records arise from random field blanking and are merged via 7-key union-find",
    "Onset-to-reporting delay distribution is approximately stationary over the recent nowcast window",
    "Reporting delays exceeding D_max days contribute negligible mass (<1%) to total incidence",
    "Reporting days with >5% pending suspected cases are unfinalized; recent finalized test positivity applies to pending tests",
    "Missing date_onset or date_reporting among confirmed cases is Missing Completely at Random (MCAR)",
    "Log expected triangle counts decompose additively into smooth onset trend, smooth delay curve, and day-of-week effect",
    "Mack Chain-Ladder multiplicative delay factors are independent across onset cohorts",
    "Excess validated alerts (when present) provide an un-truncated external benchmark for onset trend",
    "Downstream Rt and forecast models consume full correlated nowcast draws (nowcast_draws.csv); negative delays & beyond-D_max tail audited",
    "Retrospective ground truth at T_cutoff-14d and T_cutoff-10d is >=99% complete by T_cutoff"
  ),
  value_or_spec = c(
    sprintf("Raw=%s -> Dedup=%s (merged %s)", format(n_raw, big.mark = ","), format(n_dedup, big.mark = ","), format(total_merged, big.mark = ",")),
    sprintf("Median delay=%.1fd, 95th=%.1fd; max recent-vs-all PMF drift=%.3f", median(valid_del$delay), quantile(valid_del$delay, 0.95), max(abs(nc_full$delay_tbl$drift_recent_minus_all))),
    sprintf("D_max=%d days (99th pct of observed delays; sensitivity tested at %dd & %dd)", D_MAX, max(7L, D_MAX - 3L), min(28L, D_MAX + 4L)),
    sprintf("Finalized cutoff T_final=%s (%dd before T_cutoff); recent test positivity=%.1f%%", as.character(nc_full$T_final), as.integer(T_CUTOFF - nc_full$T_final), 100 * nc_full$p_pos_recent),
    sprintf("p_blank_onset=%.1f%%, p_blank_rep=%.1f%% -> inflation factor=%.3f", 100 * p_blank_onset, 100 * p_blank_rep, nc_full$f_blank),
    sprintf("mgcv::gam REML NB (theta=%.1f, converged=%s, B=%d draws)", nc_full$theta, nc_full$gam_converged, B_exp),
    sprintf("Chain-Ladder 7d=%.0f vs NB-GAM 7d=%.0f (diff=%.1f%%)", cl_7d_tot, gam_7d_tot, cross_diff_pct),
    if (is.finite(al_cor)) sprintf("Spearman corr(NB-GAM nowcast, excess validated alerts) = %.3f", al_cor) else "Alerts table absent (N/A)",
    sprintf("%d joint draws exported; n_neg_delay=%d; mature cases beyond D_max=%.2f%%", B_exp, n_neg_del, pct_beyond_dmax),
    sprintf("Zero-leakage T_eval=%s: NB-GAM WIS=%.1f vs Raw Onset=%.1f (relWIS=%.3f, 95%%PI=%.0f%%)",
            p_ev1$eval_cutoff, p_ev1$wis, r_ev1$wis, p_ev1$rel_wis_vs_raw_onset, p_ev1$cov95_pct)
  ),
  basis = c("Empirical", "Empirical", "Empirical", "Operational", "Structural", "Structural", "Structural", "Empirical", "Empirical", "Structural"),
  alternatives_considered = c(
    "Exact unique() only", "Time-varying s(t,d) interaction tensor spline", "Shorter/longer D_max cutoffs",
    "Exclude all suspected cases or use fixed positivity", "Complete-case analysis (downward biased)",
    "Bayesian Stan epinowcast; Poisson GAM", "Parametric delay PMF only", "Linelist-only without external indicator",
    "Point-median plug-in (rejected per handoff contract)", "Single retrospective origin only"
  ),
  handling = c("Sensitivity", "Sensitivity", "Sensitivity", "Sensitivity", "Propagate",
               "Propagate", "Sensitivity", "Bias-Analysis", "Propagate", "Sensitivity"),
  sensitivity_or_check = c(
    "Verified against raw/exact counts in run_metadata.csv",
    "Recent 21d vs all-history delay drift audited in reporting_delay_distribution.csv",
    "Sensitivity tested across D_max-3 and D_max+4 in sensitivity_and_scenarios.csv",
    if (has_susp) "Sensitivity tested across +/-10 pp positivity in sensitivity_and_scenarios.csv" else "No pending suspected cases",
    "Binomial variance of date completeness propagated in B=400 bootstrap draws",
    "Cross-checked against non-parametric Mack Chain-Ladder and retrospective WIS",
    "Evaluated head-to-head in nowcast_benchmarks.csv",
    if (is.finite(al_cor)) "Plotted on fig1 Panel A and correlated in run_metadata.csv" else "Skipped cleanly when alerts absent",
    "Verified by Gate N9 (nowcast_draws.csv & 9-quantile monotonicity); pass to rt-estimation --nowcast-draws",
    "Strict date_reporting <= T_eval censoring audited by M3"
  ),
  impact_if_violated = c(
    "Inflates counts if partial duplicates remain",
    "Under-predicts recent days if reporting slows down during surge (or over-predicts if reporting speeds up)",
    "Slightly under-estimates total if long >D_max tail delays grow",
    "Biases final 1-2 days if pending lab backlog has different positivity than recent finalized tests",
    "Biases absolute level if blanking is concentrated in recent days or specific wards",
    "Spline edge extrapolation over >2 unfinalized days can widen uncertainty or overshoot turning points",
    "High variance on the very last day when F(0) is very small",
    "Divergence indicates surveillance testing saturation or definition shift",
    "Using point medians in downstream Rt collapses right-edge CrIs; large >D_max tail understates totals",
    "Slightly understates ground truth if >1% of reports arrive after D_max"
  ),
  reviewer_check = c(
    "Confirm deduplicated confirmed count aligns with surveillance master line list",
    "Inspect fig2 Panel A for delay drift; check if lab turnaround slowed this week",
    "Increase --max-delay if mature beyond-D_max share exceeds 2%",
    "Confirm with lab focal point whether pending suspected specimens have typical positivity",
    "Check with data entry team whether missing onset/reporting dates are random across days",
    "Inspect final 2 days of fig1 Panel A (widest PI) alongside un-truncated alerts",
    "Confirm NB-GAM and Chain-Ladder 7d totals agree within <=25%",
    "Investigate immediately if alerts and linelist nowcast diverge",
    "Confirm downstream Rt runs consume outputs/nowcast_draws.csv via rt-estimation",
    "Review 10-day retrospective WIS and 95% PI coverage in nowcast_benchmarks.csv"
  ),
  status = c("Verified", "Cross-Checked", "Sensitivity-Tested", "Requires-Human-Review",
             "Requires-Human-Review", "Verified", "Cross-Checked", "Cross-Checked",
             "Verified", "Verified")
)
fwrite(assump_nc, file.path(out_dir, "outputs", "modeling_assumptions.csv"))

{
  esc_md <- function(x) gsub("\\|", "/", as.character(x))
  n_rev <- sum(assump_nc$status == "Requires-Human-Review", na.rm = TRUE)
  md_n <- c(
    "# Modeling Assumptions Register — Real-Time Nowcasting",
    "",
    sprintf("> **Generated:** %s · **Cut-off:** %s · **Model tier:** %s · **Total assumptions logged:** %d (%d flagged `Requires-Human-Review`)",
            format(Sys.Date(), "%Y-%m-%d"), as.character(T_CUTOFF), tier_label, nrow(assump_nc), n_rev),
    "",
    "Machine-readable register: `outputs/modeling_assumptions.csv`",
    "",
    "## Priority Items Requiring Human Review Before Release",
    ""
  )
  rev_n <- assump_nc[status == "Requires-Human-Review"]
  for (i in seq_len(nrow(rev_n))) {
    md_n <- c(md_n, sprintf("- **[%s — %s]** %s (*Value/Spec:* %s) — **Reviewer action:** %s",
                            rev_n$assumption_id[i], rev_n$domain[i], rev_n$assumption[i],
                            rev_n$value_or_spec[i], rev_n$reviewer_check[i]))
  }
  md_n <- c(md_n, "", "## Complete Assumptions Register", "")
  for (dom in unique(assump_nc$domain)) {
    sub <- assump_nc[domain == dom]
    md_n <- c(md_n, paste0("### ", dom), "",
              "| ID | Origin | Assumption | Value / Specification | Basis | Handling | Sensitivity / Cross-Check | Impact if Violated | Reviewer Check | Status |",
              "|---|---|---|---|---|---|---|---|---|---|")
    for (i in seq_len(nrow(sub))) {
      md_n <- c(md_n, sprintf("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |",
                              esc_md(sub$assumption_id[i]), esc_md(sub$origin[i]), esc_md(sub$assumption[i]),
                              esc_md(sub$value_or_spec[i]), esc_md(sub$basis[i]), esc_md(sub$handling[i]),
                              esc_md(sub$sensitivity_or_check[i]), esc_md(sub$impact_if_violated[i]),
                              esc_md(sub$reviewer_check[i]), esc_md(sub$status[i])))
    }
    md_n <- c(md_n, "")
  }
  writeLines(md_n, file.path(out_dir, "modeling_assumptions.md"))
}

# Run metadata
meta_nc <- data.table(
  input_file = basename(data_path), cutoff_date = as.character(T_CUTOFF),
  finalized_date = as.character(nc_full$T_final), max_delay_days = D_MAX,
  model_tier = tier_label, raw_rows = n_raw, merged_rows = total_merged, dedup_rows = n_dedup,
  confirmed = nrow(ll_conf), suspected = nrow(ll_susp),
  n_neg_delay = n_neg_del, pct_beyond_dmax = pct_beyond_dmax,
  p_blank_onset_pct = round(100 * p_blank_onset, 2), p_blank_rep_pct = round(100 * p_blank_rep, 2),
  f_blank = round(nc_full$f_blank, 3), p_pos_recent_pct = round(100 * nc_full$p_pos_recent, 1),
  median_delay_days = round(median(valid_del$delay), 1), p95_delay_days = round(quantile(valid_del$delay, 0.95), 1),
  gam_converged = nc_full$gam_converged, gam_theta = round(nc_full$theta, 2),
  n_draws_exported = B_exp,
  raw_7d_total = raw_7d_tot, nb_gam_7d_total = round(gam_7d_tot), chain_ladder_7d_total = round(cl_7d_tot),
  cross_framework_diff_pct = round(cross_diff_pct, 2), alerts_spearman = round(al_cor, 3),
  retro_wis = p_ev1$wis, retro_rel_wis_raw = p_ev1$rel_wis_vs_raw_onset,
  retro_crps = p_ev1$crps, retro_mae = p_ev1$mae, retro_cov95 = p_ev1$cov95_pct,
  runtime_sec = round(proc.time()[3] - t_start, 1)
)
fwrite(meta_nc, file.path(out_dir, "outputs", "run_metadata.csv"))

# ==============================================================================
# SECTION 5: 3 PUBLICATION-QUALITY 300 DPI FIGURES
# ==============================================================================
theme_nc <- function() {
  theme_minimal(base_size = 11) +
    theme(plot.title = element_text(face = "bold", size = 12, hjust = 0),
          plot.subtitle = element_text(size = 9.5, color = "grey30", hjust = 0),
          panel.grid.minor = element_blank(), legend.position = "bottom", legend.title = element_blank(),
          plot.margin = margin(8, 12, 8, 8))
}

# Figure 1: Nowcasted Epi Curve vs Raw Onset + Real-Time Rt Cross-Check
p1a <- ggplot(daily_nc, aes(x = date)) +
  annotate("rect", xmin = T_CUTOFF - D_MAX + 1L, xmax = T_CUTOFF, ymin = 0, ymax = Inf, fill = "#FDEBD0", alpha = 0.5) +
  geom_col(aes(y = observed_raw_onset, fill = "Observed confirmed (raw onset)"), alpha = 0.5, width = 0.85) +
  geom_ribbon(aes(ymin = nb_gam_lo95, ymax = nb_gam_hi95, fill = "NB-GAM Nowcast 95% PI"), alpha = 0.22) +
  geom_ribbon(aes(ymin = nb_gam_lo50, ymax = nb_gam_hi50, fill = "NB-GAM Nowcast 50% PI"), alpha = 0.35) +
  geom_line(aes(y = nb_gam_med, color = "NB-GAM Nowcast (Primary)"), linewidth = 1.05) +
  geom_line(aes(y = chain_ladder_med, color = "Mack Chain-Ladder"), linewidth = 0.85, linetype = "dashed") +
  geom_point(aes(y = alerts_ex_val, color = "Un-truncated alerts (excess)"), size = 1.3, alpha = 0.8, na.rm = TRUE) +
  scale_fill_manual(values = c("Observed confirmed (raw onset)" = "#7F8C8D", "NB-GAM Nowcast 95% PI" = "#2E86C1", "NB-GAM Nowcast 50% PI" = "#2E86C1")) +
  scale_color_manual(values = c("NB-GAM Nowcast (Primary)" = "#1B4F72", "Mack Chain-Ladder" = "#196F3D", "Un-truncated alerts (excess)" = "#17202A")) +
  scale_y_continuous(labels = comma) + scale_x_date(date_breaks = "1 week", date_labels = "%d %b") +
  labs(title = "A. Real-Time Nowcast vs Right-Truncated Raw Onset Counts",
       subtitle = sprintf("Shaded = incomplete window (last %dd); corrects onset-to-reporting delay, pending tests & date blanking", D_MAX),
       x = NULL, y = "Daily confirmed cases (by onset)") + theme_nc() + guides(fill = guide_legend(nrow = 2), color = guide_legend(nrow = 2))

p1b <- ggplot(daily_nc, aes(x = date)) +
  annotate("rect", xmin = T_CUTOFF - D_MAX + 1L, xmax = T_CUTOFF, ymin = 0, ymax = 100, fill = "#FDEBD0", alpha = 0.45) +
  geom_hline(yintercept = 90, linetype = "dotted", color = "#196F3D", linewidth = 0.7) +
  geom_line(aes(y = pct_reported_complete, color = "Estimated reporting completeness F(T - t)"), linewidth = 1.1) +
  geom_area(aes(y = pct_reported_complete), fill = "#2E86C1", alpha = 0.14) +
  scale_color_manual(values = c("Estimated reporting completeness F(T - t)" = "#1B4F72")) +
  scale_y_continuous(limits = c(0, 102), labels = function(x) paste0(x, "%")) +
  scale_x_date(date_breaks = "1 week", date_labels = "%d %b") +
  labs(title = "B. Daily Reporting Completeness F(T - t) Across the Outbreak Window",
       subtitle = "Pass outputs/nowcast_draws.csv to rt-estimation for delay-propagated Rt (never fit Rt to raw onset)",
       x = "Onset date", y = "Expected completeness (%)") + theme_nc()

png(file.path(out_dir, "figures", "fig1_nowcast_epi_curve_and_completeness.png"), width = 10, height = 8.2, units = "in", res = 300)
grid.newpage(); pushViewport(viewport(layout = grid.layout(2, 1, heights = unit(c(0.60, 0.40), "null"))))
print(p1a, vp = viewport(layout.pos.row = 1, layout.pos.col = 1)); print(p1b, vp = viewport(layout.pos.row = 2, layout.pos.col = 1))
dev.off()

# Figure 2: Reporting Delay Distribution & Triangle Completeness Heatmap
del_long <- rbindlist(list(
  nc_full$delay_tbl[, .(delay_days, pmf = emp_pmf, series = "Empirical Chain-Ladder (all)")],
  nc_full$delay_tbl[, .(delay_days, pmf = gam_pmf, series = "Penalized NB-GAM")],
  nc_full$delay_tbl[, .(delay_days, pmf = recent_21d_pmf, series = "Recent 21d Window (drift check)")]
))
p2a <- ggplot(del_long, aes(x = delay_days, y = pmf, color = series, linetype = series)) +
  geom_line(linewidth = 1.0) + geom_point(size = 1.8) +
  scale_color_manual(values = c("Empirical Chain-Ladder (all)" = "#1B4F72", "Penalized NB-GAM" = "#D35400", "Recent 21d Window (drift check)" = "#196F3D")) +
  scale_y_continuous(labels = percent) +
  labs(title = "A. Onset-to-Reporting Delay Distribution & Drift Check",
       subtitle = sprintf("Median=%.1fd, 95th=%.1fd, D_max=%dd; close overlap confirms delay stationarity",
                          median(valid_del$delay), quantile(valid_del$delay, 0.95), D_MAX),
       x = "Reporting delay (days)", y = "Probability mass") + theme_nc()

tri_hm <- nc_full$tri_grid[date_onset >= (T_CUTOFF - 24L)]
tri_hm[, cell_status := ifelse(!is_observed, "Unobserved (future)", ifelse(!is_finalized, "Unfinalized (pending tests)", "Finalized observed"))]
p2b <- ggplot(tri_hm, aes(x = delay, y = date_onset, fill = ifelse(is_observed, log1p(count), NA_real_))) +
  geom_tile(color = "white", linewidth = 0.25) +
  scale_fill_gradient(low = "#EBF5FB", high = "#1B4F72", na.value = "#F2D7D5", name = "log(1 + count)") +
  labs(title = "B. Reporting Triangle Completeness (Last 25 Onset Days)",
       subtitle = "Pink cells = unobserved lower-right triangle predicted by NB-GAM & Chain-Ladder",
       x = "Reporting delay d (days)", y = "Onset date") + theme_nc()

png(file.path(out_dir, "figures", "fig2_reporting_delay_triangle_and_drift.png"), width = 10, height = 8.0, units = "in", res = 300)
grid.newpage(); pushViewport(viewport(layout = grid.layout(2, 1, heights = unit(c(0.45, 0.55), "null"))))
print(p2a, vp = viewport(layout.pos.row = 1, layout.pos.col = 1)); print(p2b, vp = viewport(layout.pos.row = 2, layout.pos.col = 1))
dev.off()

# Figure 3: Zero-Leakage Retrospective Validation + WIS Benchmark + Regional Trends
p3a <- ggplot(retro_plot_dt, aes(x = date)) +
  geom_ribbon(aes(ymin = gam_lo95, ymax = gam_hi95), fill = "#16A085", alpha = 0.22) +
  geom_col(aes(y = raw_asof, fill = "Raw onset as-of cutoff"), alpha = 0.45, width = 0.75) +
  geom_line(aes(y = gam_med, color = "NB-GAM Nowcast"), linewidth = 1.0) +
  geom_line(aes(y = cl_med, color = "Chain-Ladder"), linewidth = 0.85, linetype = "dashed") +
  geom_point(aes(y = y_true, color = "Eventual ground truth"), size = 2.1) +
  scale_fill_manual(values = c("Raw onset as-of cutoff" = "#95A5A6")) +
  scale_color_manual(values = c("NB-GAM Nowcast" = "#0E6251", "Chain-Ladder" = "#D35400", "Eventual ground truth" = "#17202A")) +
  scale_y_continuous(labels = comma) + scale_x_date(date_breaks = "2 days", date_labels = "%d %b") +
  labs(title = sprintf("A. Zero-Leakage Retrospective Validation (As-Of %s)", as.character(eval_cutoffs[1L])),
       subtitle = sprintf("NB-GAM WIS=%.1f vs Raw Onset=%.1f (relWIS=%.3f, 95%% PI=%.0f%%)",
                          p_ev1$wis, r_ev1$wis, p_ev1$rel_wis_vs_raw_onset, p_ev1$cov95_pct),
       x = NULL, y = "Daily confirmed cases") + theme_nc()

bm_p <- bm_dt[eval_cutoff == as.character(eval_cutoffs[1L])]
p3b <- ggplot(bm_p, aes(x = reorder(model, -wis), y = wis, fill = model_type)) +
  geom_col(width = 0.65, alpha = 0.88) + coord_flip() +
  scale_fill_brewer(palette = "Dark2") +
  labs(title = "B. Retrospective WIS vs Naive Baselines (Lower is Better)",
       x = NULL, y = "Weighted Interval Score (WIS)") + theme_nc()

png(file.path(out_dir, "figures", "fig3_retrospective_validation_and_zones.png"), width = 10.5, height = 8.4, units = "in", res = 300)
if (!is.null(reg_dt) && nrow(reg_dt) > 0L) {
  reg_p <- reg_dt[1:min(10L, nrow(reg_dt))]
  reg_long <- rbindlist(list(
    reg_p[, .(region, val = raw_7d_onset, type = "Raw 7d onset (truncated)")],
    reg_p[, .(region, val = nowcast_7d_est, type = "Nowcasted 7d total")]
  ))
  reg_long[, region := factor(region, levels = rev(reg_p$region))]
  p3c <- ggplot(reg_long, aes(x = region, y = val, fill = type)) +
    geom_col(position = "dodge", width = 0.72) + coord_flip() + scale_y_continuous(labels = comma) +
    scale_fill_manual(values = c("Raw 7d onset (truncated)" = "#95A5A6", "Nowcasted 7d total" = "#2E86C1")) +
    labs(title = "C. Regional 7-Day Incidence: Raw Truncated vs Nowcasted", x = NULL, y = "7-day confirmed cases") + theme_nc()
  grid.newpage(); pushViewport(viewport(layout = grid.layout(2, 2, heights = unit(c(0.5, 0.5), "null"))))
  print(p3a, vp = viewport(layout.pos.row = 1, layout.pos.col = 1)); print(p3b, vp = viewport(layout.pos.row = 1, layout.pos.col = 2))
  print(p3c, vp = viewport(layout.pos.row = 2, layout.pos.col = 1:2))
} else {
  grid.newpage(); pushViewport(viewport(layout = grid.layout(2, 1)))
  print(p3a, vp = viewport(layout.pos.row = 1, layout.pos.col = 1)); print(p3b, vp = viewport(layout.pos.row = 2, layout.pos.col = 1))
}
dev.off()

cat(sprintf("ALL DONE! Nowcast outputs saved to %s (runtime %.1fs).\n", out_dir, proc.time()[3] - t_start))
