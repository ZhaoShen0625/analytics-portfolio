# KPI and Forecasting Dashboard

**Question:** Can management trust a daily KPI view built on raw transaction data, and how accurately can revenue be forecast?

**Data:** 541,909 raw transaction lines from the UCI *Online Retail* dataset (real UK online retailer, December 2010 to December 2011; the partial final month is excluded from the daily KPIs).

## Method
- **Data-quality funnel:** every cleaning step is counted and logged.

| Step | Rows remaining |
|---|---|
| Raw lines | 541,909 |
| Customer ID present | 406,829 |
| Not a cancellation | 397,924 |
| Positive quantity and price | 397,884 |
| Duplicates removed | 392,692 |

- Daily revenue, order and customer KPIs over 297 trading days.
- **Anomaly detection:** rolling 30-day z-score using only prior data, so it would work in real time; days with |z| > 3 are flagged.
- **Forecasting:** a same-weekday seasonal benchmark, scored with WAPE on the last 60 days.

## Results
- **27.5%** of raw rows removed, mostly lines with no customer ID (135,080) and cancellations (9,288).
- **6** anomalous trading days flagged.
- Forecast error: WAPE **29%** daily but **13%** weekly.

**Recommendation:** set planning targets weekly and use the daily figures for monitoring only.

![Daily revenue](outputs/chart.png)

## Run
```bash
python kpi-and-forecasting-dashboard/analysis.py
```
