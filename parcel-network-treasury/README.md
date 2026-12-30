# Parcel Network Treasury Pack

**Question:** Will a parcel delivery company have enough cash over the next 13 weeks, and why is margin below budget?

**Data:** Simulated. 52 weeks of parcels, prices and costs in four regions, customer payments, and one month of bank lines with planted differences. Amounts are in thousands of pounds.

## Method
1. Match 640 cash book entries to the bank and give every difference a reason.
2. Learn how long customers take to pay from past invoices.
3. Forecast receipts, drivers, payroll, linehaul, rent and VAT for 13 weeks.
4. Test the forecast from past dates against a simple run rate.
5. Split the margin gap into volume, mix, price and delivery cost.
6. Deliver it as an Excel workbook with live formulas and a late-payment switch.

## Results
- **Cash stays above the £1.5m minimum, but only just:** the low point is £1.69m in week 8, after VAT and payroll.
- **One late customer breaks it.** If the largest pays three weeks late, cash falls to £1.17m in week 6.
- **The forecast is useful:** the average error over 13 weeks was £167k, against £999k for a run rate.
- **41 bank differences were found and all given the right reason,** including five payments made twice (£122k).
- **Margin is £165k below budget.** Higher delivery cost in the South (£145k) and a lower price in London (£85k) explain it. Volume helped.

## Recommendations
- Agree a short-term facility or move the VAT funding aside before week 6.
- Call the largest customer before its invoices are due.
- Recover the five duplicate payments and review driver rates in the South.

![Chart](outputs/chart.png)

## Limitations
- The data is simulated, and the forecast is given the true seasonal pattern. Errors on real data would be larger.
- Tax is simplified, and there is one currency.

## Run
```bash
python parcel-network-treasury/analysis.py
```
