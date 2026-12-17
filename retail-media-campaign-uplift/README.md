# In-Store Retail Media Campaign Uplift

**Question:** A brand paid £60,000 for a six-week campaign on in-store screens in 120 supermarkets. Did it lift the brand's sales, and was it worth it for the brand and for the retailer?

**Data:** Simulated weekly store-level sales for 420 stores over 26 weeks: the brand's sales, sales of other brands in the same category, and screen proof-of-play logs. The data has real-world gaps: missing EPOS uploads, duplicate uploads, and a store closed for a refit mid-campaign. The screens were put in larger, busier stores, so the test stores are not a random sample.

## Method
1. **Data-gap checks:**
   - remove duplicate uploads
   - count missing store-weeks
   - find runs of zero sales
   - exclude stores with less than 80% coverage in either the pre-period or the campaign, instead of patching them
2. **Matched controls:** each test store is matched to the non-campaign store in the same format with the closest pre-campaign sales level and trend. Stores with no close match (distance above a caliper) are excluded and reported.
3. **Difference-in-differences:** compares what test stores sold with what they would have sold based on their matched controls' change. A store-level bootstrap gives a 95% interval.
4. **Placebo test:** the same calculation on pre-campaign weeks, which should show about zero.
5. **Further checks:**
   - uplift split by screen compliance (share of scheduled plays that actually ran)
   - effect on other brands in the category
   - return on ad spend

## Results
**Data checks**
- 60 duplicate uploads removed and 218 missing store-weeks found.
- A refit store showed three weeks of zero sales.
- 4 stores excluded for low coverage; 6 of the largest test stores had no comparable control and were excluded.

**Uplift: naive readings vs a proper comparison**
- Naive readings overstate the effect a lot:
  - campaign weeks vs pre-campaign weeks show **+21.7%**, mostly the summer peak
  - test stores vs all other stores show **+108%**, because test stores were bigger to begin with
- Against matched controls the uplift is **+8.8%** (95% CI 7.6% to 10.0%), about £132k of extra brand sales. The placebo test gives −0.6%, so the method is not finding effects where there are none.

**By screen compliance**
- 16 of 113 test stores ran under 80% of scheduled plays. They gained only **+3.8%**, against **+9.7%** where screens played properly.

**Value for the brand and the retailer**
- **Brand:** £2.20 of sales per £1 of media. At a 30% margin that is £40k of gross profit, so the campaign lost about £20k.
- **Retailer:** other brands in the category fell 1.2% (−£74k), so the category gained only £58k net.

## Recommendations
- **Report results against matched controls**, never pre/post or test vs rest.
- **Make screen play rate a campaign KPI** and credit or re-run under-played stores.
- **Renegotiate on value:** at this price and margin the brand loses money, so it should pay less or target stores where uplift is highest.
- **Report category net uplift** alongside brand uplift, because part of the brand's gain is switching within the category.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated, so the results show the method, not real campaign results.
- Controls are matched with replacement, so the bootstrap interval is slightly too narrow.
- Carry-over after the campaign is not counted in the uplift.

## Run
```bash
python retail-media-campaign-uplift/analysis.py
```
