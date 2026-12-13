# VaR Model Validation

**Question:** Which volatility model produces a 99% VaR that passes formal backtests on S&P 500 returns?

**Data:** Daily S&P 500 returns from FRED (public, real). The first 500 days calibrate the models; the next 1,705 days are an out-of-sample test.

## Method
Three one-day 99% VaR models, all using only information available before each day:
1. EWMA volatility (λ = 0.94) with normal quantiles
2. EWMA volatility with a Student-t quantile fitted on the calibration window
3. Filtered historical simulation (EWMA-standardised returns, empirical quantile)

Each model is tested with the **Kupiec** unconditional-coverage test, the **Christoffersen** independence test and Basel traffic-light zones, and exceptions are split between high- and low-volatility regimes.

## Results
| Model | Exceptions (expected 17.1) | Kupiec p | Christoffersen p | Zone |
|---|---|---|---|---|
| EWMA normal | 42 | < 0.001 | 0.39 | Yellow |
| EWMA Student-t | 35 | < 0.001 | 0.20 | Yellow |
| **Filtered HS** | **16** | **0.80** | 0.14 | **Green** |

**Recommendation:** reject the EWMA-normal model, whose fat-tail failures are what put it in the yellow zone, and adopt filtered historical simulation as the production model.

![EWMA volatility](outputs/chart.png)

## Run
```bash
python var-model-validation/analysis.py
```
