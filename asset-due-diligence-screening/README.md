# Asset Due Diligence Screening

**Question:** Which fund assets need enhanced checks, and who really owns them?

**Data:** 420 simulated alternative assets and 852 owners, screened against an invented sanctions and political-exposure list. All names are made up.

## Method
1. Follow each ownership chain and add up every person's share.
2. Screen owners of 25% or more with close-name matching, then confirm or clear by year of birth.
3. Rate risk from country, business type, missing documents and list matches.
4. Compare with a simple exact-name search.
5. Record a reason and a next step for each asset.

## Results
- **All 26 true matches were found, with 1 false alert.** An exact-name search finds only 13 and raises 32 false alerts.
- **10 matches appear only when shares are combined.** Each person holds under 25% through any one company, but 33% in total.
- **Rating:** 14 assets stop for escalation, 46 are high risk, 124 medium and 236 low.
- **Files:** 74% are complete. Ownership charts are missing most often (46).

## Recommendations
- Always calculate ownership across all chains, not one at a time.
- Require year of birth with every name, because it clears most false alerts.
- Chase documents for the 57 medium and higher risk assets first.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- Real screening uses official lists, several identifiers and trained reviewers. It must not rely on one score.
- Control without ownership, such as board rights, is not covered.

## Run
```bash
python asset-due-diligence-screening/analysis.py
```
