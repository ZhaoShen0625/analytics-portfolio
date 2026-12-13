"""See README.md in this folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
from portfolio_common import CCF, LGD_CARD  # noqa: E402


def market_risk_engine(out):
    r, dq = fred_returns()
    w = np.repeat(0.25, 4); notional = 10_000_000
    pnl = (np.exp(r) - 1).values @ w * notional
    loss = -pnl
    hs_var = np.quantile(loss, .99); hs_es = loss[loss >= hs_var].mean()
    cov = (np.exp(r) - 1).cov().values
    sig = np.sqrt(w @ cov @ w) * notional
    par_var = Z99 * sig
    comp = w * (cov @ w) / (w @ cov @ w)            # Euler share of portfolio variance
    # rolling 500-day backtest: historical simulation vs normal vs EWMA-filtered HS
    win, rows = 500, []
    lam = 0.94; v = np.var(pnl[:win]); ewma = np.empty(len(pnl))
    for t in range(len(pnl)):
        ewma[t] = v; v = lam * v + (1 - lam) * pnl[t] ** 2
    for t in range(win, len(pnl)):
        hist = pnl[t - win:t]
        hs = -np.quantile(hist, .01)
        nm = -(hist.mean() - Z99 * hist.std())
        z = hist / np.sqrt(ewma[t - win:t]); fhs = -np.quantile(z, .01) * np.sqrt(ewma[t])
        rows.append((r.index[t], pnl[t], hs, nm, fhs))
    bt = pd.DataFrame(rows, columns=["date", "pnl", "var_hs", "var_normal", "var_fhs"])
    res = {}
    for m in ["var_hs", "var_normal", "var_fhs"]:
        hits = (-bt.pnl > bt[m]).values; n, x = len(hits), int(hits.sum())
        res[m] = {"exceptions": x, "expected": round(0.01 * n, 1), "kupiec_p": round(kupiec(n, x)[1], 4),
                  "zone": basel_zone(x, n), "avg_var_usd": round(bt[m].mean())}
    worst = int(np.argmin(pnl))
    pnl_s = pd.Series(pnl, index=r.index)
    windows = {"COVID crash (20 Feb-23 Mar 2020)": ("2020-02-20", "2020-03-23"),
               "Oil collapse (6-21 Apr 2020)": ("2020-04-06", "2020-04-21"),
               "2022 rate shock (3 Jan-12 Oct 2022)": ("2022-01-03", "2022-10-12")}
    stress = {k: round(float(pnl_s.loc[a:b].sum())) for k, (a, b) in windows.items()}
    comp_var = comp * par_var          # Euler allocation of parametric VaR
    ev = pd.DataFrame({"asset": r.columns, "weight": w, "daily_vol_pct": np.sqrt(np.diag(cov)) * 100,
                       "share_of_portfolio_variance_pct": comp * 100, "component_var_usd": comp_var})
    return save(out, "Multi-Asset Market Risk Engine",
                "One-day 99% VaR/ES for a $10m equal-weight S&P 500, Nasdaq, WTI and GBP portfolio, with a rolling backtest.",
                {"return_days": len(r), "historical_var_usd": hs_var, "historical_es_usd": hs_es,
                 "parametric_var_usd": par_var, "es_to_var": hs_es / hs_var,
                 "worst_day_loss_usd": -pnl[worst], "worst_day": str(r.index[worst].date()),
                 "backtest_days": len(bt)},
                ev, ["FRED"],
                line_chart(bt.date, [-bt.pnl.clip(upper=0), bt.var_hs, bt.var_fhs], ["daily loss", "HS VaR", "FHS VaR"],
                           "Date", "USD", "Rolling 99% VaR vs realised loss"),
                extra={"data_quality": dq, "backtest": res, "historical_stress_pnl_usd": stress,
                       "largest_var_contributor": str(r.columns[int(np.argmax(comp))]),
                       "largest_var_contribution_pct": round(float(comp.max() * 100), 1)})


if __name__ == "__main__":
    result = market_risk_engine(Path(__file__).resolve().parent / "outputs")
    print(result["title"] + ": " + result["headline"])
    for k, v in result["metrics"].items():
        print(f"  {k}: {v}")
