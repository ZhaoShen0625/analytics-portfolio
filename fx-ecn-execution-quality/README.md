# FX ECN Liquidity and Execution Quality

**Question:** On an FX electronic communication network (ECN), which liquidity providers (LPs) are really the cheapest once rejects are counted, is last look being used one-sidedly, and which flow is toxic for LPs?

**Data:** a **simulated** EURUSD ECN: 80,000 taker orders over 20 trading days from five taker segments, priced by six LPs (three firm, three with last look). Fixed random seed, fully reproducible. The simulation is built so that one taker segment carries short-term information and two LPs reject only when the market moves against them; the analysis has to find this from trade data alone.

## Method
1. **Order flow:** taker segments differ in ticket size, burstiness and how often an order is informed; mid-price volatility is higher in the London/New York overlap.
2. **Routing and last look:** each order goes to the best quote; last-look LPs hold the order (30–120ms) and may reject it. A rejected order is re-sent 50ms later to the best firm LP at the new price.
3. **LP scorecard:** quoted half-spread vs **all-in taker cost** (including re-trade slippage after a reject), reject rate and hold time.
4. **Last-look symmetry test:** logistic regression of reject on the mid-price move during the hold, plus reject rates when the market moved for vs against the taker.
5. **Markouts:** LP P&L at 100ms, 1s, 5s and 30s after the trade by taker segment, with t-statistics.
6. **Toxic-flow flag:** logistic regression on order-level features only (size, 60-second order burst, 1-second prior move in the order's direction, overlap hours), trained on the first 70% of orders and tested on the last 30%.

## Results
| LP | Share of orders | Reject rate | Hold | All-in taker cost (pips) | $ per €1m |
|---|---|---|---|---|---|
| LP5 bank (firm) | 7% | 0% | 0ms | 0.082 | 8.2 |
| LP1 bank (firm) | 5% | 0% | 0ms | 0.083 | 8.3 |
| LP6 regional (firm) | 2% | 0% | 0ms | 0.085 | 8.5 |
| LP2 bank | 10% | 25% | 30ms | 0.095 | 9.5 |
| LP4 non-bank | 22% | 14% | 60ms | 0.104 | 10.4 |
| LP3 non-bank | 55% | 33% | 120ms | 0.137 | 13.7 |

- **Routing on quoted price alone is misleading.** LP3 won 55% of orders on price, but after its rejects it cost takers **0.137 pips, 67% more than the firm banks (0.082)**. Only 76% of orders filled at the first attempt, and each reject cost the taker a further 0.16 pips.
- **Last look is one-sided at LP3 and LP4:** they rejected 64% and 28% of orders when the market moved in the taker's favour during the hold, and **0%** when it moved against the taker. LP2 rejects symmetrically (26% vs 24%).
- **One segment is toxic:** LPs made about +0.1 pip per trade at 1s on four segments, but **lost 0.20 pips** on the latency-sensitive fund (t = −35), 10% of orders.
- **The flag finds it without taker IDs:** test AUC **0.72**; the top 10% of flagged orders lost LPs 0.22 pips at 1s vs a 0.10 pip gain on the rest. Order bursts were the strongest signal, then the prior 1-second move.

**Recommendation:** rank LPs on all-in cost, not quoted spread; cap last-look hold times and require symmetric last look; route flagged flow to a firm or speed-bump pool, and share markouts by flow tier with LPs so they can price each tier rather than widen for everyone.

![Markout by taker segment](outputs/chart.png)

## Run
```bash
python fx-ecn-execution-quality/analysis.py
pytest -q tests/test_fx_ecn.py
```
Outputs: `outputs/summary.json` (all tables above), `outputs/evidence.csv` (LP scorecard), `outputs/chart.png`.

## Limitations
- Simulated data: magnitudes depend on the assumptions in `analysis.py` (volatility, hold times, reject thresholds, share of informed orders). The value is in the method, which runs unchanged on real ECN trade and quote data.
- Each order sees its own price path; there is no shared order book, queue position or market impact.
