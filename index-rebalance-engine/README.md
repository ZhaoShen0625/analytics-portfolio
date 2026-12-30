# Index Rebalance Engine

**Question:** How do you run a rules-based share index that is cheap to follow and stays correct when companies split, merge or pay special dividends?

**Data:** Real daily prices and volumes for 505 US companies, February 2013 to February 2018 (619,040 rows). The corporate actions are planted on real closing prices so the right answer is known.

## Method
1. Check the prices: duplicates, missing values, impossible highs and lows, late listings and large moves.
2. Each quarter, rank companies by median daily value traded over six months and hold 100.
3. Set members on the review date and trade two days later, so no future price is used. Charge 10 basis points per unit traded.
4. Test a buffer: a member stays until it falls below rank 130.
5. Adjust the divisor for five types of corporate action and check that the index level does not move.

## Results
- **The buffer cut turnover by 44%**, from 37% to 21% a year, and new names at each review from 5.6 to 1.5.
- **The price of the buffer was small:** 1.0% a year of tracking difference and 0.4 points less return over this period.
- **Weighting by lower risk worked as intended:** volatility fell from 13.3% to 12.5%, but return fell from 10.9% to 9.9%.
- **All five corporate actions left the index level unchanged.** Ignoring a 10-for-1 split would have moved it by 90 basis points.
- **The data was mostly clean:** 11 rows with missing prices, 10 with impossible ones and 29 companies that joined late.

## Recommendations
- Use the buffer. Lower turnover saves more for a fund that follows the index than it costs in tracking.
- Check every one-day move above 25% (46 in this data) against news before a review.
- Test each corporate action on a copy of the index before it goes live.

![Chart](outputs/chart.png)

## Limitations
- The list of companies is from 2018, so firms that failed or left earlier are missing. This makes returns look better than they were.
- Prices exclude ordinary dividends, and there is no share count, so size is measured by value traded.
- Five years is short, and mostly a rising market.

## Run
```bash
python index-rebalance-engine/analysis.py
```
