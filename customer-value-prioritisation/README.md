# Customer Value Prioritisation

**Question:** Which customers should a retention campaign target first?

**Data:** 3,196 real wholesale customers from the UCI *Online Retail* dataset. Behaviour in the first 250 days predicts whether each customer buys again in the following period.

## Method
- Recency, frequency and monetary-value (RFM) features, then a logistic-regression model of repeat purchase, evaluated on a 30% hold-out.
- **Value at risk** = probability of not returning × customer spend.
- Compared two targeting rules: rank by value at risk vs rank by churn probability alone.

## Results
- Hold-out **AUC 0.75**; base retention rate 62%.
- The top 20% of customers by value at risk hold **51%** of all value at risk.
- Targeting the top 20% by churn probability alone would cover only **11%**.

**Recommendation:** allocate retention budget by value at risk, not by churn risk alone; the same budget protects about four to five times more revenue.

![Value at risk by decile](outputs/chart.png)

## Run
```bash
python customer-value-prioritisation/analysis.py
```
