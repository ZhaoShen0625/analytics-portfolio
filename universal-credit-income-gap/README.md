# Universal Credit Income Gap

**Question:** Which low-income households are missing support they are entitled to, and how much is it worth?

**Data:** Published 2026/27 and proposed 2027/28 Universal Credit rates from GOV.UK. The council file of 8,000 households is simulated, with known errors added.

## Method
1. Build a Universal Credit calculator: standard allowance, children, rent, health, work allowance and the 55% taper.
2. Compare the amount due with the award on file for each household.
3. Where they differ, test each known cause until one reproduces the award on file.
4. Rank causes and households by value in SQL.

## Results
- **946 households (12%) have the wrong award**, worth £7.2m a year, or about £635 a month each.
- **Not claiming at all is the largest gap:** 347 households and £4.4m a year.
- **198 larger families are still paid as if the two-child limit applied.** It ended in April 2026. They are missing about £393 a month.
- **A fifth of the flagged households hold 48% of the missing money,** so the order of contact matters.
- **Work pays, but slowly.** A single parent with two children keeps all of the first seven hours' pay, then about 35p of each extra £1 between 16 and 30 hours.
- **From April 2027** the proposed rates add about £39 a month on average, before any change in rent or pay.

## Recommendations
- Contact households with no claim first, then families with three or more children.
- Give advisers the likely cause with each case, so the first call can fix it.

![Chart](outputs/chart.png)

## Limitations
- The households and errors are simulated, so the totals show the method, not a real council.
- The benefit cap, savings, childcare costs, Council Tax support and deductions are left out. A real check must include them.
- This is an analysis tool, not benefits advice.

## Run
```bash
python universal-credit-income-gap/analysis.py
```
