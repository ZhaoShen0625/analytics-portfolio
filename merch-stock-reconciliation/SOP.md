# SOP: Weekly stock reconciliation (ERP vs 3PL)

**Owner:** Merchandising data administrator. **When:** every Monday by 12:00. **Time:** about 45 minutes.

## Inputs
| File | Source | Check before use |
|---|---|---|
| ERP stock export | ERP, "Stock on hand by SKU" report | Run date is today; row count is close to last week's |
| 3PL stock file | Emailed by the warehouse on Monday morning | Has an EAN and quantity column; no blank EANs |
| Receipts not yet booked | 3PL receipts report, last 7 days | Each line has a PO number |
| Returns not yet processed | 3PL returns report | Each line has a return ID |
| In-transit POs | Merchandising PO tracker | Every PO has an ETA |

## Steps
1. Paste each file into its tab in `stock_reconciliation.xlsx` (ERP_Stock, 3PL_Stock, Receipts_Pending, Returns_Pending, In_Transit). Do not edit the Stock_Recon tab: it is all formulas.
2. Check the Summary tab. Totals should equal the number of SKUs in the product master.
3. Deal with each cause:
   - **EAN lookup failed at 3PL:** find the correct EAN in the product master, ask the 3PL to correct its record, then re-run.
   - **Timing: receipt not booked** and **Returns not processed:** book them in the ERP the same day.
   - **Escalate to warehouse:** send the lines to the 3PL as a count request, with SKU, location if known, ERP quantity and 3PL quantity.
   - **Monitor next week:** leave them; escalate if they are still there next week.
4. Check that no PO in In_Transit has a blank ETA or an ETA in the past. Chase the supplier for any that do.
5. Save the file as `stock_recon_YYYY-MM-DD.xlsx` in the shared Reconciliations folder.
6. Send a three-line summary to the Head of Merchandising: SKUs that disagree, lines escalated (with £ value), and anything unusual.

## Changing the rules
Escalation thresholds are on the Thresholds tab (yellow cells). Change them only with sign-off from the Head of Merchandising, and note the change in this SOP.

## Could be automated
- Loading the four files into the workbook (Power Query or a short Python script).
- Emailing the count request for escalated lines.
