# Payments Management Accounts and Forecast

**Question:** Why did revenue miss budget, and will cash hold?

**Data:** Simulated 24 months for a fictional payments company in five markets, with budget, actuals, operating costs and 4,200 settlement batches.

## Method
1. Reconcile processor files to the ledger and name the cause of each difference.
2. Report month and year-to-date results against budget.
3. Split the revenue variance into volume, market mix, take rate and FX.
4. Forecast revenue from its drivers and back-test it over six start dates.
5. Project 12 months of cash in a base and a downside case.
6. Produce the report in Excel with formulas that pick up the chosen month. Totals match Python.

## Results
- **Revenue is £1.1m (1.1%) below budget year to date, even though volume is ahead.** Volume added £0.8m, but a falling take rate cost £1.5m. Mix and FX cost another £0.5m.
- **EBITDA is £0.8m against a budget of £1.8m.** Technology is £0.5m over, partly offset by £0.2m less marketing.
- **Reconciliation:** 102 of 4,200 batches differ. 45 are cut-off timing and 57 need a journal. The net difference (£64k) hides a gross one of £166k.
- **Forecast:** the driver-based method misses by 1.5% on average over three months, against 4.7% for a flat run-rate.
- **Cash:** it stays above £8.6m in the base case. If the take rate keeps falling 2% a month it drops below the £6m minimum in month 7.

## Recommendations
- Review UK and German pricing first: that is where the take rate is falling.
- Report take rate next to volume every month, because volume growth hid the problem.
- Agree now which costs would be cut if cash approaches the £6m minimum.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- The £6m minimum cash level is an assumption.
- Client money and settlement timing are not modelled.

## Run
```bash
python payments-management-accounts/analysis.py
```
