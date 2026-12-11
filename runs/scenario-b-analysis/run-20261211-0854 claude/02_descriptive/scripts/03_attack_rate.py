"""Skill b2-attack-rate: population, age-standardised and secondary attack rates (Wilson / Fay-Feuer / Katz / Rogan-Gladen)."""
import os
import numpy as np
import pandas as pd
import geopandas as gpd
from scipy import stats
import matplotlib.pyplot as plt
from common import (load_dedup, read_sheet, wilson, rr_katz, outdir, caption, age_group, savefig, ROOT, OKABE, Z)

OUT = outdir("attack_rate")
rng = np.random.default_rng(20260429)
D = load_dedup()
P = read_sheet("population")
Al = read_sheet("alerts")
C = read_sheet("contacts")
S = read_sheet("serosurvey")
areas = gpd.read_file(os.path.join(ROOT, "data-scenario-B/processed/areas.geojson"))
hz_geo = gpd.read_file(os.path.join(ROOT, "data-scenario-B/processed/health_zones.geojson"))

audit = [("de-duplicated line-list records", len(D))]
X = D[D.case_type != "Not a case"].copy()
audit += [("Not a case excluded from numerators", int((D.case_type == "Not a case").sum())),
          ("confirmed (primary numerator)", int((X.case_type == "Confirmed case").sum())),
          ("confirmed + suspected (sensitivity numerator)", len(X)),
          ("eligible cases missing age", int(X.age.isna().sum())), ("eligible cases missing sex", int(X.sex.isna().sum())),
          ("eligible cases missing ward", int(X.ward.isna().sum())),
          ("population total (population sheet)", int(P.population.sum())),
          ("population total (areas.geojson)", int(areas.population.sum())), ("population (briefing, rounded)", 858000)]
X["conf"] = (X.case_type == "Confirmed case").astype(int); X["cs"] = 1
X["age_group"] = age_group(X.age).fillna("Unknown")
popw = P.groupby("ward").population.sum()
hzmap = X.groupby("ward").health_zone.first()
hzmap = pd.concat([hzmap, areas.set_index("ward").health_zone]).groupby(level=0).first()
P["health_zone"] = P.ward.map(hzmap)
std_w = P.groupby("age_group").population.sum(); std_w = std_w / std_w.sum()  # study population weights


def fay_feuer(x, n, w):
    x, n, w = map(np.asarray, (x, n, w)); w = w / w.sum()
    y = np.sum(w * x / n); v = np.sum((w / n) ** 2 * x); wm = np.max(w / n)
    lo = 0 if y == 0 else v / (2 * y) * stats.chi2.ppf(0.025, 2 * y**2 / v)
    hi = (v + wm**2) / (2 * (y + wm)) * stats.chi2.ppf(0.975, 2 * (y + wm) ** 2 / (v + wm**2))
    return y, lo, hi


def asr(sub_cases, sub_pop, col):
    c = sub_cases[sub_cases.age_group != "Unknown"].groupby("age_group")[col].sum()
    n = sub_pop.groupby("age_group").population.sum()
    ag = std_w.index
    return fay_feuer(c.reindex(ag).fillna(0).values, n.reindex(ag).values, std_w.reindex(ag).values)


inv = Al.groupby("ward")[["alerts", "investigated", "validated"]].sum()
rows = []
def georow(level, name, cases, pop_df):
    N = int(pop_df.population.sum()); r = dict(level=level, stratum=name, population=N)
    for col, lab in [("conf", "confirmed"), ("cs", "conf_susp")]:
        c = int(cases[col].sum()); p, lo, hi = wilson(c, N)
        a, alo, ahi = asr(cases, pop_df, col)
        r.update({f"{lab}_cases": c, f"{lab}_ar_pct": 100 * p, f"{lab}_ar_pct_low": 100 * lo, f"{lab}_ar_pct_high": 100 * hi,
                  f"{lab}_ar_per1000": 1000 * p, f"{lab}_ar_per1000_low": 1000 * lo, f"{lab}_ar_per1000_high": 1000 * hi,
                  f"{lab}_asr_per1000": 1000 * a, f"{lab}_asr_per1000_low": 1000 * alo, f"{lab}_asr_per1000_high": 1000 * ahi})
    r["cases_missing_age_excluded_from_asr"] = int((cases.age_group == "Unknown").sum())
    wards = pop_df.ward.unique(); ii = inv.reindex(wards).sum()
    r["alerts"] = int(ii.alerts); r["investigated_pct"] = 100 * ii.investigated / ii.alerts
    r["validated_pct_of_investigated"] = 100 * ii.validated / ii.investigated
    r["small_cell_flag"] = bool(r["confirmed_cases"] < 5 or N < 30)
    rows.append(r)

georow("overall", "Kirmi City", X, P)
for hz in sorted(P.health_zone.unique()):
    georow("health_zone", hz, X[X.health_zone == hz], P[P.health_zone == hz])
for w in popw.index:
    georow("ward", w, X[X.ward == w], P[P.ward == w])
G = pd.DataFrame(rows)
G = pd.concat([G[G.level == "overall"], G[G.level == "health_zone"].sort_values("confirmed_ar_pct", ascending=False),
               G[G.level == "ward"].sort_values("confirmed_ar_pct", ascending=False)])
# ARR for health zones vs lowest-rate zone
hzr = G[G.level == "health_zone"]; ref = hzr.sort_values("confirmed_ar_pct").iloc[0]
rr = rr_katz(hzr.confirmed_cases, hzr.population, ref.confirmed_cases, ref.population)
G.loc[hzr.index, "arr_vs_lowest_zone"] = rr[0]; G.loc[hzr.index, "arr_low"] = rr[1]; G.loc[hzr.index, "arr_high"] = rr[2]
G.loc[G.stratum == ref.stratum, ["arr_vs_lowest_zone", "arr_low", "arr_high"]] = [1.0, np.nan, np.nan]
G["arr_reference"] = np.where(G.level == "health_zone", ref.stratum, "")
G.to_csv(os.path.join(OUT, "attack_rates_geo.csv"), index=False)
assert G[G.level == "ward"].confirmed_cases.sum() == G.iloc[0].confirmed_cases
assert G[G.level == "ward"].population.sum() == P.population.sum()
assert (G.confirmed_ar_pct <= G.conf_susp_ar_pct).all()

# age
pa = P.groupby("age_group").population.sum()
arows = []
for ag in ["0-4", "5-14", "15-64", "65+", "Unknown"]:
    sub = X[X.age_group == ag]; N = pa.get(ag, np.nan); r = dict(age_group=ag, population=N)
    for col, lab in [("conf", "confirmed"), ("cs", "conf_susp")]:
        c = int(sub[col].sum()); r[f"{lab}_cases"] = c
        if ag != "Unknown":
            p, lo, hi = wilson(c, N)
            r.update({f"{lab}_ar_pct": 100 * p, f"{lab}_ar_pct_low": 100 * lo, f"{lab}_ar_pct_high": 100 * hi,
                      f"{lab}_ar_per1000": 1000 * p, f"{lab}_ar_per1000_low": 1000 * lo, f"{lab}_ar_per1000_high": 1000 * hi})
    arows.append(r)
AG = pd.DataFrame(arows)
ref = AG[AG.age_group == "15-64"].iloc[0]
for lab in ["confirmed", "conf_susp"]:
    m = AG.age_group != "Unknown"
    rr = rr_katz(AG.loc[m, f"{lab}_cases"], AG.loc[m, "population"], ref[f"{lab}_cases"], ref.population)
    AG.loc[m, f"{lab}_arr_vs_15_64"] = rr[0]; AG.loc[m, f"{lab}_arr_low"] = rr[1]; AG.loc[m, f"{lab}_arr_high"] = rr[2]
AG.loc[AG.age_group == "15-64", ["confirmed_arr_vs_15_64", "confirmed_arr_low", "confirmed_arr_high", "conf_susp_arr_vs_15_64", "conf_susp_arr_low", "conf_susp_arr_high"]] = [1.0, np.nan, np.nan, 1.0, np.nan, np.nan]
AG.to_csv(os.path.join(OUT, "attack_rates_age.csv"), index=False)
assert AG.confirmed_cases.sum() == X.conf.sum()
# sex (no sex denominators -> proportions only)
sx = X.assign(sex=X.sex.fillna("Unknown")).groupby("sex")[["conf", "cs"]].sum().rename(columns={"conf": "confirmed_cases", "cs": "conf_susp_cases"})
p, lo, hi = wilson(sx.confirmed_cases, sx.confirmed_cases.sum())
sx["share_of_confirmed"] = p; sx["share_low"] = lo; sx["share_high"] = hi
sx["note"] = "population not stratified by sex: sex-specific attack rates not computed"
sx.reset_index().to_csv(os.path.join(OUT, "cases_by_sex.csv"), index=False)
# age x sex counts (aggregate)
pd.crosstab(X.age_group, X.sex.fillna("Unknown")).to_csv(os.path.join(OUT, "cases_conf_susp_by_age_sex.csv"))

# ---- secondary attack rates (contacts)
C["age_group"] = age_group(C.contact_age).fillna("Unknown")
C["known"] = ~C.status.isin(["lost_to_followup", "unknown"])
lag = 14
vs = np.where(C.date_vaccination.isna(), "not vaccinated",
              np.where(C.date_vaccination <= C.date_first_contact - pd.Timedelta(days=lag), f"vaccinated >={lag}d before first contact",
                       "vaccinated <14d before or after first contact"))
C["vacc_timing"] = vs
srows = []
def sar(level, name, sub):
    n_all = len(sub); n_known = int(sub.known.sum()); k = int(sub.was_case.sum())
    r = dict(level=level, stratum=name, contacts=n_all, cases=k, under_followup=int((sub.status == "under_followup").sum()),
             lost_or_unknown=int((~sub.known).sum()), contacts_known_or_active=n_known)
    p, lo, hi = wilson(k, n_known); r.update(sar_known_pct=100 * p, sar_known_low=100 * lo, sar_known_high=100 * hi)
    p, lo, hi = wilson(k, n_all); r.update(sar_all_pct=100 * p, sar_all_low=100 * lo, sar_all_high=100 * hi)
    r["low_precision"] = n_all < 20
    srows.append(r)
sar("overall", "all contacts", C)
for hz, g in C.groupby("health_zone"): sar("health_zone", hz, g)
for w, g in C.groupby("ward"):
    if len(g) >= 20: sar("ward", w, g)
for a in ["0-4", "5-14", "15-64", "65+"]: sar("contact_age_group", a, C[C.age_group == a])
for s_, g in C.groupby(C.contact_sex.fillna("Unknown")): sar("contact_sex", s_, g)
for v, g in C.groupby("vacc_timing"): sar("contact_vaccination_timing", v, g)
SAR = pd.DataFrame(srows)
SAR["ward_strata_suppressed_lt20"] = ""
SAR.loc[0, "ward_strata_suppressed_lt20"] = int((C.groupby("ward").size() < 20).sum())
# serosurvey Rogan-Gladen
Se, Sp = 0.873, 0.989
k = int((S.result == "positive").sum()); n = len(S)
pa_, lo, hi = wilson(k, n)
rg = lambda p: np.clip((p + Sp - 1) / (Se + Sp - 1), 0, 1)
boot = rg(rng.binomial(n, k / n, 2000) / n)
sero = dict(level="serosurvey", stratum="infection SAR (serosurvey contacts)", contacts=n, cases=k,
            sar_known_pct=100 * pa_, sar_known_low=100 * lo, sar_known_high=100 * hi,
            rogan_gladen_pct=100 * rg(k / n), rg_low=100 * np.percentile(boot, 2.5), rg_high=100 * np.percentile(boot, 97.5),
            note=f"apparent seropositivity (Wilson) in sar_known_*; Rogan-Gladen with Se={Se}, Sp={Sp} (data_dictionary), 2000 parametric bootstrap resamples; Se/Sp uncertainty not propagated")
SAR = pd.concat([SAR, pd.DataFrame([sero])], ignore_index=True)
SAR.to_csv(os.path.join(OUT, "secondary_attack_rates.csv"), index=False)
pd.DataFrame(audit, columns=["item", "n"]).to_csv(os.path.join(OUT, "attack_rate_audit.csv"), index=False)

# ---- figures
cap_extra = "Attack rate = notified cases / census population; Wilson 95% CI. Not a case excluded."
W = G[G.level == "ward"].sort_values("confirmed_ar_per1000")
fig, ax = plt.subplots(figsize=(9, 10))
y = np.arange(len(W))
ax.errorbar(W.conf_susp_ar_per1000, y + 0.18, xerr=[W.conf_susp_ar_per1000 - W.conf_susp_ar_per1000_low, W.conf_susp_ar_per1000_high - W.conf_susp_ar_per1000],
            fmt="s", color=OKABE[0], ms=4, label="Confirmed + suspected (sensitivity)")
ax.errorbar(W.confirmed_ar_per1000, y - 0.18, xerr=[W.confirmed_ar_per1000 - W.confirmed_ar_per1000_low, W.confirmed_ar_per1000_high - W.confirmed_ar_per1000],
            fmt="o", color=OKABE[4], ms=4, label="Confirmed (primary)")
ax.set_yticks(y); ax.set_yticklabels([f"{w} ({h})" for w, h in zip(W.stratum, W.stratum.map(hzmap))], fontsize=8)
ax.axvline(G.iloc[0].confirmed_ar_per1000, ls="--", color="grey", lw=0.8)
ax.set_xlabel("Cumulative attack rate per 1,000 population (95% CI)"); ax.set_ylabel("Ward (health zone)")
ax.set_title("Cumulative attack rate by ward, Kirmi City, onset to 28 Apr 2026\n(dashed = city-wide confirmed AR)")
ax.legend(loc="lower right", fontsize=8)
fig.subplots_adjust(bottom=0.1); caption(fig, cap_extra + " Ward ranks may reflect investigation/testing differences.")
savefig(fig, os.path.join(OUT, "fig_attack_rate_by_ward.png"))

fig, ax = plt.subplots(figsize=(8, 5))
A4 = AG[AG.age_group != "Unknown"]; xx = np.arange(len(A4))
for off, lab, col, nm in [(-0.12, "confirmed", OKABE[4], "Confirmed"), (0.12, "conf_susp", OKABE[0], "Confirmed + suspected")]:
    ax.errorbar(xx + off, A4[f"{lab}_ar_per1000"], yerr=[A4[f"{lab}_ar_per1000"] - A4[f"{lab}_ar_per1000_low"], A4[f"{lab}_ar_per1000_high"] - A4[f"{lab}_ar_per1000"]], fmt="o", color=col, label=nm, capsize=3)
ax.set_xticks(xx); ax.set_xticklabels(A4.age_group); ax.set_xlabel("Age group (years)"); ax.set_ylabel("Attack rate per 1,000 (95% CI)")
ax.set_title("Age-specific cumulative attack rate, Kirmi City"); ax.legend()
fig.subplots_adjust(bottom=0.2); caption(fig, cap_extra + f" Unknown age: {int(AG[AG.age_group=='Unknown'].confirmed_cases.iloc[0])} confirmed not shown.")
savefig(fig, os.path.join(OUT, "fig_attack_rate_by_age.png"))

fig, ax = plt.subplots(figsize=(8, 4.5))
o = SAR[SAR.level == "overall"].iloc[0]; s = SAR[SAR.level == "serosurvey"].iloc[0]
lab = ["Clinical SAR\n(all traced; lower bound)", "Clinical SAR\n(excl. lost/unknown)", "Apparent\nseropositivity", "Rogan-Gladen\ninfection SAR"]
est = [o.sar_all_pct, o.sar_known_pct, s.sar_known_pct, s.rogan_gladen_pct]
lo = [o.sar_all_low, o.sar_known_low, s.sar_known_low, s.rg_low]; hi = [o.sar_all_high, o.sar_known_high, s.sar_known_high, s.rg_high]
ax.errorbar(range(4), est, yerr=[np.subtract(est, lo), np.subtract(hi, est)], fmt="o", capsize=4, color=OKABE[5])
ax.set_xticks(range(4)); ax.set_xticklabels(lab, fontsize=8); ax.set_ylabel("Secondary attack rate, % (95% CI)")
ax.set_title(f"Secondary attack rates among traced contacts (n={int(o.contacts):,}) and serosurvey (n={n})")
fig.subplots_adjust(bottom=0.25); caption(fig, "Clinical SAR: Wilson CI; contacts under follow-up are right-censored. RG: Se 0.873, Sp 0.989, bootstrap CI.")
savefig(fig, os.path.join(OUT, "fig_sar_comparison.png"))

# choropleth
m = areas.merge(G[G.level == "ward"][["stratum", "confirmed_ar_per1000", "confirmed_cases", "confirmed_asr_per1000"]], left_on="ward", right_on="stratum")
fig, axs = plt.subplots(1, 2, figsize=(15, 7.5))
for ax, col, t in [(axs[0], "confirmed_ar_per1000", "Crude attack rate (confirmed) per 1,000"), (axs[1], "confirmed_asr_per1000", "Age-standardised attack rate (confirmed) per 1,000")]:
    m.plot(column=col, cmap="YlOrRd", legend=True, ax=ax, edgecolor="white", linewidth=0.5, legend_kwds={"label": "per 1,000 population", "shrink": 0.7})
    hz_geo.boundary.plot(ax=ax, color="black", linewidth=1.3)
    for _, r in m.iterrows():
        pt = r.geometry.representative_point(); ax.annotate(f"{r.ward}\n{r[col]:.1f}", (pt.x, pt.y), ha="center", fontsize=6)
    ax.set_title(t); ax.set_axis_off()
fig.suptitle("Kirmi City: cumulative attack rate of confirmed H5N12 cases by ward (onsets to 28 Apr 2026); black lines = health zones", fontsize=12)
caption(fig, "Direct age standardisation to the city population (4 age groups). Map polygons from areas.geojson / health_zones.geojson.", y=0.02)
savefig(fig, os.path.join(OUT, "fig_attack_rate_choropleth.png"))
print(G.head(9)[["level", "stratum", "population", "confirmed_cases", "confirmed_ar_per1000", "confirmed_ar_per1000_low", "confirmed_ar_per1000_high", "conf_susp_ar_per1000", "confirmed_asr_per1000", "investigated_pct"]].to_string())
print(G[G.level == "ward"].head(5)[["stratum", "confirmed_cases", "confirmed_ar_per1000", "confirmed_ar_per1000_low", "confirmed_ar_per1000_high", "confirmed_asr_per1000", "investigated_pct"]].to_string())
print(AG.to_string()); print(sx.to_string()); print(SAR[["level", "stratum", "contacts", "cases", "sar_known_pct", "sar_known_low", "sar_known_high", "sar_all_pct", "sar_all_low", "sar_all_high", "rogan_gladen_pct", "rg_low", "rg_high"]].to_string())
