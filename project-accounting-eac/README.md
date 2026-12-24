# Project Accounting and Margin Review

**Question:** Is each contract making the margin it reports?

**Data:** 8 fictional rail engineering contracts worth £66.9m, with 1,723 simulated cost entries in a project system and a ledger.

## Method
1. Reconcile the ledger to the project system entry by entry and name the cause of each error.
2. Calculate percentage of completion, revenue and profit to date from corrected costs.
3. Compare margin as sold, last month and now.
4. Show contract assets (earned, not billed) and liabilities (billed in advance).
5. Provide for the rest of the loss on a loss-making contract.
6. Build it in Excel with 1,824 formulas. Totals match Python.

## Results
- **Forecast margin falls from 14.2% to 11.8%** (£9.5m to £7.9m). The contracts were sold at 16.9%.
- **Telecoms renewal is now loss-making:** a £130k total loss, with £42k still to provide.
- **Train control software needs billing attention:** £1.5m earned but not billed while its margin is also falling.
- **30 posting errors** were found and classified. They net to £256k but move £514k between projects, so a total-only check would miss them.

## Recommendations
- Review the Telecoms renewal cost forecast and any claims with the project manager this month.
- Check which milestones on Train control software can now be invoiced.
- Run the entry-level reconciliation before month-end revenue is calculated.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- Revenue uses the cost-to-cost method. Claims, variations and VAT are not included.

## Run
```bash
python project-accounting-eac/analysis.py
```
