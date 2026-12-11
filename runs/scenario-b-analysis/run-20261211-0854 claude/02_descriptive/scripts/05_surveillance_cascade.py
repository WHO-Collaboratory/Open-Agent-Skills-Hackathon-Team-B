"""Surveillance cascade: alerts -> investigated -> validated (alerts sheet) -> listed (line list) -> tested -> confirmed,
by health zone and ward, Wilson 95% CIs. Aggregates only."""
import os
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
from common import load_dedup, read_sheet, wilson, outdir, caption, savefig, ROOT, OKABE

OUT = outdir("surveillance")
D = load_dedup()
A = read_sheet("alerts")
hzm = A.groupby("ward").health_zone.first()


def cascade(groupcol):
    a = A.groupby(groupcol)[["alerts", "investigated", "validated"]].sum()
    l = D.groupby(groupcol).agg(listed=("case_type", "size"), tested=("date_test", lambda s: int(s.notna().sum())),
                                confirmed=("case_type", lambda s: int((s == "Confirmed case").sum())),
                                suspected_untested=("case_type", lambda s: int((s == "Suspected case").sum())))
    return a.join(l)


rows = []
tot = cascade(lambda _: "Kirmi City") if False else None
city = pd.DataFrame([{**A[["alerts", "investigated", "validated"]].sum().to_dict(), "listed": len(D), "tested": int(D.date_test.notna().sum()),
                      "confirmed": int((D.case_type == "Confirmed case").sum()), "suspected_untested": int((D.case_type == "Suspected case").sum())}],
                    index=["Kirmi City"])
frames = [city.assign(level="overall"), cascade("health_zone").assign(level="health_zone"), cascade("ward").assign(level="ward")]
Cz = pd.concat(frames)
Cz.index.name = "stratum"
steps = [("investigated", "alerts", "investigated_of_alerts"), ("validated", "investigated", "validated_of_investigated"),
         ("listed", "validated", "listed_of_validated"), ("tested", "validated", "tested_of_validated"),
         ("tested", "listed", "tested_of_listed"), ("confirmed", "tested", "confirmed_of_tested")]
for num, den, lab in steps:
    p, lo, hi = wilson(Cz[num].clip(upper=Cz[den]), Cz[den])
    Cz[lab] = p; Cz[lab + "_low"] = lo; Cz[lab + "_high"] = hi
Cz["listed_exceeds_validated"] = Cz.listed > Cz.validated
Cz["health_zone"] = [hzm.get(s, s) if l == "ward" else (s if l == "health_zone" else "") for s, l in zip(Cz.index, Cz.level)]
Cz = Cz.reset_index()
Cz.to_csv(os.path.join(OUT, "surveillance_cascade.csv"), index=False)

# weekly cascade (city) to see whether investigation/testing keeps up
A["week"] = A.date.dt.to_period("W-SUN").apply(lambda p: p.start_time.date())
wk = A.groupby("week")[["alerts", "investigated", "validated"]].sum()
for num, den in [("investigated", "alerts"), ("validated", "investigated")]:
    p, lo, hi = wilson(wk[num], wk[den]); wk[f"{num}_of_{den}"] = p; wk[f"{num}_of_{den}_low"] = lo; wk[f"{num}_of_{den}_high"] = hi
D["rweek"] = D.date_reporting.dt.to_period("W-SUN").apply(lambda p: p.start_time.date() if pd.notna(p) else None)
lw = D.groupby("rweek").agg(listed=("case_type", "size"), suspected_untested=("case_type", lambda s: int((s == "Suspected case").sum())))
wk = wk.join(lw, how="outer"); wk.index.name = "week_start"
wk.to_csv(os.path.join(OUT, "surveillance_cascade_weekly.csv"))

# figure 1: cascade by health zone (proportions with CIs)
hz = Cz[Cz.level.isin(["overall", "health_zone"])]
labs = [("investigated_of_alerts", "Investigated / alerts"), ("validated_of_investigated", "Validated / investigated"),
        ("tested_of_validated", "Tested (line list) / validated"), ("confirmed_of_tested", "Confirmed / tested")]
fig, axs = plt.subplots(1, 2, figsize=(15, 6.5), gridspec_kw={"width_ratios": [1.1, 1]})
x = np.arange(len(labs)); wdt = 0.13
for i, (_, r) in enumerate(hz.iterrows()):
    e = [r[l] for l, _ in labs]; lo = [r[l] - r[l + "_low"] for l, _ in labs]; hi = [r[l + "_high"] - r[l] for l, _ in labs]
    axs[0].bar(x + (i - 2.5) * wdt, e, wdt, yerr=[lo, hi], capsize=2, color=(["black"] + OKABE)[i], label=r.stratum)
axs[0].set_xticks(x); axs[0].set_xticklabels([l for _, l in labs], fontsize=9); axs[0].set_ylabel("Proportion (95% Wilson CI)")
axs[0].set_title("Surveillance cascade by health zone"); axs[0].legend(fontsize=8, ncol=2); axs[0].set_ylim(0, 1.05)
wd = Cz[Cz.level == "ward"].sort_values("investigated_of_alerts")
axs[1].errorbar(wd.investigated_of_alerts, np.arange(len(wd)), xerr=[wd.investigated_of_alerts - wd.investigated_of_alerts_low, wd.investigated_of_alerts_high - wd.investigated_of_alerts], fmt="o", color=OKABE[4], label="Investigated / alerts", ms=4)
axs[1].errorbar(wd.tested_of_validated, np.arange(len(wd)), xerr=[wd.tested_of_validated - wd.tested_of_validated_low, wd.tested_of_validated_high - wd.tested_of_validated], fmt="s", color=OKABE[5], label="Tested / validated", ms=4)
axs[1].set_yticks(np.arange(len(wd))); axs[1].set_yticklabels([f"{w} ({h})" for w, h in zip(wd.stratum, wd.health_zone)], fontsize=7.5)
axs[1].set_xlabel("Proportion (95% Wilson CI)"); axs[1].set_title("Investigation and testing completeness by ward"); axs[1].legend(fontsize=8)
fig.suptitle("Kirmi City surveillance cascade: alerts -> investigated -> validated -> tested -> confirmed (alerts dated to 28 Apr 2026)")
fig.subplots_adjust(bottom=0.14); caption(fig, "Alerts/investigated/validated from sheet 'alerts' (by date of alert); tested = de-duplicated line-list records with a test date. Validated alerts not yet entered/tested are pending, so recent weeks are incomplete.")
savefig(fig, os.path.join(OUT, "fig_surveillance_cascade.png"))

# figure 2: ward maps of investigation and testing completeness
areas = gpd.read_file(os.path.join(ROOT, "data-scenario-B/processed/areas.geojson"))
m = areas.merge(wd[["stratum", "investigated_of_alerts", "tested_of_validated"]], left_on="ward", right_on="stratum")
fig, axs = plt.subplots(1, 2, figsize=(14, 7))
for ax, col, t in [(axs[0], "investigated_of_alerts", "Investigated / alerts"), (axs[1], "tested_of_validated", "Tested / validated alerts")]:
    m.plot(column=col, cmap="RdYlGn", vmin=0, vmax=1, legend=True, ax=ax, edgecolor="white", legend_kwds={"label": "proportion", "shrink": 0.7})
    for _, r in m.iterrows():
        pt = r.geometry.representative_point(); ax.annotate(f"{r.ward}\n{r[col]:.2f}", (pt.x, pt.y), ha="center", fontsize=6)
    ax.set_axis_off(); ax.set_title(t)
fig.suptitle("Surveillance completeness by ward, Kirmi City (alerts to 28 Apr 2026)")
caption(fig, "Low values = weak spots (alerts not investigated, or validated alerts not tested).", y=0.02)
savefig(fig, os.path.join(OUT, "fig_surveillance_completeness_map.png"))
print(hz[["stratum", "alerts", "investigated", "validated", "listed", "tested", "confirmed", "investigated_of_alerts", "validated_of_investigated", "listed_of_validated", "tested_of_validated", "confirmed_of_tested"]].to_string())
print(wd[["stratum", "health_zone", "alerts", "investigated_of_alerts", "investigated_of_alerts_low", "investigated_of_alerts_high", "tested_of_validated", "tested_of_validated_low", "tested_of_validated_high", "listed_exceeds_validated"]].head(8).to_string())
print(wd.sort_values("tested_of_validated")[["stratum", "tested_of_validated", "suspected_untested"]].head(6).to_string())
print(wk.tail(4).to_string())
