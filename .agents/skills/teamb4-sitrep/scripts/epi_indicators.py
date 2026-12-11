#!/usr/bin/env python3
"""Compute every outbreak indicator once, from the clean tables of outbreak-data-prep.

Usage:
    python epi_indicators.py --workdir WORKDIR [--cutoff YYYY-MM-DD] [--period-days 7]
                                 [--followup-days 14] [--small-pop 10000]

Reads WORKDIR/clean/manifest.json and the clean CSVs. Writes
WORKDIR/indicators/indicators.json (definitions in ../references/epi-indicators.md)
and prints a short summary. Indicators whose source table is missing are left
out, not guessed. Only aggregates are written.
"""
import argparse
import json
import os
import re
import sys

import numpy as np
import pandas as pd


def to_json(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return None if np.isnan(o) else float(o)
    if isinstance(o, (pd.Timestamp, np.datetime64)):
        return str(pd.Timestamp(o).date())
    try:
        if pd.isna(o):
            return None
    except (TypeError, ValueError):
        pass
    return str(o)


def load(workdir):
    c = os.path.join(workdir, "clean")
    man = json.load(open(os.path.join(c, "manifest.json"), encoding="utf-8"))
    T = {}
    for t in man["tables"]:
        df = pd.read_csv(os.path.join(c, f"{t}.csv"), low_memory=False)
        for col in [x for x in df.columns if x.startswith("date")]:
            df[col] = pd.to_datetime(df[col], errors="coerce")
        T[t] = df
    return man, T


def pct(a, b, nd=1):
    return round(100 * a / b, nd) if b else None


def chg(cur, prev):
    return round(100 * (cur - prev) / prev, 1) if prev and prev >= 10 else None


def med_iqr(s):
    s = s.dropna()
    if not len(s):
        return None
    return [float(s.median()), float(s.quantile(.25)), float(s.quantile(.75)), int(len(s))]


AGE_BAND, AGE_TOP = 5, 90   # ages per area are written as counts in bands of AGE_BAND years; AGE_TOP and over is one open band


def age_bands(ages):
    """Counts of ages in bands of AGE_BAND years (0-4, 5-9, ...); the last band is AGE_TOP and over. No single age is written."""
    out = [0] * (AGE_TOP // AGE_BAND + 1)
    for x in ages.dropna():
        out[min(max(int(x), 0) // AGE_BAND, len(out) - 1)] += 1
    return out


def parse_groups(labels):
    """'0-4','5-14','65+' -> sorted [(label, lo, hi)]."""
    out = []
    for lab in labels:
        m = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)", lab) or re.fullmatch(r"(\d+)\s*\+", lab) or re.fullmatch(r"(\d+)\s*(?:and over|plus)", lab)
        if not m:
            continue
        lo = int(m.group(1)); hi = int(m.group(2)) if m.lastindex and m.lastindex >= 2 else 200
        out.append((lab, lo, hi))
    return sorted(out, key=lambda x: x[1])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--cutoff")
    ap.add_argument("--period-days", type=int, default=7)
    ap.add_argument("--followup-days", type=int, default=14)
    ap.add_argument("--small-pop", type=int, default=10000)
    ap.add_argument("--incomplete-days", type=int, help="days of onset-date counts to treat as incomplete, if the user or a "
                    "reporting-delay analysis gives the figure; otherwise it is worked out from the reporting delays in the data")
    a = ap.parse_args()
    man, T = load(a.workdir)
    L = T["linelist"]
    cutoff = pd.Timestamp(a.cutoff or man["suggested_cutoff"])
    P = a.period_days
    p_start, q_start = cutoff - pd.Timedelta(days=P - 1), cutoff - pd.Timedelta(days=2 * P - 1)
    q_end = p_start - pd.Timedelta(days=1)
    flags = []

    late = (L.date_report > cutoff).sum() if "date_report" in L else 0
    if late:
        flags.append(f"{late} records reported after the cut-off were excluded.")
        L = L[~(L.date_report > cutoff)]
    case_classes = man["options"].get("case_classes", ["confirmed"])
    case_label = " and ".join(case_classes).replace("_", " ")
    is_case = L.classification.isin(case_classes)
    C = L[is_case]
    S = L[L.classification == "suspected"]
    NR = L[L.classification != "not_a_case"]
    D_ = NR[NR.outcome == "died"] if "outcome" in L else NR.iloc[0:0]
    A_ = NR[NR.hospital.notna()] if "hospital" in L else NR.iloc[0:0]

    areas = [x["area2"] for x in man["areas"]]
    a1_of = {x["area2"]: x["area1"] for x in man["areas"]}
    if not any(a1_of.values()):
        a1_of = {k: man.get("place") or "All" for k in a1_of}
    areas = sorted(areas, key=lambda w: (str(a1_of[w]), w))
    pop_t = T.get("population")
    pop = pop_t.groupby("area2").population.sum().to_dict() if pop_t is not None else {}
    if not pop and man.get("boundaries") and man["boundaries"].get("population_field"):
        gj = json.load(open(os.path.join(a.workdir, "clean", man["boundaries"]["file"]), encoding="utf-8"))
        pop = {f["properties"][man["boundaries"]["area2_field"]]: f["properties"][man["boundaries"]["population_field"]] for f in gj["features"]}

    # ---- time axis
    starts = [x.min() for x in [L.get("date_onset"), L.get("date_report")] if x is not None]
    for t, col in (("alerts", "date"), ("vaccinations", "date")):
        if t in T:
            starts.append(T[t][col].min())
    start = min(s for s in starts if pd.notna(s))
    days = pd.date_range(start, cutoff, freq="D")

    def daily(df, col, weight=None):
        d = df[df[col].notna() & (df[col] <= cutoff)]
        g = d.groupby(["area2", col]).size() if weight is None else d.groupby(["area2", col])[weight].sum()
        out = {}
        for w in areas:
            s = g.xs(w, level=0) if w in g.index.get_level_values(0) else pd.Series(dtype=float)
            out[w] = [int(x) for x in s.reindex(days, fill_value=0).values]
        return out

    series = {}
    if "date_onset" in L:
        series.update(cases_onset=daily(C, "date_onset"), susp_onset=daily(S, "date_onset"), records_onset=daily(L, "date_onset"))
    series["cases_report"] = daily(C, "date_report")
    series["susp_report"] = daily(S, "date_report")
    if "date_test" in L:
        series.update(cases_test=daily(C, "date_test"), neg_test=daily(L[L.classification == "not_a_case"], "date_test"))
    if "date_outcome" in L:
        series["deaths"] = daily(D_, "date_outcome")
    if "date_admission" in L:
        series["admissions"] = daily(A_, "date_admission")
    if "alerts" in T:
        for k in ("alerts", "investigated", "validated"):
            if k in T["alerts"]:
                series[k] = daily(T["alerts"], "date", k)
    if "vaccinations" in T:
        series["doses"] = daily(T["vaccinations"], "date", "doses")
    tot = {k: np.array([sum(v[w][i] for w in areas) for i in range(len(days))]) for k, v in series.items()}
    per = lambda k: int(tot[k][-P:].sum()) if k in tot else None
    prev = lambda k: int(tot[k][-2 * P:-P].sum()) if k in tot else None

    # ---- delays and incompleteness window
    delays = {}
    if "date_onset" in L:
        delays["onset_to_report"] = med_iqr((C.date_report - C.date_onset).dt.days)
        p90 = (C.date_report - C.date_onset).dt.days.dropna().quantile(.9) if len(C) else 7
        incomplete_days = int(min(21, max(7, np.ceil(p90))))
    else:
        incomplete_days = 0
    if a.incomplete_days is not None and incomplete_days:
        incomplete_days = max(0, a.incomplete_days)
    # reporting-date counts of cases are incomplete while tests are pending: the days that hold 90% of records still awaiting a test
    wait = (cutoff - S.date_report).dt.days.dropna() if len(S) else pd.Series(dtype=float)
    pending_test_days = int(min(21, np.ceil(wait.quantile(.9)) + 1)) if len(wait) else 0
    if "date_test" in L:
        delays["report_to_test"] = med_iqr((L.date_test - L.date_report).dt.days)
    if {"date_onset", "date_outcome"} <= set(L):
        delays["onset_to_death"] = med_iqr((D_.date_outcome - D_.date_onset).dt.days)
        delays["onset_to_recovery"] = med_iqr((NR[NR.outcome == "recovered"].date_outcome - NR[NR.outcome == "recovered"].date_onset).dt.days)

    # ---- growth (descriptive)
    growth = None
    if "cases_onset" in tot and len(days) > incomplete_days + 14:
        end = len(days) - incomplete_days
        y = tot["cases_onset"][end - 14:end]
        if (y > 0).sum() >= 10:
            r = float(np.polyfit(np.arange(14), np.log(np.clip(y, 1, None)), 1)[0])
            growth = {"window": [str(days[end - 14].date()), str(days[end - 1].date())], "daily_growth_rate": round(r, 4),
                      "doubling_days": float(round(np.log(2) / r, 1)) if r > 0.005 else None,
                      "halving_days": float(round(np.log(2) / -r, 1)) if r < -0.005 else None,
                      "method": "log-linear fit to daily cases by onset over 14 days ending before the incomplete period"}

    # ---- area table
    def g(df, col="area2"):
        return df.groupby(col).size().to_dict()
    cc, sc, dc, ac = g(C), g(S), g(D_), g(A_)
    agegroups = parse_groups(sorted(pop_t.age_group.astype(str).unique())) if pop_t is not None and "age_group" in pop_t else []
    if not agegroups:
        agegroups = [("0-4", 0, 4), ("5-14", 5, 14), ("15-24", 15, 24), ("25-44", 25, 44), ("45-64", 45, 64), ("65+", 65, 200)]
    AG = [x[0] for x in agegroups]

    def agcol(df):
        if "age" not in df:
            return pd.Series(["unknown"] * len(df), index=df.index)
        out = pd.Series("unknown", index=df.index)
        for lab, lo, hi in agegroups:
            out[(df.age >= lo) & (df.age <= hi)] = lab
        return out
    C = C.assign(ag=agcol(C)); NR = NR.assign(ag=agcol(NR))
    ct = T.get("contacts")
    if ct is not None:
        last = ct.date_last_contact.fillna(ct.get("date_first_contact")) if "date_last_contact" in ct else None
        ct = ct.assign(active=(ct.status == "under_followup") & ((cutoff - last).dt.days <= a.followup_days) if last is not None else ct.status == "under_followup")
    rows = []
    for w in areas:
        cw, nw = C[C.area2 == w], NR[NR.area2 == w]
        row = {"area2": w, "area1": a1_of[w], "pop": int(pop.get(w, 0)) or None,
               "cases": int(cc.get(w, 0)), "suspected": int(sc.get(w, 0)), "deaths": int(dc.get(w, 0)), "admissions": int(ac.get(w, 0)),
               "cases_period": int(sum(series["cases_report"][w][-P:])), "cases_prev": int(sum(series["cases_report"][w][-2 * P:-P])),
               "cases_no_report_date": int(cw.date_report.isna().sum()),
               "deaths_no_date": int(D_[D_.area2 == w].date_outcome.isna().sum()) if "date_outcome" in L else 0,
               "admissions_no_date": int(A_[A_.area2 == w].date_admission.isna().sum()) if "date_admission" in L else 0,
               "cases_admitted": int(cw.hospital.notna().sum()) if "hospital" in L else 0,
               "cases_died": int((cw.outcome == "died").sum()) if "outcome" in L else 0,
               "cases_outcome_known": int(cw.outcome.notna().sum()) if "outcome" in L else 0,
               "age_sex": {sx: {ag: int(((cw.sex == sx) if sx != "unknown" else cw.sex.isna() if "sex" in cw else True).__and__(cw.ag == ag).sum())
                                for ag in AG + ["unknown"]} for sx in ["f", "m", "unknown"]} if "sex" in L else None,
               "adm_age": {ag: int(((nw.hospital.notna()) & (nw.ag == ag)).sum()) for ag in AG + ["unknown"]} if "hospital" in L else None,
               "death_age": {ag: int(((nw.outcome == "died") & (nw.ag == ag)).sum()) for ag in AG + ["unknown"]} if "outcome" in L else None,
               "age_bands": age_bands(cw.age) if "age" in L else None,
               "pop_age": {ag: int(pop_t[(pop_t.area2 == w) & (pop_t.age_group.astype(str) == ag)].population.sum()) for ag in AG} if pop_t is not None and "age_group" in pop_t else None}
        if row["pop"]:
            row["rate"] = round(1e5 * row["cases"] / row["pop"], 1)
            row["small_population"] = row["pop"] < a.small_pop
        for k in ("alerts", "investigated", "validated", "doses"):
            if k in series:
                row[k] = int(sum(series[k][w]))
        if "investigated" in row and row.get("alerts"):
            row["investigation_rate"] = pct(row["investigated"], row["alerts"])
        if "doses" in row and row["pop"]:
            row["coverage"] = pct(row["doses"], row["pop"])
        if ct is not None:
            cw2 = ct[ct.area2 == w]
            row.update(contacts=len(cw2), contacts_active=int(cw2.active.sum()), contacts_register_under=int((cw2.status == "under_followup").sum()),
                       contacts_lost=int((cw2.status == "lost_to_followup").sum()),
                       contacts_became_cases=int(cw2.became_case.fillna(False).astype(bool).sum()) if "became_case" in cw2 else None)
        rows.append(row)

    # ---- city-level blocks
    n_cases, popt = len(C), sum(pop.values()) or None
    head = []

    def hrow(id_, label, cum, k=None, undated=0, note=""):
        head.append({"id": id_, "label": label, "cumulative": cum, "period": per(k) if k else None, "previous": prev(k) if k else None,
                     "change_pct": chg(per(k), prev(k)) if k else None, "undated": undated, "note": note})
    if "alerts" in tot:
        hrow("alerts", "Alerts raised", int(tot["alerts"].sum()), "alerts", note="includes other illnesses")
    if "validated" in tot:
        hrow("validated", "Validated alerts", int(tot["validated"].sum()), "validated")
    hrow("cases", f"Cases ({case_label}), by reporting date", n_cases, "cases_report", int(C.date_report.isna().sum()))
    hrow("suspected", "Suspected, awaiting test", len(S))
    if "admissions" in tot:
        hrow("admissions", "Hospital admissions", len(A_), "admissions", int(A_.date_admission.isna().sum()), "cases and suspected")
    if "deaths" in tot:
        hrow("deaths", "Deaths", len(D_), "deaths", int(D_.date_outcome.isna().sum()), "cases and suspected")
    if "doses" in tot:
        hrow("doses", "Vaccine doses", int(tot["doses"].sum()), "doses")
    if ct is not None:
        hrow("contacts", "Contacts listed", len(ct))

    severity = {"deaths": len(D_), "deaths_period": per("deaths"), "deaths_prev": prev("deaths"),
                "deaths_among_cases": int((C.outcome == "died").sum()) if "outcome" in L else None,
                "admissions": len(A_), "admissions_period": per("admissions"), "admissions_prev": prev("admissions")}
    if "outcome" in L:
        known = int(C.outcome.notna().sum())
        severity.update(cases_outcome_known=known, outcome_pending_pct=pct(n_cases - known, n_cases),
                        cfr_all_cases=pct(severity["deaths_among_cases"], n_cases, 2), cfr_resolved=pct(severity["deaths_among_cases"], known, 2),
                        deaths_not_a_case=int(((L.outcome == "died") & (L.classification == "not_a_case")).sum()))
    if "hospital" in L:
        severity["share_cases_admitted"] = pct(int(C.hospital.notna().sum()), n_cases)
    hospitals = None
    if "hospital" in L and "facilities" in T and {"outcome", "date_outcome"} <= set(L):
        inh = L[L.hospital.notna() & L.outcome.isna() & L.date_outcome.isna()]
        hospitals = []
        for _, f in T["facilities"].iterrows():
            e = int((inh.hospital == f.hospital).sum())
            hospitals.append({"hospital": f.hospital, "area2": f.get("area2"), "type": f.get("type"), "beds": int(f.beds) if pd.notna(f.beds) else None,
                              "estimated_in_hospital": e, "of_which_not_a_case": int(((inh.hospital == f.hospital) & (inh.classification == "not_a_case")).sum()),
                              "longitude": f.get("longitude"), "latitude": f.get("latitude")})
        severity.update(estimated_in_hospital=int(len(inh)), outbreak_beds=int(T["facilities"].beds.sum()),
                        estimated_bed_use_pct=pct(len(inh), T["facilities"].beds.sum(), 0),
                        hospitals_over_capacity=[h["hospital"] for h in hospitals if h["beds"] and h["estimated_in_hospital"] > h["beds"]])

    surveillance = {"tests_done": int(L.date_test.notna().sum()) if "date_test" in L else None, "awaiting_test": len(S),
                    "awaiting_test_reported_last_days": int((S.date_report >= cutoff - pd.Timedelta(days=2)).sum()) if len(S) else 0}
    if "cases_test" in tot:
        ct_, nt_ = tot["cases_test"], tot["neg_test"]
        surveillance.update(positivity_cum=pct(ct_.sum(), ct_.sum() + nt_.sum()), positivity_period=pct(ct_[-P:].sum(), ct_[-P:].sum() + nt_[-P:].sum()),
                            positivity_prev=pct(ct_[-2 * P:-P].sum(), ct_[-2 * P:-P].sum() + nt_[-2 * P:-P].sum()))
    if "alerts" in T:
        al = T["alerts"]
        surveillance.update(alerts=int(al.alerts.sum()))
        if "investigated" in al:
            surveillance.update(investigated=int(al.investigated.sum()), investigation_rate=pct(al.investigated.sum(), al.alerts.sum()),
                                areas_below_90pct=[r["area2"] for r in rows if r.get("investigation_rate") is not None and r["investigation_rate"] < 90])
        if "validated" in al and "investigated" in al:
            surveillance["validation_rate"] = pct(al.validated.sum(), al.investigated.sum())

    vaccination = None
    if "doses" in tot:
        d = tot["doses"]; first = int(np.argmax(d > 0)) if d.sum() else None
        daily_mean = float(d[first:].mean()) if first is not None else 0
        vaccination = {"doses": int(d.sum()), "doses_period": per("doses"), "start": str(days[first].date()) if first is not None else None,
                       "mean_daily_doses": round(daily_mean, 1), "coverage_pct": pct(d.sum(), popt),
                       "areas_reached": sum(1 for r in rows if r.get("doses")), "areas_total": len(rows),
                       "days_to_full_coverage": round((popt - d.sum()) / daily_mean) if popt and daily_mean else None,
                       "note": "coverage assumes one dose per person and the whole population eligible"}
    contacts = None
    if ct is not None:
        contacts = {"listed": len(ct), "per_case": round(len(ct) / n_cases, 2) if n_cases else None, "active": int(ct.active.sum()),
                    "register_under_followup": int((ct.status == "under_followup").sum()), "lost": int((ct.status == "lost_to_followup").sum()),
                    "lost_pct": pct((ct.status == "lost_to_followup").sum(), len(ct)),
                    "became_cases": int(ct.became_case.fillna(False).astype(bool).sum()) if "became_case" in ct else None,
                    "followup_days": a.followup_days, "first_contact_date": str(ct.date_first_contact.min().date()) if "date_first_contact" in ct else None,
                    "definition": f"status under follow-up and last contact (first contact if blank) within {a.followup_days} days of the cut-off"}
    sero = None
    if "serosurvey" in T:
        s_ = T["serosurvey"]; posv = s_[s_.result == "positive"]
        sero = {"tested": len(s_), "positive": len(posv), "positive_pct": pct(len(posv), len(s_))}
        if "notified_as_case" in s_:
            nn = int((~posv.notified_as_case.fillna(False).astype(bool)).sum())
            sero.update(positive_never_notified=nn, never_notified_pct=pct(nn, len(posv), 0))
        if "date_sampled" in s_:
            sero["sampling"] = [str(s_.date_sampled.min().date()), str(s_.date_sampled.max().date())]

    completeness = {k: pct(L[k].notna().sum(), len(L)) for k in ["date_onset", "date_report", "age", "sex", "outcome", "vaccination_status"] if k in L}
    first_case = C.sort_values("date_onset").iloc[0] if "date_onset" in L and len(C) else None
    # ---- flags for the writer
    if incomplete_days:
        why = " (as given)" if a.incomplete_days is not None else f" (90% of cases are reported within {incomplete_days} days of onset)"
        flags.append(f"Counts by onset date for the last {incomplete_days} days are incomplete{why}. Do not describe them as a decline.")
    small = [r["area2"] for r in rows if r.get("small_population")]
    if small:
        flags.append(f"{len(small)} areas have fewer than {a.small_pop:,} residents; show counts beside rates: {', '.join(small)}.")
    if severity.get("outcome_pending_pct") and severity["outcome_pending_pct"] > 20:
        flags.append(f"{severity['outcome_pending_pct']}% of cases have no outcome: report deaths as counts and any fatality ratio with both denominators.")
    if len(S):
        flags.append(f"{len(S)} suspected cases await testing ({surveillance['awaiting_test_reported_last_days']} reported in the last 3 days). Call them 'awaiting test', not a backlog, unless delays are growing.")
    if vaccination:
        flags.append("Do not estimate vaccine effectiveness from the line list (vaccination status may include doses after onset; coverage targets affected areas).")

    out = {
        "meta": {"place": man.get("place"), "country": man.get("country"), "disease": man.get("disease"), "issuer": man.get("issuer"),
                 "labels": man.get("labels"), "cutoff": str(cutoff.date()), "period": [str(p_start.date()), str(cutoff.date())],
                 "previous": [str(q_start.date()), str(q_end.date())], "period_days": P, "start": str(start.date()),
                 "case_classes": case_classes, "case_label": case_label, "incomplete_days": incomplete_days, "pending_test_days": pending_test_days,
                 "small_pop": a.small_pop, "population": popt, "records": len(L), "sources": man.get("sources"),
                 "dedup": man.get("dedup"), "reference_totals": man.get("reference_totals", {}),
                 "first_case": {"date_onset": str(first_case.date_onset.date()), "area2": first_case.area2} if first_case is not None and pd.notna(first_case.date_onset) else None,
                 "boundaries": man.get("boundaries")},
        "headline": head,
        "counts": {"cases": n_cases, "suspected": len(S), "not_a_case": int((L.classification == "not_a_case").sum()),
                   "probable": int((L.classification == "probable").sum()), "cases_period": per("cases_report"), "cases_prev": prev("cases_report"),
                   "cases_change_pct": chg(per("cases_report"), prev("cases_report")), "areas_affected": sum(1 for r in rows if r["cases"]),
                   "areas_affected_period": sum(1 for r in rows if r["cases_period"]), "areas_total": len(rows),
                   "incidence_per_100k": round(1e5 * n_cases / popt, 1) if popt else None,
                   "validated_change_pct": chg(per("validated"), prev("validated")) if "validated" in tot else None,
                   "healthcare_workers": int(C.healthcare_worker.astype(str).str.lower().isin(["true", "yes", "1"]).sum()) if "healthcare_worker" in L else None},
        "person": {"age_groups": AG, "median_age": med_iqr(C.age) if "age" in L else None,
                   "age_bands": {"years": AGE_BAND, "open_from": AGE_TOP} if "age" in L else None,
                   "by_sex": {k: int(v) for k, v in C.sex.fillna("unknown").value_counts().items()} if "sex" in L else None},
        "severity": severity, "hospitals": hospitals, "surveillance": surveillance, "vaccination": vaccination,
        "contacts": contacts, "serosurvey": sero, "delays": delays, "growth": growth, "completeness": completeness,
        "areas": rows, "days": [str(d.date()) for d in days], "series": series, "flags": flags,
    }
    os.makedirs(os.path.join(a.workdir, "indicators"), exist_ok=True)
    json.dump(out, open(os.path.join(a.workdir, "indicators", "indicators.json"), "w", encoding="utf-8"), default=to_json)
    print(f"cut-off {cutoff.date()} | period {p_start.date()} to {cutoff.date()} | records {len(L):,} | cases ({case_label}) {n_cases:,}")
    for h in head:
        print(f"  {h['label']}: {h['cumulative']:,}" + (f" | period {h['period']:,} vs {h['previous']:,} ({h['change_pct']}%)" if h["period"] is not None else ""))
    if growth:
        print("  growth:", growth)
    for f in flags:
        print("FLAG:", f)
    print(f"wrote {a.workdir}/indicators/indicators.json")


if __name__ == "__main__":
    main()
