# Clearing Margin: What-If and Change Attribution

**Question:** How much initial margin should a clearing house call on a member's futures book, how does that margin behave in a crash, and can every change in it be explained to the member?

**Data:** Daily FRED prices for the S&P 500, Nasdaq Composite, WTI crude oil and USD/GBP, December 2016 to November 2026 (public, real; 2,471 common trading days). WTI's negative print of 20 April 2020 is removed rather than turned into an impossible return.

**Book:** a clearing member holding $20m long S&P 500 futures, $12m short Nasdaq futures (a relative-value hedge), $6m long WTI and $8m short GBP. During the 2020 crash the member halves its oil position (9 March) and cuts the equity spread (16 March).

## Method
- `margin_engine.py` is a small library: filtered historical simulation (FHS) margin at 99% over a 2-day margin period of risk, using 500 days of standardised shocks rescaled to today's EWMA volatility (which uses only data up to the prior day).
- Three margin models backtested daily over 1,969 days against the realised 2-day P&L of the book: plain historical simulation (HS), FHS, and FHS with 25% weight on the most stressed year seen so far (an EMIR-style anti-procyclicality measure). Kupiec and Christoffersen tests use non-overlapping 2-day windows.
- Procyclicality measured as the peak-to-trough ratio of margin and the largest 20-day increase.
- **What-if:** margin before and after a proposed trade, its incremental and stand-alone margin, and the offset benefit.
- **Explainability:** margin allocated by instrument (Euler-style, from the scenarios at the 99% quantile; components add up to the total), and every day-over-day change split into position, volatility and scenario-window effects, which add up exactly.
- `api.py` exposes the what-if calculator as a small HTTP API (Starlette): `POST /what-if`.

## Results
| Model | Exceptions (non-overlapping, expected 9.8) | Kupiec p | Christoffersen p | Avg margin | Peak / trough | Largest 20-day rise |
|---|---|---|---|---|---|---|
| Historical simulation | 17 | 0.04 | < 0.001 | $0.52m | 3.3x | +42% |
| Filtered HS | 10 | 0.96 | 0.09 | $0.52m | 16.2x | +363% |
| FHS + 25% stressed weight | 3 | 0.01 (conservative) | 0.89 | $0.69m | 5.5x | +266% |

- **HS reacts too late, then falls off a cliff.** Its exceptions cluster in the 2020 crash, and in March–April 2022 its margin halved ($0.88m to $0.44m) with no change in the book, simply because the 2020 crash days dropped out of the 500-day window.
- **FHS has the right coverage but is highly procyclical:** margin jumped 3.6x in 20 days in March 2020, exactly when members are short of liquidity.
- **The stressed-weight buffer** cut the peak-to-trough swing from 16x to 5.5x for 33% more margin on average, but it only helped after the first stress was in the data; a fixed historical stress period would also cover the first crash.
- **COVID attribution (19 Feb to 23 Mar 2020):** FHS margin rose from $0.53m to $2.38m. Volatility added **+$2.58m**, new scenarios **+$0.10m**, and the member's own de-risking **−$0.83m**. Without that action the call would have been **$4.32m (8.1x)**.
- **Netting:** today's margin is $1.00m against $3.94m if each position were margined alone, a 75% offset benefit. **WTI is 13% of gross notional but 88% of margin.**
- **What-if (latest date):** selling $3m of WTI saves $0.30m of margin; buying back $4m of the Nasdaq short *adds* $0.31m, because that short is the hedge on the S&P long.

**Recommendation:** use FHS for coverage, with an anti-procyclicality buffer anchored to a fixed historical stress period; send members the position / volatility / window split with every margin call, and offer the what-if API so they can see the margin effect of a trade before they do it.

![Initial margin through the 2020 crash](outputs/chart.png)

## Run
```bash
python clearing-margin-whatif/analysis.py
uvicorn api:app --app-dir clearing-margin-whatif      # optional: the what-if API
pytest -q tests/test_clearing_margin.py
```
Outputs: `outputs/summary.json`, `outputs/evidence.csv` (daily margin by model and realised 2-day P&L), `outputs/chart.png`.

## Limitations
- Four linear futures only; options would need full revaluation of each scenario (see `commodity-options-risk`).
- 2-day scenarios use square-root-of-time scaling of 1-day shocks; no liquidity add-on or concentration charge.
- The stressed period is chosen from data since December 2016, which does not include 2008.
