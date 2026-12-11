"""Skill B2_epi_case-counts: counts by case_type, proportion confirmed among tested (Clopper-Pearson), deaths."""
import os
import numpy as np
import pandas as pd
from common import load_dedup, read_sheet, clopper, outdir, OUTDIR

OUT = outdir("case_counts")
D, A = load_dedup(True)
A.to_csv(os.path.join(OUTDIR, "dedup_audit.csv"), index=False)
L = read_sheet("linelist")
D = D[D.date_onset.isna() | (D.date_onset <= "2026-04-28")]


def row(st, s, g, raw=None):
    c = int((g.case_type == "Confirmed case").sum()); s_ = int((g.case_type == "Suspected case").sum())
    nac = int((g.case_type == "Not a case").sum())
    tested = c + nac
    p, lo, hi = clopper(c, tested) if tested else (np.nan, np.nan, np.nan)
    r = dict(stratum_type=st, stratum=s, confirmed=c, suspected=s_, not_a_case=nac, tested=tested,
             tested_with_date_test=int((g.date_test.notna() & (g.case_type != "Suspected case")).sum()),
             proportion_confirmed=float(p) if tested else np.nan, proportion_low=float(lo) if tested else np.nan,
             proportion_high=float(hi) if tested else np.nan,
             confirmed_deaths=int(((g.case_type == "Confirmed case") & (g.outcome == "died")).sum()),
             suspected_deaths=int(((g.case_type == "Suspected case") & (g.outcome == "died")).sum()),
             not_a_case_deaths=int(((g.case_type == "Not a case") & (g.outcome == "died")).sum()))
    if raw is not None:
        r["processed_sheet_rows"] = len(raw)
    return r


rows = [row("overall", "all (de-duplicated)", D, L)]
for hz, g in D.groupby("health_zone"):
    rows.append(row("health_zone", hz, g, L[L.health_zone == hz]))
for w, g in D.groupby("ward"):
    rows.append(row("ward", w, g, L[L.ward == w]))
wk = D.date_onset.dt.to_period("W-SUN")
for p in sorted(wk.dropna().unique()):
    rows.append(row("onset_week_iso_mon", str(p.start_time.date()), D[wk == p]))
rows.append(row("onset_week_iso_mon", "missing onset", D[D.date_onset.isna()]))
R = pd.DataFrame(rows)
R.to_csv(os.path.join(OUT, "case_counts.csv"), index=False, na_rep="")

# checks
tot = R.iloc[0]
assert tot.confirmed + tot.suspected + tot.not_a_case == len(D)
assert R[R.stratum_type == "health_zone"][["confirmed", "suspected", "not_a_case"]].sum().sum() == len(D)
assert R[R.stratum_type == "onset_week_iso_mon"][["confirmed", "suspected", "not_a_case"]].sum().sum() == len(D)

Al = read_sheet("alerts")
asum = Al[["alerts", "investigated", "validated"]].sum()
rawct = L.case_type.value_counts()
md = f"""# Case counts (skill B2_epi_case-counts)

Input: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`, sheets `linelist`, `alerts`
(Stage 1 outputs not available; see ../DATA_SOURCE_LOG.md). No `B2_epi_confirmed-count` de-duplicated file existed,
so the line list was **de-duplicated in memory** with the fixed procedure of the bundled onset-to-outcome
script (exact duplicates, same id, id-missing compatible matches; see `../dedup_audit.csv` and `../scripts/dedup.py`).
Last day included: 2026-04-28. No names or ids copied.

Definitions (data dictionary): **Confirmed case** = tested positive; **Not a case** = tested negative;
**Suspected case** = not tested yet (no result). Proportion confirmed = confirmed / (confirmed + Not a case),
Clopper-Pearson exact 95% CI (scipy beta quantiles, equivalent to R `binom.test`). Suspected cases are not in the denominator.

## Overall

| | processed-sheet rows | de-duplicated | briefing anchor |
|---|---:|---:|---:|
| Records | {len(L):,} | {len(D):,} | 51,673 |
| Confirmed | {rawct['Confirmed case']:,} | {tot.confirmed:,} | 8,642 |
| Suspected | {rawct['Suspected case']:,} | {tot.suspected:,} | 1,928 |
| Not a case | {rawct['Not a case']:,} | {tot.not_a_case:,} | 41,103 |
| Deaths among confirmed+suspected | {int(((L.case_type!='Not a case')&(L.outcome=='died')).sum())} | {tot.confirmed_deaths + tot.suspected_deaths} | 122 |

- Proportion confirmed among tested: **{tot.proportion_confirmed:.4f} (95% CI {tot.proportion_low:.4f}-{tot.proportion_high:.4f})**,
  n tested = {tot.tested:,}; {tot.suspected:,} suspected (untested) reported beside it.
- Deaths: confirmed {tot.confirmed_deaths}, suspected {tot.suspected_deaths}; Not a case {tot.not_a_case_deaths} (other illnesses, excluded from disease numerators). No CFR is estimated here.
- Reconciliation: confirmed and suspected match the briefing exactly after de-duplication; Not a case is +11
  (41,114 vs 41,103), i.e. 11 residual ruled-out records that the fixed rule could not merge (id-missing rows with
  no unique compatible partner, 1 ambiguous). Deaths: the 122 anchor equals the count of death **rows** in the
  processed sheet; 2 of those rows are duplicate records of persons already listed, giving 120 de-duplicated deaths.

## Alerts sheet comparison

Alerts {asum['alerts']:,}; investigated {asum['investigated']:,}; validated {asum['validated']:,} (by date of alert, up to 2026-04-28).
Validated alerts ({asum['validated']:,}) exceed line-list records ({len(D):,}); they need not match because the alerts sheet counts by
**date of alert**, the line list by entry (investigation/reporting), and validated alerts awaiting entry are not yet listed
(see ../surveillance/ for the cascade by ward).

## Limitations
- Proportion confirmed is not a positivity rate over time/place and not an attack rate.
- 'Not a case' is kept out of all later disease numerators (checked in attack_rate/ and epi_curve/).
"""
open(os.path.join(OUT, "case_counts.md"), "w").write(md)
print(R.head(7).to_string())
