"""Global credit relative-value and portfolio monitor (simulated bond data).

Question: which bonds trade wide or tight for their risk, and is the portfolio's credit risk where the manager wants it?
Steps: composite rating across agencies -> monthly cross-sectional spread model -> residual z-scores
-> walk-forward test of the signal after costs -> DTS, sector and rating-change monitoring.
Run: python credit-relative-value-monitor/analysis.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, psi, save  # noqa: E402

OUT = HERE / "outputs"

SEED = 14
RAT = ["AAA", "AA", "A", "BBB", "BB", "B"]
SECT = ["Banks", "Utilities", "Industrials", "Telecoms", "Consumer", "Energy"]
NB, NM, COST_BP = 480, 60, 35              # cost: bp of price per round trip, per leg


def simulate(seed=SEED):
    rng = np.random.default_rng(seed)
    iss = pd.DataFrame({"issuer": np.arange(160), "sector": rng.choice(SECT, 160), "notch": rng.choice(np.arange(3, 17), 160)})
    iss["esg"] = np.clip(rng.normal(5, 1.8, 160), 0, 10)
    b = pd.DataFrame({"bond": np.arange(NB), "issuer": rng.integers(0, 160, NB), "duration": rng.uniform(1.5, 11, NB)}).merge(iss, on="issuer").sort_values("bond")
    b["currency"] = rng.choice(["EUR", "USD", "GBP"], NB, p=[.45, .4, .15]); b["subordinated"] = ((b.sector == "Banks") & (rng.random(NB) < .35)).astype(int)
    for a in ("sp", "moodys", "fitch"):
        b[a] = np.clip(b.notch + rng.choice([-1, 0, 1], NB, p=[.14, .72, .14]), 1, 18).astype(float)
        b.loc[rng.random(NB) < .12, a] = np.nan
    b.loc[b[["sp", "moodys", "fitch"]].isna().all(axis=1), "sp"] = b.notch
    sect = dict(zip(SECT, [.05, -.12, 0, .06, -.03, .10]))
    fair = 2.65 + .155 * b.notch + .28 * np.log(b.duration) + b.sector.map(sect) + .42 * b.subordinated - .022 * (b.esg - 5) + b.currency.map({"EUR": 0, "USD": .06, "GBP": .11})
    mkt = np.cumsum(rng.normal(0, .06, NM)); dev = rng.normal(0, .2, NB); sec_dev = np.zeros(6); si = b.sector.map({k: i for i, k in enumerate(SECT)}).values; rows = []
    for t in range(NM):
        sec_dev = .9 * sec_dev + rng.normal(0, .06, 6)             # sector shocks
        dev = .93 * dev + rng.normal(0, .075, NB)                 # mispricing that fades slowly, plus noise
        rows.append(b.assign(month=t, spread=np.exp(fair + mkt[t] + dev + sec_dev[si] + rng.normal(0, .02, NB))))
    return pd.concat(rows, ignore_index=True)


def composite(d):
    """Middle of three ratings, lower of two, or the only one available."""
    r = np.sort(d[["sp", "moodys", "fitch"]].values, axis=1)      # NaN sorts last; higher notch = weaker rating
    n = (~np.isnan(r)).sum(axis=1)
    return np.where(n == 1, r[:, 0], r[:, 1])


def fit_month(g):
    X = pd.concat([g[["comp", "subordinated", "esg"]], np.log(g.duration).rename("ld"),
                   pd.get_dummies(g.sector, drop_first=True), pd.get_dummies(g.currency, drop_first=True)], axis=1).astype(float)
    X.insert(0, "const", 1.0); y = np.log(g.spread)
    beta, *_ = np.linalg.lstsq(X.values, y.values, rcond=None); res = y.values - X.values @ beta
    return pd.DataFrame({"fair": np.exp(X.values @ beta), "z": res / res.std(ddof=X.shape[1]), "resid_bp": g.spread.values - np.exp(X.values @ beta),
                         "r2": 1 - (res ** 2).sum() / ((y - y.mean()) ** 2).sum()}, index=g.index), dict(zip(X.columns, beta))


def main():
    d = simulate(); d["comp"] = composite(d)
    parts, betas = zip(*[fit_month(g) for _, g in d.groupby("month")])
    d = d.join(pd.concat(parts))
    d = d.sort_values(["bond", "month"]); H = 3
    nxt = d.groupby("bond").spread.shift(-H)
    d["excess_bp"] = -(nxt - d.spread) * (d.duration - H / 12) + d.spread * H / 12       # spread-change P&L plus carry, bp of price
    t = d.dropna(subset=["excess_bp"]).copy()
    g = t.groupby(["month", pd.cut(t.comp, [0, 10, 18], labels=["IG", "HY"])], observed=True)
    t["bucket"] = g.z.transform(lambda x: pd.qcut(x, 5, labels=False))
    q = t.groupby("bucket").agg(z=("z", "mean"), spread_change_bp=("spread", "size"), excess_bp=("excess_bp", "mean"))
    q["spread_change_bp"] = (d.groupby("bond").spread.shift(-H) - d.spread).reindex(t.index).groupby(t.bucket).mean()
    ls = t.pivot_table(index="month", columns="bucket", values="excess_bp")
    spread = (ls[4] - ls[0])[::H]                                                          # non-overlapping quarters
    net = spread - 2 * COST_BP
    # current portfolio monitor
    now = d[d.month == NM - 1].copy(); rng = np.random.default_rng(3)
    port = now.sample(70, random_state=6).copy(); port["w"] = rng.dirichlet(np.ones(70) * 4)
    now["w"] = 1 / len(now)
    dts = lambda x: (x.w * x.duration * x.spread).sum()
    sec = pd.DataFrame({"portfolio": port.assign(c=port.w * port.duration * port.spread).groupby("sector").c.sum(),
                        "index": now.assign(c=now.w * now.duration * now.spread).groupby("sector").c.sum()}); sec["active"] = sec.portfolio - sec["index"]
    split = port[port[["sp", "moodys", "fitch"]].max(axis=1).gt(10) & port[["sp", "moodys", "fitch"]].min(axis=1).le(10)]
    out = port.assign(z=port.z.round(2)).sort_values("z")
    M = {"bonds": NB, "issuers": int(d.issuer.nunique()), "months": NM, "mean_r2_pct": 100 * d.groupby("month").r2.first().mean(),
         "notch_effect_pct": 100 * (np.exp(np.mean([b["comp"] for b in betas])) - 1), "sub_effect_pct": 100 * (np.exp(np.mean([b["subordinated"] for b in betas])) - 1),
         "wide_excess_bp": q.excess_bp[4], "tight_excess_bp": q.excess_bp[0], "gross_long_short_bp": spread.mean(), "net_long_short_bp": net.mean(),
         "quarters_tested": len(net), "quarters_positive": int((net > 0).sum()), "t_stat_net": net.mean() / (net.std(ddof=1) / np.sqrt(len(net))),
         "portfolio_bonds": len(port), "portfolio_dts": dts(port), "index_dts": dts(now), "dts_ratio": dts(port) / dts(now),
         "largest_active_sector": sec.active.abs().idxmax(), "largest_active_dts": sec.active[sec.active.abs().idxmax()],
         "split_rated_ig_hy": len(split), "portfolio_tight_flags": int((port.z < -1.5).sum()), "portfolio_wide_flags": int((port.z > 1.5).sum()),
         "round_trip_cost_bp_per_leg": COST_BP}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
        ax[0].bar(["Tightest", "2", "3", "4", "Widest"], q.excess_bp, color="#2b5c8a"); ax[0].set_title("Average 3-month excess return by signal bucket (bp)")
        x = np.arange(len(sec)); ax[1].bar(x, sec.active, color=["#c44" if v > 0 else "#2a7" for v in sec.active]); ax[1].set_xticks(x, sec.index, fontsize=8)
        ax[1].axhline(0, color="k", lw=.6); ax[1].set_title("Active DTS by sector (portfolio minus index)")
        fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Global Credit Relative-Value Monitor", "Spread model, signal test and portfolio monitor", M, q.reset_index().round(3), [], chart)
    out[["bond", "issuer", "sector", "comp", "duration", "spread", "fair", "resid_bp", "z", "w"]].round(3).to_csv(OUT / "portfolio_monitor.csv", index=False)
    return M, q, sec


if __name__ == "__main__":
    for r in main():
        print(r)
