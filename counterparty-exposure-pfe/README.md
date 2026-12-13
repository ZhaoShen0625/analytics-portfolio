# Counterparty Credit Exposure & Limits

Simulated rates (seed 9). Run: `python counterparty-exposure-pfe/analysis.py`

The portfolio is three GBP swaps with one counterparty: pay fixed 5y £100m, receive fixed 10y £50m and pay fixed 3y £75m, each struck at par on day one. They are revalued on a weekly grid over 10 years across 2,000 Vasicek short-rate paths (a = 0.10, b = 4.0%, σ = 1.0%), using closed-form zero-coupon prices. The floating leg is set at each annual reset. Exposure is shown three ways: gross (no netting), netted under one ISDA netting set, and netted with a CSA (variation margin, £2m threshold, 2-week margin period of risk).

| | Peak PFE 95% | Expected positive exposure | Within £6m limit? |
|---|---|---|---|
| Gross | £9.2m (year 2) | £1.75m | No |
| Netted | £5.9m (−35%) | £0.78m | Yes |
| Netted + CSA | £3.4m (−63%) | £0.57m | Yes |

- **Netting** offsets the receive-fixed 10y against the two pay-fixed swaps. Without it, the counterparty would breach a £6m PFE limit.
- **The CSA** caps exposure at roughly the threshold plus two weeks of moves. Small spikes remain at payment and maturity dates because of the margin period of risk.
- **The sawtooth shape** comes from coupon exchanges and maturities stepping exposure down.

**Limitations.** One-factor Vasicek model, annual payments, no wrong-way risk, no initial margin, and no CVA calculation.
