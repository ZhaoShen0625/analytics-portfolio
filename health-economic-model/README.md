# Health Economic Model

**Question:** Is a new medicine good value for the NHS, and at what price would it be?

**Data:** Illustrative inputs for a hypothetical medicine and disease, listed with ranges in the workbook. The value-for-money range is NICE's standard £25,000 to £35,000 per QALY, in force since April 2026. A QALY is one year of life in full health.

## Method
1. Follow patients month by month for 20 years through three states: before progression, after progression, and dead.
2. Add up costs and QALYs, discounted at 3.5% a year, with a half-cycle correction.
3. Change one input at a time to see which matter most.
4. Run 5,000 simulations with all inputs uncertain together.
5. Find the highest price that meets the range.
6. Build the model twice, in Python and in Excel with live formulas. Both give the same answer.

## Results
- **At £720 a month the medicine is not good value.** It adds 0.48 QALYs for £26,000, or about £54,400 per QALY.
- **Price is the main lever.** It needs to fall to £455 a month (37% lower) to reach £35,000 per QALY, or £318 (56% lower) to reach £25,000.
- **The size of the benefit is the main doubt.** Across its range, the cost per QALY runs from about £41,000 to £99,000.
- **How long the benefit lasts comes second:** £66,000 if it ends after three years, £48,000 if it lasts ten.
- **At the lower price the answer is stable:** 90% of simulations are good value at £35,000 per QALY.

## Recommendations
- Do not recommend at the current price. Ask for a discount of at least 37%.
- Collect longer follow-up on how long the benefit lasts before spending more on other inputs.

![Chart](outputs/chart.png)

## Limitations
- The inputs are not from a real trial. A real model would take them from published studies and expert advice.
- Chances of moving between states stay constant over time, and side effects are left out.
- Real appraisals also check other ways to model survival, and rules for severe diseases.

## Run
```bash
python health-economic-model/analysis.py
```
