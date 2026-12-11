"""Shared helpers for Stage 2 descriptive scripts (CIs, captions, paths)."""
import os
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from dedup import load_dedup, read_sheet, OUTDIR, ROOT, CUTOFF  # noqa: F401

Z = 1.959964
VAX_START = pd.Timestamp("2026-03-24")
SOURCE = "Source: outbreak_data_processed_2026-04-29.xlsx (processed; Stage 1 fallback), de-duplicated in memory"
CUTNOTE = "Data cut-off 2026-04-28 (extract 29 Apr 2026); recent days are right-truncated (incomplete)."
OKABE = ["#E69F00", "#56B4E9", "#009E73", "#F0E442", "#0072B2", "#D55E00", "#CC79A7", "#000000"]
HZ_ORDER = ["Lifelo", "Mita", "Ostan", "Renna", "Renren"]


def outdir(sub):
    p = os.path.join(OUTDIR, sub)
    os.makedirs(p, exist_ok=True)
    return p


def wilson(x, n):
    x = np.asarray(x, float); n = np.asarray(n, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        p = x / n
        den = 1 + Z**2 / n
        c = (p + Z**2 / (2 * n)) / den
        h = Z * np.sqrt(p * (1 - p) / n + Z**2 / (4 * n**2)) / den
        lo, hi = np.clip(c - h, 0, 1), np.clip(c + h, 0, 1)
    return p, lo, hi


def clopper(x, n):
    x = np.asarray(x, float); n = np.asarray(n, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        lo = np.where(x > 0, stats.beta.ppf(0.025, x, n - x + 1), 0.0)
        hi = np.where(x < n, stats.beta.ppf(0.975, x + 1, n - x), 1.0)
        p = x / n
    lo = np.where(n > 0, lo, np.nan); hi = np.where(n > 0, hi, np.nan)
    return p, lo, hi


def rr_katz(a, n1, b, n0):
    a, n1, b, n0 = map(lambda v: np.asarray(v, float), (a, n1, b, n0))
    with np.errstate(invalid="ignore", divide="ignore"):
        rr = (a / n1) / (b / n0)
        se = np.sqrt(1 / a - 1 / n1 + 1 / b - 1 / n0)
        return rr, rr * np.exp(-Z * se), rr * np.exp(Z * se)


def caption(fig, extra="", y=0.005):
    txt = SOURCE + ". " + CUTNOTE + (" " + extra if extra else "")
    fig.text(0.01, y, txt, fontsize=7.5, ha="left", va="bottom", wrap=True, color="#333333")


def age_group(a):
    return pd.cut(a, [-0.1, 4.999, 14.999, 64.999, 200], labels=["0-4", "5-14", "15-64", "65+"]).astype(object)


def savefig(fig, path):
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
