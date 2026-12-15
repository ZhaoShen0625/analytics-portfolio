# B2B Partner Funnel and CRM Analytics

**Question:** For a B2B SaaS company selling through partners in the UK, Ireland and the Nordics, which partners and campaigns actually produce revenue, how clean is the CRM data behind those answers, and how far can the sales forecast be trusted?

**Data:** a **simulated** CRM export shaped like a Salesforce report (fixed seed): 30 partners (Gold, Silver, Registered; resellers, referral and technology partners), 12 campaigns with costs, and about 6,000 leads from January 2025 to November 2026 with source, country, stage reached, cycle time and first-year ARR. Typical CRM problems are built in: duplicate records, partner-sourced leads with no partner tagged, and won deals with no amount.

## Method
1. **CRM hygiene checks in SQL** (SQLite): duplicates, untagged partner leads, won deals without ARR, campaign leads without a campaign. Duplicates are removed before any analysis.
2. **Funnel conversion** from lead to SQL, opportunity and won, by source and by region (UKI vs Nordics).
3. **Partner scorecard in SQL** (CTE plus a `RANK()` window): leads, opportunities, wins, ARR, win rate, sales cycle and days since the last lead, with a tier review and a list of dormant partners.
4. **Campaign ROI:** cost per opportunity, customer acquisition cost and first-year ARR per £1 by channel.
5. **Forecast backtest:** for five past quarters, bookings forecast from reps' stage probabilities vs from historical stage conversion, against what actually closed.

## Results
- **Data quality first:** 90 duplicate records, 108 partner-sourced leads with no partner tagged and 17 won deals with no ARR. Untagged leads understate partner performance, so the fix is a required partner field on partner-sourced leads.
- **Partners are the best channel:** they bring 27% of leads but **58% of won ARR**; lead-to-win is 11.4% vs 5.2% for inbound and 1.8% for outbound.
- **Revenue is concentrated:** the top 20% of partners deliver 58% of partner ARR. A **Registered partner ranks second** (£205k, 52% win rate), ahead of every Gold partner but one and every Silver partner, so it is a candidate for upgrade.
- **Seven partners have gone quiet** (no lead in 150+ days, mostly UK and Ireland). They produced £237k of ARR before stopping, so they top the reactivation list.
- **Campaigns:** webinars returned £5.5 of first-year ARR per £1 and partner co-marketing £4.7, against £1.4 for paid social and £0.3 for events. Each channel has only 3–7 wins, so this is a direction to test, not a final answer.
- **Forecasts:** reps' stage probabilities over-forecast every quarter (average error 96%). Historical stage-conversion rates cut the error to 29%, so the forecast should start from conversion history and use rep judgement only to adjust it.

![Partner ARR concentration and campaign return](outputs/chart.png)

## Run
```bash
python b2b-partner-funnel-analytics/analysis.py
pytest -q tests/test_b2b_funnel.py
```
Outputs: `outputs/summary.json` (all tables, SQL checks, forecast backtest), `outputs/evidence.csv` (partner scorecard), `outputs/chart.png`.

## Limitations
- Simulated data: patterns depend on the assumptions in `analysis.py`; the SQL and the analysis steps run unchanged on a real CRM export.
- First-year ARR only (no expansion or churn); campaign attribution is single-touch.
