# Factor Portfolio Construction

**Question:** Can a simple, long-only allocation across US industries cut risk out of sample, and where does the risk reduction come from?

**Data:** Kenneth French daily returns for 10 US industry portfolios, plus the Fama–French factors (both included in `data/raw/`).

## Method
- Estimated a minimum-variance portfolio with Ledoit–Wolf shrinkage covariance on 1,560 training days: long-only, fully invested, with a 15bp cost on turnover from equal weight.
- Tested it out of sample (Dec 2024 – Sep 2026) against an equal-weight portfolio.
- Regressed the portfolio's returns on the Fama–French factors to explain the result.

## Results
| | Volatility | Sharpe | Max drawdown |
|---|---|---|---|
| Minimum variance | **13.1%** | 0.76 | **−10.4%** |
| Equal weight | 14.4% | 0.83 | −16.5% |

- Out-of-sample risk fell, and the maximum drawdown fell by about 6 points, at the cost of a lower Sharpe ratio.
- Market beta was 0.41 and the value loading (HML) was 0.39. The risk reduction came from defensive, value-leaning industries, not from skill.

**Takeaway:** minimum variance is a risk tool, not a return tool. Use it when the objective is drawdown control, and monitor its value tilt.

![Chart](outputs/chart.png)

## Run
```bash
python factor-portfolio-construction/analysis.py
```
