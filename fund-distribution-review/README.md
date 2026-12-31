# Fund Distribution Review

**Question:** An asset manager's assets grew by 12%. Is the sales business healthy?

**Data:** Simulated. Eight quarters of opening assets, sales, redemptions, market moves, currency and fees for eight countries and four fund types.

## Method
1. Split the change in assets into sales, redemptions, market and currency.
2. Compare net sales with target by country and fund type.
3. Measure how the average fee changes as clients move between fund types.
4. Deliver it as an Excel workbook with live formulas.

## Results
- **Two thirds of the growth came from the market.** Assets rose from €44.5bn to €49.8bn, of which markets added €3.5bn and net sales €2.7bn. Currency took away €0.9bn.
- **The headline is on target, but it hides a problem.** Net sales beat the plan by €167m, while the UK missed by €563m.
- **The UK problem is one product:** clients took €821m out of active equity funds. Other UK sales were positive.
- **Active equity lost €1.0bn across all countries.** Index funds, bonds and private assets grew.
- **The average fee fell from 52.9 to 51.8 basis points** in a year as money moved to cheaper funds.

## Recommendations
- Speak to the largest UK active equity clients first.
- Report net sales apart from market growth each month.
- Set targets on fees as well as assets.

![Chart](outputs/chart.png)

## Limitations
- The data is simulated, and the UK problem was built in so that the method could be tested.
- Fees for each fund type are fixed, so discounts for large clients are not covered.

## Run
```bash
python fund-distribution-review/analysis.py
```
