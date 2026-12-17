# Rail Bookings Metrics Layer and GTV Dashboard

**Question:** Ticket value grew 31.4% this year. How much of that is real growth, how much is fare mix and exchange rates, and which customers keep coming back?

**Data:** Simulated bookings for a fictional rail and coach booking platform: 442,061 raw booking rows over 24 months, five markets (UK, France, Italy, Spain, Germany), GBP and EUR. The raw feed has the problems real feeds have: resent rows, test accounts, missing fields, inconsistent codes and refunds mixed in with bookings.

## Method
1. **dbt-style SQL models** (`models/`), built in dependency order on SQLite by `analysis.py`:
   - `staging/`: removes duplicates and test accounts, cleans codes, separates refunds, and fills a missing market only where the currency allows it; the rest go to a quarantine table for review rather than being guessed
   - `intermediate/`: converts each booking to GBP at its month's FX rate
   - `marts/`: `fct_bookings`, `dim_customers` (segments), `mart_market_month`, `mart_cohort_retention`
2. **Data tests** in `models/schema.yml` (unique, not null, accepted values, relationships, positive values, and a check that currency matches market) run on every build.
3. **Metric definitions** in `metrics.yml`, so GTV, net GTV, active customers, retention and constant-currency growth each have one meaning.
4. **Analyses on the marts:**
   - a year-on-year GTV bridge per market, split into volume, fare-type mix, price and FX (the parts add up exactly)
   - cohort retention by acquisition channel
   - customer segments
   - a robust z-score check for unusual market-months
5. **Dashboard:** `outputs/dashboard.html` (Chart.js; open it in a browser) and `outputs/chart.png`.

## Results
**Data checks**
- Fixed upstream before any metric was calculated:
  - 4,377 resent duplicate rows
  - 1,860 test-account bookings
  - 2,652 bookings with no market
  - 4,519 non-standard currency codes
  - 41 bookings whose market could not be inferred safely (held for review)
  - 19,609 refund rows mixed into the bookings feed
- All 16 data tests pass on the clean models (435,798 bookings).

**GTV bridge**
- GTV grew from £3.98m to £5.23m (+31.4%). Of the £1.25m increase:
  - volume (more bookings): £891k (71%)
  - fare-type mix: £153k (12%)
  - fare changes: £129k (10%)
  - FX: £78k (6%)

**By market**
- **EU markets:** 11% of growth came from a stronger euro. Constant-currency growth is 31.5%, against 35.4% reported.
- **Italy and Spain:** GTV rose 42% and 41%, but bookings rose only 22%. A shift to high-speed fares added £149k, about a third of their growth.
- **UK:** July 2026 was the only market-month flagged as unusual. Bookings were down 6.9% year on year, against a typical +25% (z = −5.6), which matches industrial action.

**Customers**
- **Retention by channel:** customers from app stores keep booking more than those from paid search:
  - 23.1% vs 15.4% book in month 3
  - 17.5% vs 11.0% book in month 12
- **Frequent travellers:** 11% of customers produce 59% of first-year net ticket value, about 30 times a one-off customer.

## Recommendations
- **Reporting:** show constant-currency growth next to reported growth for EU markets.
- **Italy and Spain:** track fare-type mix separately, because growth that depends on high-speed supply can reverse.
- **Acquisition:** compare cost per acquisition with retained value by channel before adding paid-search spend.
- **Retention:** put retention offers into the first three months, when most of the drop-off happens.

![Dashboard](outputs/chart.png)

## Limitations
- All data is simulated, so the results show the method, not real market facts.
- Segments use the first 12 months after sign-up, so only cohorts from Dec 2024 to Nov 2025 are segmented.
- The bridge allocates interactions in a fixed order (volume, then mix, then price, then FX).

## Run
```bash
python rail-bookings-metrics-layer/analysis.py
```
