# International Tax Data Pipeline

**Question:** Does the tax on every fee and cost reach the right return?

**Data:** A fictional money transfer company in six markets: 60,000 simulated transactions and 1,400 costs. The tax rules are invented and do not describe any real country.

## Method
1. Hold each market's rules in one table: rates, recovery, withholding and thresholds.
2. Draft returns in SQL for tax on fees, reverse charge on imported services and withholding tax.
3. Compare every return line with the ledger and calculate each cause of difference separately.
4. Run 6 data tests before any return is drafted.

## Results
- **Tax was understated by a net £50k (29% of the ledger figure).**
- **One cause explains most of it:** reverse charge was never applied to marketing bought from abroad (£43k). An old withholding rate in one market adds £7k.
- **Every difference is explained:** four causes account for all 42 lines that did not match, with nothing left over.
- **New market:** it was launched without a tax set-up. The amount is still small (£884), so it is cheap to fix now.

## Recommendations
- Correct the reverse charge first and check earlier years.
- Read rates from the rules table only, with a start date for each change.
- Add a tax set-up check to the launch list for every new market.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- Real returns need local advice, filing formats and official exchange rates.
- Corporate income tax and transfer pricing are not included.

## Run
```bash
python international-tax-data-pipeline/analysis.py
```
