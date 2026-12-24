# Procurement Spend and Savings Analysis

**Question:** Where does the money go, and how much of the savings list is real?

**Data:** 48,000 simulated purchase order lines worth £72m a year, across six categories and 12 sites. The tender bids are invented.

## Method
1. Clean supplier names with rules and close-match checks.
2. Build a spend view in SQL: contract price, average item price and supplier rank.
3. Estimate four savings levers for every order line.
4. Count each line once, under its largest saving, then apply a confidence factor.
5. Compare three tender bids on total yearly cost instead of unit price.

## Results
- **1,894 supplier names are really about 390 suppliers.** Cleaning assigned 99.9% of lines correctly.
- **47% of spend is off contract**, highest in Facilities (53%).
- **39% of the savings list was double counting.** Adding the four levers gives £7.9m, but £4.8m once each line is counted once, and £2.8m (3.9% of spend) after confidence factors.
- **The cheapest unit price was the dearest bid.** Bidder 1 costs £2.90m a year after freight, defects and set-up, against £2.68m for Bidder 3.

## Recommendations
- Start with off-contract spend: it is about four fifths of the realistic saving.
- Set the budget target at £2.8m, not £7.9m.
- Score tenders on total cost, with payment terms and defect rates in the template.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- Confidence factors are judgements and should be agreed with category owners.
- Moving spend to contract assumes suppliers can take the extra volume at the same price.

## Run
```bash
python procurement-spend-analysis/analysis.py
```
