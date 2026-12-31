# Emerging Markets Currency Monitor

**Question:** Can local prices warn us before a currency in an emerging market falls sharply?

**Data:** Real burger prices and exchange rates for 27 countries, April 2000 to July 2026, from The Economist's Big Mac index (1,053 readings). Eleven of the countries are in Central and Eastern Europe, the Middle East and Africa. Currencies fixed to the dollar are left out.

## Method
1. Match each reading to the one a year before and a year after. Gaps of more than six weeks are left empty.
2. Correct for new currency units, such as the Turkish lira losing six zeros in 2005.
3. Measure how much faster local prices rose than US prices over the past year, and how cheap or dear the currency looks.
4. Test whether each one says anything about the next 12 months, using only what was known on the day.
5. Compare with the simplest forecast, "no change".

## Results
- **The warning looks strong at first.** When prices rose more than 10 points faster than in the US, a large fall followed within a year 26% of the time, against 8% otherwise. A large fall means the dollar gained 20% or more.
- **Most of it comes from two countries.** Without Argentina and Turkey the figures are 10% and 6%.
- **The same is true of the forecast.** It beat "no change" by 11% over 714 forecasts from 2010, but by about 1% without those two.
- **Cheap or dear added nothing** once inflation was known.
- **On watch in July 2026:** Turkey, Argentina, Egypt and Israel.

## Recommendations
- Use the signal for countries with very high inflation. Elsewhere, do not rely on it.
- Treat it as a first list of countries to read about: three in four warnings were not followed by a large fall, and it missed 58% of them.
- Pair it with reserves, debt payments and politics.

![Chart](outputs/chart.png)

## Limitations
- One product stands in for all prices. Official inflation is broader.
- Official exchange rates hide black-market rates, and readings a year apart overlap, so the sample is smaller than it looks.
- The country list was chosen today.

## Run
```bash
python emerging-markets-currency-monitor/analysis.py
```
