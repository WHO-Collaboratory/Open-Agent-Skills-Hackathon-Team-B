"""Vaccination coverage over time and by ward (doses / census population) and vaccination status of cases.
Assumes one dose per person (single-dose campaign): coverage = cumulative doses / population is an upper bound if
anyone received >1 dose. Aggregates only."""
import os
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
from common import load_dedup, read_sheet, wilson, outdir, caption, savefig, ROOT, OKABE, VAX_START, CUTOFF

OUT = outdir("vaccination")
V = read_sheet("vaccinations"); P = read_sheet("population"); D = load_dedup()
pop = P.groupby("ward").population.sum(); hzm = V.groupby("ward").health_zone.first()
hzpop = pop.groupby(hzm).sum()
days = pd.date_range(VAX_START, CUTOFF)
daily = V.pivot_table(index="date", columns="ward", values="doses", aggfunc="sum").reindex(days, fill_value=0).fillna(0)
cum = daily.cumsum()
city = pd.DataFrame({"date": days, "doses": daily.sum(1).values, "cumulative_doses": cum.sum(1).values})
city["coverage"] = city.cumulative_doses / pop.sum()
p, lo, hi = wilson(city.cumulative_doses, pop.sum()); city["coverage_low"] = lo; city["coverage_high"] = hi
city.to_csv(os.path.join(OUT, "vaccination_coverage_city_daily.csv"), index=False)
hzc = cum.T.groupby(hzm).sum().T
hz_long = hzc.reset_index().melt(id_vars="index", var_name="health_zone", value_name="cumulative_doses").rename(columns={"index": "date"})
hz_long["coverage"] = hz_long.cumulative_doses / hz_long.health_zone.map(hzpop)
hz_long.to_csv(os.path.join(OUT, "vaccination_coverage_health_zone_daily.csv"), index=False)

# ward at cut-off
X = D[D.case_type != "Not a case"]
wcases = X.groupby("ward").size(); wconf = D[D.case_type == "Confirmed case"].groupby("ward").size()
first_case = X.groupby("ward").date_reporting.min()
first_dose = V[V.doses > 0].groupby("ward").date.min()
W = pd.DataFrame({"health_zone": hzm, "population": pop, "doses": cum.iloc[-1], "first_dose_date": first_dose,
                  "first_reported_case": first_case, "confirmed_cases": wconf}).fillna({"confirmed_cases": 0})
p, lo, hi = wilson(W.doses, W.population); W["coverage"] = p; W["coverage_low"] = lo; W["coverage_high"] = hi
W["days_first_case_to_first_dose"] = (W.first_dose_date - W.first_reported_case).dt.days
W["confirmed_ar_per1000"] = 1000 * W.confirmed_cases / W.population
W["doses_last7d"] = daily.iloc[-7:].sum()
W = W.sort_values("coverage", ascending=False); W.index.name = "ward"
W.to_csv(os.path.join(OUT, "vaccination_coverage_by_ward.csv"))
H = W.groupby("health_zone")[["population", "doses"]].sum(); p, lo, hi = wilson(H.doses, H.population)
H["coverage"] = p; H["coverage_low"] = lo; H["coverage_high"] = hi; H.to_csv(os.path.join(OUT, "vaccination_coverage_by_health_zone.csv"))

# vaccination status of line-list records (status is "at any time before the extract")
rows = []
for ct, g in D.groupby("case_type"):
    vac = int((g.vaccination_status == "vaccinated").sum()); unv = int((g.vaccination_status == "unvaccinated").sum()); miss = int(g.vaccination_status.isna().sum())
    p, lo, hi = wilson(vac, vac + unv)
    dv = (g.date_onset - g.date_vaccination).dt.days
    rows.append(dict(case_type=ct, n=len(g), vaccinated=vac, unvaccinated=unv, status_missing=miss, pct_vaccinated_known=100 * p,
                     pct_low=100 * lo, pct_high=100 * hi,
                     vaccinated_ge14d_before_onset=int((dv >= 14).sum()), vaccinated_0_13d_before_onset=int(((dv >= 0) & (dv < 14)).sum()),
                     vaccinated_after_onset=int((dv < 0).sum()), vaccinated_onset_or_date_missing=int(vac - dv.notna().sum())))
VS = pd.DataFrame(rows); VS.to_csv(os.path.join(OUT, "linelist_vaccination_status.csv"), index=False)

# figures
fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6))
a1.bar(city.date, city.doses, color=OKABE[1], label="daily doses")
a1b = a1.twinx(); a1b.plot(city.date, 100 * city.coverage, color="black", lw=2, label="city cumulative coverage")
for i, (h, g) in enumerate(hz_long.groupby("health_zone")):
    a1b.plot(g.date, 100 * g.coverage, lw=1, color=OKABE[[0, 2, 4, 5, 6][i]], label=h)
a1.set_ylabel("Doses per day"); a1b.set_ylabel("Cumulative coverage (% of population)"); a1.set_xlabel("Date of vaccination")
a1.set_title("Daily doses and cumulative coverage (city and health zones)"); a1b.legend(fontsize=8, loc="upper left")
a1.tick_params(axis="x", rotation=45)
areas = gpd.read_file(os.path.join(ROOT, "data-scenario-B/processed/areas.geojson"))
m = areas.merge(W.reset_index()[["ward", "coverage"]], on="ward")
m["cov_pct"] = 100 * m.coverage
m.plot(column="cov_pct", cmap="Greens", legend=True, ax=a2, edgecolor="grey", legend_kwds={"label": "% of population (cumulative doses)", "shrink": 0.7})
for _, r in m.iterrows():
    pt = r.geometry.representative_point(); a2.annotate(f"{r.ward}\n{r.cov_pct:.0f}%", (pt.x, pt.y), ha="center", fontsize=6)
a2.set_axis_off(); a2.set_title("Cumulative coverage by ward at 28 Apr 2026")
fig.suptitle(f"Reactive vaccination campaign, Kirmi City (from 24 Mar 2026): {int(city.cumulative_doses.iloc[-1]):,} doses, {100*city.coverage.iloc[-1]:.1f}% of population")
fig.subplots_adjust(bottom=0.2); caption(fig, "Doses from sheet 'vaccinations' / census population; assumes one dose per person (upper bound otherwise). Recent days may be incompletely registered.")
savefig(fig, os.path.join(OUT, "fig_vaccination_coverage.png"))

fig, ax = plt.subplots(figsize=(8, 6))
ax.scatter(100 * W.coverage, W.confirmed_ar_per1000, s=W.population / 800, color=OKABE[4], alpha=0.7)
for w, r in W.iterrows():
    ax.annotate(w, (100 * r.coverage, r.confirmed_ar_per1000), fontsize=7)
ax.set_xlabel("Cumulative vaccination coverage at 28 Apr (%)"); ax.set_ylabel("Confirmed attack rate per 1,000")
ax.set_title("Ward vaccination coverage vs attack rate (ecological; reactive targeting)")
fig.subplots_adjust(bottom=0.18); caption(fig, "Point size = population. Vaccination was targeted at wards with cases, so a positive association is expected and is NOT evidence about vaccine effect.")
savefig(fig, os.path.join(OUT, "fig_coverage_vs_attack_rate.png"))
print(city.tail(1).to_string()); print(H.to_string()); print(W.head(5)[["health_zone", "coverage", "coverage_low", "coverage_high", "confirmed_ar_per1000", "days_first_case_to_first_dose"]].to_string())
print(W.tail(5)[["health_zone", "coverage", "confirmed_ar_per1000", "first_dose_date", "days_first_case_to_first_dose"]].to_string()); print(VS.to_string())
