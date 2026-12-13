# Business Energy Quote Builder and Meter Data Checks

**Question:** When a business-energy supplier prices a tender, how much does it matter to price each site from its own half-hourly (HH) meter data rather than a flat "average business" rate, and can bad meter data and wrong broker volumes be caught before the quote goes out?

**Data:** a **case study**: one contract year of simulated HH consumption for 40 business sites (offices, retail, restaurants, cold storage, workshops; 17,520 half-hours each, 12.6 GWh in total), supplied through three meter agents, plus broker-supplied annual volumes (EACs). Tariff inputs (wholesale peak/off-peak, DUoS red/amber/green, policy and balancing costs, Climate Change Levy, margin, standing charge) are illustrative assumptions listed in `ASSUMPTIONS` at the top of `analysis.py`, not live prices.

## Method
1. **Meter-data checks** on each site's HH file: duplicate half-hours, spikes (more than 5x the same half-hour on the same weekday in nearby weeks), zero runs of 6 hours or more, and missing half-hours. Every exception is logged by site and meter agent; flagged values are re-estimated from like-for-like half-hours.
2. **Volume check:** broker EAC against the metered annual volume, flagging differences above 20%.
3. **Quote build:** a single unit rate (p/kWh) per site that recovers its actual cost stack (time-of-day wholesale cost with losses and a shape-risk premium, DUoS by time band, flat-rate costs and margin) plus a standing charge, compared with a flat rate built for an average business shape.
4. **Scoring:** the checks are scored against the faults injected into the data, and the quote from cleaned data against the quote from the true data.

## Results
- **The checks caught every injected fault:** 12,230 bad half-hours, recall 100% and precision 99.6%. After cleaning, every site's unit rate was within 0.01% of the rate on perfect data; quoting from the raw file (gaps read as zero) would have understated volume by up to 5.5%.
- **The root cause sits with one data provider:** Agent B supplies 20% of the sites but **54% of the bad half-hours**, so fixing its feed at source removes over half the exception work.
- **9 of 40 broker EACs were more than 20% wrong**, enough to mis-size the hedge for those sites by about 980 MWh (8% of the portfolio's volume).
- **One flat rate does not fit all sites:** the cost-reflective rate ranged from 16.4 to 18.1 p/kWh against a flat 17.4 p/kWh. The flat rate **under-priced 19 of 40 sites by more than 2%**: offices and workshops, with most of their load on weekday daytimes, would lose the supplier about **£35k a year**. It **over-priced cold storage by 6% (£37k)**, the sites a competitor pricing from HH data would win.
- A ±20% move in wholesale prices moves the portfolio's total cost by about ±10%, so the wholesale assumption needs refreshing on the day the quote is issued.

**Recommendation:** price every HH-metered tender from validated HH data, not a flat rate; block a quote when the broker EAC differs from metered volume by more than 20% until it is confirmed; and raise Agent B's data quality with the agent directly, with the exception log as evidence.

![A flat rate under-prices weekday daytime load](outputs/chart.png)

## Run
```bash
python business-energy-quote-builder/analysis.py
pytest -q tests/test_energy_quotes.py
```
Outputs: `outputs/summary.json` (metrics, exception counts by check and agent, results by site type, sensitivity), `outputs/evidence.csv` (one quote line per site), `outputs/chart.png`.

## Limitations
- Simulated consumption and illustrative tariffs: the structure is realistic, but the pence-per-kWh figures are not market prices.
- Single unit-rate product; no capacity charges, reactive power, or multi-rate (day/night) tariffs; no credit or cost-to-serve differences between customers.
