# Public Spending Survey

**Question:** What do people want government to spend more on, and which differences between groups are real?

**Data:** Real answers from 2,348 US adults in the 2018 General Social Survey, on 12 areas of public spending.

## Method
1. Check for repeated respondents, missing answers and how many gave no opinion on each topic.
2. Report each result with its margin of error.
3. Compare age groups, men and women, and graduates with others: 36 comparisons.
4. Correct for making many comparisons, so that chance findings are not reported.
5. Check one finding again after allowing for age, sex and income.

## Results
- **Education comes first:** 77% say the country spends too little (75% to 79%). Health follows at 72%.
- **Space is last at 24%,** and more people (26%) say too much is spent on it.
- **Age divides people most on roads and bridges:** 41% of those under 35 want more spending, against 69% of those aged 55 and over.
- **Women are 15 points more likely than men** to say too little is spent on fighting crime.
- **28 of 36 differences are reliable,** and all 28 pass the stricter test.
- **The graduate gap on social security is not explained by age, sex or income.** It is 11 points before allowing for them and 13 points after.

## Recommendations
- Lead with education and health for a general audience.
- Report roads and transport by age and education, because the overall figure hides large gaps.

![Chart](outputs/chart.png)

## Limitations
- The file has no survey weights, so results describe the people who answered and may differ from official national figures.
- 42% did not give an income, so the check uses 1,290 people.
- Some topics were asked in two wordings, which the file combines.

## Run
```bash
python public-spending-survey/analysis.py
```
