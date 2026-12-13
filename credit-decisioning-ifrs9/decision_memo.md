# Decision memo: approval cut-off for the consumer loan book

**To:** Credit Strategy · **Basis:** simulated application book, out-of-time test on Jul–Dec 2024 (5,958 applicants)

## Recommendation

Replace the bureau-score rule (score ≥ 600) with a PD cut-off of **21%** from the new scorecard, and recalibrate the scorecard before launch.

| | Current rule | Recommended (PD ≤ 21%) | Change |
|---|---|---|---|
| Approval rate | 81.6% | 75.1% | −6.5 pts |
| 12-month bad rate, approved loans | 11.9% | 9.0% | −2.9 pts |
| NPV per applicant | £8 | £185 | +£177 |
| Total NPV, test period | £0.04m | £1.10m | +£1.06m |

## Why

- **Better ranking.** At the same 81.6% approval rate, the PD scorecard alone cuts the bad rate from 11.9% to 10.7% and raises NPV per applicant to £138. The gain comes from replacing high-risk approvals with lower-risk declines that the score rule misranked.
- **Value, not just risk.** Each loan is valued with its own amount, term, APR, PD, LGD, funding and servicing costs. Some higher-PD loans are still worth booking because they are priced for the risk; the 21% cut-off is where the extra loans stop adding value.
- **Chosen without hindsight.** The cut-off was set on the Jan–Jun 2024 validation sample and then tested once on Jul–Dec 2024.

## Risks and conditions

- **Drift.** Out-of-time, the model under-predicts defaults (15.6% vs 17.7% observed), and the slightly tighter 18% cut-off did marginally better. Recalibrate before launch, then monitor the bad rate monthly against prediction.
- **Assumption sensitivity.** If LGD rises to 80% and funding cost to 8%, the value-maximising cut-off tightens to 9% PD (49% approval), and the current rule becomes loss-making (−£360 per applicant). The cut-off should be reviewed when funding costs change.
- **Volume.** Approval falls 6.5 points. Debt consolidation is the most affected segment (72% approval vs 81% for car loans).

## Next steps

1. Recalibrate the PD (e.g. intercept or Platt scaling) on the latest six months.
2. Run the 21% rule as a challenger on 10–20% of traffic against the current champion.
3. Track monthly: approval rate, early arrears, bad rate vs predicted, and NPV per applicant by segment.

*All figures come from simulated data and illustrate the method; they do not describe a real portfolio.*
