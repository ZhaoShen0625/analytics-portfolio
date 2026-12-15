# Mid-Market M&A Valuation: Fernhill Compliance Services

**Case study.** Fernhill is a fictional UK testing, inspection and compliance business (fire safety, electrical and lift inspections for commercial buildings). Peer and precedent multiples are anonymised and illustrative, not quoted market data. Everything else is computed in `analysis.py`, and the core model is also built as a formula-driven Excel workbook (`outputs/valuation_model.xlsx`).

**Question.** The founder is selling. As the sell-side adviser, what is the business worth, who is the most likely buyer, and what price range should we take to market?

## Answer
- **Adjusted EBITDA is £21.3m, not the £22.4m reported.** Rent goes back in as a cost (pre-IFRS 16 basis), one-offs are added back, a provision release and an under-market founder salary are taken out, and the July bolt-on is annualised.
- **Recommended enterprise value: £225m–£250m (10.6x–11.7x LTM adjusted EBITDA).** After £52.0m of net debt and debt-like items, equity value is £173m–£198m.
- **Strategic buyers can pay the most; sponsors can't.** A sponsor needing a 20% IRR at 5.0x leverage can pay at most 9.2x (£196m), and gets only 16.7% at the range midpoint. A listed strategic buyer stays EPS-accretive up to £273m without synergies (£313m with £3m of cost synergies). So the process should target strategics and use sponsors to set the floor.

![Football field](outputs/chart.png)

## Method
| Step | What it does | Result |
|---|---|---|
| Quality of earnings | Six adjustments from reported to adjusted EBITDA, each with a reason | £22.4m → £21.3m (17.2% margin) |
| Equity bridge | Debt, cash, deferred consideration, pension deficit, unpaid accruals, working capital vs a 12-month average peg | £52.0m |
| DCF | 5-year forecast, unlevered FCF, mid-year discounting; WACC from CAPM with peer beta relevered at 25% debt and a 2% size premium | WACC 10.7%; EV £203m (perpetuity, 2.5% growth) and £242m (9.5x exit); terminal value 69% of EV |
| Trading comps | 8 listed peers, interquartile range of EV / NTM EBITDA less a 10% private-company discount | £211m–£261m |
| Precedent transactions | 10 UK deals 2021–26, interquartile EV / LTM EBITDA (includes control premia) | £222m–£258m |
| LBO affordability | 5.0x leverage at 8.5%, cash sweep, 5-year hold, exit at the entry multiple; solve the price for an 18%–25% IRR | £164m–£218m |
| Accretion / dilution | Listed buyer at 16x P/E, 60% debt at 6.5%, 40% new shares | +4.0% EPS at the midpoint with synergies, +1.8% without |

**How the range was set:** it is the overlap of the trading comps and precedent ranges, capped at the high case of the standalone DCF and rounded to £5m. The perpetuity DCF (£203m, 9.5x) sits below the market range because it values Fernhill alone, with no control premium or synergies. That gap is what a strategic buyer would pay for.

## Excel model
`outputs/valuation_model.xlsx` has four sheets (Inputs, QoE and equity bridge, DCF with a WACC × growth sensitivity grid, comps and precedents) and 98 live formulas. Blue cells are inputs. Recalculated in LibreOffice, it gives the same EV as Python (£203.1m) with no formula errors.

## Limitations
- Market multiples are illustrative; a live deal would use Capital IQ or FactSet peers and Mergermarket precedents.
- The forecast is management-style and not stress-tested by segment; a buyer's due diligence would test contract renewal rates and inspector capacity.
- The LBO is simplified (one debt tranche, no minimum cash, exit at the entry multiple).

Run: `python analysis.py` · Tests: `pytest tests/test_ma_valuation.py`
