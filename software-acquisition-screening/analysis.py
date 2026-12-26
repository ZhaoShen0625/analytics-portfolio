"""Software acquisition screening: which small software companies are worth a call, and what could a buyer pay? (simulated companies)

Steps: clean a messy long list -> market map by segment -> score against a clear thesis -> test the ranking -> price the first choice in Excel.
Run: python software-acquisition-screening/analysis.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402
from common.xl import book, put  # noqa: E402

OUT = HERE / "outputs"; SEED, N = 53, 180; SEG = {"Field service": (.13, .92, .16), "Legal": (.10, .94, .20), "Property": (.09, .91, .18), "Restaurants": (.16, .80, .02), "Identity and access": (.21, .93, .12), "Fleet": (.12, .90, .17), "Education": (.05, .89, .10), "Marketing tools": (.18, .78, .03)}    # growth, gross retention, EBITDA margin
W = {"retention": .30, "growth": .20, "margin": .20, "recurring": .15, "spread": .15}


def simulate(seed=SEED):
    r = np.random.default_rng(seed); s = r.choice(list(SEG), N); b = np.array([SEG[x] for x in s]); d = pd.DataFrame({"company": [f"Company {i + 1:03d}" for i in range(N)], "segment": s, "arr": r.lognormal(1.35, .65, N), "growth": b[:, 0] + r.normal(0, .08, N), "retention": np.clip(b[:, 1] + r.normal(0, .045, N), .55, .99), "margin": b[:, 2] + r.normal(0, .11, N), "recurring": np.clip(r.beta(9, 1.8, N), .3, 1), "top10": np.clip(r.beta(2.2, 5, N), .03, .9), "founder_owned": r.random(N) < .7}); d["unit"] = "GBP m"; i = r.choice(N, 9, replace=False); d.loc[i, "arr"] *= 1000; d.loc[i, "unit"] = "GBP k"; j = r.choice(N, 7, replace=False); d.loc[j, "retention"] *= 100; k = r.choice(N, 8, replace=False); d.loc[k, "margin"] = np.nan; return pd.concat([d, d.sample(6, random_state=2)], ignore_index=True)


def clean(d):
    n = {"duplicates": int(d.company.duplicated().sum())}; d = d.drop_duplicates("company").reset_index(drop=True); u = d.unit == "GBP k"; d.loc[u, "arr"] /= 1000; p = d.retention > 1.5; d.loc[p, "retention"] /= 100; m = d.margin.isna(); d["margin_known"] = ~m; d["margin"] = d.margin.fillna(d.groupby("segment").margin.transform("median")); return d, {**n, "units_fixed": int(u.sum()), "percent_fixed": int(p.sum()), "margin_estimated": int(m.sum())}


def score(d, w=W):
    lim = {"retention": (.80, .97), "growth": (0, .30), "margin": (-.05, .35), "recurring": (.6, 1)}; z = {k: ((d[k] - a) / (b - a)).clip(0, 1) for k, (a, b) in lim.items()}; z["spread"] = 1 - d.top10.clip(0, .6) / .6; t = sum(w.values()); return 100 * sum(z[k] * w[k] for k in w) / t


def irr(price, c, exit_multiple, years=5, uplift=.02, debt_x=1.0, rate=.09):
    """Buyer's yearly return: grow ARR at a slowing rate, lift margin two points a year, repay debt from cash flow."""
    arr, g, m = c.arr, c.growth, c.margin; debt = debt_x * arr; eq = price - debt
    for _ in range(years): arr *= 1 + g; g *= .88; m = min(m + uplift, .40); cash = arr * m * .75 - debt * rate; debt = max(0, debt - max(0, cash))
    return ((exit_multiple * arr - debt) / eq) ** (1 / years) - 1


def workbook(path, c, price, mult):
    wb = book(); put(wb, "Inputs", ["Input", "Value"], [["ARR £m", round(c.arr, 4)], ["Growth", round(c.growth, 5)], ["EBITDA margin", round(c.margin, 5)], ["Price £m", round(price, 4)], ["Exit multiple of ARR", mult], ["Debt (times ARR)", 1.0], ["Interest rate", .09], ["Growth kept each year", .88], ["Margin gain a year", .02], ["Margin limit", .40], ["Cash kept after tax and capex", .75]]); I = "Inputs!$B$"; r = [[0, f"={I}2", f"={I}3", f"={I}4", None, f"={I}7*{I}2"]]
    for i in range(3, 8): r.append([i - 2, f"=B{i - 1}*(1+C{i - 1})", f"=C{i - 1}*{I}9", f"=MIN(D{i - 1}+{I}10,{I}11)", f"=B{i}*D{i}*{I}12-F{i - 1}*{I}8", f"=MAX(0,F{i - 1}-MAX(0,E{i}))"])
    put(wb, "Model", ["Year", "ARR £m", "Growth next year", "Margin", "Cash for debt £m", "Debt £m"], r, {2: "0.00", 3: "0.0%", 4: "0.0%", 5: "0.00", 6: "0.00"}, first=10); put(wb, "Returns", ["Item", "Value"], [["Equity in £m", f"={I}5-{I}7*{I}2"], ["Exit value £m", f"={I}6*Model!B7"], ["Equity out £m", "=B3-Model!F7"], ["Money multiple", "=B4/B2"], ["Yearly return", "=B5^(1/5)-1"]], {2: "0.000"}); wb.save(path)


def main():
    from scipy.optimize import brentq
    d, fixed = clean(simulate()); d["score"] = score(d); keep = d[(d.arr.between(2, 12)) & (d.retention >= .88) & d.founder_owned & (d.recurring >= .75)].copy(); top = keep.sort_values("score", ascending=False).head(12); r = np.random.default_rng(1); hits = pd.Series(0, top.index)
    for _ in range(2000): w = {k: v * r.uniform(.5, 1.5) for k, v in W.items()}; hits[score(keep, w).nlargest(12).index.intersection(top.index)] += 1
    top["stable_pct"] = hits / 20; seg = d.groupby("segment").agg(companies=("arr", "size"), arr=("arr", "sum"), growth=("growth", "median"), retention=("retention", "median"), margin=("margin", "median"), score=("score", "median")).sort_values("score", ascending=False); c = top[top.margin_known].iloc[0]; mult = 3.5; price = brentq(lambda p: irr(p, c, mult) - .25, 1.05 * c.arr, 12 * c.arr); lo, hi = irr(price, c, mult - 1), irr(price, c, mult + 1); low_ret = c.copy(); low_ret["growth"] = c.growth / 2; half = irr(price, low_ret, mult); OUT.mkdir(parents=True, exist_ok=True); workbook(OUT / "acquisition_model.xlsx", c, price, mult); top.round(3).to_csv(OUT / "shortlist.csv", index=False)
    M = {"companies": len(d), **fixed, "passed_filter": len(keep), "shortlist": 12, "always_shortlisted": int((top.stable_pct >= 95).sum()), "fragile": int((top.stable_pct < 70).sum()), "target_arr_m": c.arr, "target_growth_pct": 100 * c.growth, "target_retention_pct": 100 * c.retention, "target_margin_pct": 100 * c.margin, "max_price_m": price, "max_price_x_arr": price / c.arr, "irr_exit_lower_pct": 100 * lo, "irr_exit_higher_pct": 100 * hi, "irr_half_growth_pct": 100 * half}; M["best_segment"], M["target"], M["target_segment"], M["fastest_segment"] = seg.index[0], c.company, c.segment, seg.growth.idxmax(); M["fastest_segment_rank"] = int(list(seg.index).index(seg.growth.idxmax()) + 1); M["worst_retention_segment"] = seg.retention.idxmin()

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.8)); ax[0].scatter(100 * seg.retention, 100 * (seg.growth + seg.margin), s=seg.arr * 2.2, alpha=.6, color="#2b5c8a"); [ax[0].annotate(k, (100 * v.retention, 100 * (v.growth + v.margin)), fontsize=8, ha="center") for k, v in seg.iterrows()]; ax[0].set(title="Segments: retention against growth plus margin", xlabel="Median gross retention (%)", ylabel="Growth + margin (%)"); g = top[::-1]; ax[1].barh(g.company + " (" + g.segment + ")", g.stable_pct, color=["#2b5c8a" if v >= 70 else "#c98" for v in g.stable_pct]); ax[1].tick_params(axis="y", labelsize=7); ax[1].set_title("How often each stays on the shortlist when weights change (%)"); ax[1].title.set_fontsize(10); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Software Acquisition Screening", "From long list to a price", M, seg.round(3).reset_index(), [], chart); return M, seg, top


if __name__ == "__main__":
    m, s, t = main(); [print(k, v if isinstance(v, str) else round(float(v), 2)) for k, v in m.items()]; print(s.round(2)); print(t[["company", "segment", "arr", "score", "stable_pct"]].round(1))
