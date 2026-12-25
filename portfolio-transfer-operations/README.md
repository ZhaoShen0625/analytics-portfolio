# Portfolio Transfer Operations

**Question:** Which client transfers are stuck, why, and what can be cleared by rule?

**Data:** 6,400 simulated cash and stock transfers from eight brokers over 120 days.

## Method
1. Compare what the client asked for, what the broker sent and what should be booked, using SQL.
2. Give every exception one cause, an action and an owner.
3. Measure lateness against a limit: 30 days for stock and 21 for cash.
4. Rank open cases by days left and value (`outputs/open_exceptions.csv`).

## Results
- **13% of transfers have an exception, but they cause 81% of late ones.** Only 1% of clean transfers are late, against 34% with an exception.
- **Name or account mismatches are the slowest:** 53% finish late.
- **One broker stands out.** Broker C has exceptions on 28% of transfers against 10% elsewhere, and a third of them are wrong security codes.
- **60% of exceptions follow a fixed rule** (chase cash, correct a code, sell a fraction, apply a split), so the first step can be automated.
- **Work list:** 146 open exceptions worth £0.59m, 18 of them within five days of the limit.

## Recommendations
- Check client name and account number when the transfer is requested.
- Raise the security-code problem with Broker C and agree a mapping table.
- Automate the four rule-based actions and keep people for mismatches.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- Time limits are based on common ISA transfer guidance and should be checked against current rules.
- Client money and tax-year rules are not modelled.

## Run
```bash
python portfolio-transfer-operations/analysis.py
```
