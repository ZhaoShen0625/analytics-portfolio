# Global Credit Relative-Value Monitor

**Question:** Which bonds trade wide or tight for their risk, and is the portfolio's credit risk where the manager wants it?

**Data:** Simulated panel of 480 bonds from 154 issuers over 60 months in EUR, USD and GBP, with ratings from three agencies, ESG scores and subordination.

## Method
1. Combine agency ratings into one composite: middle of three, lower of two.
2. Each month, regress log spread on rating, duration, sector, currency, subordination and ESG score. The residual shows how wide or tight a bond is for its risk.
3. Test the signal using only information available each month: buy the widest fifth and sell the tightest fifth for three months, within investment grade and high yield, after costs.
4. Monitor the current portfolio: duration times spread (DTS) by sector, split-rated bonds and bonds flagged tight or wide.

## Results
- **Spread model:** explains 89% of spread differences on average. One rating notch adds about 16% to spread; subordination adds 52%.
- **Signal:** widest minus tightest earned 103bp per quarter before costs and 33bp after, positive in 15 of 19 quarters (t = 2.9). About two thirds of the gross return went on trading costs.
- **Portfolio risk:** DTS is 0.90 times the index, so the portfolio runs less credit risk. The largest active sector is Utilities (+45 DTS).
- **Watchlist:** 3 holdings look tight, 8 look wide, and 2 are split between investment grade and high yield.

## Recommendations
- Use the signal to choose between similar bonds when already trading, rather than to drive turnover.
- Confirm that the Utilities overweight is intended.
- Review the tight holdings as sources of cash and the split-rated bonds for downgrade risk.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- The simulator contains mispricing that fades over time, so a positive signal is expected. This tests the process and is not evidence of a real trading edge.
- The long and short baskets carry different spread income, which is part of the return.

## Run
```bash
python credit-relative-value-monitor/analysis.py
```
