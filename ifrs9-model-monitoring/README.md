# IFRS 9 Model Monitoring

**Question:** Are the PD and LGD models behind the expected credit loss (ECL) still fit for use, and is the ECL calculated as documented?

**Data:** Simulated secured property loans: 24,000 loan observations over eight quarterly snapshots, buy-to-let and owner-occupied. Interest rates rise from quarter 5.

## Method
1. Reconcile the finance ledger to the model input file in SQL.
2. Monitor the PD model each quarter: population stability (PSI), ranking (Gini) and calibration (Jeffreys test), with red, amber and green limits.
3. Back-test LGD by region on defaulted loans.
4. Re-perform the ECL calculation independently and compare it loan by loan with the version under test, which contains one deliberate defect.
5. Recalibrate PD on quarters 5 to 7 and test it on quarter 8, which was not used.

## Results
- **Data:** 37 loans in the latest quarter did not reconcile (missing, duplicated or stale balance); 98.8% matched.
- **PD stability:** PSI reached 0.66 by quarter 8 and Gini fell from 46% to 41%.
- **PD calibration:** turned red in quarter 7. In quarter 8 predicted PD was 4.6% against 6.4% observed.
- **Cause:** buy-to-let. In quarters 6 to 8 its predicted PD was 4.3% against 6.8% observed; owner-occupied loans were in line (3.5% against 3.1%).
- **LGD:** London losses were under-predicted (7.3% against 14.2%), and over-predicted elsewhere (7.1% against 4.0%).
- **ECL re-performance:** found the defect. The LGD floor was skipped for Stage 2 loans, understating ECL by £199k on 79 loans.
- **ECL on the £554m book:** £1.90m as produced, £2.10m corrected, £2.24m after recalibration. Mean PD rises to 5.2%, still below the quarter 8 outcome.

## Recommendations
- Correct the Stage 2 LGD floor and add the re-performance check to each release.
- Recalibrate buy-to-let separately and hold an overlay until new data confirms the level.
- Use a deeper forced-sale discount for London.
- Block the ECL run until ledger breaks are cleared.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- Twelve-month outcomes are treated as known at each snapshot; in practice they arrive a year later.
- Staging uses arrears only, and collateral is assumed to sell after one year.

## Run
```bash
python ifrs9-model-monitoring/analysis.py
```
