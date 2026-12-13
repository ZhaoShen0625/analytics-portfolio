"""See README.md in this folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403


def workforce_capacity(out):
    d = retail(); uk = d[d.Country == "United Kingdom"]
    day = uk.groupby("date").size().rename("line_items")
    day = day[day.index < "2011-12-01"]                       # December 2011 is a partial month
    act, f = seasonal_forecast(day, 60)
    naive = day.shift(1).loc[act.index]
    week = day.resample("W-SUN").sum(); week = week[week > 0]
    wa, wf = week.iloc[-8:], week.shift(1).rolling(4).mean().iloc[-8:]
    minutes, prod_hours, buffer = 2.7, 6.25, 0.10
    fte = np.ceil(f * minutes / 60 / prod_hours)
    p80 = np.ceil(np.quantile(act / f, .8) * f * minutes / 60 / prod_hours)
    ev = pd.DataFrame({"date": act.index, "actual_line_items": act.values, "forecast": f.values,
                       "base_fte": fte.values, "fte_p80_cover": p80.values})
    short = float(np.mean(np.ceil(act * minutes / 60 / prod_hours) > fte))
    short80 = float(np.mean(np.ceil(act * minutes / 60 / prod_hours) > p80))
    return save(out, "Workforce Capacity Plan",
                "Forecast UK order-line workload from real transactions and converted it into a staffing plan with explicit cover.",
                {"forecast_days": len(act), "daily_wape_seasonal": wape(act, f), "daily_wape_naive": wape(act, naive),
                 "weekly_wape": wape(wa, wf), "mean_base_fte": fte.mean(), "mean_fte_p80": p80.mean(),
                 "days_understaffed_base_pct": short * 100, "days_understaffed_p80_pct": short80 * 100,
                 "mean_actual_to_forecast": float((act / f).mean())},
                ev, ["UCI Online Retail"],
                line_chart(act.index, [act.values, f.values], ["actual", "seasonal forecast"], "Date", "Order lines",
                           "UK daily workload: forecast vs actual"),
                extra={"assumptions": {"minutes_per_line": minutes, "productive_hours_per_fte": prod_hours}})


if __name__ == "__main__":
    result = workforce_capacity(Path(__file__).resolve().parent / "outputs")
    print(result["title"] + ": " + result["headline"])
    for k, v in result["metrics"].items():
        print(f"  {k}: {v}")
