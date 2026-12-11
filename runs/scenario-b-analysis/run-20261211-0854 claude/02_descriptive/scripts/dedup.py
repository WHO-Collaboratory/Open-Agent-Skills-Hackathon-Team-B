"""Stage 2 shared loader: in-memory, auditable de-duplication of the processed line list.

Ports the fixed procedure of the bundled B2_epi_onset-to-outcome script (steps 1-3) so that
all Stage 2 outputs use the same record set:
  1. remove exact duplicate rows;
  2. rows sharing a non-missing `id` are one record (compatible fields coalesced; conflicts -> missing);
  3. rows with missing `id` join a UNIQUE compatible group: named rows = same case_name + ward and
     agreeing on >= 2 of (sex, age, date_onset, date_reporting); unnamed rows = same ward + date_onset
     and agreeing on all of (sex, age, date_onset, date_reporting). "Compatible" = no non-missing
     field disagrees. Several compatible groups -> kept separate (ambiguous).
Source workbook is read-only. The returned frame has `case_name` and `id` DROPPED (no PII leaves
this module). Only aggregate counts are written (dedup_audit.csv) when run as __main__.
"""
import os
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *[".."] * 5))
SRC = os.path.join(ROOT, "data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx")
OUTDIR = os.path.abspath(os.path.join(HERE, ".."))
CUTOFF = pd.Timestamp("2026-04-28")
OFFICIAL = {"records": 51673, "Confirmed case": 8642, "Not a case": 41103, "Suspected case": 1928, "deaths_not_ruled_out": 122}


def read_sheet(name):
    return pd.read_excel(SRC, sheet_name=name)


def _dedup(L):
    audit = [("processed linelist rows", len(L), "")]
    cols = list(L.columns)
    exact = L.duplicated(keep="first")
    audit.append(("step1 exact duplicate rows removed", int(exact.sum()), ""))
    d = L[~exact].reset_index(drop=True).copy()
    d["grp"] = np.where(d["id"].isna(), "row" + d.index.astype(str), "id" + d["id"].astype(str))
    cmp_cols = [c for c in cols if c != "id"]
    vals = d[cmp_cols]

    def compatible(i, j):
        a, b = vals.iloc[i], vals.iloc[j]
        m = a.notna() & b.notna()
        return bool((a[m] == b[m]).all())

    def eqv(a, b):
        return pd.notna(a) and pd.notna(b) and a == b

    blk_n = d["case_name"].astype(str) + "|" + d["ward"].astype(str)
    blk_n[d["case_name"].isna()] = np.nan
    blk_o = d["ward"].astype(str) + "|" + d["date_onset"].astype(str)
    blk_o[d["date_onset"].isna()] = np.nan
    idx_n = d.groupby(blk_n).indices
    idx_o = d.groupby(blk_o).indices
    n_ambig = n_nameless = n_joined = 0
    for i in np.where(d["id"].isna())[0]:
        named = pd.notna(d.at[i, "case_name"])
        if not named and pd.isna(blk_o[i]):
            continue
        js = idx_n.get(blk_n[i], []) if named else idx_o.get(blk_o[i], [])
        js = [j for j in js if j != i]
        ok = []
        for j in js:
            agree = [eqv(d.at[i, c], d.at[j, c]) for c in ("sex", "age", "date_onset", "date_reporting")]
            if (sum(agree) >= 2 if named else all(agree)) and compatible(i, j):
                ok.append(j)
        gs = set(d.loc[ok, "grp"]) if ok else set()
        if len(gs) == 1:
            d.at[i, "grp"] = gs.pop(); n_joined += 1
            if not named:
                n_nameless += 1
        elif len(gs) > 1:
            n_ambig += 1
    sizes = d.groupby("grp").size()
    n_merged = int((sizes - 1).sum())
    # coalesce: unique non-missing value; conflicting -> missing
    multi = d[d["grp"].isin(sizes[sizes > 1].index)]
    single = d[~d["grp"].isin(sizes[sizes > 1].index)]
    n_conf = 0
    rows = []
    for g, sub in multi.groupby("grp"):
        out = {}
        conf = False
        for c in cols:
            u = sub[c].dropna().unique()
            if len(u) == 1:
                out[c] = u[0]
            elif len(u) > 1:
                out[c] = np.nan if c != "id" else u[0]; conf = conf or c != "id"
            else:
                out[c] = np.nan
        n_conf += conf
        rows.append(out)
    D = pd.concat([single[cols], pd.DataFrame(rows, columns=cols)], ignore_index=True)
    for c in cols:
        if c.startswith("date"):
            D[c] = pd.to_datetime(D[c])
    audit.append(("step2+3 rows merged into same-id or compatible id-missing records", n_merged,
                  f"{n_joined} id-missing rows joined a record ({n_nameless} without name); {n_ambig} ambiguous kept separate; {n_conf} merged records with conflicting values"))
    audit.append(("de-duplicated records", len(D), f"official {OFFICIAL['records']}; diff {len(D) - OFFICIAL['records']}"))
    for ct in ("Confirmed case", "Suspected case", "Not a case"):
        n = int((D.case_type == ct).sum()); raw = int((L.case_type == ct).sum())
        audit.append((f"{ct}: de-duplicated (raw rows {raw})", n, f"official {OFFICIAL[ct]}; diff {n - OFFICIAL[ct]}"))
    dth = int(((D.case_type != "Not a case") & (D.outcome == "died")).sum())
    dth_raw = int(((L.case_type != "Not a case") & (L.outcome == "died")).sum())
    audit.append((f"deaths among confirmed+suspected: de-duplicated (raw rows {dth_raw})", dth, f"official 122; diff {dth - 122}"))
    audit.append(("deaths among Not a case (de-duplicated; excluded from disease numerators)",
                  int(((D.case_type == "Not a case") & (D.outcome == "died")).sum()), ""))
    return D, pd.DataFrame(audit, columns=["step", "n", "note"])


_CACHE = {}


def load_dedup(return_audit=False):
    if "D" not in _CACHE:
        L = read_sheet("linelist")
        D, A = _dedup(L)
        D = D.drop(columns=["case_name", "id"])  # PII never leaves this module
        _CACHE["D"], _CACHE["A"] = D, A
    return (_CACHE["D"], _CACHE["A"]) if return_audit else _CACHE["D"]


if __name__ == "__main__":
    D, A = load_dedup(True)
    A.to_csv(os.path.join(OUTDIR, "dedup_audit.csv"), index=False)
    print(A.to_string(index=False))
