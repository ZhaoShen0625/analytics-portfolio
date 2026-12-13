"""See README.md in this folder. Simulated data with a fixed seed: every number is reproducible."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
from sklearn.linear_model import LogisticRegression as LR  # noqa: E402

rng = np.random.default_rng(42)
DAYS, ORDERS_PER_DAY = 20, 4000
PIP_USD_PER_M = 100.0                       # 1 pip on EUR 1m of EURUSD is about $100
SIG = 0.26                                  # mid-price volatility, pips per sqrt(second), before intraday scaling
HORIZONS = {"100ms": 0.1, "1s": 1.0, "5s": 5.0, "30s": 30.0}

# Taker segments: share of orders, probability an order is informed, median size (EUR m), order-burst intensity
TAKERS = {"Regional bank":          (0.30, 0.04, 1.0, 1.0),
          "Corporate hedger":       (0.15, 0.00, 3.0, 0.5),
          "Asset-manager algo":     (0.25, 0.08, 2.0, 1.5),
          "Retail aggregator":      (0.20, 0.02, 0.5, 2.0),
          "Latency-sensitive fund": (0.10, 0.60, 1.0, 6.0)}
# Liquidity providers: mean quoted spread (pips), last-look hold (s), reject rule, reject threshold (pips)
LPS = {"LP1 bank (firm)":     (0.30, 0.000, "firm", 0.0),
       "LP2 bank":            (0.26, 0.030, "symmetric", 0.06),
       "LP3 non-bank":        (0.18, 0.120, "asymmetric", 0.05),
       "LP4 non-bank":        (0.22, 0.060, "asymmetric", 0.08),
       "LP5 bank (firm)":     (0.28, 0.000, "firm", 0.0),
       "LP6 regional (firm)": (0.35, 0.000, "firm", 0.0)}


def simulate():
    n = DAYS * ORDERS_PER_DAY
    seg_names = list(TAKERS)
    seg = rng.choice(len(seg_names), n, p=[v[0] for v in TAKERS.values()])
    p_inf = np.array([TAKERS[s][1] for s in seg_names])[seg]
    informed = rng.random(n) < p_inf
    size = np.round(np.array([TAKERS[s][2] for s in seg_names])[seg] * rng.lognormal(0, .5, n), 1).clip(.1, 25)
    side = rng.choice([-1, 1], n)
    hour = rng.choice(np.arange(7, 21), n, p=np.r_[2, 4, 6, 6, 5, 4, 5, 8, 9, 8, 6, 4, 2, 1] / 70)
    vol = SIG * np.where((hour >= 13) & (hour <= 16), 1.3, 1.0)          # London/NY overlap is busier
    burst = rng.poisson(np.array([TAKERS[s][3] for s in seg_names])[seg] * (1 + 2 * informed))
    # informed orders follow a short move in their direction and predict a further ~0.6 pip move within a second
    momentum = rng.normal(0, 1, n) * vol + 0.18 * informed          # prior 1s move in the order's direction
    alpha = 0.6 * informed

    lp_names = list(LPS)
    spreads = np.array([LPS[l][0] for l in lp_names])
    quotes = spreads[None, :] * (1 + 0.25 * rng.standard_normal((n, len(lp_names)))).clip(.4, None)
    quotes = quotes + 0.02 * np.maximum(size[:, None] - 5, 0)            # wider for large tickets
    best = quotes.argmin(axis=1)
    half = quotes[np.arange(n), best] / 2
    hold = np.array([LPS[l][1] for l in lp_names])[best]

    def move(t0, t1):                                                    # mid move between t0 and t1 (taker's side)
        drift = alpha * (np.minimum(t1, 1) - np.minimum(t0, 1))
        return drift + vol * np.sqrt(np.maximum(t1 - t0, 0)) * rng.standard_normal(n)
    m_hold = move(0, hold)                                               # + = market moved in the taker's favour
    rule = np.array([LPS[l][2] for l in lp_names])[best]
    thr = np.array([LPS[l][3] for l in lp_names])[best]
    reject = ((rule == "asymmetric") & (m_hold > thr)) | ((rule == "symmetric") & (np.abs(m_hold) > thr))

    # markouts from the arrival mid, in the taker's direction (+ = market moved the taker's way)
    t_prev, cum, mk = hold.copy(), m_hold.copy(), {}
    for h, t in HORIZONS.items():
        t_eff = np.maximum(t, hold)
        cum = cum + move(t_prev, t_eff); t_prev = t_eff
        mk[h] = cum.copy()

    # a rejected order is re-sent 50ms after the reject to the best firm LP at the new mid
    firm = [i for i, l in enumerate(lp_names) if LPS[l][2] == "firm"]
    re_lp = np.array(firm)[quotes[:, firm].argmin(axis=1)]
    re_half = quotes[np.arange(n), re_lp] / 2
    retrade_slip = m_hold + move(hold, hold + 0.05)                     # price lost while waiting
    cost = np.where(reject, retrade_slip + re_half, half)               # taker all-in cost vs arrival mid, pips
    final_lp = np.where(reject, re_lp, best)

    return pd.DataFrame({"segment": np.array(seg_names)[seg], "informed": informed, "size_m": size, "side": side,
                         "hour": hour, "burst_60s": burst, "momentum_1s": momentum, "lp_routed": np.array(lp_names)[best],
                         "lp_filled": np.array(lp_names)[final_lp], "half_spread": half, "hold_s": hold,
                         "move_in_hold": m_hold, "rejected": reject, "taker_cost_pips": cost,
                         **{f"mid_move_{h}": v for h, v in mk.items()}})


def run(out):
    d = simulate()
    acc = d[~d.rejected].copy()
    # LP P&L markout = half spread earned minus the mid move in the taker's favour
    for h in HORIZONS:
        acc[f"lp_markout_{h}"] = acc.half_spread - acc[f"mid_move_{h}"]

    # 1) LP scorecard: quoted vs all-in cost, rejects and how one-sided they are
    lp = d.groupby("lp_routed").agg(orders=("side", "size"), quoted_half_spread=("half_spread", "mean"),
                                    reject_rate=("rejected", "mean"), hold_ms=("hold_s", "mean"))
    lp["all_in_taker_cost"] = d.groupby("lp_routed").taker_cost_pips.mean()
    rej = d[d.rejected]
    lp["rejects_when_market_moved_against_lp"] = rej.assign(a=rej.move_in_hold > 0).groupby("lp_routed").a.mean()
    lp["hold_ms"] *= 1000
    lp["usd_cost_per_m"] = lp.all_in_taker_cost * PIP_USD_PER_M
    lp = lp.round(3)

    # 2) Is last look used one-sidedly? logistic regression of reject on the price move during the hold
    asym = {}
    for name in ["LP2 bank", "LP3 non-bank", "LP4 non-bank"]:
        s = d[d.lp_routed == name]
        x = s[["move_in_hold"]].values
        m = LR().fit(x, s.rejected)
        up = s.move_in_hold > 0
        asym[name] = {"coef_on_move_in_taker_favour": round(float(m.coef_[0][0]), 2),
                      "reject_rate_market_moved_for_taker": round(float(s.rejected[up].mean()), 3),
                      "reject_rate_market_moved_against_taker": round(float(s.rejected[~up].mean()), 3)}

    # 3) Markouts by taker segment (LP view): who is the toxic flow?
    seg = acc.groupby("segment")[[f"lp_markout_{h}" for h in HORIZONS]].mean().round(3)
    tox = acc.groupby("segment").lp_markout_1s.agg(["mean", "std", "count"])
    seg["t_stat_1s"] = (tox["mean"] / (tox["std"] / np.sqrt(tox["count"]))).round(1)
    seg["share_of_orders"] = (d.segment.value_counts(normalize=True)).round(3)

    # 4) Flag toxic orders from order-level features only (no taker ID), time-ordered split
    acc["toxic"] = acc.lp_markout_1s < -0.3
    feats = ["size_m", "burst_60s", "momentum_1s", "hour"]
    X = acc[feats].assign(hour_overlap=lambda x: ((x.hour >= 13) & (x.hour <= 16)).astype(int)).drop(columns="hour")
    cut = int(len(acc) * .7)
    clf = make_pipeline(StandardScaler(), LR(max_iter=500)).fit(X.iloc[:cut], acc.toxic.iloc[:cut])
    p = clf.predict_proba(X.iloc[cut:])[:, 1]
    y = acc.toxic.iloc[cut:].values
    auc = roc_auc_score(y, p)
    top = p >= np.quantile(p, .9)
    lp_mk_top = acc.lp_markout_1s.iloc[cut:][top].mean(); lp_mk_rest = acc.lp_markout_1s.iloc[cut:][~top].mean()
    coefs = dict(zip(X.columns, clf[-1].coef_[0].round(2)))

    # 5) Platform view
    fill_first = 1 - d.rejected.mean()
    hhi = float(((d.lp_filled.value_counts(normalize=True)) ** 2).sum())
    reject_cost = float((d.taker_cost_pips[d.rejected] - d.half_spread[d.rejected]).mean())

    def chart(path):
        fig, ax = plt.subplots(figsize=(7.5, 3.6))
        xs = list(HORIZONS)
        for s_name, row in seg[[f"lp_markout_{h}" for h in xs]].iterrows():
            ax.plot(xs, row.values, marker="o", lw=1.3, label=s_name)
        ax.axhline(0, color="0.5", lw=.8)
        ax.set(xlabel="Time after the trade", ylabel="LP markout (pips)", title="Markout by taker segment (LP view)")
        ax.grid(alpha=.2); ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False, fontsize=7.5)
        fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig)

    ev = lp.reset_index().rename(columns={"lp_routed": "lp"})
    return save(out, "FX ECN Liquidity and Execution Quality",
                "Simulated EURUSD ECN: LP last-look behaviour, markouts by taker segment and a toxic-flow flag.",
                {"orders": len(d), "fill_rate_first_attempt": fill_first, "lp_fill_hhi": hhi,
                 "avg_reject_cost_pips": reject_cost, "toxic_flag_auc": auc,
                 "top_decile_lp_markout_1s": lp_mk_top, "other_lp_markout_1s": lp_mk_rest},
                ev, [], chart,
                extra={"lp_scorecard": lp.reset_index().to_dict("records"), "last_look_asymmetry": asym,
                       "segment_markouts": seg.reset_index().to_dict("records"), "toxic_flag_coefficients": coefs,
                       "data": "simulated, seed 42"})


if __name__ == "__main__":
    import json
    r = run(HERE / "outputs")
    print(json.dumps({k: r[k] for k in ["metrics", "lp_scorecard", "last_look_asymmetry", "segment_markouts", "toxic_flag_coefficients"]}, indent=1))
