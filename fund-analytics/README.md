# Portfolio & Fund Analytics

Simulated data (seed 19). Run: `python fund-analytics/analysis.py`

Three global-equity funds are compared over 10 years of monthly returns (2016–2025, including a sharp sell-off) against a benchmark. Each fund is shown in a retail and an institutional share class.

| Fund (retail class) | OCF | Return p.a. | Volatility | Max drawdown | Tracking error | Information ratio | Downside capture | £100k becomes |
|---|---|---|---|---|---|---|---|---|
| Index tracker | 0.20% | 3.6% | 11.8% | −21% | 0.6% | −0.75 | 102% | £142.8k |
| Active global | 0.85% | 4.4% | 13.7% | −28% | 6.8% | 0.08 | 93% | £154.4k |
| Low-volatility factor | 0.35% | 2.6% | 9.4% | −17% | 5.1% | −0.35 | 75% | £128.7k |
| Benchmark | – | 4.1% | 11.8% | −20% | – | – | – | £149.5k |

## Positioning
- **Index tracker:** the low-cost core holding. It lags the benchmark by about 0.5% a year after fees and costs.
- **Active global:** beat the benchmark after fees, but the information ratio of only 0.08 is weak evidence of skill, and the drawdown is deeper. It suits clients who accept higher risk in exchange for a chance of outperformance.
- **Low-volatility factor:** captures only 75% of the benchmark's falls and has the smallest drawdown, but gives up return in a rising market. It suits drawdown-sensitive clients, such as people drawing down a pension.
- **Share class matters:** moving from the retail to the institutional class adds £1.1k–£3.1k per £100k over 10 years.

**Limitations.** Simulated returns, no taxes or platform fees, and one 10-year period only.
