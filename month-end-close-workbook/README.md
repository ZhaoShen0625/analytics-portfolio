# Month-End Close Workbook

**Question:** Which balances are supported, and what must be posted before the books close?

**Data:** Simulated November ledger for a small services company: 10 balance sheet accounts, 140 fixed assets, 640 VAT lines, 210 expense claims and 46 suspense items.

## Method
1. Reconcile each account to separate evidence and give every difference a reason and treatment.
2. Calculate depreciation from the fixed asset register.
3. Recalculate VAT line by line and fill the main boxes of the return.
4. Check expense claims against receipts and limits.
5. Clear or escalate suspense items by age.
6. All checks are Excel formulas (2,126). Settings are on one sheet.

## Results
- **3 of 10 accounts agree.** One difference is timing, 5 need a journal and suspense must be cleared.
- **Missing postings overstate profit by £18.5k**, before the effect of disposals: one supplier invoice (£8.2k), an insurance release (£6.5k) and November depreciation (£3.7k).
- **VAT:** 9 lines were worked out on the wrong base. The corrected amount to pay is £41.3k.
- **Suspense:** a net balance of £2.7k hides £23.8k of items. 37 of 46 can be matched and 7 are old and unmatched.
- **Expenses:** 173 of 210 claims can be approved, 22 go back for a receipt and 15 are over the limit.

## Recommendations
- Post the five journals and clear matched suspense items before closing.
- Review suspense weekly, not monthly: most of the value is over 60 days old.
- Add a VAT check when an invoice is entered.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- The VAT return covers UK standard and zero rates only.
- Tax relief on assets and profit or loss on disposals are not included.

## Run
```bash
python month-end-close-workbook/analysis.py
```
