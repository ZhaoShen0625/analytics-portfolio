# Continuing Care Performance Report

**Question:** Are decisions made within 28 days, and where do cases wait?

**Data:** 5,266 simulated referrals in six areas over 12 months. There are no real patients or NHS records.

## Method
1. Apply five SQL data-quality rules and decide which records to remove, correct or query.
2. Measure performance on completed cases, and again counting open cases already past 28 days.
3. Compare time by stage for on-time and late cases.
4. Test what a shorter wait in one area would do.
5. Build an Excel report with 15,505 formulas: status by case, results by area and a target check.

## Results
- **79% of decisions are made within 28 days, just under the 80% target assumed here.** Three areas miss it.
- **Area E is the main cause:** 57% on time, 16% of cases but 31% of late ones.
- **The wait is for an assessor.** This stage explains 51% of the extra time in late cases, and takes 14 days in Area E against 7 elsewhere.
- **Fixing that one wait would be enough:** at the average of the other areas, the overall figure rises from 79% to 83%.
- **Data quality:** all 244 test errors were found. 114 records were removed, 38 corrected and 92 sent back as queries.
- **Action list:** 28 open cases are past 28 days and 34 more reach the limit within a week.

## Recommendations
- Agree extra assessor time for Area E before changing any other step.
- Send the weekly list of cases about to reach 28 days to each area lead.
- Block a decision date earlier than the referral date at data entry.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- The 80% target is an assumption and should be replaced with the current local standard.
- The Area E test assumes other stages stay the same.

## Run
```bash
python continuing-care-performance/analysis.py
```
