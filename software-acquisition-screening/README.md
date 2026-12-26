# Software Acquisition Screening

**Question:** Which small software companies are worth a call, and what could a buyer pay?

**Data:** 180 simulated companies in eight software segments. No real company is included.

## Method
1. Clean the long list: duplicates, mixed units, mixed percentages and missing margins.
2. Map segments by growth, retention and margin.
3. Filter on size, retention, recurring revenue and founder ownership, then score.
4. Test the ranking with 2,000 different sets of weights.
5. Price the first choice for a 25% yearly return, with a linked Excel model.

## Results
- **180 companies become 43 and then 12.** 7 of the 12 stay on the list in at least 95% of weight tests, so the choice does not depend on my scoring. One is fragile.
- **Best segment: identity and access**, with the fastest growth and strong retention. Marketing tools grow quickly too but lose customers fastest.
- **First choice:** a field service company with £2.6m recurring revenue, 98% retention and a 27% margin.
- **Price:** up to £7.7m (3.0 times recurring revenue) for a 25% return.
- **What could go wrong:** selling at one turn lower cuts the return to 17%, and half the growth cuts it to 18%.

## Recommendations
- Call the seven stable names first.
- Check customer concentration and churn before talking about price.
- Hold the offer below 3 times recurring revenue unless growth is proven.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- The 3.5 times exit multiple is an assumption, not a market quote.
- Eight margins were missing and use the segment median.

## Run
```bash
python software-acquisition-screening/analysis.py
```
