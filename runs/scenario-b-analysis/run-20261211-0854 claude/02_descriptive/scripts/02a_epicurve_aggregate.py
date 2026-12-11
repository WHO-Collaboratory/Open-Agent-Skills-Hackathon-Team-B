"""Skill epi-curve (part a, Python): audit dates and write AGGREGATED daily counts + truncation window.
Plotting is done in R with incidence2 (02b_epicurve_plot.R) from these aggregate counts only."""
import os
import numpy as np
import pandas as pd
from common import load_dedup, outdir, CUTOFF

OUT = outdir("epi_curve")
D = load_dedup()
n_all = len(D)
X = D[D.case_type != "Not a case"].copy()
n_excl = n_all - len(X)
X["case_type"] = X.case_type.str.replace(" case", "", regex=False)
X["outcome2"] = X.outcome.fillna("pending")

# date audit among included cases
aud = []
for c in ["date_onset", "date_reporting", "date_test", "date_admission", "date_outcome"]:
    v = X[c]
    aud.append(dict(date_column=c, n_included=len(X), n_missing=int(v.isna().sum()), pct_missing=round(100 * v.isna().mean(), 2),
                    min=str(v.min().date()), max=str(v.max().date()), n_after_cutoff=int((v > CUTOFF).sum()),
                    n_before_onset=int((v < X.date_onset).sum()) if c != "date_onset" else 0,
                    n_before_2026_03_06=int((v < "2026-03-06").sum())))
pd.DataFrame(aud).to_csv(os.path.join(OUT, "date_audit.csv"), index=False)

# onset->reporting delay (all not-ruled-out cases), and completeness by days since onset
dl = (X.date_reporting - X.date_onset).dt.days
ok = dl.notna() & (dl >= 0)
# untruncated cohort: onset <= cutoff - 28 d
early = ok & (X.date_onset <= CUTOFF - pd.Timedelta(days=28)) & (dl <= 28)
de = dl[early]
qs = de.quantile([.25, .5, .75, .9, .95]).to_dict()
F = np.array([(de <= k).mean() for k in range(0, 29)])
cmp = pd.DataFrame({"days_since_onset_at_cutoff": range(0, 29), "expected_completeness": F})
cmp.to_csv(os.path.join(OUT, "onset_to_report_completeness.csv"), index=False)
k90 = int(np.argmax(F >= 0.90)); k95 = int(np.argmax(F >= 0.95))
# shade onset dates with completeness < 95%: onset > cutoff - k95
trunc = dict(n_delay_pairs=int(ok.sum()), n_untruncated_cohort=int(early.sum()), n_negative=int((dl < 0).sum()),
             median=qs[.5], q25=qs[.25], q75=qs[.75], p90=qs[.9], p95=qs[.95],
             days_to_90pct=k90, days_to_95pct=k95,
             shade90_start=str((CUTOFF - pd.Timedelta(days=k90 - 1)).date()),
             shade95_start=str((CUTOFF - pd.Timedelta(days=k95 - 1)).date()),
             n_onset_missing=int(X.date_onset.isna().sum()), n_report_missing=int(X.date_reporting.isna().sum()),
             n_included=len(X), n_ruled_out_excluded=n_excl, n_dedup=n_all)
pd.DataFrame([trunc]).to_csv(os.path.join(OUT, "truncation_window.csv"), index=False)

frames = []
for dcol, lab in [("date_onset", "onset"), ("date_reporting", "reporting"), ("date_outcome", "outcome")]:
    for strat in ["case_type", "health_zone", "outcome2"]:
        g = X.dropna(subset=[dcol]).groupby([dcol, "case_type", strat] if strat != "case_type" else [dcol, "case_type"]).size()
        g = g.reset_index(name="count").rename(columns={dcol: "date"})
        if strat == "case_type":
            g["stratum"] = g["case_type"]
        else:
            g = g.rename(columns={strat: "stratum"})
        g["date_type"] = lab; g["stratifier"] = strat
        frames.append(g[["date_type", "stratifier", "date", "case_type", "stratum", "count"]])
E = pd.concat(frames)
E = E[~((E.date_type == "outcome") & (E.stratifier != "outcome2"))]
E["date"] = E.date.dt.date.astype(str)
E.to_csv(os.path.join(OUT, "epicurve_summary_counts.csv"), index=False)
# missing counts per graph (aggregate)
miss = []
for dcol, lab in [("date_onset", "onset"), ("date_reporting", "reporting"), ("date_outcome", "outcome")]:
    sub = X if lab != "outcome" else X[X.outcome.notna()]
    miss.append(dict(date_type=lab, n_eligible=len(sub), n_missing_date=int(sub[dcol].isna().sum()),
                     pct_missing=round(100 * sub[dcol].isna().mean(), 2)))
pd.DataFrame(miss).to_csv(os.path.join(OUT, "missing_by_graph.csv"), index=False)
print(pd.DataFrame([trunc]).T)
print(pd.DataFrame(aud))
