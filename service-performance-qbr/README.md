# Shared Mobility Service Performance & Partner QBR

Simulated data (seed 23). Run: `python service-performance-qbr/analysis.py` (pandas, numpy, sqlite3).

The dataset covers eight weeks (about 57,000 ride requests) of an on-demand service. Weekday demand peaks at 7–9am and 4–7pm, while the operating partner schedules a flat 30 vehicles every hour. SQL builds the request → assigned → completed funnel, P90 wait by hour, the cancellation rate after assignment, and rides per vehicle-hour.

## QBR findings (weekdays)

| | Current schedule | Pilot: 6 vehicles moved from 11:00–15:00 to the peaks |
|---|---|---|
| Peak cancellation rate | 10.0% | **6.7%** |
| Peak completion rate | 81% | **91%** |
| P90 wait at 8am | 33 min | **24 min** |
| P90 wait at 1pm | 7.7 min | 9.1 min |
| Overall completion | 91.7% | 95.1% |
| Rides per vehicle-hour | 1.83 | 1.89 |
| Extra completed rides over 8 weeks | – | **+1,569** |

**Recommendation for the partner:** pilot the peak-weighted rota for four weeks, using the same total vehicle-hours. Success criteria are a peak cancellation rate below 7% and a midday P90 wait of 10 minutes or less. Track both weekly.

**Limitations.** Simulated demand and a stylised wait-time curve. There is no geography, driver behaviour or pricing effect.
