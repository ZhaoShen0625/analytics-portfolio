# Invoice and Expense Tracker

**Question:** Which invoices and expenses can be paid, which need a query, and does every payment match a record?

**Data:** Simulated records for a small company: 320 invoices (£320k), 260 expense claims and 199 payments.

## Method
1. Give each invoice one status: paid, approved, overdue, query or duplicate.
2. Match payments to invoices and check the amounts.
3. Check expense claims for a receipt and against the policy limit.
4. Build it in Excel with 2,079 formulas and editable settings. Every total on the Summary tab matches a separate Python version.

## Results
- **88% of invoices need no action beyond payment.** The other 38 (£34.9k) need a query.
- **Duplicates:** 7 stopped before payment (£4.2k) and 2 already paid (£680 to recover).
- **Queries:** 14 invoices above their purchase order, 11 with no purchase order and 4 paid at the wrong amount.
- **Overdue:** 43 approved invoices (£41.4k) are late with nothing blocking them, 36 by more than 30 days.
- **Expenses:** 41 claims on hold, 27 without a receipt and 14 over policy. 3 payments match no invoice.

## Recommendations
- Pay the overdue invoices with no query first, to protect supplier relationships.
- Check supplier reference and amount when an invoice is entered, not when it is paid.
- Require a purchase order number and a receipt at submission.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- Duplicates are found by exact supplier, reference and amount. Retyped references would need a looser match.
- VAT, credit notes and part payments are not included.

## Run
```bash
python invoice-expense-tracker/analysis.py
```
