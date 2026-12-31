"""Emerging market currency monitor on real prices and exchange rates from The Economist's Big Mac index, 2000 to 2026."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
import statsmodels.api as sm  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs"
URL = "https://raw.githubusercontent.com/TheEconomist/big-mac-data/master/output-data/big-mac-full-index.csv"
EM = "TUR ZAF EGY POL HUN CZE UKR ROU MDA BRA MEX COL CHL PER ARG IDN IND THA PHL MYS CHN KOR PAK LKA VNM ISR AZE".split()   # hard pegs to the dollar are left out
CEEMEA = "TUR ZAF EGY POL HUN CZE UKR ROU MDA ISR AZE".split()
BIG, WARN = np.log(1.2), .10   # a fall of a sixth or more against the dollar; prices rising 10 points faster than in the US


def load():
    f = CACHE / "rd_bigmac.csv"
    if not f.exists(): f.parent.mkdir(parents=True, exist_ok=True); pd.read_csv(URL).to_csv(f, index=False)
    return pd.read_csv(f, parse_dates=["date"])


def pair(g, months):
    """Row index of the observation closest to `months` away, if within 6 weeks. Gaps are left empty, never filled."""
    want = g.date + pd.DateOffset(months=months); idx = np.abs(g.date.to_numpy()[None, :] - want.to_numpy()[:, None]).argmin(1); ok = np.abs(g.date.to_numpy()[idx] - want.to_numpy()) <= np.timedelta64(45, "D"); return np.where(ok, idx, -1)


def panel(d):
    """One row per country and date. Signals use only that date and earlier; the outcome is the next 12 months."""
    us = d[d.iso_a3 == "USA"].set_index("date").local_price; r = []; redenominated = 0
    for c in EM:
        g = d[d.iso_a3 == c].sort_values("date").reset_index(drop=True); lp, fx = np.log(g.local_price), np.log(g.dollar_ex); jump = (lp.diff() < -2) & (fx.diff() < -2); redenominated += int(jump.sum())
        k = jump.cumsum(); shift = np.round((-fx.diff().where(jump, 0) / np.log(10))) * np.log(10); lp, fx = lp + shift.cumsum(), fx + shift.cumsum()   # e.g. six zeros removed from the lira
        u = np.log(g.date.map(us)); back, fwd = pair(g, -12), pair(g, 12); take = lambda s, i: np.where(i >= 0, s.to_numpy()[i], np.nan)
        r.append(pd.DataFrame({"iso": c, "name": g.name if isinstance(g.name, str) else g["name"], "date": g.date, "excess_inflation": (lp - take(lp, back)) - (u - take(u, back)), "valuation": g.USD_adjusted, "past_fall": fx - take(fx, back), "next_fall": take(fx, fwd) - fx, "end": np.where(fwd >= 0, g.date.to_numpy()[fwd], np.datetime64("NaT"))}))
    p = pd.concat(r, ignore_index=True); p["ceemea"] = p.iso.isin(CEEMEA); return p, redenominated


def fit(t, cols): return np.linalg.lstsq(np.column_stack([np.ones(len(t)), t[cols]]), t.next_fall, rcond=None)[0]


def backtest(p, cols, start="2010-01-01"):
    """Forecast each date with a model trained only on outcomes already known by then. The benchmark is 'no change'."""
    q = p.dropna(subset=[*cols, "next_fall"]); o = []
    for t in sorted(q.date[q.date >= start].unique()):
        tr, te = q[q.end <= t], q[q.date == t]; b = fit(tr, cols); o.append(te.assign(forecast=b[0] + te[cols].to_numpy() @ b[1:]))
    o = pd.concat(o); rm = lambda e: np.sqrt((e ** 2).mean()); return o, rm(o.next_fall - o.forecast), rm(o.next_fall)


def warning(p, level=WARN):
    q = p.dropna(subset=["excess_inflation", "next_fall"]); w, big = q.excess_inflation > level, q.next_fall > BIG; return q, dict(cases=len(q), big_falls=int(big.sum()), warnings=int(w.sum()), rate_warned=big[w].mean(), rate_quiet=big[~w].mean(), caught=w[big].mean())


def main():
    d = load(); p, red = panel(d); q, w = warning(p); z = q.dropna(subset=["valuation"]); X = sm.add_constant(z[["excess_inflation", "valuation"]]); m = sm.OLS(z.next_fall, X).fit(cov_type="cluster", cov_kwds={"groups": z.date.astype("int64")})
    o1, e1, n1 = backtest(p, ["excess_inflation"]); o2, e2, n2 = backtest(p, ["excess_inflation", "valuation"]); calm = o1.excess_inflation <= WARN; rm = lambda e: np.sqrt((e ** 2).mean())
    last = p[p.date == p.date.max()].dropna(subset=["excess_inflation"]).copy(); last["warning"] = np.where(last.excess_inflation > WARN, "Watch", ""); last = last.sort_values("excess_inflation", ascending=False)
    out = {"countries": p.iso.nunique(), "ceemea_countries": len(CEEMEA), "observations": len(p), "last_date": str(p.date.max().date()), "redenominations_fixed": red, **w, "effect_of_inflation": m.params.iloc[1], "p_inflation": m.pvalues.iloc[1], "effect_of_valuation": m.params.iloc[2], "p_valuation": m.pvalues.iloc[2], "r2": m.rsquared, "error_no_change": n1, "error_inflation": e1, "error_both": e2, "forecasts": len(o1), "error_cut": 1 - e1 / n1, "error_no_change_calm": rm(o1.next_fall[calm]), "error_inflation_calm": rm((o1.next_fall - o1.forecast)[calm]), "on_watch_now": int((last.warning == "Watch").sum())}
    rest = p[~p.iso.isin(["ARG", "TUR"])]; _, w2 = warning(rest); _, e3, n3 = backtest(rest, ["excess_inflation"]); out.update({"error_cut_without_arg_tur": 1 - e3 / n3, "rate_warned_without_arg_tur": w2["rate_warned"], "rate_quiet_without_arg_tur": w2["rate_quiet"]})
    fig, ax = plt.subplots(1, 2, figsize=(11.5, 4.4)); b = pd.cut(q.excess_inflation, [-9, 0, .05, .10, .20, 9], labels=["Below US", "0–5", "5–10", "10–20", "Over 20"]); s = (q.next_fall > BIG).groupby(b, observed=True).mean() * 100; ax[0].bar(s.index.astype(str), s, color=["#9DB4C0"] * 3 + ["#C44E52"] * 2); ax[0].set_title("Chance of a large currency fall in the next year (%)", fontsize=10); ax[0].set_xlabel("Price rise above the US over the past year (points)")
    t = last.head(12)[::-1]; ax[1].barh(t["name"], t.excess_inflation * 100, color=np.where(t.warning == "Watch", "#C44E52", "#1F3B4D")); ax[1].set_title(f"Latest reading, {p.date.max():%B %Y}: price rise above the US (points)", fontsize=10); fig.tight_layout()
    save(OUT, "Emerging Markets Currency Monitor", "Early-warning signal for large currency falls in 27 emerging markets, tested out of sample.", out, last[["name", "excess_inflation", "valuation", "past_fall", "warning"]].round(3), [], lambda f: fig.savefig(f, dpi=130), {"prices_and_rates": URL}); return out, last, s, p


if __name__ == "__main__":
    o, l, s, p = main(); [print(k, v if isinstance(v, str) else round(v, 4)) for k, v in o.items()]; print(s.round(1).to_string()); print(l[["name", "excess_inflation", "valuation", "past_fall", "warning"]].round(3).to_string())
