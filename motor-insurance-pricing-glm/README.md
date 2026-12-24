# Motor Insurance Pricing (Frequency and Severity)

**Question:** Which risks does a simple tariff misprice, and should a partner's discount for new cars be accepted?

**Data:** Real public data: freMTPL2, 677,991 French motor third-party policies with 26,444 claims, from the CASdatasets R package (downloaded on first run). The partner proposal is hypothetical.

## Method
1. **Data checks:** claim counts against claim records, exposure, duplicate IDs. Exposure above one year capped at one.
2. **Claim frequency:** Poisson GLM with exposure as an offset.
3. **Claim severity:** gamma GLM, with single claims capped at EUR 50,000 so a few very large losses do not drive the rates.
4. **Validation:** 30% of policies held out. Actual against expected by risk decile, Gini and deviance.
5. **Rate-change test:** loss ratio of the segment before and after the proposed discount, with a bootstrap 95% interval.

## Results
- **One flat rate misprices badly.** On held-out policies its loss ratio runs from 30% in the lowest-risk decile to 177% in the highest. The model separates risks whose claim cost differs about six times (EUR 61 to EUR 356 a year).
- **The model is close on unseen data:** actual cost is 98% of expected, and actual claims 98%.
- **Young drivers are mostly a claims-history effect.** Drivers aged 18 to 21 claim 2.6 times as often as those aged 41 to 50. After allowing for their no-claims record (bonus-malus) the gap falls to 1.14 times. Charging fully for both would count the same risk twice.
- **New cars:** they claim 8% less often, and the tariff already reflects that.
- **So the extra 10% discount is not supported:** it would move the loss ratio from 65% to 72% against a 65% target (95% interval 62% to 85%).
- **Severity is hard to model:** only 5 of 24 factors are significant at 1%. 23% of all claim cost sits above the EUR 50,000 cap, in only 88 policies, so it needs a separate large-loss loading.

## Recommendations
- Decline the extra discount, or offer it as a small trial with a loss-ratio trigger.
- Set the large-loss loading separately from the risk factors.
- Monitor actual against expected by decile every quarter.

![Chart](outputs/chart.png)

## Limitations
- The data has no dates, so the test is a random split and not a later period.
- No premium is given. Premiums here are model cost divided by a 65% target loss ratio.
- French data: the bonus-malus scale differs from UK no-claims discount. In the UK, use of postcode and other factors would need checking against FCA pricing rules.

## Run
```bash
python motor-insurance-pricing-glm/analysis.py
```
