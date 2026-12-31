# Online Store Conversion

**Question:** Which visits to an online store end in a sale, and how large must a page test be to trust it?

**Data:** Real sessions from one online store (UCI Online Shoppers data): 12,330 visits, 12,205 after removing 125 repeats.

## Method
1. Measure the share of visits that end in a sale, with a margin of error, by month, visitor type and pages viewed.
2. Compare new and returning visitors within the same months, so that season is not mistaken for visitor type.
3. Check whether behaviour can predict a sale, training on earlier months and testing on November and December.
4. Work out how many visits a page test needs.

## Results
- **15.6% of visits end in a sale.** November reaches 25.5%; May, with the most visits, only 11.0%.
- **New visitors buy more often than returning ones:** 24.9% against 14.1%. Within the same months the gap is still 10.6 points.
- **Visits with five product pages or fewer rarely sell:** 4.6%, against 26.2% above 60 pages.
- **One field looks too good.** "Page value" lifts the model score from 0.68 to 0.83, but it is worked out partly from past sales, so it should not guide page design.
- **A test to find a 10% improvement needs 8,809 visits for each version;** a 20% improvement needs 2,283.

## Recommendations
- Test how to move early visitors to a second product page, starting with the home page and promotions.
- Run tests in ordinary months and keep both versions live over the same dates.
- Do not stop a test early because one version is ahead.

![Chart](outputs/chart.png)

## Limitations
- One store and one year, with January and April missing.
- Viewing more pages goes with buying but does not prove that it causes it.

## Run
```bash
python online-store-conversion/analysis.py
```
