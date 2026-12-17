# Merchandising Stock Reconciliation, Sell-Through and ERP Code Migration

**Question:** An activewear brand's ERP and its third-party warehouse (3PL) disagree on stock. What explains the differences, which ones need a warehouse count, how is the latest product drop selling, and is the SKU code map safe for the ERP migration?

**Data:** Simulated, for a fictional brand. It covers:
- a product master of 525 SKUs (style, colour, size, EAN, cost)
- an ERP stock file keyed by SKU
- a 3PL stock file keyed by EAN barcode
- receipts and customer returns processed at the 3PL but not yet in the ERP
- 60 in-transit purchase orders
- eight weeks of sales
- a legacy-to-new SKU code map

## Method
1. Look up each 3PL line's SKU from its EAN, then compare 3PL and ERP stock for every SKU.
2. Explain each difference in a fixed order:
   1. receipts not yet booked (timing)
   2. returns not yet processed
   3. EAN lookup failures
   4. whatever is left is unexplained
3. Escalate unexplained gaps of 10+ units or £250+ for a warehouse count. Smaller gaps are monitored for a week.
4. Sell-through for the Autumn drop by style: sold ÷ bought after 8 weeks. Styles at 70% or more are flagged to reorder; styles under 25% are flagged for markdown review.
5. Migration checks on the code map:
   - unmapped codes
   - codes mapped twice
   - new codes shared by two old codes
6. **Excel workbook** (`outputs/stock_reconciliation.xlsx`, 6,378 formulas):
   - every reconciliation number is an INDEX/MATCH lookup, a SUMIFS or an IF rule
   - escalation thresholds sit in editable cells, so the team can change the rules without touching formulas
   - the workbook's results were checked line by line against the Python results and match exactly
7. A written procedure for the weekly check: [SOP.md](SOP.md).

## Results
**Reconciliation**
- **81 of 525 SKUs** disagree between the ERP and the 3PL.
- **70% of them (57)** are timing or process differences that only need booking in the ERP:
  - 22 receipts not yet booked
  - 35 returns not yet processed
- **6** are EAN barcodes keyed wrongly in the 3PL file, so the stock looked missing. Fix the EAN, not the stock.
- **18** are unexplained:
  - 14 meet the escalation rule: £2,684 of gaps, mostly stock the ERP shows that the warehouse does not
  - 4 small ones are monitored
- **Other checks:** 15 ERP records have not been updated for over a month, and 6 of 60 in-transit POs have no ETA.

**Autumn drop sell-through**
- 42.7% overall after 8 weeks.
- Two styles sold out completely: reorder them and protect core sizes.
- Five are below 25%, the weakest at 10.6%: review them for markdown.

**ERP code migration**
- The map is not ready. 5 legacy codes have no new code, 3 are mapped twice, and 2 new codes are shared by two legacy products. Fix all of these before cut-over, or stock will split or merge silently.

## Recommendations
- Book timing and returns differences daily, so the weekly reconciliation only shows real problems.
- Add an EAN check when the 3PL file is loaded.
- Send the 14 escalated lines for a count.
- Put ETA and code-map checks into the migration sign-off.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated, so the results show the method, not real stock figures.
- Sell-through ignores stock-outs at size level, so true demand for the two sold-out styles is higher than recorded sales.

## Run
```bash
python merch-stock-reconciliation/analysis.py
python <xlsx-skill>/scripts/recalc.py merch-stock-reconciliation/outputs/stock_reconciliation.xlsx   # optional: cache formula values
```
