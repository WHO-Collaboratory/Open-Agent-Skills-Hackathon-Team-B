#!/usr/bin/env Rscript
# ==============================================================================
# Dual Effective Reproduction Number (Rt) Estimation Helper
# Supports BOTH:
#   1. Cori et al. (2013) sliding-window Bayesian Gamma-Poisson Rt
#      (native EpiEstim::estimate_R when installed; exact analytical conjugate
#      Gamma-Poisson fallback otherwise -- mathematically identical to EpiEstim)
#   2. EpiNow2 (Abbott et al. 2020) generative delayed-observation GP-Renewal Rt
#      (native EpiNow2::epinow Stan HMC when installed; faithful R Matern-3/2
#      GP-Renewal Laplace fallback otherwise, transparently labeled)
# Zero-leakage design: operates strictly on the supplied date/count vectors.
# ==============================================================================

estimate_rt_cori <- function(y_ex, dates, w_si, tau = 7L,
                             prior_mean = 5.0, prior_sd = 5.0,
                             shift_days = 0L, horizon = 0L, B = 300L,
                             obs_disp = 50, use_native = TRUE) {
  y_clean <- pmax(0, as.numeric(y_ex))
  Tn <- length(y_clean)
  w_si <- as.numeric(w_si)
  w_si <- w_si / sum(w_si)
  S <- length(w_si)

  a0 <- (prior_mean / prior_sd)^2
  b0 <- prior_mean / (prior_sd^2)
  prior_spec <- sprintf("Gamma(mean=%.1f, SD=%.1f; a0=%.2f, b0=%.2f), tau=%dd sliding window",
                        prior_mean, prior_sd, a0, b0, tau)

  med  <- rep(NA_real_, Tn)
  lo50 <- rep(NA_real_, Tn)
  hi50 <- rep(NA_real_, Tn)
  lo95 <- rep(NA_real_, Tn)
  hi95 <- rep(NA_real_, Tn)
  backend <- "Cori (2013) exact conjugate Gamma-Poisson (tau=7d; mathematically identical to EpiEstim)"

  used_native <- FALSE
  if (isTRUE(use_native) && requireNamespace("EpiEstim", quietly = TRUE) && Tn > tau + 2L) {
    res_ee <- tryCatch({
      t_start <- seq(2L, Tn - tau + 1L)
      t_end   <- t_start + tau - 1L
      EpiEstim::estimate_R(
        incid = round(y_clean),
        method = "non_parametric_si",
        config = EpiEstim::make_config(list(
          t_start = t_start,
          t_end = t_end,
          si_distr = c(0, w_si),
          mean_prior = prior_mean,
          std_prior = prior_sd
        ))
      )
    }, error = function(e) NULL)
    if (!is.null(res_ee) && !is.null(res_ee$R) && nrow(res_ee$R) > 0L) {
      r_df <- res_ee$R
      idx <- r_df$t_end
      valid <- idx >= 1L & idx <= Tn & is.finite(r_df[["Median(R)"]])
      med[idx[valid]]  <- r_df[["Median(R)"]][valid]
      lo50[idx[valid]] <- r_df[["Quantile.0.25(R)"]][valid]
      hi50[idx[valid]] <- r_df[["Quantile.0.75(R)"]][valid]
      lo95[idx[valid]] <- r_df[["Quantile.0.025(R)"]][valid]
      hi95[idx[valid]] <- r_df[["Quantile.0.975(R)"]][valid]
      backend <- "EpiEstim::estimate_R (native)"
      used_native <- TRUE
    }
  }

  # Exact analytical Cori et al. (2013) conjugate Gamma-Poisson posterior
  # Also computes a_post / b_post for forward renewal projection
  Lambda <- numeric(Tn)
  for (t in 2:Tn) {
    s_max <- min(S, t - 1L)
    Lambda[t] <- sum(w_si[seq_len(s_max)] * y_clean[t - seq_len(s_max)])
  }
  a_post_vec <- rep(NA_real_, Tn)
  b_post_vec <- rep(NA_real_, Tn)
  for (t in (tau + 1L):Tn) {
    win <- (t - tau + 1L):t
    sum_I <- sum(y_clean[win])
    sum_L <- sum(Lambda[win])
    if (sum_L > 0.5 && sum_I >= 1) {
      a_post <- a0 + sum_I
      b_post <- b0 + sum_L
      a_post_vec[t] <- a_post
      b_post_vec[t] <- b_post
      if (!used_native) {
        med[t]  <- qgamma(0.50,  shape = a_post, rate = b_post)
        lo50[t] <- qgamma(0.25,  shape = a_post, rate = b_post)
        hi50[t] <- qgamma(0.75,  shape = a_post, rate = b_post)
        lo95[t] <- qgamma(0.025, shape = a_post, rate = b_post)
        hi95[t] <- qgamma(0.975, shape = a_post, rate = b_post)
      }
    }
  }

  # Shift Cori left by mean delay + half-window to align to approximate infection time
  total_shift <- as.integer(round(shift_days + (tau - 1) / 2))
  shifted_med <- rep(NA_real_, Tn)
  if (total_shift > 0L && total_shift < Tn) {
    shifted_med[1:(Tn - total_shift)] <- med[(1L + total_shift):Tn]
  } else {
    shifted_med <- med
  }

  valid_idx <- which(is.finite(med) & med > 0)
  last_idx <- if (length(valid_idx) > 0L) tail(valid_idx, 1L) else NA_integer_
  latest_rt <- if (!is.na(last_idx)) {
    list(med = med[last_idx], lo95 = lo95[last_idx], hi95 = hi95[last_idx], date = dates[last_idx])
  } else {
    list(med = NA_real_, lo95 = NA_real_, hi95 = NA_real_, date = tail(dates, 1L))
  }

  fc_cases_mat <- NULL
  fc_rt_mat <- NULL
  if (horizon > 0L && !is.na(last_idx)) {
    cap_val <- 20 * max(1e5, sum(y_clean))
    a_last <- if (is.finite(a_post_vec[last_idx])) a_post_vec[last_idx] else a0 + sum(tail(y_clean, tau))
    b_last <- if (is.finite(b_post_vec[last_idx])) b_post_vec[last_idx] else b0 + max(1, sum(tail(Lambda, tau)))
    r_draws <- pmin(6.0, pmax(0.05, rgamma(B, shape = a_last, rate = b_last)))
    fc_cases_mat <- matrix(0, B, horizon)
    fc_rt_mat <- matrix(rep(r_draws, each = horizon), nrow = B, ncol = horizon, byrow = TRUE)
    seed_hist <- tail(y_clean, S)
    if (length(seed_hist) < S) seed_hist <- c(rep(0, S - length(seed_hist)), seed_hist)
    for (b in seq_len(B)) {
      hist_vec <- c(seed_hist, numeric(horizon))
      r_b <- r_draws[b]
      for (h in seq_len(horizon)) {
        pos <- S + h
        lam_h <- sum(w_si * rev(hist_vec[(pos - S):(pos - 1L)]))
        mu_h <- min(cap_val, max(1e-6, r_b * lam_h))
        y_h <- min(cap_val, rnbinom(1L, mu = mu_h, size = max(5, obs_disp)))
        hist_vec[pos] <- mu_h
        fc_cases_mat[b, h] <- y_h
      }
    }
  }

  tbl <- data.table::data.table(
    date = dates,
    cori_rt_med = round(med, 3),
    cori_rt_lo50 = round(lo50, 3),
    cori_rt_hi50 = round(hi50, 3),
    cori_rt_lo95 = round(lo95, 3),
    cori_rt_hi95 = round(hi95, 3),
    cori_rt_shifted_med = round(shifted_med, 3)
  )

  list(
    backend = backend,
    table = tbl,
    fc_cases_mat = fc_cases_mat,
    fc_rt_mat = fc_rt_mat,
    latest_rt = latest_rt,
    prior_spec = prior_spec,
    shift_days = total_shift
  )
}

estimate_rt_epinow2 <- function(y_tot, dates, w_gt, w_delay,
                                base_lvl = 0, fit_start_idx = 1L,
                                horizon = 0L, B = 300L, backend = "auto",
                                gp_ls = 14, gp_sd = 0.35,
                                prior_r0_mean = 1.5, prior_r0_sd = 0.5,
                                rw_fc_sd = 0.015) {
  y_tot <- as.numeric(y_tot)
  Tn <- length(y_tot)
  w_gt <- as.numeric(w_gt)
  w_gt <- w_gt / sum(w_gt)
  S_gt <- length(w_gt)

  w_delay <- as.numeric(w_delay)
  w_delay <- w_delay / sum(w_delay)
  D_len <- length(w_delay) # indexed lag 0, 1, ..., D_len - 1

  fit_start_idx <- max(1L, min(as.integer(fit_start_idx), Tn - 5L))
  prior_spec <- sprintf("Matern-3/2 GP (ls=%gd, sd=%.2f) on log(Rt), mu_R ~ N(log(%.1f), %.2f), future='latest' (rw_sd=%.3f), NegBin obs",
                        gp_ls, gp_sd, prior_r0_mean, prior_r0_sd, rw_fc_sd)

  # Path 1: Native EpiNow2::epinow (Stan HMC) when installed
  if (tolower(backend) %in% c("auto", "native") && requireNamespace("EpiNow2", quietly = TRUE)) {
    en2_res <- tryCatch({
      inc_df <- data.frame(date = dates, confirm = as.integer(round(pmax(0, y_tot - base_lvl))))
      gt_dist <- EpiNow2::NonParametric(pmf = c(0, w_gt))
      del_dist <- EpiNow2::NonParametric(pmf = w_delay)
      fit <- EpiNow2::epinow(
        data = inc_df,
        generation_time = EpiNow2::generation_time_opts(gt_dist),
        delays = EpiNow2::delay_opts(del_dist),
        rt = EpiNow2::rt_opts(
          prior = EpiNow2::LogNormal(mean = prior_r0_mean, sd = prior_r0_sd),
          future = "latest"
        ),
        obs = EpiNow2::obs_opts(family = "negbin"),
        horizon = as.integer(horizon),
        stan = EpiNow2::stan_opts(samples = 400L, chains = 2L, cores = 1L),
        verbose = FALSE
      )
      sm <- fit$estimates$summarised
      r_sm <- sm[sm$variable == "R" & sm$date %in% dates, ]
      inf_sm <- sm[sm$variable == "infections" & sm$date %in% dates, ]
      rc_sm <- sm[sm$variable == "reported_cases" & sm$date %in% dates, ]
      idx_r <- match(dates, r_sm$date)
      idx_i <- match(dates, inf_sm$date)
      idx_c <- match(dates, rc_sm$date)
      tbl <- data.table::data.table(
        date = dates,
        epinow2_rt_med = round(r_sm$median[idx_r], 3),
        epinow2_rt_lo50 = round(r_sm$lower_50[idx_r], 3),
        epinow2_rt_hi50 = round(r_sm$upper_50[idx_r], 3),
        epinow2_rt_lo95 = round(r_sm$lower_90[idx_r], 3),
        epinow2_rt_hi95 = round(r_sm$upper_90[idx_r], 3),
        epinow2_latent_inf_med = round(inf_sm$median[idx_i], 2),
        epinow2_exp_cases_med = round(rc_sm$median[idx_c], 2)
      )
      fc_cases_mat <- NULL
      fc_rt_mat <- NULL
      if (horizon > 0L && !is.null(fit$estimates$samples)) {
        smp <- fit$estimates$samples
        fc_dates <- seq(max(dates) + 1L, max(dates) + horizon, by = "1 day")
        sc_fc <- smp[smp$variable == "reported_cases" & smp$date %in% fc_dates, ]
        sr_fc <- smp[smp$variable == "R" & smp$date %in% fc_dates, ]
        if (nrow(sc_fc) > 0L) {
          s_ids <- unique(sc_fc$sample)
          pick <- sample(s_ids, B, replace = length(s_ids) < B)
          fc_cases_mat <- matrix(0, B, horizon)
          fc_rt_mat <- matrix(NA_real_, B, horizon)
          for (h in seq_len(horizon)) {
            sub_c <- sc_fc[sc_fc$date == fc_dates[h], ]
            sub_r <- sr_fc[sr_fc$date == fc_dates[h], ]
            fc_cases_mat[, h] <- sub_c$value[match(pick, sub_c$sample)]
            if (nrow(sub_r) > 0L) fc_rt_mat[, h] <- sub_r$value[match(pick, sub_r$sample)]
          }
        }
      }
      last_ok <- tail(which(is.finite(tbl$epinow2_rt_med)), 1L)
      list(
        backend = "EpiNow2::epinow (native Stan HMC)",
        conv = 0L,
        table = tbl,
        fc_cases_mat = fc_cases_mat,
        fc_rt_mat = fc_rt_mat,
        latest_rt = list(
          med = tbl$epinow2_rt_med[last_ok],
          lo95 = tbl$epinow2_rt_lo95[last_ok],
          hi95 = tbl$epinow2_rt_hi95[last_ok],
          date = tbl$date[last_ok]
        ),
        prior_spec = paste0("Native EpiNow2 Stan HMC; ", prior_spec)
      )
    }, error = function(e) NULL)
    if (!is.null(en2_res)) return(en2_res)
  }

  # Path 2: Faithful R Matern-3/2 GP-Renewal Laplace Fallback (offline-capable)
  backend_lbl <- if (tolower(backend) == "laplace") {
    "EpiNow2-style GP-Renewal (R Matern-3/2 Laplace; selected via --epinow2-backend laplace)"
  } else {
    "EpiNow2-style GP-Renewal (R Matern-3/2 Laplace fallback; EpiNow2 pkg not installed)"
  }

  # Construct exact Matern-3/2 covariance matrix on 1:Tn and Karhunen-Loeve basis
  dmat <- abs(outer(seq_len(Tn), seq_len(Tn), "-"))
  u_mat <- sqrt(3) * dmat / gp_ls
  K_mat <- (gp_sd^2) * (1 + u_mat) * exp(-u_mat)
  eig_K <- eigen(K_mat, symmetric = TRUE)
  M <- min(10L, max(2L, sum(eig_K$values > 1e-4 * eig_K$values[1])))
  Phi <- eig_K$vectors[, seq_len(M), drop = FALSE] %*% diag(sqrt(eig_K$values[seq_len(M)]), nrow = M, ncol = M)

  n_pad <- max(S_gt, D_len) + 2L
  mean_gt <- sum(seq_len(S_gt) * w_gt)
  y_ex_obs <- pmax(0, y_tot - base_lvl)
  y_fit_counts <- round(pmax(0, y_tot[fit_start_idx:Tn]))
  init_seed <- max(1.0, mean(y_ex_obs[fit_start_idx:min(Tn, fit_start_idx + 4L)]))
  cap_val <- 20 * max(1e5, sum(pmax(0, y_tot)))

  sim_gp_ren <- function(par_vec, H_fwd = 0L, rw_steps = NULL) {
    mu_R <- par_vec[1]
    I0   <- exp(par_vec[2])
    z    <- par_vec[3:(2L + M)]

    log_rt_obs <- pmin(log(6.0), pmax(log(0.1), mu_R + as.vector(Phi %*% z)))
    rt_obs <- exp(log_rt_obs)

    if (H_fwd > 0L) {
      log_rt_last <- mean(tail(log_rt_obs, min(3L, length(log_rt_obs))))
      if (is.null(rw_steps)) rw_steps <- numeric(H_fwd)
      log_rt_fc <- pmin(log(6.0), pmax(log(0.1), log_rt_last + rw_steps))
      rt_all <- c(rt_obs, exp(log_rt_fc))
    } else {
      rt_all <- rt_obs
    }
    T_all <- length(rt_all)

    I_inf <- numeric(n_pad + T_all)
    r0 <- min(0.45, max(-0.25, (rt_obs[fit_start_idx] - 1) / max(1.0, mean_gt)))
    seed_t <- seq(0, n_pad - 1L)
    I_inf[seq_len(n_pad)] <- I0 * exp(r0 * seed_t)

    for (t in seq_len(T_all)) {
      idx <- n_pad + t
      lam <- sum(w_gt * I_inf[(idx - 1L):(idx - S_gt)])
      I_inf[idx] <- min(cap_val, max(1e-8, rt_all[t] * lam))
    }

    exp_ex <- numeric(T_all)
    for (t in seq_len(T_all)) {
      idx <- n_pad + t
      exp_ex[t] <- sum(w_delay * I_inf[idx:(idx - D_len + 1L)])
    }
    list(
      rt = rt_all,
      latent_inf = I_inf[(n_pad + 1L):(n_pad + T_all)],
      exp_cases_ex = exp_ex,
      exp_cases_tot = base_lvl + exp_ex
    )
  }

  neg_logpost <- function(par_vec) {
    if (any(!is.finite(par_vec))) return(1e12)
    mu_R <- par_vec[1]
    log_I0 <- par_vec[2]
    z <- par_vec[3:(2L + M)]
    phi <- exp(par_vec[M + 3L])
    if (mu_R < log(0.15) || mu_R > log(5.0) || log_I0 < -8 || log_I0 > 14 || phi < 2 || phi > 3000) return(1e12)

    s <- sim_gp_ren(par_vec, H_fwd = 0L)
    mu_fit <- pmax(s$exp_cases_tot[fit_start_idx:Tn], 1e-6)
    if (any(!is.finite(mu_fit))) return(1e12)

    ll <- sum(dnbinom(y_fit_counts, mu = mu_fit, size = phi, log = TRUE))
    lp <- sum(dnorm(z, 0, 1, log = TRUE)) +
      dnorm(mu_R, log(prior_r0_mean), prior_r0_sd, log = TRUE) +
      dnorm(log_I0, log(init_seed), 2.5, log = TRUE) +
      dnorm(par_vec[M + 3L], log(40), 1.5, log = TRUE)
    val <- -(ll + lp)
    if (!is.finite(val)) 1e12 else val
  }

  p_init <- c(log(1.3), log(init_seed), rep(0, M), log(40))
  opt <- optim(p_init, neg_logpost, method = "BFGS", control = list(maxit = 250))
  if (opt$convergence != 0L || !is.finite(opt$value)) {
    o_nm <- optim(p_init, neg_logpost, method = "Nelder-Mead", control = list(maxit = 1200))
    opt <- optim(o_nm$par, neg_logpost, method = "BFGS", control = list(maxit = 300))
  }

  H_mat <- tryCatch(numDeriv::hessian(neg_logpost, opt$par), error = function(e) diag(M + 3L) * 10)
  H_mat <- 0.5 * (H_mat + t(H_mat))
  ev <- eigen(H_mat, symmetric = TRUE)
  Sig <- ev$vectors %*% diag(1 / pmax(ev$values, 1e-2)) %*% t(ev$vectors)
  draws <- MASS::mvrnorm(B, mu = opt$par, Sigma = Sig)

  rt_obs_mat <- matrix(NA_real_, B, Tn)
  inf_obs_mat <- matrix(NA_real_, B, Tn)
  exp_obs_mat <- matrix(NA_real_, B, Tn)
  fc_cases_mat <- if (horizon > 0L) matrix(0, B, horizon) else NULL
  fc_rt_mat <- if (horizon > 0L) matrix(NA_real_, B, horizon) else NULL

  for (b in seq_len(B)) {
    p_b <- draws[b, ]
    p_b[1] <- min(log(4.8), max(log(0.2), p_b[1]))
    p_b[2] <- min(13.5, max(-7.5, p_b[2]))
    phi_b <- min(2500, max(3.0, exp(p_b[M + 3L])))
    rw_b <- if (horizon > 0L) cumsum(rnorm(horizon, 0, rw_fc_sd)) else NULL
    sb <- sim_gp_ren(p_b, H_fwd = horizon, rw_steps = rw_b)
    rt_obs_mat[b, ] <- sb$rt[seq_len(Tn)]
    inf_obs_mat[b, ] <- sb$latent_inf[seq_len(Tn)]
    exp_obs_mat[b, ] <- sb$exp_cases_ex[seq_len(Tn)]
    if (horizon > 0L) {
      fc_idx <- (Tn + 1L):(Tn + horizon)
      fc_rt_mat[b, ] <- sb$rt[fc_idx]
      mu_fc <- pmin(cap_val, pmax(1e-6, sb$exp_cases_ex[fc_idx]))
      fc_cases_mat[b, ] <- pmin(cap_val, rnbinom(horizon, mu = mu_fc, size = phi_b))
    }
  }

  # Mask pre-outbreak days before fit_start_idx as NA for clean Rt reporting
  if (fit_start_idx > 1L) {
    rt_obs_mat[, seq_len(fit_start_idx - 1L)] <- NA_real_
  }

  tbl <- data.table::data.table(
    date = dates,
    epinow2_rt_med = round(apply(rt_obs_mat, 2, median, na.rm = TRUE), 3),
    epinow2_rt_lo50 = round(apply(rt_obs_mat, 2, quantile, 0.25, na.rm = TRUE), 3),
    epinow2_rt_hi50 = round(apply(rt_obs_mat, 2, quantile, 0.75, na.rm = TRUE), 3),
    epinow2_rt_lo95 = round(apply(rt_obs_mat, 2, quantile, 0.025, na.rm = TRUE), 3),
    epinow2_rt_hi95 = round(apply(rt_obs_mat, 2, quantile, 0.975, na.rm = TRUE), 3),
    epinow2_latent_inf_med = round(apply(inf_obs_mat, 2, median, na.rm = TRUE), 2),
    epinow2_exp_cases_med = round(apply(exp_obs_mat, 2, median, na.rm = TRUE), 2)
  )

  valid_idx <- which(is.finite(tbl$epinow2_rt_med) & tbl$epinow2_rt_med > 0)
  last_ok <- if (length(valid_idx) > 0L) tail(valid_idx, 1L) else Tn
  latest_rt <- list(
    med = tbl$epinow2_rt_med[last_ok],
    lo95 = tbl$epinow2_rt_lo95[last_ok],
    hi95 = tbl$epinow2_rt_hi95[last_ok],
    date = tbl$date[last_ok]
  )

  list(
    backend = backend_lbl,
    conv = opt$convergence,
    table = tbl,
    fc_cases_mat = fc_cases_mat,
    fc_rt_mat = fc_rt_mat,
    latest_rt = latest_rt,
    prior_spec = prior_spec
  )
}
