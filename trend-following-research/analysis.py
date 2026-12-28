"""Does trend following still work? Real prices, one-day lag, costs, a held-out period and a multiple-testing correction."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403

OUT = Path(__file__).resolve().parent / "outputs"
FX = {"Australia": 1, "Canada": -1, "Euro": 1, "Japan": -1, "New Zealand": 1, "Norway": -1, "Sweden": -1, "Switzerland": -1, "United Kingdom": 1}
RAW_FX = "https://raw.githubusercontent.com/datasets/exchange-rates/main/data/daily.csv"
RAW_BRENT = "https://raw.githubusercontent.com/datasets/oil-prices/main/data/brent-daily.csv"
START, SPLIT = "1999-06-01", "2015-01-01"
TARGET, COST = .10, .0003                      # 10% yearly volatility target; 3bp per unit traded
SPEEDS = [21, 42, 63, 126, 189, 252]           # look-backs in trading days, fixed before testing


def cached(name, url):
    f = CACHE / name
    if not f.exists(): f.parent.mkdir(parents=True, exist_ok=True); pd.read_csv(url).to_csv(f, index=False)
    return pd.read_csv(f, parse_dates=["Date"])


def load():
    """Daily returns: nine currencies against the dollar, Brent, and US shares over cash."""
    d = cached("fx_daily.csv", RAW_FX).pivot_table(index="Date", columns="Country", values="Exchange rate")
    r = pd.DataFrame()
    names = {c.lower(): c for c in d.columns}
    for c in FX:
        s = d[names[c.lower()]].dropna()
        # quotes are foreign currency per dollar, so invert: a rise means the currency gained
        r[c] = (1 / s).pct_change()
    r["Brent"] = cached("oil_brent.csv", RAW_BRENT).set_index("Date").Price.pct_change()
    _, fac = french(); r["US shares"] = fac["Mkt-RF"]
    r = r.loc[START:fac.index[-1]]
    return r[r["US shares"].notna()]


def positions(r, look):
    """Long if the past return is positive, short if negative, sized so each market carries equal risk."""
    vol = r.ewm(span=60, min_periods=40).std() * np.sqrt(252)
    trend = np.sign(r.fillna(0).rolling(look).sum())
    return (trend / vol.clip(lower=.03)).iloc[max(SPEEDS):]      # every speed starts on the same day


def backtest(r, w, cost=COST, lag=1):
    """Trade on the next day's return. Portfolio is scaled to the risk target using past data only."""
    r = r.reindex(w.index); w = w / r.shape[1]
    raw = (w.shift(lag) * r).sum(axis=1)
    k = (TARGET / (raw.ewm(span=120, min_periods=60).std() * np.sqrt(252))).clip(upper=4).shift(1)
    w = w.mul(k, axis=0); gross = (w.shift(lag) * r).sum(axis=1)
    return (gross - w.diff().abs().sum(axis=1).shift(lag) * cost).loc[lambda s: k.notna()].dropna()


def sharpe(x): return x.mean() / x.std() * np.sqrt(252)
def drawdown(x): c = (1 + x).cumprod(); return (c / c.cummax() - 1).min()


def boot(x, n=2000, block=60, seed=5):
    """Block bootstrap range for the Sharpe ratio: keeps runs of good and bad days together."""
    g = np.random.default_rng(seed); v = x.to_numpy(); m = len(v) // block
    i = (g.integers(0, len(v) - block, (n, m))[:, :, None] + np.arange(block)).reshape(n, -1); s = v[i]
    return np.percentile(s.mean(1) / s.std(1) * np.sqrt(252), [5, 95])


def deflated(x, trials):
    """Probability that the true Sharpe is above what the best of several lucky trials would show (Bailey and Lopez de Prado)."""
    s, n = x.mean() / x.std(), len(x); sd = np.std(trials, ddof=1) / np.sqrt(252); k = len(trials); e = .5772
    s0 = sd * ((1 - e) * stats.norm.ppf(1 - 1 / k) + e * stats.norm.ppf(1 - 1 / (k * np.e)))
    return stats.norm.cdf((s - s0) * np.sqrt(n - 1) / np.sqrt(1 - stats.skew(x) * s + (stats.kurtosis(x, fisher=False) - 1) / 4 * s * s))


def main():
    r = load(); runs = {k: backtest(r, positions(r, k)) for k in SPEEDS}
    w = sum(positions(r, k) for k in SPEEDS) / len(SPEEDS); blend = backtest(r, w); free = backtest(r, w, 0)
    hold = backtest(r, (1 / (r.ewm(span=60, min_periods=40).std() * np.sqrt(252)).clip(lower=.03)).iloc[max(SPEEDS):])
    tab = pd.DataFrame([[f"{k} days", sharpe(v[:SPLIT]), sharpe(v[SPLIT:])] for k, v in runs.items()] + [["Blend of all six", sharpe(blend[:SPLIT]), sharpe(blend[SPLIT:])], ["Always long", sharpe(hold[:SPLIT]), sharpe(hold[SPLIT:])]], columns=["speed", "sharpe_design", "sharpe_test"])
    best = max(SPEEDS, key=lambda k: sharpe(runs[k][:SPLIT])); te = blend[SPLIT:]; lo, hi = boot(te)
    mk = r["US shares"].reindex(blend.index); q = pd.qcut(mk.resample("QE").sum(), 5, labels=False); bq = blend.resample("QE").sum()
    byyear = blend.groupby(blend.index.year).sum()
    one = {c: sharpe(backtest(r[[c]].dropna(), sum(positions(r[[c]].dropna(), k) for k in SPEEDS) / 6)[SPLIT:]) for c in r}
    m = {"markets": r.shape[1], "days": len(r), "start": str(r.index[0].date()), "end": str(r.index[-1].date()), "best_speed_design": best,
         "best_speed_design_sharpe": sharpe(runs[best][:SPLIT]), "best_speed_test_sharpe": sharpe(runs[best][SPLIT:]),
         "blend_design_sharpe": sharpe(blend[:SPLIT]), "blend_test_sharpe": sharpe(te), "test_low": lo, "test_high": hi,
         "test_return": te.mean() * 252, "test_vol": te.std() * np.sqrt(252), "test_drawdown": drawdown(te), "full_sharpe": sharpe(blend),
         "test_sharpe_no_cost": sharpe(free[SPLIT:]), "cost_per_year": (free - blend).mean() * 252, "deflated_prob_design_best": deflated(runs[best][:SPLIT], [sharpe(v[:SPLIT]) for v in runs.values()]),
         "corr_shares": blend.corr(mk), "worst_quarters_return": bq[q == 0].mean(), "worst_quarters_shares": mk.resample("QE").sum()[q == 0].mean(), "return_2008": byyear[2008], "return_2022": byyear[2022],
         "lookahead_sharpe": sharpe(backtest(r, w, lag=0)[SPLIT:]), "markets_positive_test": int(sum(v > 0 for v in one.values()))}
    fig, ax = plt.subplots(1, 2, figsize=(11, 4)); c = (1 + blend).cumprod(); ax[0].plot(c, color="#1F3B4D"); ax[0].axvline(pd.Timestamp(SPLIT), color="#C44E52", ls="--"); ax[0].text(pd.Timestamp(SPLIT), c.min(), " test period", color="#C44E52", fontsize=9); ax[0].set_title("Growth of 1 after costs, blend of six speeds", fontsize=10)
    x = np.arange(len(tab)); ax[1].barh(x + .2, tab.sharpe_design, .4, color="#9DB4C0", label="2000–2014"); ax[1].barh(x - .2, tab.sharpe_test, .4, color="#C44E52", label="2015–2026"); ax[1].set_yticks(x, tab.speed); ax[1].invert_yaxis(); ax[1].axvline(0, color="k", lw=.6); ax[1].legend(frameon=False); ax[1].set_title("Sharpe ratio: design period and test period", fontsize=10); fig.tight_layout()
    OUT.mkdir(parents=True, exist_ok=True); pd.Series(one, name="sharpe_test").round(3).to_csv(OUT / "by_market.csv", index_label="market")
    save(OUT, "Trend Following Research", "Trend signals on 11 markets, tested on a held-out period with costs and a multiple-testing check.", m, tab, ["Kenneth French"], lambda p: fig.savefig(p, dpi=130), {"other_data": [RAW_FX, RAW_BRENT]})
    return m, tab, r


if __name__ == "__main__":
    m, tab, _ = main(); print(tab.round(2).to_string())
    for k, v in m.items(): print(k, v)
