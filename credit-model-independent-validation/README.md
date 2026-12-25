# Independent Validation of a Credit PD Model

**Question:** Is this default model fit for use, and what do its weaknesses mean for capital?

**Data:** Real data: 4,454 consumer loans, 28% of them bad, from the public CreditScoring data set (downloaded on first run). The 'submitted' model is a simple logistic model built here so that it could be challenged.

## Method
1. **Re-perform** the submitted model and review its data and design.
2. **Data:** check coding, missing values and variables.
3. **Discrimination:** AUC with bootstrap 95% intervals on 35% of loans held out.
4. **Calibration:** predicted against observed default by grade (Jeffreys test) and by customer segment.
5. **Challenge:** a corrected logistic model and a gradient-boosting model.
6. **Sensitivity:** all incomes 15% lower.
7. **Capital:** Basel IRB formula for other retail loans, 45% LGD.

## Results
- **Finding 1 (high): job type was left out.** Part-time workers defaulted at 60%, but the submitted model predicted 36%. The corrected model predicts 58%.
- **Finding 2 (high): missing values were read as real numbers.** 77 loans carry the code 99,999,999 for income, assets or debt. This wipes out the normal effect of those variables for every other loan.
- **Discrimination:** AUC rises from 0.78 (0.76 to 0.80) to 0.84 (0.82 to 0.86). Gradient boosting adds almost nothing (0.85), so the model that is easier to explain is preferred.
- **Calibration:** no grade of the corrected model under-predicts default. Its calibration slope is 1.13.
- **Capital:** the requirement moves from 7.8% to 7.3% of exposure. A lower total does not make the first model prudent: it was wrong by segment in both directions.
- **Sensitivity:** 15% lower incomes raise average PD by 7%.

## Recommendations
- **Do not approve the submitted model.** Approve the corrected one with conditions.
- Fix missing-value coding at source and add a rule that stops code values reaching the model.
- Monitor default by job type every quarter, with a trigger for recalibration.

![Chart](outputs/chart.png)

## Limitations
- The data has no dates, so there is no out-of-time test. This is the main condition on approval.
- 28% of loans are bad, far above a normal loan book, so capital figures show direction and not a realistic level.
- The data is old and not from the UK. Employment type would need a fairness review before use in lending.

## Run
```bash
python credit-model-independent-validation/analysis.py
```
