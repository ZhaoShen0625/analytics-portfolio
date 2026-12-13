"""See README.md in this folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403


def factor_portfolio(out):
    ind, fac = french()
    ix = ind.index.intersection(fac.index)
    ind, fac = ind.loc[ix].tail(2000), fac.loc[ix].tail(2000)
    cut = int(.78 * len(ind)); tr, te = ind.iloc[:cut], ind.iloc[cut:]
    cov = LedoitWolf().fit(tr).covariance_
    n = cov.shape[0]; w = np.repeat(1 / n, n); step = .15 / np.linalg.eigvalsh(cov).max()

    def simplex(v):
        u = np.sort(v)[::-1]; c = np.cumsum(u) - 1
        k = np.where(u - c / (np.arange(len(v)) + 1) > 0)[0][-1]
        return np.maximum(v - c[k] / (k + 1), 0)
    for _ in range(3000):
        w = simplex(w - step * 2 * cov @ w)
    eq = np.repeat(1 / n, n)
    turnover = np.abs(w - eq).sum() / 2
    cost = turnover * 0.0015
    mv = te.values @ w; mv[0] -= cost; ew = te.values @ eq
    ann = lambda z: (z.mean() * 252, z.std() * np.sqrt(252), z.mean() / z.std() * np.sqrt(252),
                     (np.cumprod(1 + z) / np.maximum.accumulate(np.cumprod(1 + z)) - 1).min())
    beta = np.linalg.lstsq(np.c_[np.ones(len(te)), fac.loc[te.index, ["Mkt-RF", "SMB", "HML"]]],
                           mv - fac.loc[te.index, "RF"].values, rcond=None)[0]
    a_mv, a_ew = ann(mv), ann(ew)
    ev = pd.DataFrame({"industry": tr.columns, "min_var_weight": w, "equal_weight": eq})
    return save(out, "Factor Portfolio Construction",
                "Long-only minimum-variance allocation across 10 US industries with shrinkage covariance, costs and factor exposures.",
                {"train_days": len(tr), "test_days": len(te), "turnover": turnover,
                 "mv_return": a_mv[0], "mv_vol": a_mv[1], "mv_sharpe": a_mv[2], "mv_max_dd": a_mv[3],
                 "ew_return": a_ew[0], "ew_vol": a_ew[1], "ew_sharpe": a_ew[2], "ew_max_dd": a_ew[3],
                 "mv_market_beta": beta[1], "mv_smb": beta[2], "mv_hml": beta[3],
                 "test_start": str(te.index[0].date()), "test_end": str(te.index[-1].date())}, ev, ["Kenneth French"],
                line_chart(te.index, [np.cumprod(1 + mv), np.cumprod(1 + ew)], ["minimum variance", "equal weight"],
                           "Date", "Growth of 1", "Out-of-sample net value"))


if __name__ == "__main__":
    result = factor_portfolio(Path(__file__).resolve().parent / "outputs")
    print(result["title"] + ": " + result["headline"])
    for k, v in result["metrics"].items():
        print(f"  {k}: {v}")
