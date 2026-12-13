# Reconciliation, Exception Reporting & Control Testing

Simulated data (seed 5). Run: `python reconciliation-and-controls/analysis.py` (pandas, numpy, sqlite3).

The internal book and custodian records for 400 positions over 20 business days (8,000 position-days) are reconciled in SQL with a LEFT JOIN plus CASE rules. Each break is then classified, valued, tested against a £50k materiality threshold and escalated: analyst below £50k, team lead from £50k, Head of Operations from £1m. A daily exposure report uses a LAG window function for day-on-day change and checks each asset class against its limit. A control test re-performs 25 randomly sampled items.

## Results
- **198 breaks** found. Every injected break was detected, and 99.5% were classified correctly.
- **119 material breaks**, of which 33 were escalated to the Head of Operations.

  | Break type | Count |
  |---|---|
  | Unsettled trades | 84 |
  | Price differences | 68 |
  | Quantity / booking errors | 26 |
  | Missing at custodian | 20 |

- **Equity limit breached** on 6 days from 21 Oct, peaking at 108% utilisation after a market move. No other asset class went above 92%.
- **Control test:** 25 of 25 sampled items re-performed with no exceptions.

**Limitations.** Simulated data. Real reconciliations also need FX and corporate-action matching, and tolerance rules agreed with operations.
