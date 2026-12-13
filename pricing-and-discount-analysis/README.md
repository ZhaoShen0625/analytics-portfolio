# Pricing and Volume-Discount Analysis

**Question:** Can we estimate customers' price sensitivity from historical sales, and what does the price structure actually look like?

**Data:** 31,404 order lines for the 30 most widely bought products in the UCI *Online Retail* dataset (a real UK online wholesaler, 2010–2011).

## Method
- Indexed each line's unit price to the product's median price for small orders (1–6 units).
- Grouped lines into quantity bands and measured price, volume and revenue in each band.
- Ran the naive log-log regression of quantity on price per product, and examined why it is biased.

## Results
| Units per line | Share of lines | Share of revenue | Median price vs 1–6 units |
|---|---|---|---|
| 1–6 | 56% | 20% | 1.00 |
| 25–48 | 4% | 11% | 0.86 |
| **49+** | **4%** | **37%** | **0.86** |

- Large orders are a small share of lines but **37% of revenue**, at a **14% lower** unit price.
- The naive price elasticity is **−4.6**. This does not show that customers are very price-sensitive: price falls *because* customers buy more, so the regression recovers the discount tariff, not demand.

**Recommendation:** do not set prices from this elasticity; run a controlled price test (for example, by product or region) before changing the tariff.

![Tariff](outputs/chart.png)

## Run
```bash
python pricing-and-discount-analysis/analysis.py
```
