# LP Secondaries Pricing

**Question:** What should a secondary buyer pay for a portfolio of six buyout fund interests, and how much of the return depends on NAV growth, the age of each fund and the deal structure?

**Data:** a **case study**. Six fictional buyout LP interests (vintages 2015–2021, €270m committed, €224m reported NAV, €50m unfunded) as at December 2026. Inputs are at the top of `analysis.py`.

## Method
1. **Portfolio metrics** for each fund: paid-in, distributions, NAV, unfunded, DPI, RVPI and TVPI.
2. **Cash-flow projection** with the Takahashi–Alexander (Yale) model: each year 35% of the remaining unfunded is called, NAV grows at a scenario rate, and a rising share of NAV is distributed as the fund ages (all funds wound up by age 15).
3. **Buyer view:** the buyer pays a price as a percentage of reported NAV at closing, then funds the remaining calls and receives the distributions. The bid is solved for a 15% IRR in the base case.
4. **Scenarios:** base (8% NAV growth), downside (15% NAV mark-down at closing, flat NAV, slower exits) and upside (12% growth, faster exits); an IRR grid by price and NAV growth; each fund priced on its own; and a structure with half the price deferred by 12 months.

## Results
- The portfolio is 1.59x TVPI and 0.57x DPI. **A bid of 86% of NAV (€193m) returns 15.3% IRR and 1.40x in the base case**, 20.6% in the upside, and about 0% (0.99x) in the downside; breakeven comes in year 3.
- **Deferring half the price by 12 months lifts the base IRR from 15.3% to 20.0%** at the same headline price, which is why deferred payment is so common in LP deals.
- **Younger funds need deeper discounts:** priced alone for 15%, the 2015 fund is worth 94% of NAV but the 2021 fund only 77%, because its unfunded commitment is 65% of NAV and its cash comes back later.
- **The downside is about the entry mark, not just growth:** to earn 10% even in the downside, the bid would have to fall to 65% of NAV.

| IRR by NAV growth (rows) and price (columns) | 70% | 80% | 86%* | 90% | 100% |
|---|---|---|---|---|---|
| 0% growth | 17% | 10% | – | 5% | 0% |
| 4% | 22% | 15% | – | 9% | 4% |
| 8% (base) | 27% | 19% | 15% | 13% | 8% |
| 12% | 32% | 24% | – | 17% | 12% |

\*the base-case bid; full grid in `outputs/summary.json`.

**Recommendation:** bid in the mid-80s as a percentage of NAV with part of the price deferred, and ask for the young 2021 fund to be priced separately (or excluded), since it carries most of the unfunded commitment and duration.

![Buyer cash flows and price by fund](outputs/chart.png)

## Run
```bash
python lp-secondaries-pricing/analysis.py
pytest -q tests/test_secondaries.py
```
Outputs: `outputs/summary.json`, `outputs/evidence.csv` (price for a 15% IRR by fund), `outputs/chart.png`.

## Limitations
- Fictional funds; Takahashi–Alexander parameters (call rate, fund life, bow) are set by assumption rather than calibrated to Burgiss or Preqin data.
- Annual time steps; no fees on the secondary vehicle, FX, or recallable distributions.
