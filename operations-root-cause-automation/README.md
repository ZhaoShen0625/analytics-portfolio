# Operations Root Cause and Automation

**Question:** Why are jobs finishing late, what should be fixed first, and can the daily follow-up be automated?

**Data:** 9,000 simulated jobs over 12 weeks on a fictional service platform: intake, quoting, supplier assignment and completion. Target: 72 hours.

## Method
1. Use SQL to time each stage of every job.
2. Compare late rates for each suspected cause, first simply and then like for like, holding the other causes constant.
3. Size each cause by the number of late jobs linked to it.
4. Build a small tool (`daily_exceptions.py`) that lists open jobs at risk, the reason and who should act.
5. Test the tool on the last two weeks, using only what was known 24 hours after each job was created.

## Results
- **20% of jobs finish late.**
- **Biggest cause: missing information at intake.** It adds 41 percentage points to the late rate and is linked to 47% of late jobs. 43% of phone jobs have details missing against 8% of web jobs.
- **West region is not the problem it appears to be.** Its late rate is 7 points higher, but only 1 point like for like. It takes more jobs by phone.
- **Other causes:** Friday afternoon hand-offs (16% of late jobs) and one slow supplier (8%).
- **Daily list:** it picked 13% of test jobs and caught 47% of those that finished late. 76% of listed jobs were late, against 21% overall.

## Recommendations
- Add a required-details checklist to phone intake first.
- Give Friday afternoon jobs a named owner before the weekend.
- Do not restructure the West team: the comparison does not support it.
- Run the daily list each morning and track the late rate for four weeks.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- Linked does not mean proven: the effect of the checklist should be confirmed with a trial.
- The daily list cannot see problems that start after the first 24 hours, which is why it misses about half of late jobs.

## Run
```bash
python operations-root-cause-automation/analysis.py
```

To run the daily list:
```bash
cd operations-root-cause-automation
python daily_exceptions.py outputs/jobs.csv --now 1700 --out exceptions.csv
```
