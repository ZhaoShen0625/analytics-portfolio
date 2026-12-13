# Commercial Performance Diagnostic

**Question:** Why do some international markets generate less revenue per customer, and what is the upside?

**Data:** UCI *Online Retail* (real UK wholesaler, 2010–2011). Run `python data/download_data.py` first.

## Method
- Built a KPI tree: revenue per customer = orders per customer × average order value.
- Benchmarked the 10 international markets with 10+ customers against the pooled benchmark (3.9 orders per customer, £562 per order).
- Decomposed each lagging market's gap into frequency and basket-value effects.

## Results
- 6 markets were below benchmark. In 5 of them, **order frequency, not basket size**, explained most of the gap.
- Bringing lagging markets to benchmark revenue per customer is worth about **£60k a year**.

**Recommendation:** run reorder and re-engagement campaigns, not basket-building discounts.

## Run
```bash
python commercial-performance-diagnostic/analysis.py
```
