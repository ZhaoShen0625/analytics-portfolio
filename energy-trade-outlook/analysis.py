"""Energy trade outlook: which countries drive import demand for oil, gas and coal, and how far ahead can it be forecast? (real public data)

Data: Our World in Data energy data set (Energy Institute and EIA figures, to 2024) and daily Brent and WTI prices.
Steps: data checks -> net imports by market -> drivers of change -> back-tested forecasts to 2027 -> crude price spread.
Run: python energy-trade-outlook/analysis.py
"""
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import CACHE, plt, save  # noqa: E402

OUT = HERE / "outputs"; URL = {"owid_energy": "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv", "oil_brent": "https://raw.githubusercontent.com/datasets/oil-prices/main/data/brent-daily.csv", "oil_wti": "https://raw.githubusercontent.com/datasets/oil-prices/main/data/wti-daily.csv"}
MARKETS = {"China": "China", "India": "India", "Japan": "Japan", "South Korea": "South Korea", "European Union (27)": "EU"}; FUELS = ["oil", "gas", "coal"]; MT = {"oil": 11.63, "coal": 8.14}    # TWh per million tonnes


def load(k):
    p = CACHE / f"{k}.csv"
    if not p.exists(): CACHE.mkdir(parents=True, exist_ok=True); urllib.request.urlretrieve(URL[k], p)
    return pd.read_csv(p)


def net_imports(d):
    """Net imports = consumption less production, in TWh. A blank in production is treated as zero only where the last reported value is under 5% of consumption."""
    rows = []; filled = 0
    for c, n in MARKETS.items():
        g = d[(d.country == c) & d.year.between(2000, 2024)].set_index("year")
        for f in FUELS:
            p, u = g[f"{f}_production"].copy(), g[f"{f}_consumption"]; last = p.dropna(); small = last.empty or last.iloc[-1] < .05 * u.dropna().iloc[-1]; gaps = p.isna() & u.notna()
            if gaps.any() and small: p[gaps] = 0; filled += int(gaps.sum())
            rows.append(pd.DataFrame({"market": n, "fuel": f, "year": u.index, "consumption": u.values, "production": p.values, "net": (u - p).values}))
    return pd.concat(rows).dropna().reset_index(drop=True), filled


METHODS = {"No change": lambda v, h: np.repeat(v[-1], h), "5-year trend": lambda v, h: v[-1] + (v[-1] - v[-6]) / 5 * np.arange(1, h + 1), "Damped trend": lambda v, h: v[-1] + (v[-1] - v[-6]) / 5 * np.cumsum(.7 ** np.arange(1, h + 1))}


def backtest(t, h=3):
    e = []
    for (m, f), g in t.groupby(["market", "fuel"]):
        s = g.set_index("year").net
        for o in range(2009, 2022):
            v, a = s.loc[:o].values, s.loc[o + 1:o + h].values
            for k, fn in METHODS.items(): e += [(k, m, f, o, i + 1, x - y, s.loc[o]) for i, (x, y) in enumerate(zip(fn(v, h), a))]
    return pd.DataFrame(e, columns=["method", "market", "fuel", "origin", "h", "error", "base"])


def main():
    d = load("owid_energy"); t, filled = net_imports(d); b = backtest(t); acc = b.assign(a=b.error.abs()).groupby("method").a.sum() / b.groupby("method").apply(lambda g: g.base.abs().sum(), include_groups=False) * 100; best = acc.idxmin(); w = t.pivot_table(index="year", columns=["market", "fuel"], values="net"); ch = (w.loc[2024] - w.loc[2014]).unstack(); fc = []
    for (m, f), g in t.groupby(["market", "fuel"]):
        v = g.set_index("year").net.values; q = b[(b.method == best) & (b.market == m) & (b.fuel == f) & (b.h == 3)].error; r80 = q.abs().quantile(.8); x = METHODS[best](v, 3)[-1]; fc.append((m, f, v[-1], x, x - r80, x + r80, 100 * (q < 0).mean()))
    F = pd.DataFrame(fc, columns=["market", "fuel", "net_2024", "net_2027", "low", "high", "past_under_pct"]); T = w.T.groupby(level="fuel").sum().T; cons = t.pivot_table(index="year", columns=["market", "fuel"], values="consumption"); prod = t.pivot_table(index="year", columns=["market", "fuel"], values="production"); eu = w["EU"]["gas"]
    p = {k: load(f"oil_{k}") for k in ("brent", "wti")}; s = pd.concat([x.set_index(pd.to_datetime(x.iloc[:, 0])).iloc[:, 1].rename(k) for k, x in p.items()], axis=1, sort=True).dropna(); s = s[s.wti > 0]; sp = (s.brent - s.wti); y = sp.loc["2016":].groupby(sp.loc["2016":].index.year).agg(["mean", "std"])
    M = {"years": "2000-2024", "gaps_filled": filled, "forecasts_tested": int(len(b) / 3), **{f"error_{k}_pct": v for k, v in acc.items()}, "best_method": best, "oil_imports_2024_mt": T.oil[2024] / MT["oil"], "oil_change_mt": (T.oil[2024] - T.oil[2014]) / MT["oil"], "india_oil_change_mt": ch.loc["India", "oil"] / MT["oil"], "china_oil_change_mt": ch.loc["China", "oil"] / MT["oil"], "jpkreu_oil_change_mt": (ch.loc[["Japan", "South Korea", "EU"], "oil"].sum()) / MT["oil"], "china_oil_2023_24_mt": (w["China"]["oil"][2024] - w["China"]["oil"][2023]) / MT["oil"], "coal_change_mt": (T.coal[2024] - T.coal[2014]) / MT["coal"], "india_coal_change_mt": ch.loc["India", "coal"] / MT["coal"], "eu_coal_change_mt": ch.loc["EU", "coal"] / MT["coal"], "eu_gas_peak_year": int(eu.idxmax()), "eu_gas_fall_from_peak_pct": 100 * (1 - eu[2024] / eu.max()), "eu_gas_use_change_twh": cons["EU"]["gas"][2024] - cons["EU"]["gas"][2014], "eu_gas_output_change_twh": prod["EU"]["gas"][2024] - prod["EU"]["gas"][2014], "china_gas_change_twh": ch.loc["China", "gas"], "last_price_date": str(s.index[-1].date()), "last_brent": s.brent.iloc[-1], "last_spread": sp.iloc[-1], "spread_1y": sp.iloc[-250:].mean(), "spread_5y_low": sp.iloc[-1250:].quantile(.05), "spread_5y_high": sp.iloc[-1250:].quantile(.95)}
    for r in F.itertuples():
        if r.fuel == "oil" and r.market in ("China", "India"): M[f"{r.market.lower()}_oil_2027_mt"] = {"mid": r.net_2027 / MT["oil"], "low": r.low / MT["oil"], "high": r.high / MT["oil"], "past_under_pct": r.past_under_pct, "now": r.net_2024 / MT["oil"]}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.7)); col = ["#2b5c8a", "#c98", "#444"]; ch.loc[["China", "India", "Japan", "South Korea", "EU"], FUELS].plot.barh(ax=ax[0], color=col, width=.75); ax[0].invert_yaxis(); ax[0].axvline(0, color="k", lw=.8); ax[0].legend(frameon=False, title=""); ax[0].set(title="Change in net imports, 2014 to 2024 (TWh)", ylabel="")
        for m, c in (("China", "#c44"), ("India", "#2b5c8a")):
            z = w[m]["oil"].loc[2010:] / MT["oil"]; r = F[(F.market == m) & (F.fuel == "oil")].iloc[0]; ax[1].plot(z.index, z.values, color=c, label=m); ax[1].errorbar([2027], [r.net_2027 / MT["oil"]], yerr=[[max(0, r.net_2027 - r.low) / MT["oil"]], [max(0, r.high - r.net_2027) / MT["oil"]]], fmt="o", color=c, capsize=4)
        ax[1].set_title("Net oil imports (million tonnes) and 2027 forecast (80% range)"); ax[1].title.set_fontsize(10); ax[1].set_xticks(range(2010, 2028, 4)); ax[1].legend(frameon=False); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Energy Trade Outlook", "Import demand for oil, gas and coal", M, F.round(1), [], chart, {"public_data_sources": URL}); t.round(2).to_csv(OUT / "net_imports.csv", index=False); return M, F, ch


if __name__ == "__main__":
    m, F, ch = main(); [print(k, v if isinstance(v, (str, dict)) else round(float(v), 2)) for k, v in m.items()]; print(F.round(0)); print(ch.round(0))
