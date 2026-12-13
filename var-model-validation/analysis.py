"""See README.md in this folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
from portfolio_common import CCF, LGD_CARD  # noqa: E402


def volatility_validation(out):
    r, _ = fred_returns()
    x = r["S&P 500"].values; n0 = 500
    lam = 0.94; v = np.empty(len(x)); v[0] = x[:n0].var()
    for t in range(1, len(x)):
        v[t] = lam * v[t - 1] + (1 - lam) * x[t - 1] ** 2      # uses information up to t-1 only
    s = np.sqrt(v)
    z_cal = x[:n0] / s[:n0]
    df, _, _ = stats.t.fit(z_cal, floc=0)
    t_scale = np.sqrt((df - 2) / df)
    q_t = -stats.t.ppf(0.01, df) * t_scale
    test = slice(n0, len(x))
    hits, rows = {}, []
    for name, q in [("EWMA normal", Z99), ("EWMA Student-t", q_t)]:
        var = q * s[test]; hits[name] = (-x[test] > var)
    fhs = np.array([-np.quantile(x[:t] / s[:t], .01) * s[t] for t in range(n0, len(x))])
    hits["Filtered HS"] = (-x[test] > fhs)
    hi = s[test] > np.median(s[test])
    for name, h in hits.items():
        n, k = len(h), int(h.sum())
        rows.append({"model": name, "days": n, "exceptions": k, "expected": round(0.01 * n, 1),
                     "kupiec_p": kupiec(n, k)[1], "christoffersen_p": christoffersen(h), "zone": basel_zone(k, n),
                     "exceptions_high_vol": int(h[hi].sum()), "exceptions_low_vol": int(h[~hi].sum())})
    ev = pd.DataFrame(rows)
    best = ev.sort_values("kupiec_p", ascending=False).iloc[0]
    return save(out, "Volatility Model Validation",
                "Validated three 99% VaR models on S&P 500 daily returns with Kupiec and Christoffersen tests.",
                {"test_days": len(x) - n0, "student_t_df": df,
                 "normal_exceptions": int(ev.loc[0, "exceptions"]), "normal_kupiec_p": ev.loc[0, "kupiec_p"],
                 "t_exceptions": int(ev.loc[1, "exceptions"]), "t_kupiec_p": ev.loc[1, "kupiec_p"],
                 "fhs_exceptions": int(ev.loc[2, "exceptions"]), "fhs_kupiec_p": ev.loc[2, "kupiec_p"],
                 "best_model": best.model}, ev, ["FRED"],
                line_chart(r.index[test], [s[test] * np.sqrt(252) * 100], ["EWMA vol"], "Date", "Annualised vol (%)",
                           "S&P 500 EWMA volatility"))


if __name__ == "__main__":
    result = volatility_validation(Path(__file__).resolve().parent / "outputs")
    print(result["title"] + ": " + result["headline"])
    for k, v in result["metrics"].items():
        print(f"  {k}: {v}")
