# Renewables and Infrastructure Valuation

**Question:** What is a portfolio of offshore wind, onshore wind and a battery worth, and what can a bidder afford?

**Data:** Fictional assets with illustrative assumptions: 300 MW offshore wind with a contract for difference to 2036, 120 MW onshore wind contracted to 2031 and a 100 MW battery still being built.

## Method
1. Project revenue, costs, capex and tax for each asset to the end of its life.
2. Discount contracted cash flows at 6.5% and merchant (market-price) cash flows at 9%.
3. Size debt on cash flow cover (1.35 times contracted, 2.0 times merchant).
4. Find the price that gives a buyer a 10% equity return.
5. Build the same valuation in Excel with 612 formulas. It matches the Python result.

## Results
- **Enterprise value: £662m** (6.9 times 2028 EBITDA). Offshore wind is £549m, onshore wind £103m and the battery £9m after £38m still to spend.
- **77% of value is contracted.** Offshore revenue falls 41% in 2037 when the contract ends, so the buyer is really taking a view on power prices after that.
- **Affordability:** with £499m of debt, a buyer can pay up to £665m for a 10% equity return.
- **Downside:** power prices 20% lower cut that return to 6.2%.
- **Sensitivity:** one point on discount rates moves value by £41m to £45m, more than a 10% power price move (£25m).

## Recommendations
- Bid up to about £660m and avoid paying for merchant value beyond the base case.
- Consider a price adjustment linked to power prices or a new long-term sales contract for the years after 2036.
- Value the battery separately: almost all of its value depends on the market after 2034.

![Chart](outputs/chart.png)

## Limitations
- All assets and assumptions are invented and need market evidence before real use.
- Interest tax relief is ignored, which understates equity returns slightly.
- There are no trading or transaction multiples as a cross-check.

## Run
```bash
python renewables-infrastructure-valuation/analysis.py
```
