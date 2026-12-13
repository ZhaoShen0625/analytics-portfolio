# Fixed Income Research & Funding Comparables

Simulated market data (seed 11). Run: `python dcm-funding-comparables/analysis.py`

## Part A: new-issue pricing for a UK bank

Six GBP senior comparables, priced off a Nelson–Siegel SONIA mid-swap curve. The fitted issuer spread curve is 64.2 + 33.8 × ln(T) bp. For each tenor, the GBP re-offer spread is fair value plus a 10bp new-issue premium. The EUR alternative is priced with a 4bp EUR investor concession and swapped back to GBP using cross-currency basis.

| Tenor | Fair spread | GBP re-offer | GBP all-in | EUR swapped to GBP | GBP cheaper by |
|---|---|---|---|---|---|
| 5y | MS+119 | MS+129 | 5.26% | 5.40% | 14bp |
| 7y | MS+130 | MS+140 | 5.38% | 5.53% | 15bp |
| 10y | MS+142 | MS+152 | 5.51% | 5.67% | 16bp |

**Recommendation:** issue a 7-year GBP deal at around MS+140. GBP funding is 15bp cheaper all-in than EUR once the cross-currency basis is included. DV01 per 100 of the comparables ranges from 0.027 (3y) to 0.075 (10y).

## Part B: sovereign relative value

Three sovereigns are scored on reserves (months of imports), external debt/GDP and current account/GDP. A one-factor fit then maps the score to a fundamentals-implied USD 10y spread.

- Sovereign C trades **29bp cheap** to fundamentals (420bp actual vs 391bp implied), so it is the relative-value pick. A and B trade 15bp rich.
- Downside: if reserves fall by two months of imports, C's implied spread widens to about 442bp.

**Limitations.** Simulated data, a single-factor spread model, and a flat new-issue premium assumption.
