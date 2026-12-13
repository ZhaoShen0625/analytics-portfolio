"""P15 Shared Mobility Service Performance & Partner QBR (simulated data, seed 23).

Eight weeks of on-demand ride requests for one city service. Demand peaks at commute times while the
operating partner's fleet is scheduled flat. SQL (sqlite3) builds the request -> assigned -> completed funnel,
P90 wait by hour, cancellation rates and rides per vehicle-hour. A pilot that moves vehicles from midday
into the peaks is then re-simulated and compared.
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "outputs"
OUT.mkdir(exist_ok=True)
DAYS = pd.date_range("2026-09-07", periods=56, freq="D")
HOURS = np.arange(6, 23)
base_demand = {h: 40 for h in HOURS}
base_demand.update({7: 110, 8: 140, 9: 90, 16: 90, 17: 130, 18: 120, 12: 55, 13: 55})
RIDES_PER_VEH_HOUR = 3.5


def schedule(pilot=False):
    veh = {h: 30 for h in HOURS}
    if pilot:                                               # move 6 vehicles from 11:00-15:00 into the peaks
        for h in [11, 12, 13, 14]:
            veh[h] -= 6
        for h in [7, 8, 17, 18]:
            veh[h] += 6
    return veh


def simulate(veh, seed):
    rng = np.random.default_rng(seed)
    rows = []
    rid = 0
    for d in DAYS:
        wk = d.dayofweek < 5
        for h in HOURS:
            lam = base_demand[h] * (1 if wk else 0.6)
            n = rng.poisson(lam)
            cap = veh[h] * RIDES_PER_VEH_HOUR
            util = min(n / cap, 1.6)
            mean_wait = 4 + 20 * max(util - 0.7, 0)          # minutes, rises above 70% load
            for _ in range(n):
                wait = rng.gamma(2.0, mean_wait / 2)
                assigned = rng.random() > max(util - 1.0, 0) * 0.5       # some requests never get a vehicle
                cancel_p = min(0.02 + 0.012 * max(wait - 8, 0), 0.6)
                completed = assigned and rng.random() > cancel_p
                rows.append((rid, str(d.date()), int(h), bool(wk), round(wait, 1) if assigned else None,
                             int(assigned), int(completed), veh[h]))
                rid += 1
    return pd.DataFrame(rows, columns=["request_id", "service_date", "hour", "weekday", "wait_min",
                                       "assigned", "completed", "vehicles_on_shift"])


def kpis(df, label):
    con = sqlite3.connect(":memory:")
    df.to_sql("requests", con, index=False)
    funnel = pd.read_sql("""SELECT COUNT(*) AS requested, SUM(assigned) AS assigned, SUM(completed) AS completed,
                            ROUND(1.0 * SUM(completed) / COUNT(*), 4) AS completion_rate FROM requests""", con)
    peak = pd.read_sql("""SELECT CASE WHEN hour IN (7,8,17,18) THEN 'Peak' ELSE 'Off-peak' END AS period,
                          COUNT(*) AS requests, ROUND(1.0 * SUM(assigned AND NOT completed) / SUM(assigned), 4) AS cancel_rate,
                          ROUND(1.0 * SUM(completed) / COUNT(*), 4) AS completion_rate
                          FROM requests WHERE weekday = 1 GROUP BY period""", con)
    by_hour = pd.read_sql("SELECT hour, wait_min FROM requests WHERE weekday = 1 AND assigned = 1", con)
    p90 = by_hour.groupby("hour").wait_min.quantile(0.9).rename(f"p90_wait_{label}")
    vh = pd.read_sql("""SELECT SUM(completed) * 1.0 / SUM(vh) AS rides_per_vehicle_hour FROM (
                        SELECT service_date, hour, SUM(completed) AS completed, MAX(vehicles_on_shift) AS vh
                        FROM requests GROUP BY service_date, hour)""", con)
    return funnel, peak, p90, vh


res = {}
for label, pilot, seed in [("current", False, 1), ("pilot", True, 1)]:
    df = simulate(schedule(pilot), seed)
    res[label] = kpis(df, label)
    df.to_csv(OUT / f"requests_{label}.csv", index=False)

summary = pd.DataFrame({
    lab: {"requests": int(r[0].requested[0]), "completion_rate": r[0].completion_rate[0],
          "weekday_peak_cancel_rate": r[1].set_index("period").loc["Peak", "cancel_rate"],
          "weekday_peak_completion": r[1].set_index("period").loc["Peak", "completion_rate"],
          "weekday_offpeak_cancel_rate": r[1].set_index("period").loc["Off-peak", "cancel_rate"],
          "peak_p90_wait_min_8am": r[2].loc[8], "p90_wait_min_1pm": r[2].loc[13],
          "rides_per_vehicle_hour": round(r[3].rides_per_vehicle_hour[0], 2),
          "extra_completed_vs_current": 0} for lab, r in res.items()}).T
cur, pil = res["current"][0].completed[0], res["pilot"][0].completed[0]
summary.loc["pilot", "extra_completed_vs_current"] = int(pil - cur)
summary.to_csv(OUT / "qbr_summary.csv")
pd.concat([res["current"][2], res["pilot"][2]], axis=1).round(1).to_csv(OUT / "p90_wait_by_hour.csv")
print(summary.T); print(pd.concat([res["current"][2], res["pilot"][2]], axis=1).round(1))
