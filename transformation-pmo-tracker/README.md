# Transformation Project Tracker

**Question:** What does the new process save, and will the project finish on time?

**Data:** A fictional client replacing a manual onboarding process: six process steps, 54 requirements, 11 linked tasks and six risks. All data is simulated.

## Method
1. Map each step with time, waiting and rework, now and after the change.
2. Record requirements by priority, and check that each has a test and sign-off.
3. Link tasks, find the critical path and test the finish date with 20,000 simulations.
4. Produce a one-page status report from the same Excel file (162 formulas).

## Results
- **The new process saves 2,114 hours a year (62%)** and cuts waiting from 13 to 4 days a case. Collecting documents causes 44% of today's wait.
- **The plan looks safe but is not.** The latest estimate is day 93 against a deadline of day 95, yet the chance of finishing on time is only 15%.
- **The cause is supplier choice**, which every later task on the critical path waits for.
- **Recovery:** finishing supplier choice in 15 days and testing in 9 raises the chance to 87%.
- **Requirements:** 5 of 21 must-have requirements lack a test or sign-off.

## Recommendations
- Ask the sponsor for a supplier decision this week.
- Report the chance of finishing on time as well as the planned date.
- Close the five must-have gaps before system set-up starts.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- Task ranges are judgements (10% faster to 35% slower).
- Tasks are treated as independent, so real delays could cluster.

## Run
```bash
python transformation-pmo-tracker/analysis.py
```
