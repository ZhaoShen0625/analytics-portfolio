# International Market Expansion Case

**Question:** Which international markets should a UK online wholesaler prioritise for expansion?

**Data:** UCI *Online Retail* (real UK wholesaler, 2010–2011). Run `python data/download_data.py` first.

## Method
- Scored 18 international markets with 5+ customers on revenue, customer count and second-half growth, using £1.28m of non-UK sales.
- Tested whether the ranking holds under value-, customer- and growth-led weightings.
- Checked revenue concentration by customer in each market.

## Results
- **France** (£209k, 87 customers), **Germany** and **Switzerland** ranked top three, and all three stayed in the top five under every weighting.
- **Concentration risk:** the Netherlands had the most revenue (£285k) from only 9 customers, and Ireland (£265k) from 3, so neither is a broad-based market.

**Recommendation:** prioritise France, Germany and Switzerland. Treat the Netherlands and Ireland as key-account relationships, not markets.

## Run
```bash
python international-market-expansion/analysis.py
```
