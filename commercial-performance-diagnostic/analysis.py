"""See README.md in this folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403


def commercial_diagnostic(out):
    d = retail(); intl = d[d.Country != "United Kingdom"]
    x = intl.groupby("Country").agg(revenue=("revenue", "sum"), orders=("InvoiceNo", "nunique"),
                                    customers=("CustomerID", "nunique"))
    x = x[x.customers >= 10]
    x["orders_per_customer"] = x.orders / x.customers; x["aov"] = x.revenue / x.orders
    x["rev_per_customer"] = x.revenue / x.customers
    bench_f = x.orders.sum() / x.customers.sum(); bench_a = x.revenue.sum() / x.orders.sum()
    # log decomposition of revenue per customer vs benchmark: frequency effect + basket effect
    gap = np.log(x.rev_per_customer / (bench_f * bench_a))
    x["frequency_effect"] = np.log(x.orders_per_customer / bench_f) / gap.replace(0, np.nan) * (x.rev_per_customer - bench_f * bench_a)
    x["basket_effect"] = (x.rev_per_customer - bench_f * bench_a) - x.frequency_effect
    x["main_lever"] = np.where(x.frequency_effect.abs() > x.basket_effect.abs(), "order frequency", "basket value")
    x["revenue_if_benchmark_per_customer"] = np.maximum(bench_f * bench_a - x.rev_per_customer, 0) * x.customers
    ev = x.sort_values("revenue", ascending=False).reset_index()
    under = ev[ev.rev_per_customer < bench_f * bench_a]
    return save(out, "Commercial Performance Diagnostic",
                "Split revenue per customer into order frequency and basket value for each international market.",
                {"markets": len(x), "benchmark_orders_per_customer": bench_f, "benchmark_aov_gbp": bench_a,
                 "markets_below_benchmark": len(under), "upside_gbp_if_lagging_markets_reach_benchmark": under.revenue_if_benchmark_per_customer.sum(),
                 "lagging_driven_by_frequency": int((under.main_lever == "order frequency").sum()),
                 "lagging_driven_by_basket": int((under.main_lever == "basket value").sum())},
                ev, ["UCI Online Retail"])


if __name__ == "__main__":
    result = commercial_diagnostic(Path(__file__).resolve().parent / "outputs")
    print(result["title"] + ": " + result["headline"])
    for k, v in result["metrics"].items():
        print(f"  {k}: {v}")
