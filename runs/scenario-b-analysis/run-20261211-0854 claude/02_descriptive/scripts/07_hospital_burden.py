"""Hospital burden: admissions over time, bed occupancy estimate (admission -> outcome date; pending = still in hospital
at cut-off), beds by facility, admissions per bed by hospital and ward. Confirmed + suspected only. Aggregates only."""
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from common import load_dedup, read_sheet, wilson, outdir, caption, savefig, OKABE, CUTOFF

OUT = outdir("hospital")
D = load_dedup(); F = read_sheet("facilities")
X = D[D.case_type != "Not a case"].copy()
H = X[X.date_admission.notna()].copy()
nac_adm = int(D[(D.case_type == "Not a case") & D.date_admission.notna()].shape[0])
audit = dict(admitted_conf_susp=len(H), admitted_confirmed=int((H.case_type == "Confirmed case").sum()), admitted_not_a_case_excluded=nac_adm,
             admitted_missing_hospital=int(H.hospital.isna().sum()), hospital_without_admission_date=int((X.hospital.notna() & X.date_admission.isna()).sum()),
             outcome_known_no_date=int((H.outcome.notna() & H.date_outcome.isna()).sum()), date_without_outcome=int((H.outcome.isna() & H.date_outcome.notna()).sum()),
             pending=int(H.outcome.isna().sum()), died=int((H.outcome == "died").sum()), recovered=int((H.outcome == "recovered").sum()))
# length of stay (admission -> outcome) among complete records
los = (H.date_outcome - H.date_admission).dt.days
H["los"] = los
med_los = H[H.los >= 0].groupby("outcome").los.median().to_dict()
los_tab = H[H.los >= 0].groupby("outcome").los.describe(percentiles=[.25, .5, .75, .95])
los_tab.to_csv(os.path.join(OUT, "length_of_stay_naive.csv"))
# end of stay: outcome date; pending -> still occupying at cut-off; outcome w/o date -> admission + median LOS for that outcome;
# date w/o outcome -> that date.
end = H.date_outcome.copy()
miss = end.isna() & H.outcome.notna()
end[miss] = H.date_admission[miss] + pd.to_timedelta(H.outcome[miss].map(med_los), unit="D")
pend = end.isna()
end[pend] = CUTOFF + pd.Timedelta(days=1)
H["end"] = end
days = pd.date_range(H.date_admission.min(), CUTOFF)
hosp_list = sorted(F.hospital)
occ = pd.DataFrame(0, index=days, columns=hosp_list + ["Unknown hospital"])
adm = pd.DataFrame(0, index=days, columns=hosp_list + ["Unknown hospital"])
for (_, r) in H.iterrows():
    h = r.hospital if pd.notna(r.hospital) else "Unknown hospital"
    adm.loc[r.date_admission, h] += 1
    e = r.end if r.end > r.date_admission else r.date_admission + pd.Timedelta(days=1)
    occ.loc[(occ.index >= r.date_admission) & (occ.index < e), h] += 1  # bed-night counting: occupied on admission day, free on outcome day
occ_city = occ.sum(1); beds_total = F.beds.sum()
# sensitivity: pending patients discharged at admission + p95 length of stay among completed stays (caps stale pending)
p95 = int(np.ceil(H[H.los >= 0].los.quantile(.95)))
end_cap = H.end.where(~pend, np.minimum(H.end, H.date_admission + pd.Timedelta(days=p95)))
occ_cap = pd.Series(0, index=days)
for a_, e_ in zip(H.date_admission, end_cap):
    e_ = e_ if e_ > a_ else a_ + pd.Timedelta(days=1)
    occ_cap[(occ_cap.index >= a_) & (occ_cap.index < e_)] += 1
daily = pd.DataFrame({"date": days, "admissions": adm.sum(1).values, "occupied_beds_est": occ_city.values, "occupied_beds_pending_capped_p95los": occ_cap.values,
                      "beds_total": beds_total, "occupancy_pct": 100 * occ_city.values / beds_total})
daily.to_csv(os.path.join(OUT, "hospital_daily_city.csv"), index=False)
occ.reset_index(names="date").melt(id_vars="date", var_name="hospital", value_name="occupied_beds_est").to_csv(os.path.join(OUT, "hospital_daily_occupancy_by_hospital.csv"), index=False)
adm.reset_index(names="date").melt(id_vars="date", var_name="hospital", value_name="admissions").to_csv(os.path.join(OUT, "hospital_daily_admissions_by_hospital.csv"), index=False)

# by facility
bf = F.set_index("hospital")[["ward", "type", "beds"]]
bf["admissions_total"] = adm.sum().reindex(bf.index)
bf["admissions_last7d"] = adm.iloc[-7:].sum().reindex(bf.index)
bf["admissions_per_bed"] = bf.admissions_total / bf.beds
bf["occupied_at_cutoff_est"] = occ.iloc[-1].reindex(bf.index)
bf["occupancy_at_cutoff_pct"] = 100 * bf.occupied_at_cutoff_est / bf.beds
bf["peak_occupied_est"] = occ.max().reindex(bf.index)
bf["peak_occupancy_pct"] = 100 * bf.peak_occupied_est / bf.beds
bf["days_over_capacity"] = (occ[bf.index] > bf.beds.values).sum().values
# share admitted from outside the hospital's ward
fw = F.set_index("hospital").ward
H["out_of_ward"] = H.ward != H.hospital.map(fw)
bf["pct_admissions_from_other_wards"] = 100 * H.groupby("hospital").out_of_ward.mean().reindex(bf.index)
bf["deaths_in_admitted"] = H[H.outcome == "died"].groupby("hospital").size().reindex(bf.index).fillna(0).astype(int)
bf = bf.sort_values("admissions_per_bed", ascending=False); bf.index.name = "hospital"
bf.to_csv(os.path.join(OUT, "hospital_burden_by_facility.csv"))
# by ward of residence: admissions, admission proportion among confirmed (Wilson, censoring caveat), admissions per local bed
C = X[X.case_type == "Confirmed case"]
wr = pd.DataFrame({"confirmed": C.groupby("ward").size(), "confirmed_admitted": C[C.date_admission.notna()].groupby("ward").size(),
                   "conf_susp_admitted": H.groupby("ward").size()}).fillna(0)
p, lo, hi = wilson(wr.confirmed_admitted, wr.confirmed); wr["pct_confirmed_admitted"] = 100 * p; wr["pct_low"] = 100 * lo; wr["pct_high"] = 100 * hi
wr["local_beds"] = F.groupby("ward").beds.sum().reindex(wr.index)
wr["residents_admitted_per_local_bed"] = wr.conf_susp_admitted / wr.local_beds
wr = wr.sort_values("residents_admitted_per_local_bed", ascending=False); wr.index.name = "ward"
wr.to_csv(os.path.join(OUT, "hospital_burden_by_ward.csv"))
p, lo, hi = wilson(len(C[C.date_admission.notna()]), len(C))
audit.update(pct_confirmed_admitted=100 * p, pct_confirmed_admitted_low=100 * lo, pct_confirmed_admitted_high=100 * hi,
             median_los_recovered=med_los.get("recovered"), median_los_died=med_los.get("died"), beds_total=int(beds_total),
             peak_occupied_city=int(occ_city.max()), peak_date=str(occ_city.idxmax().date()), occupied_at_cutoff=int(occ_city.iloc[-1]), occupied_at_cutoff_pending_capped=int(occ_cap.iloc[-1]), p95_los_cap_days=p95,
             pending_admitted_gt_p95los_before_cutoff=int((pend & (H.date_admission < CUTOFF - pd.Timedelta(days=p95))).sum()),
             hospitals_over_capacity_at_cutoff=int((bf.occupancy_at_cutoff_pct > 100).sum()))
pd.DataFrame([audit]).T.rename(columns={0: "value"}).to_csv(os.path.join(OUT, "hospital_audit.csv"))

# figures
fig, (a1, a2) = plt.subplots(2, 1, figsize=(12, 9), sharex=True)
a1.bar(daily.date, daily.admissions, color=OKABE[4]); a1.set_ylabel("Admissions per day")
a1.axvspan(CUTOFF - pd.Timedelta(days=4), CUTOFF + pd.Timedelta(days=0.5), color="grey", alpha=0.2)
a1.set_title("Daily hospital admissions, confirmed + suspected cases (all hospitals)")
a2.plot(daily.date, daily.occupied_beds_est, color="black", label="estimated occupied beds (city)")
a2.plot(daily.date, daily.occupied_beds_pending_capped_p95los, color="grey", ls=":", label=f"sensitivity: pending stays capped at p95 LOS ({p95} d)")
a2.axhline(beds_total, color=OKABE[5], ls="--", label=f"outbreak beds set aside ({beds_total})")
top = bf.index[:4]
for i, h in enumerate(top):
    a2.plot(days, occ[h], lw=1, color=OKABE[i], label=f"{h} (beds {bf.loc[h,'beds']})")
a2.set_ylabel("Occupied beds (estimate)"); a2.set_xlabel("Date"); a2.legend(fontsize=8)
a2.set_title("Estimated bed occupancy: admission to outcome date; pending patients counted as still admitted")
fig.subplots_adjust(bottom=0.12); caption(fig, f"Shaded: last days with likely incomplete admissions. {audit['outcome_known_no_date']} outcomes without date given median length of stay. Occupancy is an estimate (no discharge date in data; recovery date used as proxy).")
savefig(fig, os.path.join(OUT, "fig_hospital_admissions_occupancy.png"))
fig, ax = plt.subplots(figsize=(10, 8))
b = bf.sort_values("admissions_per_bed")
ax.barh(b.index, b.admissions_per_bed, color=[OKABE[5] if t == "referral" else OKABE[4] for t in b.type])
for i, (h, r) in enumerate(b.iterrows()):
    ax.annotate(f"{int(r.admissions_total)} adm / {r.beds} beds; {r.occupancy_at_cutoff_pct:.0f}% occupied 28 Apr", (r.admissions_per_bed, i), fontsize=6.5, va="center")
ax.set_xlabel("Cumulative admissions per outbreak bed"); ax.set_ylabel("Hospital"); ax.set_title("Cumulative admissions per outbreak bed by hospital (orange = referral)")
fig.subplots_adjust(bottom=0.1); caption(fig, "Beds = beds set aside for the outbreak (sheet 'facilities'). Confirmed + suspected admissions.")
savefig(fig, os.path.join(OUT, "fig_admissions_per_bed_by_hospital.png"))
print(pd.Series(audit).to_string()); print(bf.head(6).to_string()); print(daily.tail(3).to_string()); print(los_tab.to_string())
