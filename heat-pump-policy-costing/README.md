# Heat Pump Policy Costing

**Question:** Does a heat pump cut bills today, and which policy buys the most extra installations?

**Data:** Public inputs: Ofgem price cap rates for October 2026 to March 2027, and Boiler Upgrade Scheme grant (£7,500) and median cost (£12,826). Heat pump efficiency, current installations and how people respond are assumptions, listed in the workbook.

## Method
1. Compare yearly heating costs for a gas boiler and a heat pump under two price caps.
2. Find the break-even heat pump efficiency.
3. Estimate extra installations from a change in upfront or running cost.
4. Count public money paid for homes that would have installed anyway.
5. Test 20,000 combinations of assumptions, and rebuild the costing in Excel.

## Results
- **A heat pump now saves about £239 a year** at January prices, up from £132 at October prices, because gas rose faster than electricity. Both figures treat one quarter's price as a full year.
- **Break-even efficiency is 2.3**, or 2.4 if 5% VAT returns to electricity. If the home keeps gas for cooking, it is 2.5.
- **Upfront cost is still the barrier:** after the grant, a heat pump costs about £2,326 more than a boiler, a payback of about 10 years.
- **A higher grant buys more per pound.** Raising it to £9,000 costs about £16k per extra installation (80% range £13k to £21k), against £28k (£20k to £43k) for 5p per kWh off electricity.
- **But 43% of the extra grant money goes to homes that would have installed anyway.**

## Recommendations
- Prefer the higher grant if the aim is installations. Prefer cheaper electricity if the aim is to protect existing users from bills.
- Target any increase at homes that would not otherwise switch, for example by income.
- Publish the response assumption: it drives the answer more than any other input.

![Chart](outputs/chart.png)

## Limitations
- The response to cost is assumed, not estimated from data.
- Installer capacity, noise, insulation work and electricity network costs are not included.
- Savings depend on prices for one quarter and will change with the next cap.

## Run
```bash
python heat-pump-policy-costing/analysis.py
```
