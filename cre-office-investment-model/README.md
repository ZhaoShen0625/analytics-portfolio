# London Multi-Let Office Investment Model (case study)

An illustrative 8-tenant London office. Every input is set in `model()` in `analysis.py`; outputs include the full sensitivity grid.

**Model:** lease-by-lease rent roll with expiries, a 6-month void plus 6 months rent-free on re-letting, ERV growth of 2.5% a year, and 3% non-recoverable costs. It also includes void costs, £1.5m of refurbishment capex in year 2, purchase costs of 6.8%, and 50% LTV interest-only debt at 5.0%. The asset is sold at the end of year 5 on year-6 NOI.

**Key results:** purchase price £42.3m (6.75% NIY) and 11% rental reversion. Levered IRR is 7.5% (unlevered 6.5%), the equity multiple is 1.40x, and the minimum ICR is 2.1x. NOI dips 12% in year 2 because of lease events, then rises to £3.3m.

**Sensitivity:** exit yield × ERV growth. A 10% levered IRR needs an exit yield of about 5.77%, around 50bp of compression. Bidding £39.8m (a 7.18% NIY) delivers 10% with no compression.

**Downside:** 7.0% exit yield, no ERV growth and 21-month re-letting periods give a levered IRR of −5.8% and an ICR of 1.5x.
