"""See README.md in this folder."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "common"))
sys.path.insert(0, str(HERE))
from portfolio_common import *  # noqa: E402,F401,F403
import margin_engine as me      # noqa: E402

WIN = 500                                       # look-back days in the scenario window
ASSETS = ["S&P 500", "Nasdaq Composite", "WTI Oil", "USD/GBP"]
BASE = np.array([20e6, -12e6, 6e6, -8e6])       # clearing member's futures book, USD notional
ACTIONS = {"2020-03-09": np.array([20e6, -12e6, 3e6, -8e6]),   # member halves the oil position
           "2020-03-16": np.array([14e6, -8e6, 3e6, -8e6])}    # and cuts the equity spread
APC_WEIGHT = 0.25                               # weight on stressed scenarios (EMIR anti-procyclicality option)


def positions(dates):
    pos = np.tile(BASE, (len(dates), 1))
    for d, p in ACTIONS.items():
        pos[dates >= pd.Timestamp(d)] = p
    return pos


def returns_full_history():
    """Same cleaning as fred_returns(), but from the first S&P 500 date in the FRED file (Dec 2016),
    so the backtest covers the 2020 crash with a full 500-day window behind it."""
    frames = []
    for code, label in zip(["SP500", "NASDAQCOM", "DCOILWTICO", "DEXUSUK"], ASSETS):
        d = pd.read_csv(CACHE / f"fred_{code}.csv"); d.columns = ["date", label]
        d["date"] = pd.to_datetime(d["date"]); d[label] = pd.to_numeric(d[label], errors="coerce")
        frames.append(d.set_index("date"))
    px = pd.concat(frames, axis=1, sort=True).loc[:FRED_END]
    nonpos = int((px <= 0).sum().sum())
    clean = px.where(px > 0).dropna()
    r = np.log(clean).diff().dropna()
    return r, {"common_trading_dates": len(clean), "first_date": str(r.index[0].date()),
               "non_positive_prices_removed": nonpos}


def run(out):
    r_df, dq = returns_full_history()
    r = np.expm1(r_df.values)                   # simple returns for P&L
    lr = r_df.values
    dates = r_df.index
    n = len(r)
    sig_start = me.ewma_vol(lr)                 # vol known at start of each day
    v_next = me.LAMBDA * sig_start[-1] ** 2 + (1 - me.LAMBDA) * lr[-1] ** 2
    sig_end = np.vstack([sig_start[1:], np.sqrt(v_next)])   # vol known at the END of each day
    z = lr / sig_start
    pos = positions(dates)

    # worst 250-day stress window seen so far (by realised vol of the base book), for anti-procyclicality
    book = r @ BASE
    roll_vol = pd.Series(book).rolling(250).std().values

    rows = []
    for t in range(WIN, n - me.MPOR):
        zw = z[t - WIN + 1:t + 1]
        scen_fhs = me.scenarios(zw, sig_end[t])
        scen_hs = np.expm1(lr[t - WIN + 1:t + 1] * np.sqrt(me.MPOR))
        im_fhs = me.margin(pos[t], scen_fhs)
        im_hs = me.margin(pos[t], scen_hs)
        s_end = int(np.nanargmax(roll_vol[:t + 1]))            # end of the most volatile year so far
        stress = np.expm1(lr[max(s_end - 249, 0):s_end + 1] * np.sqrt(me.MPOR))
        im_stress = me.margin(pos[t], stress)
        im_apc = (1 - APC_WEIGHT) * im_fhs + APC_WEIGHT * im_stress
        pnl2 = float(((1 + r[t + 1]) * (1 + r[t + 2]) - 1) @ pos[t])   # realised 2-day P&L on today's book
        rows.append((dates[t], im_hs, im_fhs, im_apc, pnl2))
    bt = pd.DataFrame(rows, columns=["date", "im_hs", "im_fhs", "im_fhs_apc", "pnl_2d"]).set_index("date")

    models = {}
    for m in ["im_hs", "im_fhs", "im_fhs_apc"]:
        hits = (-bt.pnl_2d > bt[m]).values
        ind = hits[::2]                                         # non-overlapping 2-day windows for the tests
        x = int(ind.sum()); nn = len(ind)
        s = bt[m]
        inc20 = (s / s.shift(20) - 1).max()
        models[m] = {"exceptions_all_days": int(hits.sum()), "nonoverlap_days": nn, "nonoverlap_exceptions": x,
                     "expected": round(0.01 * nn, 1), "kupiec_p": round(kupiec(nn, x)[1], 3),
                     "christoffersen_p": round(christoffersen(ind), 3),
                     "avg_margin_usd": round(float(s.mean())), "peak_to_trough": round(float(s.max() / s.min()), 2),
                     "max_20d_increase_pct": round(float(inc20 * 100), 1)}

    # COVID: explain the move in FHS margin from 19 Feb to 23 Mar 2020, day by day
    i0, i1 = dates.get_loc(pd.Timestamp("2020-02-19")), dates.get_loc(pd.Timestamp("2020-03-23"))
    att = {"position": 0.0, "volatility": 0.0, "window": 0.0, "total": 0.0}
    for t in range(i0 + 1, i1 + 1):
        a = me.change_attribution(pos[t - 1], pos[t], z[t - WIN:t], z[t - WIN + 1:t + 1], sig_end[t - 1], sig_end[t])
        for k in att:
            att[k] += a[k]
    im_start = me.margin(pos[i0], me.scenarios(z[i0 - WIN + 1:i0 + 1], sig_end[i0]))
    im_end = me.margin(pos[i1], me.scenarios(z[i1 - WIN + 1:i1 + 1], sig_end[i1]))
    no_action = me.margin(BASE, me.scenarios(z[i1 - WIN + 1:i1 + 1], sig_end[i1]))

    # What-if and component margin on the latest date
    t = n - 1
    scen = me.scenarios(z[t - WIN + 1:t + 1], sig_end[t])
    book_now = BASE
    comp = me.component_margin(book_now, scen)
    trades = {"Buy $4m Nasdaq (unwind part of the hedge)": np.array([0, 4e6, 0, 0]),
              "Sell $3m WTI (cut the long)": np.array([0, 0, -3e6, 0]),
              "Buy $5m S&P 500 (add to the long)": np.array([5e6, 0, 0, 0])}
    wi = {k: {kk: round(vv) for kk, vv in me.what_if(book_now, tr, scen).items()} for k, tr in trades.items()}
    standalone_sum = sum(me.margin(np.eye(4)[i] * book_now[i], scen) for i in range(4))
    im_now = me.margin(book_now, scen)

    ev = bt.reset_index()
    ev["date"] = ev["date"].dt.date
    def chart(path):
        fig, ax = plt.subplots(figsize=(7.5, 3.6))
        s = bt.loc["2019-10":"2022-12"]
        ax.plot(s.index, -s.pnl_2d.clip(upper=0) / 1e6, lw=.7, color="0.6", label="2-day loss")
        ax.plot(s.index, s.im_hs / 1e6, lw=1.2, label="HS margin")
        ax.plot(s.index, s.im_fhs / 1e6, lw=1.2, label="FHS margin")
        ax.plot(s.index, s.im_fhs_apc / 1e6, lw=1.2, label="FHS + 25% stressed weight")
        ax.set(ylabel="USD m", title="Initial margin through the 2020 crash and after")
        ax.grid(alpha=.2); ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False, fontsize=8)
        fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig)

    return save(out, "Clearing Margin: What-If and Change Attribution",
                "FHS initial margin for a futures book, backtested, with anti-procyclicality, what-if and attribution.",
                {"return_days": n, "backtest_days": len(bt), "margin_now_usd": im_now,
                 "sum_of_standalone_usd": standalone_sum, "netting_benefit_pct": 1 - im_now / standalone_sum,
                 "covid_im_start_usd": im_start, "covid_im_end_usd": im_end, "covid_im_without_member_action_usd": no_action},
                ev, ["FRED"], chart,
                extra={"data_quality": dq, "models": models,
                       "covid_attribution_usd": {k: round(v) for k, v in att.items()},
                       "component_margin_now_usd": {a: round(float(c)) for a, c in zip(ASSETS, comp)},
                       "what_if_now": wi, "as_of": str(dates[t].date())})


if __name__ == "__main__":
    res = run(HERE / "outputs")
    import json
    print(json.dumps({k: res[k] for k in ["metrics", "models", "covid_attribution_usd", "component_margin_now_usd", "what_if_now", "as_of"]}, indent=1))
