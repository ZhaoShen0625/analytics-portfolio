# Energy Trade Outlook

**Question:** Which countries drive import demand for oil, gas and coal, and how far ahead can it be forecast?

**Data:** Real public data: Our World in Data energy statistics (2000 to 2024) and daily Brent and WTI prices to 2026-12-22. Covers China, India, Japan, South Korea and the EU. Files download on first run.

## Method
1. Check gaps and definitions, and record every value filled.
2. Net imports = consumption less production, by market and fuel.
3. Split each change into use and output.
4. Back-test three simple forecast methods over 585 forecasts, one to three years ahead.
5. Forecast 2027 with a range taken from past errors.
6. Track the Brent-WTI spread, a guide to US crude export demand.

## Results
- **China drove most of the growth in oil imports.** Its net imports rose by 241 million tonnes from 2014 to 2024, out of 293 for all five markets. India added 86, while Japan, South Korea and the EU together fell by 35.
- **China's growth has paused:** down 15 million tonnes in 2024.
- **The EU imports more gas although it uses less.** Use fell by 85 TWh, but its own output fell by 669 TWh. Net imports are still 18% below their 2021 peak.
- **2027 forecast:** China 580 million tonnes of oil (80% range 520 to 639) and India 235 (204 to 266).
- **Simple methods are hard to beat:** a damped trend misses by 10.8%, against 11.6% for assuming no change.
- **Brent-WTI spread:** $6.4 a barrel on the last day, against a one-year average of $9.5.

## Recommendations
- Watch India for oil growth and treat China as the main uncertainty.
- Explain EU gas demand through falling output, not rising use.
- Give clients the range as well as the forecast, and update it every year.

![Chart](outputs/chart.png)

## Limitations
- The method under-forecast China's oil imports in 85% of past tests, because growth was faster than the damped trend. The 2024 fall suggests that may not continue.
- Net imports are calculated, not observed. They leave out stock building and refining for export, and production and use come from different sources.
- The data is yearly. Vessel tracking would show monthly flows and routes.

## Run
```bash
python energy-trade-outlook/analysis.py
```
