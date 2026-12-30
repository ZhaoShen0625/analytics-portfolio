"""Rules-based index engine on real US share prices: cleaning, quarterly rebalancing, a turnover buffer and corporate actions."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403

OUT = Path(__file__).resolve().parent / "outputs"
URL = "https://raw.githubusercontent.com/plotly/datasets/master/all_stocks_5yr.csv"
SIZE, KEEP, COST, BASE = 100, 130, .0010, 1000.   # members, buffer rank, 10bp per unit traded, index start level


def load():
    f = CACHE / "rd_stocks_5yr.csv"
    if not f.exists(): f.parent.mkdir(parents=True, exist_ok=True); pd.read_csv(URL).to_csv(f, index=False)
    return pd.read_csv(f, parse_dates=["date"]).rename(columns={"Name": "ticker"})


def clean(d):
    """Counts each problem before fixing it. Gaps are never filled forward for more than one day."""
    q = {"rows": len(d), "tickers": d.ticker.nunique(), "duplicate_rows": int(d.duplicated(["ticker", "date"]).sum()), "missing_open_high_low": int(d[["open", "high", "low"]].isna().any(axis=1).sum()),
         "high_below_low": int((d.high < d.low).sum()), "close_outside_range": int(((d.close > d.high * 1.0001) | (d.close < d.low * .9999)).sum()), "zero_or_missing_volume": int((d.volume.fillna(0) <= 0).sum())}
    px = d.pivot_table(index="date", columns="ticker", values="close").sort_index(); val = d.assign(v=d.close * d.volume).pivot_table(index="date", columns="ticker", values="v").sort_index()
    thin = px.notna().sum(axis=1) < .5 * px.shape[1]; q["thin_days_removed"] = int(thin.sum()); px, val = px[~thin], val[~thin]; q["late_listings"] = int(px.iloc[0].isna().sum()); ret = px.pct_change(fill_method=None); q["moves_over_25pct"] = int((ret.abs() > .25).sum().sum())
    return px, val, q


def select(val, px, day, held, buffer):
    """Rank by median daily value traded over six months. With the buffer, members stay until they fall below rank 130."""
    w = val.loc[:day].tail(126); ok = px.loc[:day].tail(126).notna().sum() >= 120; r = w.median()[ok].rank(ascending=False)
    if not buffer or not held: return set(r[r <= SIZE].index)
    keep = {t for t in held if r.get(t, 1e9) <= KEEP}; new = [t for t in r.sort_values().index if t not in keep]; core = set(r[r <= SIZE - (KEEP - SIZE)].index)
    keep |= core; new = [t for t in new if t not in keep]
    while len(keep) < SIZE: keep.add(new.pop(0))
    return set(sorted(keep, key=lambda t: r[t])[:SIZE])


def run(px, val, buffer=False, scheme="equal", lag=2):
    """Members and weights are set on the review date and trade two days later, so no future price is used."""
    ret = px.pct_change(fill_method=None).fillna(0); q = px.index.to_series().groupby([px.index.year, px.index.quarter]).max().tolist(); review = [d for d in q if px.index.get_loc(d) >= 126 and px.index.get_loc(d) + lag < len(px)]
    eff = {px.index[px.index.get_loc(d) + lag]: d for d in review}; w = pd.Series(dtype=float); held = set(); lvl = []; to = []; names = []; level = BASE
    for d in px.index[px.index.get_loc(next(iter(eff))):]:
        if len(w):
            g = (w * (1 + ret.loc[d, w.index])); level *= g.sum() / w.sum(); w = g / g.sum()
        if d in eff:
            m = select(val, px, eff[d], held, buffer); m = sorted(t for t in m if pd.notna(px.at[d, t])); vol = ret.loc[:eff[d], m].tail(126).std(); t = pd.Series(1., m) if scheme == "equal" else 1 / vol; t /= t.sum()
            if len(w): x = t.sub(w, fill_value=0).abs().sum(); to.append(x / 2); names.append(len(set(m) - held)); level *= 1 - x * COST
            w, held = t, set(m)
        lvl.append((d, level))
    s = pd.Series(dict(lvl)); return s, np.array(to), np.array(names)


def divisor_step(price, shares, divisor, event):
    """Apply one corporate action after the close. The index level must not move because of the event itself."""
    p, n = price.copy(), shares.copy(); before = (p * n).sum(); k, t = event["type"], event["ticker"]
    if k == "split": p[t] /= event["ratio"]; n[t] *= event["ratio"]
    elif k == "special dividend": p[t] -= event["cash"]
    elif k == "rights issue": terp = (p[t] + event["ratio"] * event["price"]) / (1 + event["ratio"]); n[t] *= 1 + event["ratio"]; p[t] = terp
    elif k == "spin-off": p[t] -= event["value"]; p[event["new"]] = event["value"]; n[event["new"]] = n[t]
    elif k == "cash takeover": p, n = p.drop(t), n.drop(t)
    return p, n, divisor * (p * n).sum() / before


def action_test(px, val):
    """Real closing prices with planted events, so the right answer is known. Compares the engine with ignoring the event."""
    d = px.index[-1]; m = sorted(select(val, px, d, set(), False)); p = px.loc[d, m]; n = 1e6 / p; div = (p * n).sum() / BASE; big = p.idxmax(); o = [t for t in m if t != big][:4]
    ev = [{"type": "split", "ticker": big, "ratio": 10}, {"type": "special dividend", "ticker": o[0], "cash": .08 * p[o[0]]}, {"type": "rights issue", "ticker": o[1], "ratio": .25, "price": .7 * p[o[1]]}, {"type": "spin-off", "ticker": o[2], "value": .2 * p[o[2]], "new": "NEWCO"}, {"type": "cash takeover", "ticker": o[3]}]; rows = []
    for e in ev:
        p2, n2, d2 = divisor_step(p, n, div, e); good = (p2 * n2).sum() / d2; naive = (p2.reindex(p.index).fillna(0) * n).sum() / div; rows.append([e["type"], e["ticker"], good - BASE, (naive / BASE - 1) * 1e4])
    return pd.DataFrame(rows, columns=["event", "ticker", "level_error_points", "error_if_ignored_bp"])


def stat(s): r = s.pct_change().dropna(); return r.mean() * 252, r.std() * np.sqrt(252), (s / s.cummax() - 1).min()


def main():
    px, val, q = clean(load()); a = {"Equal weight": run(px, val), "Equal weight, buffer": run(px, val, True), "Lower risk weight, buffer": run(px, val, True, "risk")}; t = pd.DataFrame([[k, *stat(s), to.mean() * 4, nm.mean(), s.iloc[-1]] for k, (s, to, nm) in a.items()], columns=["index", "return", "volatility", "max_fall", "yearly_turnover", "new_names_each_review", "final_level"])
    base, buf, risk = (a[k][0] for k in a); td = (buf.pct_change() - base.pct_change()).std() * np.sqrt(252); act = action_test(px, val); act.round(4).to_csv(OUT / "corporate_actions.csv", index=False) if OUT.exists() else None
    m = {**q, "start": str(base.index[0].date()), "end": str(base.index[-1].date()), "reviews": len(a["Equal weight"][1]) + 1, "turnover_plain": t.yearly_turnover[0], "turnover_buffer": t.yearly_turnover[1], "turnover_cut": 1 - t.yearly_turnover[1] / t.yearly_turnover[0], "names_plain": t.new_names_each_review[0], "names_buffer": t.new_names_each_review[1], "tracking_buffer": td, "return_gap_buffer": t["return"][1] - t["return"][0],
         "vol_equal": t.volatility[1], "vol_risk": t.volatility[2], "return_equal": t["return"][1], "return_risk": t["return"][2], "worst_event_error_points": act.level_error_points.abs().max(), "split_error_if_ignored_bp": act.error_if_ignored_bp[0], "total_event_error_ignored_bp": act.error_if_ignored_bp.abs().sum()}
    fig, ax = plt.subplots(1, 2, figsize=(11.5, 4))
    for (k, v), c in zip(a.items(), ["#9DB4C0", "#1F3B4D", "#C44E52"]): ax[0].plot(v[0], label=k, color=c)
    ax[0].legend(frameon=False, fontsize=8); ax[0].set_title("Index level (start = 1,000)", fontsize=10); ax[0].set_xticks(pd.to_datetime([f"{y}-01-01" for y in range(2014, 2019)]), range(2014, 2019)); ax[1].barh(act.event[::-1], act.error_if_ignored_bp[::-1], color="#1F3B4D"); ax[1].set_title("Index error if the event is ignored (basis points)", fontsize=10); fig.tight_layout()
    save(OUT, "Index Rebalance Engine", "Rules-based index of 100 US shares with a turnover buffer and corporate action handling.", m, t.round(4), [], lambda p: fig.savefig(p, dpi=130), {"prices": URL}); return m, t, act


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True); m, t, act = main(); print(t.round(4).to_string()); print(act.round(3).to_string())
    for k, v in m.items(): print(k, v)
