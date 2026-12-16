# Department Cost Budget, Variance Reporting and Q3 Reforecast

**Case study, simulated data.** A fictional company runs a 24-event international live-events calendar with eight cost departments (event operations, logistics and freight, TV production, broadcast technology, marketing, hospitality, licensing and corporate). Everything is computed in `analysis.py`, and the reporting pack is also built as a formula-driven Excel workbook (`outputs/budget_reforecast_model.xlsx`).

**Question.** At the end of September, costs are on budget overall. Is the business really on track, and where will the full year land?

## Answer
- **"On budget" is hiding a £6.9m underlying overspend.** Year-to-date costs are within £0.1m of the £132.0m budget only because two items offset each other: a cancelled April event saved £5.1m of variable cost, and a deferred Marketing campaign moved £1.8m into Q4. Underneath, there is £3.4m of price inflation (freight fuel surcharge +12%, hospitality +6%), £1.9m of FX (sterling weaker than the budget rate), and £1.9m of one-offs.
- **The full year lands at £172.9m, £3.7m (2.2%) over the £169.2m budget.** In the reforecast, the Marketing timing reverses in Q4, while price and FX pressure continue.
- **Logistics & Freight drives most of it (+£3.0m for the year).** Two departments are red (>5% variance): Logistics, which is a real overspend, and Marketing, which is only timing.
- **Actions:** renegotiate the freight fuel clause before the next season, and hedge Q4 USD costs at today's rate. The rest of 2026 FX exposure is worth £0.7m. Report variances by driver (volume, price, FX, timing, one-off), so that a cancelled event does not mask cost inflation.

![Variance bridge](outputs/chart.png)

## Method
| Step | What it does |
|---|---|
| Budget | Each department has fixed monthly cost plus cost per event, phased by the event calendar (0 events in Jan–Feb, peak of 3 a month in Q2–Q3). |
| Actuals | Jan–Sep actuals are built from a variance log: volume (cancelled event), price uplifts, FX on USD-denominated costs, one-offs (cancellation fees, camera upgrade brought forward), Marketing timing, and small unexplained noise. |
| Monthly report | YTD budget vs actual by department, variance %, a RAG flag (Red >5%, Amber >2%) and a driver bridge that reconciles exactly to the total variance. |
| Reforecast | Oct–Dec equals the budget, adjusted for the current calendar, continuing price uplifts, FX at the current rate, and the Marketing catch-up. Full-year outturn = YTD actual + reforecast. |

## Excel model
`outputs/budget_reforecast_model.xlsx` has five sheets (Inputs, Budget, Actuals, YTD report, Reforecast) and 239 live formulas, including RAG flags and conditional formatting. Blue cells are inputs: change the FX rate, an uplift or the event calendar, and the reforecast updates. Recalculated in LibreOffice, it matches the Python outturn (£172.9m) with no formula errors.

## Limitations
- Simulated data; revenue (and the income lost from the cancelled event) is out of scope, because this is a cost-centre view.
- FX is modelled as one USD exposure per department. A real pack would split currencies and use the hedge book.

Run: `python analysis.py` · Tests: `pytest tests/test_budget_reforecast.py`
