# Trading Risk Metrics Monitor (Python and VBA)

**Question:** What drives each desk's risk and P&L every day, and which numbers need a call to the desk before they are certified?

**Data:** Real daily prices for the S&P 500, GBP/USD and WTI from FRED, 250 trading days from 2025-11-20 to 2026-11-20. Desk positions, sizes and limits are hypothetical.

## Method
1. **VaR and stressed VaR:** one-day 99%, full revaluation of options and futures on the last 500 days, and on February 2020 to January 2021.
2. **Greeks:** delta, gamma, vega and theta from Black-76 with zero rates.
3. **P&L explain:** daily P&L split into delta, gamma, vega, theta and unexplained. A gap above 10% of P&L and $0.03m becomes a query for the desk.
4. **Limits:** VaR and vega limits by desk, with a warning at 90%.
5. **VaR change:** each move split into a position effect and a market effect by revaluing today's book on yesterday's market.
6. **Stress tests:** four scenarios that move prices and volatility together.
7. **VBA:** `vba/RiskMonitor.bas` checks limits and P&L and writes a report in Excel. It was run on all 750 desk-days and every status matched Python.

## Results
- **VaR held up:** 2, 1 and 4 exceptions for Equity, FX and Commodities in 250 days, all in the green zone.
- **But VaR understates the equity tail:** the desk is short downside puts, so stressed VaR averages 6.6 times VaR (FX: 1.4 times). An equity crash scenario loses $4.4m against a VaR of $0.64m on the last day.
- **P&L explain:** Greeks explain 95% of absolute daily P&L. 12 of 750 desk-days need a query, none of them in FX.
- **What earned the money:** FX gained $4.5m from gamma and paid $4.4m in time decay. Commodities was the reverse: $3.7m earned from time decay and $4.6m lost on gamma.
- **Limits:** 126 desk-days over a VaR limit, from 10 separate breaches. 4 were caused mainly by the market and the rest mainly by position size.
- **Example:** equity VaR doubled to $0.46m on 5 November 2026. The split shows a market effect of +$0.24m and almost no position change.

## Recommendations
- Set a stressed VaR or crash-loss limit for the equity desk, because VaR alone looks calm.
- Send position-led breaches to the desk and market-led ones to a limit review.
- Add cross effects between price and volatility to P&L explain, since the largest gaps come on days when both move sharply.

![Chart](outputs/chart.png)

## Limitations
- Positions and limits are invented. Only the market prices are real.
- Implied volatility is not available in FRED, so a smoothed realised volatility is used in its place. There is no volatility skew.
- Options are reset to the same maturity and relative strike each day, and interest rates are set to zero.

## Run
```bash
python trading-risk-metrics-monitor/analysis.py
```

To use the macro: open `outputs/risk_metrics.xlsx` in Excel, press Alt+F11, choose File > Import File, select `vba/RiskMonitor.bas`, then run `RunDailyMonitor`. Save as `.xlsm` to keep it.

The macro was tested in LibreOffice's VBA mode.
