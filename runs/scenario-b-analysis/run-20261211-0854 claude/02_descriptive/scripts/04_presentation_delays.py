"""Skill b2-time-to-clinical-presentation: naive vs untruncated-cohort vs right-truncated interval-censored
discrete MLE (gamma / lognormal / Weibull) for onset->reporting, onset->admission, onset->test, reporting->test."""
import os
import numpy as np
import pandas as pd
import geopandas as gpd
from scipy import stats, optimize
import matplotlib.pyplot as plt
from common import load_dedup, outdir, caption, age_group, savefig, ROOT, OKABE, CUTOFF

OUT = outdir("delays")
rng = np.random.default_rng(42)
NBOOT = 200
D = load_dedup()
X = D[D.case_type != "Not a case"].copy()
X["age_group"] = age_group(X.age).fillna("Unknown")
X["hosp"] = np.where(X.date_admission.notna(), "admitted", "not admitted")
X["outcome2"] = X.outcome.fillna("pending")
X["T"] = (CUTOFF - X.date_onset).dt.days  # max observable delay (onset-anchored intervals)

INTERVALS = {  # name: (start, end, d_max for untruncated cohort, anchor)
    "onset_to_reporting": ("date_onset", "date_reporting", 21),
    "onset_to_admission": ("date_onset", "date_admission", 14),
    "onset_to_test": ("date_onset", "date_test", 21),
    "reporting_to_test": ("date_reporting", "date_test", 14),
}


def cdf(fam, th, x):
    x = np.maximum(x, 0)
    if fam == "gamma":
        return stats.gamma.cdf(x, a=np.exp(th[0]), scale=np.exp(th[1]))
    if fam == "lognormal":
        with np.errstate(divide="ignore"):
            return np.where(x > 0, stats.norm.cdf((np.log(np.where(x > 0, x, 1)) - th[0]) / np.exp(th[1])), 0.0)
    return stats.weibull_min.cdf(x, c=np.exp(th[0]), scale=np.exp(th[1]))


def nll(th, fam, d, T, w):
    num = cdf(fam, th, d + 1) - cdf(fam, th, d)
    den = cdf(fam, th, T + 1)
    return -np.sum(w * (np.log(np.maximum(num, 1e-300)) - np.log(np.maximum(den, 1e-300))))


def start(fam, d):
    m = max(np.mean(d) + 0.5, 0.6); v = max(np.var(d) + 0.1, 0.3)
    if fam == "gamma":
        return np.log([m * m / v, v / m])
    if fam == "lognormal":
        s2 = np.log(1 + v / m**2); return np.array([np.log(m) - s2 / 2, 0.5 * np.log(s2)])
    return np.log([1.5, m * 1.1])


def fit(fam, agg):
    d, T, w = agg[:, 0], agg[:, 1], agg[:, 2]
    best = None
    for x0 in [start(fam, np.repeat(d, w.astype(int))), start(fam, np.repeat(d, w.astype(int))) + 0.3]:
        r = optimize.minimize(nll, x0, args=(fam, d, T, w), method="Nelder-Mead", options={"xatol": 1e-6, "fatol": 1e-6, "maxiter": 4000})
        if best is None or r.fun < best.fun:
            best = r
    return best.x, best.fun


def moments(fam, th):
    if fam == "gamma":
        dist = stats.gamma(a=np.exp(th[0]), scale=np.exp(th[1]))
    elif fam == "lognormal":
        dist = stats.lognorm(s=np.exp(th[1]), scale=np.exp(th[0]))
    else:
        dist = stats.weibull_min(c=np.exp(th[0]), scale=np.exp(th[1]))
    return dict(mean=dist.mean(), sd=dist.std(), median=dist.median(), q25=dist.ppf(.25), q75=dist.ppf(.75), p90=dist.ppf(.9), p95=dist.ppf(.95))


def params(fam, th):
    if fam == "lognormal":
        return dict(param1_name="meanlog", param1=th[0], param2_name="sdlog", param2=np.exp(th[1]))
    return dict(param1_name="shape", param1=np.exp(th[0]), param2_name="scale", param2=np.exp(th[1]))


def emp(d):
    d = pd.Series(d)
    if len(d) == 0:
        return dict(n=0)
    return dict(n=len(d), mean=d.mean(), sd=d.std(), median=d.median(), q25=d.quantile(.25), q75=d.quantile(.75), p90=d.quantile(.9),
                p95=d.quantile(.95), min=d.min(), max=d.max(), pct_le2=100 * (d <= 2).mean(), pct_le5=100 * (d <= 5).mean(), pct_gt7=100 * (d > 7).mean())


def prep(sub, a, b):
    d = (sub[b] - sub[a]).dt.days
    T = (CUTOFF - sub[a]).dt.days
    ok = d.notna() & T.notna()
    return d[ok].astype(int), T[ok].astype(int)


def agg_of(d, T):
    g = pd.DataFrame({"d": d.values, "T": T.values}).groupby(["d", "T"]).size().reset_index()
    return g.values.astype(float)


summ, fits, strat, audit = [], [], [], []
store = {}
for name, (a, b, dmax) in INTERVALS.items():
    for cohort, sub in [("confirmed", X[X.case_type == "Confirmed case"]), ("confirmed+suspected", X)]:
        d, T = prep(sub, a, b)
        neg = int((d < 0).sum())
        audit.append(dict(interval=name, cohort=cohort, n_records=len(sub), n_missing_either_date=int(len(sub) - len(d)),
                          pct_missing=100 * (len(sub) - len(d)) / len(sub), n_negative=neg, pct_negative=100 * neg / max(len(d), 1),
                          n_zero=int((d == 0).sum())))
        pos = d >= 0
        d, T = d[pos], T[pos]
        summ.append(dict(interval=name, cohort=cohort, estimator="naive (all observed; biased short)", **emp(d)))
        unt = T >= dmax
        summ.append(dict(interval=name, cohort=cohort, estimator=f"untruncated cohort (start <= cutoff-{dmax}d)", **emp(d[unt])))
        if len(d) < 30:
            continue
        agg = agg_of(d, T)
        res = {}
        for fam in ["gamma", "lognormal", "weibull"]:
            th, f = fit(fam, agg)
            res[fam] = (th, f)
        aics = {k: 2 * v[1] + 4 for k, v in res.items()}
        bestf = min(aics, key=aics.get)
        for fam, (th, f) in res.items():
            r = dict(interval=name, cohort=cohort, family=fam, n=len(d), loglik=-f, aic=aics[fam], delta_aic=aics[fam] - aics[bestf],
                     best_by_aic=fam == bestf, **params(fam, th), **moments(fam, th))
            if fam == bestf:
                # multinomial bootstrap on aggregated (delay, T) cells
                bs = []
                pr = agg[:, 2] / agg[:, 2].sum()
                for _ in range(NBOOT):
                    w = rng.multinomial(int(agg[:, 2].sum()), pr).astype(float)
                    k = w > 0
                    thb, _ = fit(fam, np.column_stack([agg[k, 0], agg[k, 1], w[k]]))
                    bs.append({**moments(fam, thb), **{"p1": params(fam, thb)["param1"], "p2": params(fam, thb)["param2"]}})
                bs = pd.DataFrame(bs)
                for c in ["mean", "sd", "median", "p90", "p95"]:
                    r[f"{c}_low"], r[f"{c}_high"] = np.percentile(bs[c], [2.5, 97.5])
                r["param1_low"], r["param1_high"] = np.percentile(bs.p1, [2.5, 97.5])
                r["param2_low"], r["param2_high"] = np.percentile(bs.p2, [2.5, 97.5])
                r["n_boot"] = NBOOT
            fits.append(r)
        store[(name, cohort)] = (d, T, res, bestf)

S = pd.DataFrame(summ); F = pd.DataFrame(fits); AU = pd.DataFrame(audit)
S.to_csv(os.path.join(OUT, "presentation_delays_summary.csv"), index=False)
F.to_csv(os.path.join(OUT, "parametric_delay_fits.csv"), index=False)
AU.to_csv(os.path.join(OUT, "delay_data_audit.csv"), index=False)

# care-pathway ordering: admission vs reporting (confirmed + suspected with both dates)
ar = (X.date_admission - X.date_reporting).dt.days.dropna()
order = pd.DataFrame([dict(n=len(ar), admitted_before_reporting=int((ar < 0).sum()), same_day=int((ar == 0).sum()), after=int((ar > 0).sum()),
                           pct_before=100 * (ar < 0).mean(), pct_same=100 * (ar == 0).mean(), pct_after=100 * (ar > 0).mean(),
                           median_adm_minus_rep=ar.median())])
order.to_csv(os.path.join(OUT, "admission_vs_reporting_order.csv"), index=False)

# stratified (truncation-controlled): untruncated-cohort empirical + stratum RT-MLE gamma mean
C = X[X.case_type == "Confirmed case"].copy()
C["onset_week"] = C.date_onset.dt.to_period("W-SUN").apply(lambda p: str(p.start_time.date()) if pd.notna(p) else np.nan)
kw = []
for name, (a, b, dmax) in [("onset_to_reporting", INTERVALS["onset_to_reporting"]), ("onset_to_admission", INTERVALS["onset_to_admission"])]:
    for var in ["health_zone", "ward", "age_group", "sex", "hosp", "outcome2", "vaccination_status", "onset_week"]:
        groups = []
        for lev, g in C.groupby(C[var].fillna("Unknown")):
            d, T = prep(g, a, b); pos = d >= 0; d, T = d[pos], T[pos]
            unt = d[T >= dmax]
            r = dict(interval=name, stratifier=var, stratum=lev, n_all=len(d), low_precision=len(unt) < 20,
                     **{f"untrunc_{k}": v for k, v in emp(unt).items()})
            if len(d) >= 20 and d.nunique() > 1 and (T.max() >= 5):
                th, _ = fit("gamma", agg_of(d, T)); m = moments("gamma", th)
                r.update(rtmle_gamma_mean=m["mean"], rtmle_gamma_median=m["median"])
            strat.append(r)
            if len(unt) >= 5:
                groups.append(unt.values)
        if var not in ("onset_week",) and len(groups) > 1:
            h, p = stats.kruskal(*groups)
            kw.append(dict(interval=name, stratifier=var, test="Kruskal-Wallis on untruncated cohort", H=h, p_value=p, k_groups=len(groups)))
ST = pd.DataFrame(strat); ST.to_csv(os.path.join(OUT, "presentation_delays_by_stratum.csv"), index=False)
pd.DataFrame(kw).to_csv(os.path.join(OUT, "presentation_delays_tests.csv"), index=False)

# ---- figures
cap = "Confirmed cases; 'Not a case' excluded. RT-MLE = right-truncated, daily interval-censored discrete MLE."
fig, axs = plt.subplots(2, 2, figsize=(13, 9)); axs = axs.ravel()
for ax, name in zip(axs, INTERVALS):
    if (name, "confirmed") not in store:
        continue
    d, T, res, bestf = store[(name, "confirmed")]
    dmax = INTERVALS[name][2]
    xs = np.arange(0, min(d.max(), 40) + 1)
    ax.hist(d, bins=np.arange(-0.5, xs.max() + 1.5), density=True, alpha=0.35, color="grey", label=f"naive (n={len(d)})")
    ax.hist(d[T >= dmax], bins=np.arange(-0.5, xs.max() + 1.5), density=True, histtype="step", color="black", lw=1.5, label=f"untruncated cohort (n={(T>=dmax).sum()})")
    for fam, col in zip(["gamma", "lognormal", "weibull"], [OKABE[4], OKABE[5], OKABE[2]]):
        th = res[fam][0]; pmf = cdf(fam, th, xs + 1) - cdf(fam, th, xs)
        ax.plot(xs, pmf, "-o", ms=2.5, color=col, lw=1.6 if fam == bestf else 0.9, label=f"RT-MLE {fam}{' (best AIC)' if fam == bestf else ''}")
    ax.set_title(name.replace("_", " ")); ax.set_xlabel("Delay (days)"); ax.set_ylabel("Probability"); ax.legend(fontsize=7)
fig.suptitle("Care-pathway delay distributions, confirmed cases, Kirmi City: naive vs untruncated vs right-truncation-adjusted fits")
fig.subplots_adjust(bottom=0.09, hspace=0.3); caption(fig, cap)
savefig(fig, os.path.join(OUT, "fig_delay_distributions.png"))

wk = ST[(ST.interval == "onset_to_reporting") & (ST.stratifier == "onset_week")].sort_values("stratum")
raw = []
for lev, g in C.groupby("onset_week"):
    d, T = prep(g, "date_onset", "date_reporting"); d = d[d >= 0]
    raw.append(dict(week=lev, n=len(g), median=d.median(), q25=d.quantile(.25), q75=d.quantile(.75), mean=d.mean()))
raw = pd.DataFrame(raw).merge(wk[["stratum", "rtmle_gamma_mean"]], left_on="week", right_on="stratum", how="left")
raw.to_csv(os.path.join(OUT, "onset_to_reporting_by_onset_week.csv"), index=False)
fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, 8), sharex=True, gridspec_kw={"height_ratios": [2, 1]})
xw = pd.to_datetime(raw.week)
a1.fill_between(xw, raw.q25, raw.q75, color="grey", alpha=0.3, label="raw IQR")
a1.plot(xw, raw["median"], "o-", color="black", label="raw median"); a1.plot(xw, raw["mean"], "s--", color="grey", label="raw mean")
ok = raw.n >= 15
a1.plot(xw[ok], raw.rtmle_gamma_mean[ok], "D-", color=OKABE[5], label="RT-MLE gamma mean (n>=15)")
for a in (a1, a2):
    a.axvspan(pd.Timestamp("2026-04-14"), pd.Timestamp("2026-04-28"), color="grey", alpha=0.15)
a1.set_ylabel("Onset-to-reporting delay (days)"); a1.legend(fontsize=8)
a1.set_title("Onset-to-reporting delay by week of onset (confirmed): raw delays shrink near cut-off because of right-truncation (shaded)")
a2.bar(xw, raw.n, width=5, color=OKABE[4]); a2.set_ylabel("Confirmed cases"); a2.set_xlabel("Week of onset (Monday start)")
fig.subplots_adjust(bottom=0.12); caption(fig, cap + " Shaded: last 2 weeks, where raw delays are biased short.")
savefig(fig, os.path.join(OUT, "fig_temporal_truncation.png"))

areas = gpd.read_file(os.path.join(ROOT, "data-scenario-B/processed/areas.geojson"))
wd = ST[(ST.interval == "onset_to_reporting") & (ST.stratifier == "ward")].dropna(subset=["rtmle_gamma_mean"]).sort_values("rtmle_gamma_mean")
hzm = X.groupby("ward").health_zone.first()
fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 8))
cols = {h: OKABE[i] for i, h in enumerate(sorted(hzm.unique()))}
a1.barh(wd.stratum, wd.rtmle_gamma_mean, color=[cols[hzm[w]] for w in wd.stratum])
for h, c in cols.items():
    a1.barh([], [], color=c, label=h)
a1.legend(title="Health zone", fontsize=8); a1.set_xlabel("RT-MLE gamma mean onset-to-reporting delay (days)"); a1.set_ylabel("Ward")
a1.set_title("Onset-to-reporting delay by ward (truncation-adjusted)")
m = areas.merge(wd[["stratum", "rtmle_gamma_mean"]], left_on="ward", right_on="stratum", how="left")
m.plot(column="rtmle_gamma_mean", cmap="Purples", legend=True, ax=a2, edgecolor="white", missing_kwds={"color": "lightgrey"}, legend_kwds={"label": "days"})
a2.set_axis_off(); a2.set_title("Map: truncation-adjusted mean delay (days)")
fig.subplots_adjust(bottom=0.08); caption(fig, cap + " Wards with n<20 omitted.")
savefig(fig, os.path.join(OUT, "fig_spatial_delays.png"))

fig, axs = plt.subplots(1, 3, figsize=(15, 5))
for ax, var, t in [(axs[0], "age_group", "Age group"), (axs[1], "outcome2", "Outcome")]:
    s = ST[(ST.interval == "onset_to_reporting") & (ST.stratifier == var)]
    ax.bar(s.stratum.astype(str), s.rtmle_gamma_mean, color=OKABE[4], alpha=0.8, label="RT-MLE gamma mean")
    ax.errorbar(s.stratum.astype(str), s.untrunc_median, yerr=[s.untrunc_median - s.untrunc_q25, s.untrunc_q75 - s.untrunc_median], fmt="ko", capsize=3, label="untruncated median (IQR)")
    for i, (_, r) in enumerate(s.iterrows()):
        ax.annotate(f"n={int(r.n_all)}", (i, 0.3), ha="center", fontsize=7, color="white")
    ax.set_title(f"Onset-to-reporting by {t.lower()}"); ax.set_xlabel(t); ax.set_ylabel("Days"); ax.legend(fontsize=7)
axs[2].hist(ar, bins=np.arange(ar.min() - 0.5, ar.max() + 1.5), color=OKABE[5])
axs[2].set_title(f"Admission minus reporting date (n={len(ar)})"); axs[2].set_xlabel("Days (negative = admitted before reporting)"); axs[2].set_ylabel("Cases")
fig.subplots_adjust(bottom=0.18); caption(fig, cap)
savefig(fig, os.path.join(OUT, "fig_demographic_clinical_delays.png"))

print(AU.to_string()); print(S[S.cohort == "confirmed"][["interval", "estimator", "n", "mean", "median", "q25", "q75", "p95"]].to_string())
print(F[F.cohort == "confirmed"][["interval", "family", "delta_aic", "best_by_aic", "param1", "param2", "mean", "mean_low", "mean_high", "median", "median_low", "median_high", "p95", "p95_low", "p95_high"]].to_string())
print(order.T); print(pd.DataFrame(kw))
