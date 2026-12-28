# Trend Following Research

**Question:** Would a simple trend strategy, chosen on past data, have kept working on data it had not seen?

**Data:** Real daily prices from June 1999 to September 2026: nine currencies against the dollar, Brent crude and US shares over cash.

## Method
1. Fix six trend speeds, from one month to one year, before testing.
2. Size each position so every market carries equal risk, and target 10% yearly volatility.
3. Trade one day after the signal and charge 3 basis points per unit traded.
4. Design on 2000 to 2014. Test on 2015 to 2026.
5. Check the result with a block bootstrap and a deflated Sharpe ratio, which corrects for trying several versions.

## Results
- **The best speed did not last.** Nine months had a Sharpe ratio of 0.55 in the design period and -0.07 in the test period.
- **All six speeds lost money after 2014.** The blend of six went from 0.47 to -0.36 (90% range -0.81 to 0.05), with a 42% fall from peak.
- **The warning was there.** After correcting for six attempts, the design result had a 91% chance of being real, below the usual 95% bar.
- **Costs matter:** about 2.3% a year. Without them the test Sharpe ratio is -0.10, so costs explain part of the loss, not all of it.
- **It still helped in crises.** In the worst fifth of quarters for US shares (-11.4% on average), the strategy made 2.6%. It gained 17% in 2008 and 6% in 2022.
- **One-day errors are dangerous.** Trading on the same day as the signal would show a Sharpe ratio of 3.9, which is impossible to earn.

## Recommendations
- Do not trade this version. Nine of the 11 markets are currencies, so it is too narrow.
- Test a wider set of futures, including bonds, rates and more commodities, before drawing a conclusion about trend following.
- Judge it as protection alongside shares, not only by its own return.

![Chart](outputs/chart.png)

## Limitations
- Spot prices are used, so interest earned or paid on currencies and the cost of rolling oil futures are missing.
- WTI is left out because its price went below zero in 2020, and natural gas because its spot price cannot be traded directly.
- The cost per trade is an assumption.

## Run
```bash
python trend-following-research/analysis.py
```
