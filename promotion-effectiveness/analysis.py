"""Grocery promotion effectiveness and demand-model monitoring (simulated data).

Question: which promotion mechanics create new sales, and which only move sales between products and weeks?
Steps: SQL on the sales table -> baseline from non-promoted weeks -> gross uplift, switching and pull-forward
-> net sales and margin by mechanic -> weekly accuracy monitoring of a machine-learning demand model.
Run: python promotion-effectiveness/analysis.py
"""
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, psi, save  # noqa: E402

OUT = HERE / "outputs"

from sklearn.ensemble import HistGradientBoostingRegressor

SEED = 8
STORES, SKUS, WEEKS = 80, 48, 104
ALERT_PCT = 25                                               # set above the range seen in unaffected categories
MECH = {  # true effects used by the simulator: discount, own uplift, share switched from the category, share pulled forward
    "25% off": (.25, .75, .30, .10), "Half price": (.50, 1.70, .35, .32), "Any 2 for": (.15, .45, .20, .08), "Shelf label only": (.05, .10, .30, .02)}


def simulate(seed=SEED):
    rng = np.random.default_rng(seed)
    price = np.round(rng.uniform(1.2, 6.5, SKUS), 2); cost = price * rng.uniform(.58, .70, SKUS)
    cat = np.arange(SKUS) // 8
    pop = rng.lognormal(3.0, .4, SKUS); size = rng.lognormal(0, .35, STORES)
    promo = np.full((SKUS, WEEKS), "", dtype=object)
    for c in range(SKUS // 8):                                    # at most one promoted SKU per category at a time
        w = int(rng.integers(3, 7))
        while w < WEEKS - 4:
            promo[c * 8 + rng.integers(0, 8), w:w + 2] = rng.choice(list(MECH))
            w += int(rng.integers(5, 8))
    season = 1 + .10 * np.sin(2 * np.pi * np.arange(WEEKS) / 52)
    mean = pop[:, None] * season[None, :]
    base = mean.copy()
    for s in range(SKUS):
        for w in range(WEEKS):
            if promo[s, w]:
                _, up, switch, pull = MECH[promo[s, w]]
                extra = base[s, w] * up; mean[s, w] += extra
                peers = [k for k in range(cat[s] * 8, cat[s] * 8 + 8) if k != s]
                mean[peers, w] -= extra * switch * base[peers, w] / base[peers, w].sum()
                if w + 1 < WEEKS and not promo[s, w + 1]:         # last promo week: dip in the two weeks after
                    for lag, sh in ((1, .65), (2, .35)):
                        mean[s, w + lag] -= 2 * extra * pull * sh
    mean[:, 92:] *= np.where(cat[:, None] == 2, .72, 1.0)         # a competitor opens a rival range late on
    units = rng.poisson(np.clip(mean, .1, None)[None] * size[:, None, None])
    st, sk, wk = np.meshgrid(np.arange(STORES), np.arange(SKUS), np.arange(WEEKS), indexing="ij")
    d = pd.DataFrame({"store": st.ravel(), "sku": sk.ravel(), "week": wk.ravel(), "units": units.ravel()})
    disc = np.array([[MECH[p][0] if p else 0 for p in r] for r in promo])
    d["category"] = cat[d.sku]; d["mechanic"] = promo[d.sku, d.week]
    d["base_price"], d["unit_cost"] = price[d.sku], cost[d.sku]
    d["price"] = (d.base_price * (1 - disc[d.sku, d.week])).round(2)
    return d


SQL = """
with sku_week as (
    select sku, category, week, max(mechanic) mechanic, max(base_price) base_price, max(unit_cost) unit_cost,
           max(price) price, sum(units) units
    from sales group by sku, category, week),
flagged as (
    select s.*, max(case when mechanic <> '' then 1 else 0 end) over (partition by category order by week
                    range between 2 preceding and current row) as category_affected
    from sku_week s)
select f.*, avg(case when category_affected = 0 then units end) over (partition by sku order by week
                    range between 8 preceding and 8 following) as baseline
from flagged f order by sku, week"""


def evaluate(d):
    con = sqlite3.connect(":memory:")
    d.to_sql("sales", con, index=False)
    s = pd.read_sql(SQL, con)
    s["baseline"] = s.groupby("sku").baseline.transform(lambda x: x.interpolate(limit_direction="both"))
    s["gap"] = s.units - s.baseline
    rows = []
    for (sku, cat), g in s[s.mechanic != ""].groupby(["sku", "category"]):
        for _, e in g.groupby((g.week.diff() != 1).cumsum()):
            w0, w1, m = e.week.min(), e.week.max(), e.mechanic.iloc[0]
            peers = s[(s.category == cat) & (s.sku != sku) & s.week.between(w0, w1)]
            post = s[(s.sku == sku) & s.week.between(w1 + 1, w1 + 2)]
            bp, c, p = e.base_price.iloc[0], e.unit_cost.iloc[0], e.price.iloc[0]
            rows.append({"mechanic": m, "sku": sku, "week": w0, "baseline_units": e.baseline.sum(), "gross_units": e.gap.sum(),
                         "switched_units": peers.gap.sum(), "pulled_units": post.gap.sum(),
                         "gross_sales": (e.units * p).sum() - (e.baseline * bp).sum(),
                         "net_sales": (e.units * p).sum() - (e.baseline * bp).sum() + (peers.gap * peers.base_price).sum() + (post.gap * bp).sum(),
                         "net_margin": (e.units * (p - c)).sum() - (e.baseline * (bp - c)).sum()
                         + (peers.gap * (peers.base_price - peers.unit_cost)).sum() + (post.gap * (bp - c)).sum()})
    ev = pd.DataFrame(rows)
    a = ev.groupby("mechanic").sum(numeric_only=True)
    a["events"] = ev.groupby("mechanic").size()
    a["gross_uplift_pct"] = 100 * a.gross_units / a.baseline_units
    a["net_uplift_pct"] = 100 * (a.gross_units + a.switched_units + a.pulled_units) / a.baseline_units
    a["pct_events_margin_positive"] = 100 * ev.assign(p=ev.net_margin > 0).groupby("mechanic").p.mean()
    return s, ev, a.loc[list(MECH)]


def monitor(s, train_to=78):
    f = s.copy()
    f["disc"] = 1 - f.price / f.base_price; f["m"] = f.mechanic.map({k: i + 1 for i, k in enumerate(MECH)}).fillna(0)
    f["lag52"] = f.groupby("sku").units.shift(52); f["lag4"] = f.groupby("sku").baseline.shift(4)
    f["mean4"] = f.groupby("sku").units.transform(lambda x: x.shift(1).rolling(4).mean())
    X = ["sku", "category", "disc", "m", "lag52", "base_price"]
    fit = lambda t: HistGradientBoostingRegressor(random_state=0, max_iter=250, learning_rate=.06).fit(t[X], t.units)
    mdl = fit(f[f.week < train_to]); te = f[f.week >= train_to].copy(); te["pred"] = mdl.predict(te[X])
    w = te.assign(err=(te.units - te.pred).abs(), bias=te.pred - te.units).groupby(["week", "category"])[["err", "bias", "units"]].sum()
    w["wape_pct"], w["bias_pct"] = 100 * w.err / w.units, 100 * w.bias / w.units
    w = w.reset_index().sort_values(["category", "week"])
    r = w.groupby("category")[["bias", "units"]].rolling(4).sum().reset_index(level=0, drop=True)
    w["bias4_pct"] = 100 * r.bias / r.units
    w["alert"] = w.bias4_pct.abs() > ALERT_PCT                    # rolling four-week bias, so one odd week does not trigger it
    return w


def main():
    d = simulate(); s, ev, a = evaluate(d); w = monitor(s)
    first = w[w.alert].groupby("category").week.min()
    c2 = w[w.category == 2]
    M = {"sales_rows": len(d), "events": len(ev), "first_alert_week": int(first.get(2, -1)), "alert_categories": [int(i) for i in first.index],
         "competitor_week": 92, "wape_before_pct": 100 * c2[c2.week.between(86, 91)].err.sum() / c2[c2.week.between(86, 91)].units.sum(),
         "wape_after_pct": 100 * c2[c2.week >= 92].err.sum() / c2[c2.week >= 92].units.sum(),
         "bias_after_pct": 100 * c2[c2.week >= 92].bias.sum() / c2[c2.week >= 92].units.sum()}
    for k, r in a.iterrows():
        t = k.lower().replace("% ", "pct_").replace(" ", "_")
        for c in ("events", "gross_uplift_pct", "net_uplift_pct", "gross_sales", "net_sales", "net_margin", "pct_events_margin_positive"):
            M[f"{t}__{c}"] = r[c]

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.8)); x = np.arange(len(a))
        ax[0].bar(x - .2, a.gross_uplift_pct, .4, label="Gross uplift"); ax[0].bar(x + .2, a.net_uplift_pct, .4, label="Net of switching and pull-forward")
        ax[0].set_xticks(x, a.index, fontsize=8); ax[0].set_title("Unit uplift by mechanic (% of baseline)"); ax[0].legend(frameon=False, fontsize=8)
        for c, g in w.groupby("category"):
            ax[1].plot(g.week, g.bias_pct, lw=2.2 if c == 2 else .8, color="#c44" if c == 2 else "#aaa", label="Category 2" if c == 2 else None)
        ax[1].axvline(92, ls=":", color="k"); ax[1].set(title="Demand-model bias by category (%)", xlabel="Week"); ax[1].legend(frameon=False, fontsize=8)
        fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Promotion Effectiveness and Demand-Model Monitoring", "Net effect of promotions by mechanic", M, a.reset_index().round(2), [], chart)
    ev.round(2).to_csv(OUT / "events.csv", index=False)
    return M, a.T.round(1), first


if __name__ == "__main__":
    for r in main():
        print(r)
