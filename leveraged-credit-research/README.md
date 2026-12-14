# Leveraged Credit Research: Alder Diagnostics

**Question:** Should a liquid-credit fund buy the term loan or the senior notes of a European leveraged-buyout company, and what happens to both in a downside?

**Data:** a **case study**. Alder Diagnostics is a fictional European laboratory-testing company (revenue €702m, EBITDA €151m) with a €120m revolver, a €650m term loan B (TLB) at Euribor + 400bp and €250m of 7.75% senior unsecured notes. The 15 comparable loans are simulated (fixed seed). All inputs are set out at the top of `analysis.py`.

## Method
1. **Five-year projections** in a base case and a downside (revenue −10% and margin down to 18% after losing a large contract, Euribor +100bp): cash interest, capex, tax, working capital, free cash flow, revolver draws and repayment, 1% TLB amortisation.
2. **Credit metrics each year:** net and first-lien leverage, EBITDA / cash interest, FCF / debt, liquidity (cash + undrawn revolver), and whether the springing revolver covenant (7.25x first-lien net leverage, tested above 40% drawn) is tested.
3. **Recovery waterfall** at default: trough EBITDA × 6.5x less 5% costs, revolver assumed fully drawn and pari passu with the TLB, notes behind; plus a severe case (EBITDA another 15% lower, 5.5x).
4. **Relative value:** regression of 3-year discount margin on net leverage and a cyclical-sector dummy across the comparables, and where Alder's TLB sits against fair value.
5. **Expected loss** on each instrument against its yield, and a one-page [credit memo](credit_memo.md).

## Results
| | 2025A | 2028 base | Downside peak / trough |
|---|---|---|---|
| Net leverage | 5.56x | 3.78x | 7.19x |
| EBITDA / cash interest | 2.52x | 3.03x | 1.71x |
| Liquidity | €180m | €323m | €195m |

- **The business deleverages fast in the base case** (to 3.8x by 2028, €301m cumulative free cash flow) and **stays liquid in the downside**: liquidity never falls below €195m and first-lien leverage peaks at 5.0x, well inside the 7.25x springing test.
- **Recovery splits the capital structure:** the secured debt recovers 93% at trough EBITDA (67% in the severe case); the notes recover nothing in either case.
- **The TLB screens cheap:** comparables price 49bp per turn of leverage plus 49bp for cyclical sectors; Alder's fair value is 454bp, so 475bp is **21bp cheap**, about 1.4 standard deviations.
- **The notes do not pay for their risk:** they yield 163bp more than the TLB but carry about 223bp a year more expected loss.

**Recommendation:** buy the TLB at 97.75, avoid the notes at 96; monitor top-customer renewals, debt-funded acquisitions and quarterly revolver usage.

![Leverage and relative value](outputs/chart.png)

## Run
```bash
python leveraged-credit-research/analysis.py
pytest -q tests/test_leveraged_credit.py
```
Outputs: `credit_memo.md`, `outputs/summary.json`, `outputs/evidence.csv` (yearly projections for both cases), `outputs/chart.png`.

## Limitations
- Fictional issuer and simulated comparables; the structure follows standard leveraged-loan analysis, but the numbers are illustrative.
- Annual model; no maturity refinancing risk (TLB due 2031, notes 2032 sit beyond the projection) and no CLO demand or technicals in the relative-value view.
