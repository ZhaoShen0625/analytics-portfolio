# Private Credit Underwriting & Cash-Flow Waterfall

Simulated data (seed 21). Run: `python private-credit-underwriting/analysis.py`. Part A takes about 20 seconds (2,000 Monte Carlo paths per case).

## Part A: loan-tape waterfall

The tape is 150 senior secured loans (£500m) rated B+/B/B-, paying SONIA (4.25%) plus a margin of 500–675bp. It is funded 70% by a senior note at SONIA + 225bp and 30% by a junior tranche. Defaults are drawn quarterly; senior interest is paid first, then senior principal at maturity, and the junior tranche takes the residual.

| Case | Defaults | Recovery | Pool IRR | Senior IRR (P5) | Junior IRR (P5) |
|---|---|---|---|---|---|
| Base | 1.0× | 65% after 4 quarters | 8.5% | 6.7% (6.7%) | **13.9% (11.6%)** |
| Downside | 1.75× | 45% after 6 quarters | 5.7% | 6.7% (6.2%) | **2.4% (−3.3%)** |

The senior note stays almost whole in the downside, while the junior tranche absorbs the losses: its median IRR falls 11.5 points, and the 5th percentile turns negative.

## Part B: direct-lending underwriting (one borrower)

- **Borrower:** EBITDA £40m growing 4% a year.
- **Loan:** £180m unitranche at SONIA + 575bp, 4.5× opening leverage.
- **Terms:** 1% annual amortisation and a 50% excess cash sweep.
- **Covenants:** maximum leverage 5.5×, minimum interest cover 2.0×.

**Base case:** leverage falls to 3.1× by 2031, and minimum EBITDA headroom to the leverage covenant is 20.7%.

**Downside (EBITDA 15–20% below base):** leverage peaks at 5.18×, still inside 5.5×, but interest cover drops to **1.89× in 2027–28**, breaching the 2.0× covenant.

**Recommendation:** lend at most about **£165m**. At that size, downside interest cover stays at or above 2.0×, since EBITDA of £33.3m ÷ (2.0 × 10% all-in rate) ≈ £166m. Alternatively, keep £180m and negotiate a 1.75× interest-cover covenant with an equity cure.

**Limitations.** Simulated tape, defaults independent across loans (no correlation), SONIA held flat.
