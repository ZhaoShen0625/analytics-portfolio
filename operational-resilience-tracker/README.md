# Operational Resilience Tracker

**Question:** Which critical activities would not recover in time after a disruption, what causes it, and are the fixes on track?

**Data:** Case study of a fictional media company: 16 activities, 21 systems and suppliers, one recovery exercise and 46 follow-up actions. All inputs are illustrative.

## Method
1. Set the longest tolerable downtime for each activity and list the systems and suppliers it depends on.
2. Compare tolerable downtime with planned recovery time and with the time achieved in the exercise. The slowest dependency sets the result.
3. Find which dependencies cause the gaps and test the effect of fixing them.
4. Track follow-up actions and escalate high-priority overdue items and anything more than 30 days late.
5. Build the tracker in Excel (233 formulas). Totals match the Python results.

## Results
- **On paper, no gaps; in the exercise, 4:** publish breaking news, website and app availability, subscriber sign-in, journalist travel safety.
- **Cause:** identity (log-in) recovery is the slowest link for three of the four, and telephony for the other.
- **Effect of fixes:** bringing identity and telephony back to plan closes all but 1 gap. Publishing breaking news also needs faster content-system recovery.
- **Actions:** 29 of 46 open, 7 overdue and 4 to escalate.

## Recommendations
- Fix identity recovery first, because it affects the most critical activities.
- Agree a manual publishing fallback until the content system recovers within an hour.
- Rely on tested recovery times rather than planned ones.
- Review overdue actions every month with their owners.

![Chart](outputs/chart.png)

## Limitations
- The company, times and actions are invented to show the method.
- Activities are assumed to recover only when all of their dependencies are back, with no manual workaround.

## Run
```bash
python operational-resilience-tracker/analysis.py
```
