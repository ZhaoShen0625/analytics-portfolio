# Promotion Effectiveness and Demand-Model Monitoring

**Question:** Which promotion mechanics create new grocery sales, and which only move sales between products and weeks?

**Data:** Simulated sales for 80 stores, 48 products and 104 weeks (399,360 rows, 99 promotions). A competitor launches a rival range in one category in week 92.

## Method
1. Build each product's baseline in SQL window functions, using only weeks when nothing in its category was on or just off promotion.
2. Measure gross uplift, then subtract sales switched from similar products and sales pulled forward from later weeks.
3. Convert units into net sales and net margin for each mechanic.
4. Train a gradient-boosting demand model on weeks 1 to 78 and monitor its error and rolling four-week bias by category.

## Results
- **Half price:** 168% gross uplift became 54% net, and margin fell by £473k.
- **25% off:** 75% gross, 43% net; sales were flat and margin fell by £85k.
- **Any 2 for:** 44% gross, 35% net. It was the only mechanic to grow net sales (+£36k), at a margin cost of £26k.
- **Shelf label only:** 10% gross, 3% net.
- **Demand model:** the bias alert fired in week 93, one week after the competitor launch, and only in the affected category. Error there rose from 8% to 46% (WAPE).

## Recommendations
- Judge promotions on net sales and margin, not gross uplift.
- Move spend from half price to multibuy unless supplier funding covers the margin gap.
- Retrain the demand model for a category when its bias alert fires.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- Supplier funding and store traffic effects are not included, so margin results are before any supplier contribution.
- The alert limit was set after seeing the normal range in unaffected categories; it should be tested on new data.

## Run
```bash
python promotion-effectiveness/analysis.py
```
