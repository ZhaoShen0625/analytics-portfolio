# Liquidity & Asset–Liability Stress Lab

Simulated data. Run: `python liquidity-and-alm/analysis.py`

## Part A: GBP 2bn short-duration liquidity portfolio

The portfolio holds T-bills, CP, CDs, FRNs and overnight cash. FRNs count at their reset date for WAM and at final maturity for WAL. The stress test is a 25% redemption (£500m) over five days: it is met first from cash and paper maturing within the window, and the remaining gap is covered by selling the shortest remaining paper, at 3bp bid–ask plus a 25bp spread shock scaled by remaining maturity.

| Portfolio | WAM | WAL | Weekly liquid | 5-day funding gap | Forced-sale cost |
|---|---|---|---|---|---|
| Current | 158 days | 173 days | 10.9% | £282m | £165k |
| Rebalanced | 41 days | 54 days | 31.1% | £0 | £0 |

**Finding:** the current portfolio breaches typical short-term limits (WAM ≤ 60 days, WAL ≤ 120 days, weekly liquidity ≥ 30%). In the redemption test it would have to sell £282m of paper. The rebalanced ladder raises overnight cash to 28% and caps maturities at 120 days, so it covers the full outflow without any sales.

## Part B: pension asset–liability matching

Liabilities are £1.0bn with a duration of 18, 60% of them inflation-linked. Assets are £940m: LDI/gilts £520m, growth assets £330m and credit £90m.

- Funding ratio is **94.0%**. The interest-rate hedge ratio is **95.4%** (asset DV01 £1.72m vs liability DV01 £1.80m) and the inflation hedge ratio is **84.7%**.
- **Rate shocks:** −100bp gives a funding ratio of 94.2%, and +100bp gives 93.7%. The scheme is well hedged against rates.
- **Inflation +100bp:** the funding ratio falls to 93.1%. This is the main remaining gap.
- **Equity −25% with rates −50bp:** the funding ratio falls to **86.6%**. Growth-asset risk now dominates.

**Next step:** lift the inflation hedge towards the interest-rate hedge level and review the size of the growth-asset allocation.

**Limitations.** Simulated data, a linear duration approximation, and no convexity or collateral (LDI margin) stress.
