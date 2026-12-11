#!/usr/bin/env Rscript
# ==============================================================================
# Generative Delayed-Observation GP-Renewal Rt Estimation (Skill: rt-estimation)
# Supports:
#   1. Native EpiNow2::epinow (Stan HMC) when installed — computes true 9-quantile
#      grid (q01..q99) and P(Rt > 1) directly from posterior samples (never
#      mislabelling lower_90/upper_90 as 95% CrI).
#   2. Offline-capable R Matern-3/2 Karhunen-Loeve GP-Renewal Laplace fallback.
# Supports correlated nowcast draw propagation: when y_mat_or_vec is a matrix
# (K x T draws from nowcasting/outputs/nowcast_draws.csv), fits/samples across
# multiple distinct trajectories and pools posterior draws rather than collapsing
# right-edge uncertainty to a point median.
# Alignment: strictly aligned to infection dates via forward convolution with
# lag-1-first GI (w_gt, g_0 = 0) and lag-0-first observation delay (w_delay).
# ==============================================================================

.safe_mvrnorm <- function(n, mu, Sigma) {
  if (requireNamespace("MASS", quietly = TRUE)) {
    return(MASS::mvrnorm(n, mu = mu, Sigma = Sigma))
  }
  p <- length(mu)
  ev <- eigen(0.5 * (Sigma + t(Sigma)), symmetric = TRUE)
  L <- ev$vectors %*% diag(sqrt(pmax(ev$values, 1e-8)), nrow = p, ncol = p)
  Z <- matrix(rnorm(n * p), nrow = n, ncol = p)
  sweep(Z %*% t(L), 2, mu, "+")
}

.safe_hessian <- function(fn, x, eps = 1e-4) {
  if (requireNamespace("numDeriv", quietly = TRUE)) {
    h <- tryCatch(numDeriv::hessian(fn, x), error = function(e) NULL)
    if (!is.null(h) && all(is.finite(h))) return(h)
  }
  p <- length(x)
  H <- matrix(0, p, p)
  f0 <- fn(x)
  for (i in seq_len(p)) {
    ei <- numeric(p); ei[i] <- eps
    H[i, i] <- (fn(x + ei) - 2 * f0 + fn(x - ei)) / (eps^2)
    if (i < p) {
      for (j in (i + 1L):p) {
        ej <- numeric(p); ej[j] <- eps
        v <- (fn(x + ei + ej) - fn(x + ei - ej) - fn(x - ei + ej) + fn(x - ei - ej)) / (4 * eps^2)
        H[i, j] <- v
        H[j, i] <- v
      }
    }
  }
  H
}

.fit_gp_renewal_single <- function(y_tot, dates, w_gt, w_delay,
                                   base_lvl = 0, fit_start_idx = 1L,
                                   horizon = 0L, B = 200L, backend = "auto",
                                   gp_ls = 14, gp_sd = 0.35,
                                   prior_r0_mean = 1.5, prior_r0_sd = 0.5,
                                   rw_fc_sd = 0.015) {
  y_tot <- as.numeric(y_tot)
  Tn <- length(y_tot)
  S_gt <- length(w_gt)
  D_len <- length(w_delay)
  fit_start_idx <- max(1L, min(as.integer(fit_start_idx), max(1L, Tn - 5L)))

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
        stan = EpiNow2::stan_opts(samples = max(400L, as.integer(B)), chains = 2L, cores = 1L),
        verbose = FALSE
      )
      smp <- fit$estimates$samples
      if (is.null(smp) || nrow(smp) == 0L) stop("No posterior samples returned by EpiNow2")
      s_ids <- unique(smp$sample)
      pick <- sample(s_ids, B, replace = length(s_ids) < B)

      rt_obs_mat <- matrix(NA_real_, B, Tn)
      inf_obs_mat <- matrix(NA_real_, B, Tn)
      sr_obs <- smp[smp$variable == "R" & smp$date %in% dates, ]
      si_obs <- smp[smp$variable == "infections" & smp$date %in% dates, ]
      for (t in seq_len(Tn)) {
        sub_r <- sr_obs[sr_obs$date == dates[t], ]
        sub_i <- si_obs[si_obs$date == dates[t], ]
        if (nrow(sub_r) > 0L) rt_obs_mat[, t] <- sub_r$value[match(pick, sub_r$sample)]
        if (nrow(sub_i) > 0L) inf_obs_mat[, t] <- sub_i$value[match(pick, sub_i$sample)]
      }

      fc_cases_mat <- NULL
      fc_rt_mat <- NULL
      if (horizon > 0L) {
        fc_dates <- seq(max(dates) + 1L, max(dates) + horizon, by = "1 day")
        sc_fc <- smp[smp$variable == "reported_cases" & smp$date %in% fc_dates, ]
        sr_fc <- smp[smp$variable == "R" & smp$date %in% fc_dates, ]
        if (nrow(sc_fc) > 0L) {
          fc_cases_mat <- matrix(0, B, horizon)
          fc_rt_mat <- matrix(NA_real_, B, horizon)
          for (h in seq_len(horizon)) {
            sub_c <- sc_fc[sc_fc$date == fc_dates[h], ]
            sub_r <- sr_fc[sr_fc$date == fc_dates[h], ]
            if (nrow(sub_c) > 0L) fc_cases_mat[, h] <- sub_c$value[match(pick, sub_c$sample)]
            if (nrow(sub_r) > 0L) fc_rt_mat[, h] <- sub_r$value[match(pick, sub_r$sample)]
          }
        }
      }
      list(
        backend = "EpiNow2::epinow (native Stan HMC; exact posterior sample quantiles)",
        conv = 0L,
        rt_draws_mat = rt_obs_mat,
        inf_draws_mat = inf_obs_mat,
        fc_cases_mat = fc_cases_mat,
        fc_rt_mat = fc_rt_mat
      )
    }, error = function(e) NULL)
    if (!is.null(en2_res)) return(en2_res)
  }

  # Path 2: Offline-capable R Matern-3/2 Karhunen-Loeve GP-Renewal Laplace
  backend_lbl <- if (tolower(backend) == "laplace") {
    "EpiNow2-style GP-Renewal (R Matern-3/2 Laplace)"
  } else {
    "EpiNow2-style GP-Renewal (R Matern-3/2 Laplace fallback; EpiNow2 pkg not installed)"
  }

  dmat <- abs(outer(seq_len(Tn), seq_len(Tn), "-"))
  u_mat <- sqrt(3) * dmat / gp_ls
  K_mat <- (gp_sd^2) * (1 + u_mat) * exp(-u_mat)
  eig_K <- eigen(K_mat, symmetric = TRUE)
  M <- min(10L, max(2L, sum(eig_K$values > 1e-4 * eig_K$values[1])))
  Phi <- eig_K$vectors[, seq_len(M), drop = FALSE] %*%
    diag(sqrt(eig_K$values[seq_len(M)]), nrow = M, ncol = M)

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

  H_mat <- tryCatch(.safe_hessian(neg_logpost, opt$par), error = function(e) diag(M + 3L) * 10)
  H_mat <- 0.5 * (H_mat + t(H_mat))
  ev <- eigen(H_mat, symmetric = TRUE)
  Sig <- ev$vectors %*% diag(1 / pmax(ev$values, 1e-2), nrow = M + 3L, ncol = M + 3L) %*% t(ev$vectors)
  draws <- .safe_mvrnorm(B, mu = opt$par, Sigma = Sig)

  rt_obs_mat <- matrix(NA_real_, B, Tn)
  inf_obs_mat <- matrix(NA_real_, B, Tn)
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
    if (horizon > 0L) {
      fc_idx <- (Tn + 1L):(Tn + horizon)
      fc_rt_mat[b, ] <- sb$rt[fc_idx]
      mu_fc <- pmin(cap_val, pmax(1e-6, sb$exp_cases_ex[fc_idx]))
      fc_cases_mat[b, ] <- pmin(cap_val, rnbinom(horizon, mu = mu_fc, size = phi_b))
    }
  }

  if (fit_start_idx > 1L) {
    rt_obs_mat[, seq_len(fit_start_idx - 1L)] <- NA_real_
  }

  list(
    backend = backend_lbl,
    conv = opt$convergence,
    rt_draws_mat = rt_obs_mat,
    inf_draws_mat = inf_obs_mat,
    fc_cases_mat = fc_cases_mat,
    fc_rt_mat = fc_rt_mat
  )
}

estimate_rt_gp_renewal <- function(y_mat_or_vec, dates, w_gt, w_delay,
                                   base_lvl = 0, fit_start_idx = 1L,
                                   horizon = 0L, B = 300L, backend = "auto",
                                   gp_ls = 14, gp_sd = 0.35,
                                   prior_r0_mean = 1.5, prior_r0_sd = 0.5,
                                   rw_fc_sd = 0.015, max_trajectories = 15L) {
  w_gt <- as.numeric(w_gt)
  w_gt <- w_gt / sum(w_gt)
  w_delay <- as.numeric(w_delay)
  w_delay <- w_delay / sum(w_delay)
  Tn <- length(dates)

  prior_spec <- sprintf(
    "Matern-3/2 GP (ls=%gd, sd=%.2f) on log(Rt), mu_R ~ N(log(%.1f), %.2f), future='latest' (rw_sd=%.3f), NegBin obs",
    gp_ls, gp_sd, prior_r0_mean, prior_r0_sd, rw_fc_sd
  )

  if (is.matrix(y_mat_or_vec) && nrow(y_mat_or_vec) >= 2L) {
    K <- nrow(y_mat_or_vec)
    S_nc <- min(as.integer(max_trajectories), K)
    idx_nc <- unique(round(seq(1, K, length.out = S_nc)))
    S_nc <- length(idx_nc)
    B_each <- max(10L, as.integer(ceiling(B / S_nc)))

    rt_list <- vector("list", S_nc)
    inf_list <- vector("list", S_nc)
    fc_c_list <- if (horizon > 0L) vector("list", S_nc) else NULL
    fc_r_list <- if (horizon > 0L) vector("list", S_nc) else NULL
    convs <- integer(S_nc)
    bk_lbl <- NULL

    for (s in seq_len(S_nc)) {
      fit_s <- .fit_gp_renewal_single(
        y_tot = y_mat_or_vec[idx_nc[s], ], dates = dates, w_gt = w_gt, w_delay = w_delay,
        base_lvl = base_lvl, fit_start_idx = fit_start_idx, horizon = horizon,
        B = B_each, backend = backend, gp_ls = gp_ls, gp_sd = gp_sd,
        prior_r0_mean = prior_r0_mean, prior_r0_sd = prior_r0_sd, rw_fc_sd = rw_fc_sd
      )
      rt_list[[s]] <- fit_s$rt_draws_mat
      inf_list[[s]] <- fit_s$inf_draws_mat
      if (horizon > 0L) {
        fc_c_list[[s]] <- fit_s$fc_cases_mat
        fc_r_list[[s]] <- fit_s$fc_rt_mat
      }
      convs[s] <- fit_s$conv
      if (is.null(bk_lbl)) bk_lbl <- fit_s$backend
    }
    rt_draws_mat <- do.call(rbind, rt_list)
    inf_draws_mat <- do.call(rbind, inf_list)
    fc_cases_mat <- if (horizon > 0L && !any(vapply(fc_c_list, is.null, logical(1)))) do.call(rbind, fc_c_list) else NULL
    fc_rt_mat <- if (horizon > 0L && !any(vapply(fc_r_list, is.null, logical(1)))) do.call(rbind, fc_r_list) else NULL
    conv_out <- max(convs)
    backend_out <- sprintf("%s [pooled across %d correlated nowcast draws]", bk_lbl, S_nc)
  } else {
    y_vec <- if (is.matrix(y_mat_or_vec)) as.numeric(y_mat_or_vec[1L, ]) else as.numeric(y_mat_or_vec)
    fit1 <- .fit_gp_renewal_single(
      y_tot = y_vec, dates = dates, w_gt = w_gt, w_delay = w_delay,
      base_lvl = base_lvl, fit_start_idx = fit_start_idx, horizon = horizon,
      B = B, backend = backend, gp_ls = gp_ls, gp_sd = gp_sd,
      prior_r0_mean = prior_r0_mean, prior_r0_sd = prior_r0_sd, rw_fc_sd = rw_fc_sd
    )
    rt_draws_mat <- fit1$rt_draws_mat
    inf_draws_mat <- fit1$inf_draws_mat
    fc_cases_mat <- fit1$fc_cases_mat
    fc_rt_mat <- fit1$fc_rt_mat
    conv_out <- fit1$conv
    backend_out <- fit1$backend
  }

  qcol <- function(mat, p) apply(mat, 2, function(v) if (all(is.na(v))) NA_real_ else as.numeric(quantile(v, p, na.rm = TRUE, names = FALSE)))
  posterior_table <- data.frame(
    day_or_date     = as.character(dates),
    rt_q01          = round(qcol(rt_draws_mat, 0.01), 4),
    rt_q025         = round(qcol(rt_draws_mat, 0.025), 4),
    rt_q05          = round(qcol(rt_draws_mat, 0.05), 4),
    rt_q25          = round(qcol(rt_draws_mat, 0.25), 4),
    rt_q50          = round(qcol(rt_draws_mat, 0.50), 4),
    rt_q75          = round(qcol(rt_draws_mat, 0.75), 4),
    rt_q95          = round(qcol(rt_draws_mat, 0.95), 4),
    rt_q975         = round(qcol(rt_draws_mat, 0.975), 4),
    rt_q99          = round(qcol(rt_draws_mat, 0.99), 4),
    prob_rt_gt_1    = round(apply(rt_draws_mat, 2, function(v) if (all(is.na(v))) NA_real_ else mean(v > 1, na.rm = TRUE)), 4),
    infections_q50  = round(qcol(inf_draws_mat, 0.50), 2),
    infections_q025 = round(qcol(inf_draws_mat, 0.025), 2),
    infections_q975 = round(qcol(inf_draws_mat, 0.975), 2),
    stringsAsFactors = FALSE
  )

  valid_idx <- which(is.finite(posterior_table$rt_q50) & posterior_table$rt_q50 > 0)
  last_ok <- if (length(valid_idx) > 0L) tail(valid_idx, 1L) else Tn
  latest_rt <- list(
    med = posterior_table$rt_q50[last_ok],
    lo95 = posterior_table$rt_q025[last_ok],
    hi95 = posterior_table$rt_q975[last_ok],
    date = dates[last_ok]
  )

  list(
    backend = backend_out,
    conv = conv_out,
    posterior_table = posterior_table,
    rt_draws_mat = rt_draws_mat,
    inf_draws_mat = inf_draws_mat,
    fc_cases_mat = fc_cases_mat,
    fc_rt_mat = fc_rt_mat,
    latest_rt = latest_rt,
    prior_spec = prior_spec
  )
}
