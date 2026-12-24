"""Procurement spend analysis: where is the money going, and how much of the savings list is real? (simulated data)

Steps: clean supplier names -> SQL spend view -> four savings levers -> remove double counting -> compare a tender on total cost.
Run: python procurement-spend-analysis/analysis.py
"""
import re
import sqlite3
import sys
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402
from common.xl import book, put  # noqa: E402

OUT = HERE / "outputs"; SEED, N = 41, 48_000; CATS = {"Packaging": (.22, 40), "Facilities": (.16, 90), "IT and software": (.2, 60), "Marketing services": (.14, 70), "Logistics": (.18, 45), "Professional services": (.1, 85)}; SITES = [f"Site {i}" for i in range(1, 13)]
WORDS = "Alder Birch Cedar Dunmore Elmfield Fairway Granite Harrow Ivory Juniper Kestrel Larkhill Meridian Northgate Oakley Pinnacle Quarry Riverside Sterling Thornbury Upland Vantage Westbrook Yarrow Zenith".split(); ENDS = "Supplies Services Solutions Trading Partners Logistics Systems Group Media Packaging".split()


def simulate(seed=SEED):
    r = np.random.default_rng(seed); names = [f"{a} {b}" for a in WORDS for b in ENDS]; r.shuffle(names); i = 0; sup = []
    for c, (w, n) in CATS.items():
        for k in range(n): sup.append((names[i % len(names)] if i < len(names) else f"{names[i % len(names)]} {CATS and c.split()[0]}", c, 1 / (k + 1) ** 1.05, k < 6)); i += 1
    s = pd.DataFrame(sup, columns=["supplier", "category", "w", "contracted"]); cat = r.choice(list(CATS), N, p=[v[0] for v in CATS.values()]); idx = np.empty(N, int)
    for c in CATS: q = s[s.category == c]; m = cat == c; idx[m] = r.choice(q.index, m.sum(), p=q.w / q.w.sum())
    item = r.integers(0, 14, N); base = pd.Series({(c, k): r.lognormal(4.0, .9) for c in CATS for k in range(14)}); site = r.choice(SITES, N); prem = pd.Series(r.normal(0, .05, 12), SITES); prem["Site 4"] = .12; prem["Site 9"] = .10
    con = s.contracted.values[idx]; price = np.array([base[c, k] for c, k in zip(cat, item)]) * (1 + prem[site].values) * r.normal(1, .04, N) * np.where(con, .94, 1.05); p = pd.DataFrame({"po": np.arange(1, N + 1), "supplier": s.supplier.values[idx], "category": cat, "item": [f"{c[:3].upper()}-{k:02d}" for c, k in zip(cat, item)], "site": site, "qty": r.lognormal(2.4, .9, N).round() + 1, "price": price.round(2), "contracted": con.astype(int)}); p["spend"] = (p.qty * p.price).round(2)
    v = r.random(N); n = p.supplier.values.astype(object); p["raw_name"] = np.where(v < .1, [x.upper() for x in n], np.where(v < .2, [x + " Ltd" for x in n], np.where(v < .27, [x + " Limited" for x in n], np.where(v < .31, [x.replace(" ", "  ") + "." for x in n], n)))); t = r.random(N) < .004; p.loc[t, "raw_name"] = [x[:3] + x[4:] for x in p.supplier[t]]; return p


def clean(names):
    """Standardise names, then merge rare spellings that are almost identical to a common one."""
    c = pd.Series(names).str.upper().str.replace(r"[^A-Z ]", " ", regex=True).str.replace(r"\b(LTD|LIMITED|PLC)\b", " ", regex=True).str.split().str.join(" "); n = c.value_counts(); good = list(n[n > 4].index); by = {}
    for g in good: by.setdefault(g.split()[-1], []).append(g)
    fix = {}
    for x in n[n <= 4].index:
        b = [(SequenceMatcher(None, x, g).ratio(), g) for g in by.get(x.split()[-1], [])]
        if b and max(b)[0] >= .94: fix[x] = max(b)[1]
    return c.replace(fix)


SQL = """
with best as (select item, sum(spend) / sum(qty) as contract_price from po where contracted = 1 group by item),
     sup as (select category, clean_name, sum(spend) as s, row_number() over (partition by category order by sum(spend) desc) as rnk from po group by category, clean_name)
select po.*, best.contract_price, sup.rnk, avg(price) over (partition by po.item) as item_avg from po join best using (item) join sup on sup.category = po.category and sup.clean_name = po.clean_name"""


def tender():
    """Three bids for the packaging contract, compared on yearly cost in use. Bid terms are invented."""
    t = pd.DataFrame({"bidder": ["Bidder 1", "Bidder 2", "Bidder 3"], "unit_price": [.405, .422, .431], "freight_per_unit": [.032, .012, .0], "defect_pct": [2.4, .9, .6], "payment_days": [14, 45, 60], "setup": [38_000, 15_000, 0]}); vol, cost_defect, wc = 6_200_000, 1.10, .08
    t["unit_cost"] = t.unit_price * vol; t["freight"] = t.freight_per_unit * vol; t["defects"] = t.defect_pct / 100 * vol * cost_defect; t["finance"] = -t.unit_cost * wc * t.payment_days / 365; t["total"] = t[["unit_cost", "freight", "defects", "finance", "setup"]].sum(axis=1); return t


def main():
    p = simulate(); raw = p.raw_name.nunique(); p["clean_name"] = clean(p.raw_name); truth = p.supplier.str.upper(); con = sqlite3.connect(":memory:"); p.to_sql("po", con, index=False); x = pd.read_sql(SQL, con); T = x.spend.sum()
    off = x.contracted.eq(0); tail = x.rnk > 20; lv = pd.DataFrame({"Move off-contract spend to contract": np.where(off, (x.price - x.contract_price).clip(lower=0) * x.qty, 0), "Align site prices": (x.price - x.item_avg).clip(lower=0) * x.qty, "Consolidate small suppliers (4%)": np.where(tail, .04 * x.spend, 0), "Volume rebate on top suppliers (2%)": np.where(x.rnk <= 3, .02 * x.spend, 0)}); gross = lv.sum(); net_line = lv.max(axis=1); owner = lv.idxmax(axis=1); net = net_line.groupby(owner).sum().reindex(lv.columns).fillna(0); conf = pd.Series([.6, .5, .4, .7], lv.columns); real = net * conf
    c = x.groupby("category").agg(spend=("spend", "sum"), suppliers=("clean_name", "nunique")); c["off_contract_pct"] = 100 * x[off].groupby("category").spend.sum() / c.spend; s = x.groupby("site").apply(lambda g: 100 * ((g.price * g.qty).sum() / (g.item_avg * g.qty).sum() - 1), include_groups=False); td = tender(); sp = x.groupby("clean_name").spend.sum().sort_values(ascending=False)
    M = {"po_lines": len(p), "spend_m": T / 1e6, "raw_names": raw, "clean_names": p.clean_name.nunique(), "true_names": truth.nunique(), "names_correct_pct": 100 * (p.clean_name == truth).mean(), "off_contract_pct": 100 * x[off].spend.sum() / T, "tail_suppliers_pct": 100 * (sp.cumsum() > .8 * T).mean(), "gross_savings_m": gross.sum() / 1e6, "net_savings_m": net.sum() / 1e6, "double_count_pct": 100 * (1 - net.sum() / gross.sum()), "realistic_m": real.sum() / 1e6, "realistic_pct_of_spend": 100 * real.sum() / T, "site4_premium_pct": s["Site 4"], "site9_premium_pct": s["Site 9"], "worst_category_off_pct": c.off_contract_pct.max(), "tender_cheapest_unit": td.unit_cost.min(), "bid1_total": td.total[0], "bid2_total": td.total[1], "bid3_total": td.total[2]}
    M["worst_category"] = c.off_contract_pct.idxmax(); OUT.mkdir(parents=True, exist_ok=True); wb = book(); put(wb, "Savings", ["Lever", "Gross £", "After overlaps £", "Confidence", "Realistic £"], [[k, round(gross[k]), round(net[k]), conf[k], f"=C{i}*D{i}"] for i, k in enumerate(lv.columns, 2)] + [["Total", "=SUM(B2:B5)", "=SUM(C2:C5)", "=E6/C6", "=SUM(E2:E5)"]], {2: "#,##0", 3: "#,##0", 4: "0%", 5: "#,##0"}, first=40)
    put(wb, "Categories", ["Category", "Spend £", "Suppliers", "Off-contract %"], [[k, round(r.spend), int(r.suppliers), r.off_contract_pct / 100] for k, r in c.iterrows()], {2: "#,##0", 4: "0.0%"}); put(wb, "Tender", ["Bidder", "Unit price £", "Freight £/unit", "Defect rate", "Payment days", "Set-up £", "Unit cost £", "Freight £", "Defects £", "Finance £", "Total cost £", "Rank", "Volume", 6_200_000, "Cost per defect £", 1.1, "Finance rate", .08], [[r.bidder, r.unit_price, r.freight_per_unit, r.defect_pct / 100, r.payment_days, r.setup, f"=B{i}*$N$1", f"=C{i}*$N$1", f"=D{i}*$N$1*$P$1", f"=-G{i}*$R$1*E{i}/365", f"=SUM(F{i}:J{i})", f"=RANK(K{i},$K$2:$K$4,1)"] for i, r in enumerate(td.itertuples(), 2)], {2: "0.000", 3: "0.000", 4: "0.0%", **{k: "#,##0" for k in range(6, 12)}}); wb.save(OUT / "procurement_savings.xlsx")

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); y = np.arange(4)[::-1]; ax[0].barh(y + .25, gross / 1e6, .24, label="Gross"); ax[0].barh(y, net / 1e6, .24, label="After overlaps"); ax[0].barh(y - .25, real / 1e6, .24, label="Realistic"); ax[0].set_yticks(y, lv.columns, fontsize=8); ax[0].legend(frameon=False); ax[0].set_title("Savings (£m a year)"); b = np.zeros(3)
        for k in ("unit_cost", "freight", "defects", "setup"): ax[1].bar(td.bidder, td[k] / 1e6, bottom=b, label=k.replace("_", " ")); b = b + td[k].values / 1e6
        for i, v in enumerate(td.total): ax[1].text(i, b[i] + .02, f"net £{v / 1e6:.2f}m", ha="center", fontsize=9)
        ax[1].set_ylim(2, b.max() * 1.13); ax[1].legend(frameon=False, fontsize=8, ncol=4, loc="upper center"); ax[1].set_title("Tender: total yearly cost (£m)"); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Procurement Spend Analysis", "Savings after removing double counting", M, pd.concat([gross.rename("gross"), net.rename("net"), real.rename("realistic")], axis=1).round(0).reset_index(names="lever"), [], chart); return M, c, s, lv


if __name__ == "__main__":
    m, c, s, _ = main(); [print(k, v if isinstance(v, str) else round(float(v), 3)) for k, v in m.items()]; print(c.round(1)); print(s.round(1).to_dict())
