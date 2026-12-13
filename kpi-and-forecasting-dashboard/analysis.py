"""See README.md in this folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
from portfolio_common import CCF, LGD_CARD  # noqa: E402


def executive_kpi_cockpit(out):
    raw = retail_raw()
    funnel = [("raw lines", len(raw))]
    s = raw[raw.CustomerID.notna()]; funnel.append(("customer ID present", len(s)))
    s = s[~s.InvoiceNo.astype(str).str.startswith("C")]; funnel.append(("not a cancellation", len(s)))
    s = s[(s.Quantity > 0) & (s.UnitPrice > 0)]; funnel.append(("positive quantity and price", len(s)))
    s = s.drop_duplicates(); funnel.append(("duplicates removed", len(s)))
    d = retail()
    day = d.groupby("date").agg(revenue=("revenue", "sum"), orders=("InvoiceNo", "nunique"), customers=("CustomerID", "nunique"))
    day = day[day.index < "2011-12-01"]
    roll = day.revenue.rolling(30, min_periods=20)
    day["z"] = (day.revenue - roll.mean().shift(1)) / roll.std().shift(1)
    day["anomaly"] = day.z.abs() > 3
    act, f = seasonal_forecast(day.revenue, 60)
    week = day.revenue.resample("W-SUN").sum(); week = week[week > 0]
    wa, wf = week.iloc[-8:], week.shift(1).rolling(4).mean().iloc[-8:]
    fun = pd.DataFrame(funnel, columns=["step", "rows"])
    return save(out, "Executive KPI & Forecasting Cockpit",
                "Built a daily KPI view on real retail data with a data-quality funnel, anomaly flags and a benchmark forecast.",
                {"raw_rows": len(raw), "clean_rows": len(s), "rows_removed_pct": (1 - len(s) / len(raw)) * 100,
                 "missing_customer_id_rows": int(raw.CustomerID.isna().sum()),
                 "cancellation_rows": int(raw.InvoiceNo.astype(str).str.startswith("C").sum()),
                 "anomaly_days": int(day.anomaly.sum()), "operating_days": len(day),
                 "daily_revenue_wape": wape(act, f), "weekly_revenue_wape": wape(wa, wf)},
                fun, ["UCI Online Retail"],
                line_chart(day.index, [day.revenue.values], ["daily revenue"], "Date", "GBP", "Daily revenue"),
                extra={"anomaly_dates": [str(x.date()) for x in day.index[day.anomaly]]})


if __name__ == "__main__":
    result = executive_kpi_cockpit(Path(__file__).resolve().parent / "outputs")
    print(result["title"] + ": " + result["headline"])
    for k, v in result["metrics"].items():
        print(f"  {k}: {v}")
