"""In-Store Retail Media Campaign Uplift (simulated data).

Question: did a six-week in-store screen campaign for a brand actually lift its sales, and was it worth the cost?

Method: data-gap checks on store-week sales and screen play logs -> matched control stores
-> difference-in-differences uplift with a store-level bootstrap -> split by screen compliance
-> category halo/cannibalisation -> return on ad spend.

Run:  python retail-media-campaign-uplift/analysis.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import save, plt  # noqa: E402

OUT = HERE / "outputs"
SEED = 11
N_STORES, N_TEST = 420, 120
WEEKS = np.arange(1, 27)
PRE, CAMP = WEEKS[(WEEKS >= 4) & (WEEKS <= 13)], WEEKS[(WEEKS >= 14) & (WEEKS <= 19)]
CAMPAIGN_COST = 60_000          # media cost paid by the brand (GBP)
MARGIN = 0.30                   # brand's gross margin on incremental sales
CALIPER = 0.5                   # max standardised distance for a usable control store


def simulate(seed=SEED):
    rng = np.random.default_rng(seed)
    stores = pd.DataFrame({
        "store_id": np.arange(1001, 1001 + N_STORES),
        "region": rng.choice(["North", "Midlands", "South", "Scotland"], N_STORES, p=[0.35, 0.25, 0.3, 0.1]),
        "format": rng.choice(["Large", "Medium", "Local"], N_STORES, p=[0.4, 0.4, 0.2]),
    })
    size = stores.format.map({"Large": 1.0, "Medium": 0.6, "Local": 0.25}).values
    base = 1800 * size * rng.lognormal(0, 0.25, N_STORES)
    # the media owner picked larger, busier stores for screens: test stores are not a random sample
    score = np.log(base) + rng.normal(0, 0.3, N_STORES)
    test_idx = np.argsort(-score)[:N_TEST]
    stores["group"] = "Not in campaign"
    stores.loc[test_idx, "group"] = "Test"
    # proof-of-play: share of scheduled plays that actually ran during the campaign
    play = np.where(rng.random(N_STORES) < 0.82, rng.uniform(0.85, 1.0, N_STORES), rng.uniform(0.0, 0.45, N_STORES))
    stores["play_rate"] = np.where(stores.group == "Test", play.round(3), np.nan)

    season = 1 + 0.07 * np.sin((WEEKS - 10) / 26 * 2 * np.pi)          # summer peak around the campaign
    trend = np.where(stores.format == "Large", 1.004, 1.001)            # large stores growing faster
    rows = []
    for i, s in stores.iterrows():
        eff = 0.0
        if s.group == "Test":
            eff = 0.10 * min(s.play_rate / 0.9, 1.0)                      # effect scales with screens actually playing
        for w in WEEKS:
            lift = eff if w in CAMP else (eff * 0.25 if w in (20, 21) else 0.0)   # small carry-over
            brand = base[i] * season[w - 1] * trend[i] ** w * (1 + lift) * rng.lognormal(0, 0.08)
            other = base[i] * 4.0 * season[w - 1] * trend[i] ** w * (1 - 0.18 * lift) * rng.lognormal(0, 0.05)
            rows.append((s.store_id, w, round(brand, 2), round(other, 2)))
    sales = pd.DataFrame(rows, columns=["store_id", "week", "brand_sales", "other_brands_sales"])
    # data gaps: missing EPOS uploads, a store that closed for a refit, and duplicated uploads
    miss = sales.sample(frac=0.02, random_state=seed).index
    sales.loc[miss, ["brand_sales", "other_brands_sales"]] = np.nan
    refit = stores.store_id.iloc[test_idx[5]]
    sales.loc[(sales.store_id == refit) & sales.week.between(15, 17), ["brand_sales", "other_brands_sales"]] = 0.0
    dups = sales.sample(n=60, random_state=seed + 1)
    sales = pd.concat([sales, dups], ignore_index=True)
    return stores, sales


def data_checks(stores, sales):
    dup = int(sales.duplicated(["store_id", "week"]).sum())
    s = sales.drop_duplicates(["store_id", "week"])
    missing = int(s.brand_sales.isna().sum())
    zero = s[s.brand_sales == 0].groupby("store_id").week.apply(list)
    # stores with too little data in either window are excluded rather than patched
    usable = s.dropna().query("brand_sales > 0")
    cover = usable.groupby("store_id").week.apply(lambda w: (np.isin(PRE, w).mean(), np.isin(CAMP, w).mean()))
    keep = cover[cover.apply(lambda c: c[0] >= 0.8 and c[1] >= 0.8)].index
    gaps = {"duplicate_uploads": dup, "missing_store_weeks": missing,
            "zero_sales_runs": {int(k): v for k, v in zero.items()},
            "stores_excluded": int(len(stores) - len(keep)),
            "test_stores_excluded": int(stores[stores.group.eq("Test") & ~stores.store_id.isin(keep)].shape[0])}
    return usable[usable.store_id.isin(keep)], gaps


def match_controls(stores, panel):
    """For each test store, the non-campaign store in the same format with the closest pre-period sales level and trend."""
    pre = panel[panel.week.isin(PRE)].groupby("store_id").brand_sales
    feat = pd.DataFrame({"level": np.log(pre.mean()),
                         "trend": pre.apply(lambda x: np.polyfit(np.arange(len(x)), x.values, 1)[0] / x.mean())})
    feat = feat.join(stores.set_index("store_id")[["group", "format", "region"]])
    test = feat[feat.group == "Test"]
    pool = feat[feat.group != "Test"].copy()
    pairs, unmatched = [], []
    for sid, t in test.iterrows():
        cand = pool[pool.format == t.format]
        d = np.sqrt(((cand.level - t.level) / feat.level.std()) ** 2 + ((cand.trend - t.trend) / feat.trend.std()) ** 2)
        if d.empty or d.min() > CALIPER:                        # no comparable store: exclude, don't force a bad match
            unmatched.append(sid)
            continue
        pairs.append((sid, d.idxmin(), d.min()))                # matching with replacement
    return pd.DataFrame(pairs, columns=["test_store", "control_store", "distance"]), unmatched


def did(panel, pairs, col="brand_sales", weeks=CAMP):
    p = panel.pivot(index="store_id", columns="week", values=col)
    t_pre, t_post = p.loc[pairs.test_store, PRE].mean(axis=1).values, p.loc[pairs.test_store, weeks].mean(axis=1).values
    c_pre, c_post = p.loc[pairs.control_store, PRE].mean(axis=1).values, p.loc[pairs.control_store, weeks].mean(axis=1).values
    expected = t_pre * (c_post / c_pre)                       # what test stores would have sold without the campaign
    return t_post, expected


def uplift_ci(panel, pairs, col="brand_sales", n_boot=2000, seed=SEED):
    t_post, exp = did(panel, pairs, col)
    est = t_post.sum() / exp.sum() - 1
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(pairs), (n_boot, len(pairs)))
    boots = t_post[idx].sum(1) / exp[idx].sum(1) - 1
    return est, np.percentile(boots, [2.5, 97.5]), (t_post - exp).sum() * len(CAMP)


def placebo(panel, pairs):
    """Run the same test on pre-period weeks 9-13 with weeks 4-8 as the base; should show ~0."""
    p = panel.pivot(index="store_id", columns="week", values="brand_sales")
    a, b = PRE[:5], PRE[5:]
    t = p.loc[pairs.test_store, b].mean(axis=1).values; e = p.loc[pairs.test_store, a].mean(axis=1).values * (
        p.loc[pairs.control_store, b].mean(axis=1).values / p.loc[pairs.control_store, a].mean(axis=1).values)
    return t.sum() / e.sum() - 1


def main():
    stores, sales = simulate()
    panel, gaps = data_checks(stores, sales)
    test_ids = stores.query("group == 'Test'").store_id
    tp = panel[panel.store_id.isin(test_ids)]
    naive = tp[tp.week.isin(CAMP)].groupby("store_id").brand_sales.mean().sum() / \
        tp[tp.week.isin(PRE)].groupby("store_id").brand_sales.mean().reindex(
            tp[tp.week.isin(CAMP)].store_id.unique()).sum() - 1
    # naive comparison 2: test stores vs all other stores during the campaign
    camp = panel[panel.week.isin(CAMP)].merge(stores, on="store_id").groupby(["group", "store_id"]).brand_sales.mean()
    naive_vs_rest = camp["Test"].mean() / camp["Not in campaign"].mean() - 1

    pairs, unmatched = match_controls(stores, panel)
    est, ci, inc_sales = uplift_ci(panel, pairs)
    plac = placebo(panel, pairs)
    play = stores.set_index("store_id").play_rate
    hi = pairs[play.loc[pairs.test_store].values >= 0.8]
    lo = pairs[play.loc[pairs.test_store].values < 0.8]
    est_hi, ci_hi, inc_hi = uplift_ci(panel, hi)
    est_lo, ci_lo, inc_lo = uplift_ci(panel, lo)
    cat_est, cat_ci, cat_inc = uplift_ci(panel, pairs, "other_brands_sales")
    roas = inc_sales / CAMPAIGN_COST
    profit = inc_sales * MARGIN - CAMPAIGN_COST
    profit_hi_only = inc_hi * MARGIN - CAMPAIGN_COST * len(hi) / len(pairs)

    evidence = pd.DataFrame([
        {"measure": "Naive: campaign weeks vs pre-period (test stores)", "uplift_pct": 100 * naive},
        {"measure": "Naive: test stores vs all other stores", "uplift_pct": 100 * naive_vs_rest},
        {"measure": "Matched controls, difference-in-differences", "uplift_pct": 100 * est, "ci_low": 100 * ci[0], "ci_high": 100 * ci[1]},
        {"measure": "  stores where screens played >= 80%", "uplift_pct": 100 * est_hi, "ci_low": 100 * ci_hi[0], "ci_high": 100 * ci_hi[1], "stores": len(hi)},
        {"measure": "  stores where screens played < 80%", "uplift_pct": 100 * est_lo, "ci_low": 100 * ci_lo[0], "ci_high": 100 * ci_lo[1], "stores": len(lo)},
        {"measure": "Other brands in the category (halo / cannibalisation)", "uplift_pct": 100 * cat_est, "ci_low": 100 * cat_ci[0], "ci_high": 100 * cat_ci[1]},
        {"measure": "Placebo test on pre-period weeks", "uplift_pct": 100 * plac},
    ]).round(2)
    pre_gap = pairs.distance.median()
    metrics = {
        **{k: v for k, v in gaps.items() if k != "zero_sales_runs"}, "refit_store_zero_weeks": sum(len(v) for v in gaps["zero_sales_runs"].values()),
        "matched_pairs": len(pairs), "unmatched_test_stores": len(unmatched), "controls_used": pairs.control_store.nunique(), "median_match_distance": pre_gap,
        "naive_pre_post_pct": 100 * naive, "naive_vs_rest_pct": 100 * naive_vs_rest,
        "did_uplift_pct": 100 * est, "did_ci_low": 100 * ci[0], "did_ci_high": 100 * ci[1],
        "uplift_high_play_pct": 100 * est_hi, "uplift_low_play_pct": 100 * est_lo, "low_play_stores": len(lo), "high_play_stores": len(hi),
        "other_brands_pct": 100 * cat_est, "other_brands_inc": cat_inc,
        "placebo_pct": 100 * plac, "incremental_sales": inc_sales, "incremental_sales_high_play": inc_hi, "incremental_sales_low_play": inc_lo,
        "roas": roas, "campaign_profit": profit, "category_net_incremental": inc_sales + cat_inc,
    }
    headline = (f"Naive reads showed +{100*naive:.0f}% and +{100*naive_vs_rest:.0f}%; matched controls give +{100*est:.1f}% "
                f"(95% CI {100*ci[0]:.1f} to {100*ci[1]:.1f}%), and only +{100*est_lo:.1f}% where screens under-played")

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
        p = panel.pivot(index="store_id", columns="week", values="brand_sales")
        t, c = p.loc[pairs.test_store].mean(), p.loc[pairs.control_store].mean()
        scale = t.loc[PRE].mean() / c.loc[PRE].mean()
        ax[0].plot(t.index, t.values, label="Test stores", lw=1.8)
        ax[0].plot(c.index, c.values * scale, label="Matched controls (scaled to pre-period)", lw=1.5, ls="--")
        ax[0].axvspan(CAMP[0] - 0.5, CAMP[-1] + 0.5, color="#f2d16b", alpha=0.3, label="Campaign")
        ax[0].set_title("Average weekly brand sales per store (£)"); ax[0].set_xlabel("Week"); ax[0].legend(fontsize=7)
        e = evidence.iloc[[0, 1, 2, 3, 4, 5]]
        y = np.arange(len(e))[::-1]
        ax[1].barh(y, e.uplift_pct, color=["#bbb", "#bbb", "#2a7", "#2a7", "#c84", "#68a"])
        err = e[["ci_low", "ci_high"]].values
        has = ~np.isnan(err[:, 0])
        ax[1].errorbar(e.uplift_pct[has], y[has], xerr=[e.uplift_pct[has] - err[has, 0], err[has, 1] - e.uplift_pct[has]], fmt="none", ecolor="k", lw=1)
        ax[1].set_yticks(y, [m.strip() for m in e.measure], fontsize=7); ax[1].axvline(0, color="k", lw=0.6)
        ax[1].set_title("Estimated uplift (%), 95% bootstrap CI")
        fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)

    save(OUT, "In-Store Retail Media Campaign Uplift", headline, metrics, evidence, [], chart,
         extra={"zero_sales_runs": gaps["zero_sales_runs"]})
    pairs.to_csv(OUT / "matched_pairs.csv", index=False)
    return metrics, evidence


if __name__ == "__main__":
    m, e = main()
    print({k: round(v, 3) if isinstance(v, float) else v for k, v in m.items()})
    print(e.to_string())
