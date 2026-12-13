"""Shared helpers and data loaders for the analytics portfolio (FRED and UCI public data)."""
from __future__ import annotations

import io
import json
import zipfile
from functools import lru_cache
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score, roc_curve
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "raw"
FRED_START, FRED_END = "2018-01-01", "2026-12-03"   # fixed window so results are reproducible
SOURCES = {
    "FRED": "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}",
    "UCI Default": "https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients",
    "UCI Online Retail": "https://archive.ics.uci.edu/dataset/352/online+retail",
    "Kenneth French": "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html",
}
Z99 = stats.norm.ppf(0.99)



# ----------------------------------------------------------------- helpers and data
def save(out: Path, title, headline, metrics, evidence, sources, chart=None, extra=None):
    out.mkdir(parents=True, exist_ok=True)
    d = {"title": title, "headline": headline,
         "metrics": {k: (round(float(v), 5) if isinstance(v, (int, float, np.floating, np.integer)) else v)
                     for k, v in metrics.items()},
         "public_data_sources": {s: SOURCES[s] for s in sources}}
    if extra:
        d.update(extra)
    (out / "summary.json").write_text(json.dumps(d, indent=2, default=str), encoding="utf-8")
    evidence.to_csv(out / "evidence.csv", index=False)
    if chart:
        chart(out / "chart.png")
    return d

def kupiec(n, x, p=0.01):
    """Unconditional coverage LR test. Returns (LR, p-value)."""
    if x == 0:
        lr = -2 * n * np.log(1 - p)
    else:
        phat = x / n
        lr = -2 * ((n - x) * np.log(1 - p) + x * np.log(p) - (n - x) * np.log(1 - phat) - x * np.log(phat))
    return lr, 1 - stats.chi2.cdf(lr, 1)

def christoffersen(hits):
    """Independence LR test on a 0/1 exception series. Returns p-value."""
    h = np.asarray(hits).astype(int)
    a, b = h[:-1], h[1:]
    n00, n01 = np.sum((a == 0) & (b == 0)), np.sum((a == 0) & (b == 1))
    n10, n11 = np.sum((a == 1) & (b == 0)), np.sum((a == 1) & (b == 1))
    p01 = n01 / max(n00 + n01, 1); p11 = n11 / max(n10 + n11, 1); p = (n01 + n11) / max(len(a), 1)
    ll = lambda q, k0, k1: (k0 * np.log(1 - q) if q < 1 else 0) + (k1 * np.log(q) if q > 0 else 0)
    lr = -2 * (ll(p, n00 + n10, n01 + n11) - ll(p01, n00, n01) - ll(p11, n10, n11))
    return 1 - stats.chi2.cdf(lr, 1)

def basel_zone(x, n):
    """Traffic-light zone scaled to the backtest length (Basel thresholds are per 250 days)."""
    scale = n / 250
    return "green" if x <= 4 * scale else ("yellow" if x <= 9 * scale else "red")

def line_chart(x, ys, labels, xlabel, ylabel, title):
    def draw(path):
        fig, ax = plt.subplots(figsize=(7.5, 3.6))
        for y, lab in zip(ys, labels):
            ax.plot(x, y, lw=1.3, label=lab)
        ax.set(xlabel=xlabel, ylabel=ylabel, title=title)
        ax.grid(alpha=.2); ax.spines[["top", "right"]].set_visible(False)
        if len(ys) > 1:
            ax.legend(frameon=False, fontsize=8)
        fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig)
    return draw

@lru_cache(maxsize=1)
def fred_prices():
    items = {"SP500": "S&P 500", "NASDAQCOM": "Nasdaq Composite", "DCOILWTICO": "WTI Oil", "DEXUSUK": "USD/GBP"}
    frames = []
    for code, label in items.items():
        d = pd.read_csv(CACHE / f"fred_{code}.csv")
        d.columns = ["date", label]
        d["date"] = pd.to_datetime(d["date"]); d[label] = pd.to_numeric(d[label], errors="coerce")
        frames.append(d.set_index("date"))
    px = pd.concat(frames, axis=1).sort_index().loc[FRED_START:FRED_END]
    return px

@lru_cache(maxsize=1)
def fred_returns():
    """Log returns on dates where all four markets have a valid, positive price (no forward-fill)."""
    px = fred_prices()
    nonpos = int((px <= 0).sum().sum())
    clean = px.where(px > 0).dropna()
    r = np.log(clean).diff().dropna()
    return r, {"raw_dates": len(px), "common_trading_dates": len(clean), "non_positive_prices_removed": nonpos}

@lru_cache(maxsize=1)
def credit():
    _need("uci_credit_default.xls")
    d = pd.read_excel(CACHE / "uci_credit_default.xls", header=1)
    return d.rename(columns={"default payment next month": "default"}).drop(columns="ID")

def credit_features(d):
    x = pd.DataFrame(index=d.index)
    x["log_limit"] = np.log(d.LIMIT_BAL)
    for c in ["PAY_0", "PAY_2", "PAY_3", "PAY_4", "PAY_5", "PAY_6"]:
        x[c] = d[c].clip(-2, 8)
    x["max_delinquency_6m"] = d[["PAY_0", "PAY_2", "PAY_3", "PAY_4", "PAY_5", "PAY_6"]].clip(lower=0).max(axis=1)
    x["months_delinquent_6m"] = (d[["PAY_0", "PAY_2", "PAY_3", "PAY_4", "PAY_5", "PAY_6"]] > 0).sum(axis=1)
    x["utilisation"] = (d.BILL_AMT1 / d.LIMIT_BAL).clip(-0.5, 1.5)
    x["utilisation_change_3m"] = ((d.BILL_AMT1 - d.BILL_AMT3) / d.LIMIT_BAL).clip(-1, 1)
    x["payment_ratio"] = (d.PAY_AMT1 / d.BILL_AMT2.where(d.BILL_AMT2 > 0)).fillna(1).clip(0, 2)
    return x

@lru_cache(maxsize=1)
def retail_raw():
    _need("uci_online_retail.xlsx")
    return pd.read_excel(CACHE / "uci_online_retail.xlsx")

@lru_cache(maxsize=1)
def retail():
    d = retail_raw()
    d = d[(d.Quantity > 0) & (d.UnitPrice > 0) & d.CustomerID.notna()].drop_duplicates().copy()
    d["InvoiceDate"] = pd.to_datetime(d.InvoiceDate)
    d["date"] = d.InvoiceDate.dt.normalize()
    d["revenue"] = d.Quantity * d.UnitPrice
    return d

LGD_CARD = 0.75     # unsecured card LGD assumption

CCF = 0.5           # share of undrawn limit drawn before default

def fit_pd(seed):
    d = credit(); X = credit_features(d)
    a, b, ya, yb = train_test_split(X, d.default, test_size=.3, random_state=seed, stratify=d.default)
    m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=0.5)).fit(a, ya)
    return d, X, m, b, yb

def ead(d):
    drawn = d.BILL_AMT1.clip(lower=0)
    return drawn + CCF * (d.LIMIT_BAL - drawn).clip(lower=0)

def psi(a, b, bins=10):
    """Population stability index of b vs a on deciles of a."""
    edges = np.unique(np.quantile(a, np.linspace(0, 1, bins + 1))); edges[0], edges[-1] = -np.inf, np.inf
    pa = np.histogram(a, edges)[0] / len(a); pb = np.histogram(b, edges)[0] / len(b)
    pa, pb = np.clip(pa, 1e-6, None), np.clip(pb, 1e-6, None)
    return float(np.sum((pb - pa) * np.log(pb / pa)))

def seasonal_forecast(series, test_days=60):
    """Benchmark: same weekday average over the previous four weeks (no future data)."""
    s = series.copy(); idx = s.index
    pred = []
    for t in idx[-test_days:]:
        past = s[(s.index < t) & (s.index.dayofweek == t.dayofweek)].tail(4)
        pred.append(past.mean())
    actual = s.loc[idx[-test_days:]]
    return actual, pd.Series(pred, index=actual.index)

def mape(a, f):
    return float(np.mean(np.abs((a - f) / a)))

def wape(a, f):
    return float(np.abs(a - f).sum() / np.abs(a).sum())

def _need(name):
    if not (CACHE / name).exists():
        raise FileNotFoundError(f"data/raw/{name} not found. Run `python data/download_data.py` first.")


def bar_chart(labels, values, xlabel, ylabel, title, fmt="{:.0f}"):
    def draw(path):
        fig, ax = plt.subplots(figsize=(7.5, 3.6))
        bars = ax.bar([str(l) for l in labels], values, color="#2b5c8a")
        for b, v in zip(bars, values):
            ax.annotate(fmt.format(v), (b.get_x() + b.get_width() / 2, b.get_height()), ha="center", va="bottom", fontsize=8)
        ax.set(xlabel=xlabel, ylabel=ylabel, title=title)
        ax.grid(axis="y", alpha=.2); ax.spines[["top", "right"]].set_visible(False)
        fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig)
    return draw


@lru_cache(maxsize=1)
def french():
    out = []
    _need("ff_10_industries_daily.zip"); _need("ff_factors_daily.zip")
    for name, marker in [("ff_10_industries_daily.zip", ",NoDur"), ("ff_factors_daily.zip", ",Mkt-RF")]:
        with zipfile.ZipFile(CACHE / name) as z:
            lines = z.read(z.namelist()[0]).decode("latin1").splitlines()
        s = next(i for i, x in enumerate(lines) if x.startswith(marker))
        e = next(i for i in range(s + 1, len(lines)) if not lines[i].strip())
        d = pd.read_csv(io.StringIO("\n".join(lines[s:e])))
        d = d.rename(columns={d.columns[0]: "date"})
        d["date"] = pd.to_datetime(d.date.astype(str).str.strip(), format="%Y%m%d")
        out.append(d.set_index("date").apply(pd.to_numeric, errors="coerce") / 100)
    return tuple(out)
