"""See README.md in this folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
from portfolio_common import CCF, LGD_CARD  # noqa: E402


def pricing_optimisation(out):
    """Volume-discount tariff analysis. Unit price falls with quantity bought, so a regression of quantity
    on price recovers the tariff, not customer price sensitivity: elasticity is not identified here."""
    d = retail()
    top = d.groupby("StockCode").CustomerID.nunique().sort_values(ascending=False).head(30).index
    t = d[d.StockCode.isin(top)].copy()
    t["ref_price"] = t.groupby("StockCode").UnitPrice.transform(lambda z: z[t.loc[z.index, "Quantity"] <= 6].median())
    t["price_index"] = t.UnitPrice / t.ref_price
    t["qty_band"] = pd.cut(t.Quantity, [0, 6, 12, 24, 48, 1e9], labels=["1-6", "7-12", "13-24", "25-48", "49+"])
    ev = t.groupby("qty_band", observed=True).agg(lines=("Quantity", "size"), median_price_index=("price_index", "median"),
                                                  units=("Quantity", "sum"), revenue=("revenue", "sum")).reset_index()
    ev["revenue_share_pct"] = ev.revenue / ev.revenue.sum() * 100
    ev["units_share_pct"] = ev.units / ev.units.sum() * 100
    pooled = []
    for code in top:
        g = t[t.StockCode == code]
        if g.UnitPrice.nunique() >= 3:
            pooled.append(np.polyfit(np.log(g.UnitPrice), np.log(g.Quantity), 1)[0])
    top_band = ev.iloc[-1]
    return save(out, "Pricing & Revenue Analytics",
                "Mapped the volume-discount tariff on real wholesale lines and showed why it blocks a naive elasticity estimate.",
                {"products": len(top), "lines": len(t), "median_naive_elasticity": float(np.median(pooled)),
                 "discount_49plus_vs_1_6_pct": (1 - top_band.median_price_index) * 100,
                 "revenue_share_49plus_pct": top_band.revenue_share_pct, "units_share_49plus_pct": top_band.units_share_pct,
                 "lines_share_49plus_pct": top_band.lines / ev.lines.sum() * 100}, ev, ["UCI Online Retail"],
                bar_chart(ev.qty_band, ev.median_price_index.values, "Units per order line", "Unit price vs 1-6 units",
                          "Volume-discount tariff: median unit price by quantity band", "{:.2f}"))


if __name__ == "__main__":
    result = pricing_optimisation(Path(__file__).resolve().parent / "outputs")
    print(result["title"] + ": " + result["headline"])
    for k, v in result["metrics"].items():
        print(f"  {k}: {v}")
