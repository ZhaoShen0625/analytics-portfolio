# Pupil Progress Multilevel Model

**Question:** Do primary-school pupils in poorer schools start behind, fall further behind, or both?

**Data:** Real maths scores for 1,721 pupils in 60 US primary schools, tested two to six times each (7,230 tests). The data comes from the Sustaining Effects Study and is public through the R package mlmRev.

## Method
1. Check for missing values, repeated tests, pupils in two schools and extreme scores.
2. Split the differences in scores into those between schools, between pupils and within pupils.
3. Fit a growth model where each school has its own starting point and pace, and each pupil has their own level.
4. Compare it with a simple regression, and with a separate growth line for each pupil.

## Results
- **Both.** For every 10 points more low-income pupils, scores start 0.07 lower (95% range 0.04 to 0.11) and grow 0.015 less each year (0.005 to 0.025).
- **The gap doubles.** Between schools at the 10th and 90th percentiles, it widens from about 0.6 to 1.3 years of normal progress over five years.
- **Most differences are within schools.** Only 13% of the overall variation is between schools.
- **A simple regression is too confident.** Its margin of error for the starting gap is 1.8 times too small, because it treats pupils in the same school as unrelated.
- **The check points the same way** but is weaker: 0.012 less progress a year (p = 0.07).

## Recommendations
- Start support early, because the gap grows each year.
- Choose pupils by their own progress, not only by school, since most of the variation is within schools.

![Chart](outputs/chart.png)

## Limitations
- This shows a link, not a cause. Other differences between schools may explain part of it.
- 32% of pupils were not tested in the final year, and those who left may differ from those who stayed.
- The data is from the US and is decades old, so the size of the gap does not transfer to UK schools today.

## Run
```bash
python pupil-progress-multilevel/analysis.py
```
