"""See README.md in this folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403


def market_entry_case(out):
    d = retail(); intl = d[d.Country != "United Kingdom"]
    mid = d.date.min() + (d.date.max() - d.date.min()) / 2
    x = intl.groupby("Country").agg(revenue=("revenue", "sum"), orders=("InvoiceNo", "nunique"),
                                    customers=("CustomerID", "nunique"))
    h1 = intl[intl.date < mid].groupby("Country").revenue.sum(); h2 = intl[intl.date >= mid].groupby("Country").revenue.sum()
    x["growth_h2_vs_h1"] = (h2 / h1).reindex(x.index).fillna(0) - 1
    x = x[x.customers >= 5]
    norm = lambda s: (s.rank(pct=True))
    weights = {"value-led": (.5, .3, .2), "customer-led": (.3, .5, .2), "growth-led": (.3, .3, .4)}
    for k, (a, b, c) in weights.items():
        x[k] = a * norm(x.revenue) + b * norm(x.customers) + c * norm(x.growth_h2_vs_h1.clip(-1, 3))
        x[k + "_rank"] = x[k].rank(ascending=False).astype(int)
    x["worst_rank"] = x[[k + "_rank" for k in weights]].max(axis=1)
    ev = x.sort_values("value-led", ascending=False).reset_index()
    top3 = ev.head(3)
    stable = int((top3.worst_rank <= 5).sum())
    return save(out, "International Market Expansion Case",
                "Ranked international markets on real revenue, customers and growth, and tested the ranking's robustness.",
                {"markets_scored": len(x), "international_revenue_gbp": x.revenue.sum(),
                 "top_market": top3.Country.iloc[0], "top_market_revenue_gbp": top3.revenue.iloc[0],
                 "top_market_customers": int(top3.customers.iloc[0]), "second_market": top3.Country.iloc[1],
                 "third_market": top3.Country.iloc[2], "top3_stay_in_top5_under_all_weightings": stable},
                ev, ["UCI Online Retail"])


if __name__ == "__main__":
    result = market_entry_case(Path(__file__).resolve().parent / "outputs")
    print(result["title"] + ": " + result["headline"])
    for k, v in result["metrics"].items():
        print(f"  {k}: {v}")
