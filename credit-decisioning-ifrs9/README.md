# Credit Decisioning & Loan NPV

**Question:** for a consumer lender, which approval cut-off creates the most risk-adjusted value, and how does that answer change when loss and funding assumptions change?

All data are **simulated** (fixed random seed 42). No real lender or customer data is used.

## How to run (about 10 seconds)

```bash
pip install -r requirements.txt
cd credit-decisioning-ifrs9
python src/generate_data.py      # writes data/applications.csv and data/performance.csv
python src/run_analysis.py       # writes everything in outputs/
```

Or open `credit_decisioning.ipynb` and run all cells.

## Method

1. **Data.** 24,000 simulated applications from Jan 2023 to Dec 2024, with performance observed to Dec 2025, so every loan has a complete 12-month default label. Inputs known at application (bureau score, income, debts, employment, homeowner, purpose, amount, term, APR from a risk-based pricing grid) are kept apart from post-origination fields (default month, arrears at month 6), which the model never sees.
2. **Time split.** Development = 2023 applications; validation = Jan–Jun 2024; out-of-time test = Jul–Dec 2024.
3. **PD scorecard.** Logistic regression on standardised inputs, trained on the development sample only.
4. **Loan NPV.** Amortising schedule; monthly default hazard implied by the 12-month PD; recovery of (1 − LGD) × balance six months after default; acquisition and servicing costs; discounted at the cost of funds.
5. **Decision rules.** Baseline = current rule (approve if bureau score ≥ 600). Three PD cut-offs chosen **on validation only**: A matches the baseline's approval volume, B maximises NPV, C is 10 percentage points more conservative than the baseline. All are then reported once on the out-of-time sample.
6. **Scenarios.** Base (LGD 65%, funding 6%), lower risk (55%, 5%), higher risk (80%, 8%).

## Results (out-of-time, base assumptions, 5,958 applicants)

| Rule | Approval rate | 12m bad rate (approved) | NPV per applicant |
|---|---|---|---|
| Baseline: score ≥ 600 | 81.6% | 11.9% | £8 |
| A: PD ≤ 26.6% (same volume) | 81.6% | 10.7% | £138 |
| **B: PD ≤ 21.0% (max NPV on validation)** | **75.1%** | **9.0%** | **£185** |
| C: PD ≤ 18.2% (conservative) | 70.4% | 8.2% | £197 |

Scorecard discrimination out-of-time: AUC 0.81, KS 0.47.

**Findings**
- At the same approval volume, ranking by PD instead of bureau score alone lowers the bad rate by 1.2 points and lifts NPV per applicant from £8 to £138.
- The value-maximising cut-off chosen on validation (PD ≤ 21%) is recommended. Out-of-time, the slightly tighter rule C did a little better, because default rates rose in H2 2024.
- The model under-predicts out-of-time (mean PD 15.6% vs observed 17.7%), so it should be recalibrated before use.
- Under the higher-risk scenario the value-maximising cut-off tightens to PD ≤ 9.2% (49% approval).

## Checks

- `outputs/hand_check_one_loan.csv`: one loan worked through by hand (instalment, interest, expected loss, recovery, NPV).
- `outputs/edge_checks.csv`: PD = 0 with funding cost = APR gives NPV = 0; PD = 1 with LGD = 1 gives NPV = −amount.
- Labels have 12 full months of observation; post-origination fields are excluded from the features.

## Limitations

- Simulated data, so the results show the method rather than a real portfolio.
- Only approved loans would have outcomes in real life (reject inference is not addressed).
- A constant monthly hazard is assumed over the term, and pricing is held fixed (no pricing or limit optimisation).

## Files

| Path | Content |
|---|---|
| `src/generate_data.py` | Simulated data with a fixed seed |
| `src/credit_npv.py` | Split, scorecard, NPV, evaluation functions |
| `src/run_analysis.py` | Runs everything and writes the outputs |
| `outputs/strategy_results.csv` | All rules × scenarios |
| `outputs/decision_chart.png` | Approval rate against NPV and bad rate |
| `outputs/model_performance.csv`, `calibration_out_of_time.csv` | AUC, KS, Brier, calibration by decile |
| `outputs/monitoring_by_month.csv`, `monitoring_by_purpose.csv` | Monitoring views |
| `decision_memo.md` | One-page decision memo |

## Extension: IFRS 9 expected credit loss
`python src/ifrs9_ecl.py` stages the booked out-of-time portfolio six months after origination (Stage 3 defaulted, Stage 2 30+ days past due, Stage 1 the rest), measures 12-month and lifetime ECL at each loan's effective rate, weights three macro scenarios and back-tests predicted against observed defaults. Result: £2.20m ECL on £30.8m (7.1% coverage); Stage 2 under-predicted (7.1% observed vs 4.4%), so a post-model overlay is recommended.
