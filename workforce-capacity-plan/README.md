# Workforce Capacity Plan

**Question:** How many staff are needed each day to process UK order lines, and how much cover should the plan include?

**Data:** UCI *Online Retail* (real UK transactions). Run `python data/download_data.py` first.

## Method
- Forecast daily UK order-line workload for a 60-day hold-out with a seasonal (day-of-week) model, benchmarked against a naive forecast.
- Converted the forecast workload into FTE using a fixed productivity rate.
- Compared a plan staffed to the forecast with a plan staffed to the 80th percentile of past forecast error.

## Results
- Daily WAPE was 22.7% (naive 26.3%), and weekly WAPE was 18.9%.
- Actual workload ran 19% above forecast on average, so the base plan (12.2 FTE) was **understaffed on 68% of days**.
- Planning to the 80th percentile of forecast error (17.2 FTE) cut understaffed days to **18%**.

**Recommendation:** staff to a forecast-error percentile, not the point forecast, and review the cover level monthly.

![Chart](outputs/chart.png)

## Run
```bash
python workforce-capacity-plan/analysis.py
```
