# Commodity Options Pricing, Greeks and VaR

**Question:** How risky is a book of options on oil futures, and does a simple delta-based VaR capture that risk?

**Data:** A simulated book of oil futures options and a futures hedge (fixed random seed, fully reproducible).

## Method
1. **Black-76 pricing** with analytic delta, gamma, vega and theta for each position.
2. **Pricer checks:** put-call parity, and analytic Greeks compared with finite differences.
3. **One-day 99% VaR** three ways: delta-normal, delta-gamma Monte Carlo and full-revaluation Monte Carlo (20,000 paths).
4. **Stress grid:** futures moves of ±10% and ±20%, combined with implied-volatility shifts of ±10 points.

## Results
- Put-call parity and finite-difference Greeks match the analytic values (differences below 1e-6).
- The book is **short gamma and short vega**.
- One-day 99% VaR:

| Method | VaR |
|---|---|
| Delta-normal | $179k |
| Delta-gamma Monte Carlo | $201k |
| Full revaluation Monte Carlo | $196k |

  Delta-normal **understates** the risk of a short-gamma book.
- Worst stress (futures +20%, volatility +10 points): **−$1.07m**.

**Recommendation:** measure this book with full revaluation, and add a vega limit alongside the delta limit.

![VaR comparison](outputs/var_comparison.png)
![Stress grid](outputs/stress_grid.png)

## Run
```bash
python commodity-options-risk/analysis.py
```
