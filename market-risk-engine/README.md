# Multi-Asset Market Risk Engine

**Question:** How much can a diversified portfolio lose on a bad day, which VaR method can be trusted, and where does the risk come from?

**Data:** Daily FRED prices for the S&P 500, Nasdaq Composite, WTI crude oil and USD/GBP, January 2018 to December 2026 (public, real).

## Method
- Built daily log returns only on dates where all four markets traded. WTI's negative settlement price on 20 April 2020 was removed rather than turned into an impossible −300% return.
- One-day 99% Value at Risk and Expected Shortfall for a $10m equal-weight portfolio: historical simulation, parametric (normal) and filtered historical simulation (EWMA-scaled).
- Rolling 500-day backtest over 1,705 days, with the Kupiec coverage test and Basel traffic-light zones.
- Euler decomposition of portfolio risk by asset, plus historical stress windows.

## Results
| Model | Exceptions (expected 17.1) | Kupiec p-value | Zone |
|---|---|---|---|
| Historical simulation | 21 | 0.35 | Green |
| Filtered historical simulation | 22 | 0.25 | Green |
| Normal (parametric) | 37 | < 0.001 | Yellow |

- Expected Shortfall ran at **1.75x** VaR: losses beyond VaR are much larger than a normal distribution implies.
- **WTI was 25% of capital but about 60% of the risk.**
- The COVID crash window (20 Feb – 23 Mar 2020) lost **$3.7m**.

**Recommendation:** do not use normal VaR for this book; use historical or filtered historical simulation, and cut the oil weight or size positions by risk contribution rather than by capital.

![Rolling VaR vs realised loss](outputs/chart.png)

## Run
```bash
python market-risk-engine/analysis.py
```
Outputs: `outputs/summary.json`, `outputs/evidence.csv`, `outputs/chart.png`.
