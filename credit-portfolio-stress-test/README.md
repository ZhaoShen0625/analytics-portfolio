# Credit Portfolio Stress Test

**Question:** How risky is a credit-card portfolio today, and how much would expected loss rise if borrowers fell behind on payments?

**Data:** 30,000 real credit-card accounts from the UCI *Default of Credit Card Clients* dataset (Taiwan, amounts in NT$).

## Method
- Logistic-regression probability-of-default model on repayment history, utilisation and payment-ratio features, with a 70/30 stratified split.
- **Sex, age, marital status and education are deliberately excluded** from the model, as they would not be acceptable credit-decision factors.
- Validation: AUC, Gini, KS, Brier score, calibration slope, population stability index (PSI), and a gradient-boosting challenger model.
- Expected loss = PD × LGD × EAD, with EAD = drawn balance + 50% of the undrawn limit and LGD = 75%.
- Model-based stress tests: shocked accounts are **re-scored by the model**, rather than by applying an arbitrary PD multiplier.
  - Mild: 10% of accounts fall one month behind.
  - Severe: every account falls one month behind and balances rise 15%.

## Results
- Test **AUC 0.76** (Gini 0.51), calibration slope **1.01**, PSI **0.001**.
- The gradient-boosting challenger reached AUC 0.79, only 0.03 better, so the **transparent logistic model was kept**.
- Base expected loss: **13.7%** of exposure. Mild stress: **+9%**. Severe stress: **+85%**.
- Strongest drivers: number of recent delinquent months and maximum delinquency.

![Calibration](outputs/chart.png)

## Run
```bash
python data/download_data.py   # once, downloads the UCI dataset
python credit-portfolio-stress-test/analysis.py
```
