"""Daily trading risk metrics: VaR, stressed VaR, Greeks, stress tests, limits and P&L explain (public FRED prices).

Question: what drives each desk's risk and P&L each day, and which numbers need a call to the desk before they are certified?
Prices are real (S&P 500, GBP/USD, WTI). Desk positions and limits are hypothetical.
Run: python trading-risk-metrics-monitor/analysis.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import basel_zone, fred_prices, kupiec, plt, save  # noqa: E402

OUT = HERE / "outputs"
ASSETS = {"SP500": "S&P 500", "GBPUSD": "USD/GBP", "WTI": "WTI Oil"}
DAYS, HIST, YEAR = 250, 500, 252
STRESS_WINDOW = ("2020-02-03", "2021-01-29")
# desk, asset, instrument, strike as a share of spot, maturity in years, notional in $m (negative = short)
BOOK = [("Equity", "SP500", "put", .95, 1 / 12, -60), ("Equity", "SP500", "call", 1.0, .25, 25), ("Equity", "SP500", "future", 1, 0, -14),
        ("FX", "GBPUSD", "call", 1.0, .25, 80), ("FX", "GBPUSD", "put", 1.0, .25, 80), ("FX", "GBPUSD", "future", 1, 0, 30),
        ("Commodities", "WTI", "future", 1, 0, 9), ("Commodities", "WTI", "call", 1.10, .25, -16)]
LIMITS = {("Equity", "VaR"): .30, ("FX", "VaR"): .19, ("Commodities", "VaR"): .62, ("Equity", "Vega"): .042, ("FX", "Vega"): .44, ("Commodities", "Vega"): .040}
SCEN = {"Equity crash": {"SP500": (-.12, .9), "GBPUSD": (-.03, .3), "WTI": (-.15, .4)}, "Sterling shock": {"SP500": (-.03, .2), "GBPUSD": (-.08, .8), "WTI": (0, 0)},
        "Oil spike": {"SP500": (-.04, .25), "GBPUSD": (-.01, .1), "WTI": (.25, .5)}, "Risk rally": {"SP500": (.05, -.2), "GBPUSD": (.02, -.1), "WTI": (.06, -.1)}}
UNEXPLAINED_SHARE, UNEXPLAINED_MIN = .10, .03                       # certification: 10% of P&L and $0.03m


def market():
    px = fred_prices()[list(ASSETS.values())]; px.columns = list(ASSETS); px = px.where(px > 0).dropna()
    ret = np.log(px).diff().dropna()
    vol = np.sqrt((ret ** 2).ewm(alpha=.06).mean() * YEAR)            # implied-vol proxy: EWMA realised volatility, smoothed
    vol = (.5 * vol + .5 * vol.rolling(60, min_periods=20).mean()).dropna()
    ret = ret.loc[vol.index]; return px.loc[vol.index], ret, vol, np.log(vol).diff().fillna(0)


def value(kind, m, t, s, v):
    """Value per unit of notional, spot starting at 1, strike m, zero rates."""
    if kind == "future": return s - 1
    t = np.maximum(t, 1e-6); d1 = (np.log(s / m) + .5 * v ** 2 * t) / (v * np.sqrt(t)); d2 = d1 - v * np.sqrt(t)
    return s * norm.cdf(d1) - m * norm.cdf(d2) if kind == "call" else m * norm.cdf(-d2) - s * norm.cdf(-d1)


def greeks(kind, m, t, v):
    if kind == "future": return 1.0, 0.0, 0.0, 0.0
    d1 = (np.log(1 / m) + .5 * v ** 2 * t) / (v * np.sqrt(t)); n = norm.pdf(d1)
    return norm.cdf(d1) - (kind == "put"), n / (v * np.sqrt(t)), n * np.sqrt(t), -n * v / (2 * np.sqrt(t))


def sizes(n, seed=4):
    rng = np.random.default_rng(seed); return pd.DataFrame({d: np.exp(np.clip(np.cumsum(rng.normal(0, .025, n)), -.35, .35)) for d in ("Equity", "FX", "Commodities")})


def reprice(desk, mult, v0, ds, dv, dt=0):
    """Desk P&L for arrays of log spot moves and log volatility moves, by asset."""
    out = 0
    for d, a, k, m, t, q in BOOK:
        if d == desk: out = out + q * mult * (value(k, m, t - dt, np.exp(ds[a]), v0[a] * np.exp(dv[a])) - value(k, m, t, 1.0, v0[a]))
    return out


def var99(pnl): return -np.sort(pnl)[int(np.ceil(.01 * len(pnl))) - 1]


def run():
    px, ret, vol, dvol = market(); n = len(px); start = n - DAYS - 1; size = sizes(DAYS + 1); rows = []; sw = slice(*STRESS_WINDOW)
    sr, sv = ret.loc[sw], dvol.loc[sw]
    for i in range(DAYS):
        t = start + i; day = px.index[t]; hr, hv, v0 = ret.iloc[t - HIST + 1:t + 1], dvol.iloc[t - HIST + 1:t + 1], vol.iloc[t]
        for desk in size:
            q = size[desk][i]; r = {"date": day, "desk": desk, "size": q, "VaR": var99(np.asarray(reprice(desk, q, v0, hr, hv))), "SVaR": var99(np.asarray(reprice(desk, q, v0, sr, sv)))}
            g = np.zeros(4); 
            for d, a, k, m, T, nq in BOOK:
                if d == desk: g += nq * q * np.array(greeks(k, m, T, v0[a])); asset = a
            r.update(Delta=g[0], Gamma=g[1], Vega=abs(g[2]) / 100, vega_raw=g[2], theta_raw=g[3])      # vega per 1 vol point
            ds, dv = ret.iloc[t + 1], dvol.iloc[t + 1]; s = np.exp(ds[asset]) - 1; chg = v0[asset] * (np.exp(dv[asset]) - 1)
            r["pnl"] = float(reprice(desk, q, v0, ds, dv, dt=1 / YEAR)); r["delta_pnl"], r["gamma_pnl"], r["vega_pnl"], r["theta_pnl"] = g[0] * s, .5 * g[1] * s * s, g[2] * chg, g[3] / YEAR
            for name, sc in SCEN.items(): r[name] = float(reprice(desk, q, v0, {k: x[0] for k, x in sc.items()}, {k: np.log1p(x[1]) for k, x in sc.items()}))
            if i:                                                  # same position on yesterday's market: splits the VaR move
                tp = t - 1; r["var_prev_mkt"] = var99(np.asarray(reprice(desk, q, vol.iloc[tp], ret.iloc[tp - HIST + 1:tp + 1], dvol.iloc[tp - HIST + 1:tp + 1])))
            rows.append(r)
    d = pd.DataFrame(rows); d["unexplained"] = d.pnl - d[["delta_pnl", "gamma_pnl", "vega_pnl", "theta_pnl"]].sum(axis=1)
    d["query"] = (d.unexplained.abs() > UNEXPLAINED_SHARE * d.pnl.abs()) & (d.unexplained.abs() > UNEXPLAINED_MIN)
    p = d.groupby("desk").VaR.shift(1); d["var_change"] = d.VaR - p; d["position_effect"] = d.var_prev_mkt - p; d["market_effect"] = d.VaR - d.var_prev_mkt
    for k in ("VaR", "Vega"): d[f"{k}_limit"] = [LIMITS[x, k] for x in d.desk]; d[f"{k}_status"] = np.select([d[k] > d[f"{k}_limit"], d[k] > .9 * d[f"{k}_limit"]], ["BREACH", "WARNING"], "OK")
    return d


def workbook(path, d):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook(); H, B, F = Font(name="Arial", bold=True, color="FFFFFF"), Font(name="Arial"), PatternFill("solid", fgColor="1F3B4D")
    cols = ["date", "desk", "VaR", "SVaR", "Delta", "Gamma", "Vega", "pnl", "delta_pnl", "gamma_pnl", "vega_pnl", "theta_pnl"]
    ws = wb.active; ws.title = "Metrics"; ws.append(cols + ["VaR limit", "VaR status", "Vega limit", "Vega status", "Unexplained", "P&L check"])
    for r in d[cols].itertuples(index=False): ws.append([r[0].to_pydatetime(), r[1]] + [round(float(x), 6) for x in r[2:]])
    lim = wb.create_sheet("Limits"); lim.append(["Desk", "VaR limit $m", "Vega limit $m", "Warning at", "Unexplained share", "Unexplained minimum $m"])
    for i, k in enumerate(("Equity", "FX", "Commodities")): lim.append([k, LIMITS[k, "VaR"], LIMITS[k, "Vega"]] + ([.9, UNEXPLAINED_SHARE, UNEXPLAINED_MIN] if i == 0 else []))
    wb.create_sheet("Report")
    for s in wb:
        for row in s.iter_rows():
            for c in row: c.font = B
        for c in s[1]: c.font, c.fill = H, F; s.column_dimensions[c.column_letter].width = 13
        s.freeze_panes = "A2"
    for c in ws["A"][1:]: c.number_format = "dd mmm yyyy"
    wb.save(path)


def main(write=True):
    d = run(); tot = d.groupby("date")[["pnl", "delta_pnl", "gamma_pnl", "vega_pnl", "theta_pnl", "unexplained"]].sum(); M = {"days": DAYS, "first_day": str(d.date.min().date()), "last_day": str(d.date.max().date())}
    for k, g in d.groupby("desk"):
        x = int((g.pnl < -g.VaR).sum()); M[k] = {"var_avg": g.VaR.mean(), "var_max": g.VaR.max(), "svar_ratio": (g.SVaR / g.VaR).mean(), "exceptions": x, "zone": basel_zone(x, DAYS), "kupiec_p": kupiec(DAYS, x)[1],
            "var_breach_days": int((g.VaR_status == "BREACH").sum()), "vega_breach_days": int((g.Vega_status == "BREACH").sum()), "queries": int(g["query"].sum()), "pnl": g.pnl.sum(), "delta": g.delta_pnl.sum(), "gamma": g.gamma_pnl.sum(), "vega": g.vega_pnl.sum(), "theta": g.theta_pnl.sum(),
            "worst_scenario": min(SCEN, key=lambda s: g[s].iloc[-1]), "worst_loss": min(g[s].iloc[-1] for s in SCEN)}
    M.update(desk_days=len(d), queries=int(d["query"].sum()), var_breaches=int((d.VaR_status == "BREACH").sum()), vega_breaches=int((d.Vega_status == "BREACH").sum()),
             explained_pct=100 * (1 - d.unexplained.abs().sum() / d.pnl.abs().sum()))
    b = d[(d.VaR_status == "BREACH") & (d.groupby("desk").VaR_status.shift(1).isin(["OK", "WARNING"]))]; M.update(new_var_breaches=len(b), breaches_market_led=int((b.market_effect > b.position_effect).sum()))
    if write:
        def chart(path):
            fig, ax = plt.subplots(1, 2, figsize=(11, 3.8)); g = d[d.desk == "Equity"]
            ax[0].bar(g.date, g.pnl, color="#9ab", width=1.5, label="Daily P&L"); ax[0].plot(g.date, -g.VaR, color="#c44", label="99% VaR (loss)"); ax[0].axhline(-LIMITS["Equity", "VaR"], color="k", ls=":", lw=1, label="VaR limit"); ax[0].set_title("Equity desk ($m)"); ax[0].legend(frameon=False, fontsize=8); ax[0].tick_params(axis="x", rotation=30)
            c = d.groupby("desk")[["delta_pnl", "gamma_pnl", "vega_pnl", "theta_pnl", "unexplained"]].sum(); c.columns = ["Delta", "Gamma", "Vega", "Theta", "Unexplained"]; c.plot.bar(ax=ax[1], rot=0, width=.8); ax[1].axhline(0, color="k", lw=.6); ax[1].set(title="P&L explain by desk, 250 days ($m)", xlabel=""); ax[1].legend(frameon=False, fontsize=8)
            fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
        save(OUT, "Trading Risk Metrics Monitor", "Daily VaR, SVaR, Greeks, stress and P&L explain", M, d.drop(columns=["vega_raw", "theta_raw", "var_prev_mkt"]).round({k: 5 for k in d.select_dtypes("number")}), ["FRED"], chart); workbook(OUT / "risk_metrics.xlsx", d)
    return M, d


if __name__ == "__main__":
    m, _ = main(); [print(k, v) for k, v in m.items()]
