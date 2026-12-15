# Risk Alert Triage

**Question:** A global security team receives thousands of incident reports a week from wires, local media, social media and government feeds. How do you turn them into a short list of alerts that matter to each client site and traveller, without missing anything serious?

**Data:** **simulated** incident reports (fixed seed) around the real coordinates of 20 cities, from Lagos and Karachi to London and Shanghai: 767 underlying incidents in one week, reported 1,947 times with slightly different locations, times and severity ratings. The client has 25 sites (offices and data centres) and 40 travellers, all fictional.

## Method
1. **Deduplicate** reports into incidents: a report joins an open cluster of the same category within 3 km and 4 hours (haversine distance); clusters are scored against the true incidents with pairwise precision and recall.
2. **Geospatial exposure:** distance from each incident to every site and traveller, with proximity bands (≤2 km, ≤10 km, ≤50 km).
3. **Risk score** = reported severity × proximity weight × asset criticality (traveller > data centre > office), discounted 20% when only one source type reports it.
4. **Escalation tiers:** Flash (call within 15 minutes), Alert (message within an hour), Daily brief, Log only.
5. **Daily brief:** an automatically written summary for one day with the action for each item ([example](daily_brief_example.md)).

## Results
- **Deduplication** grouped 1,947 reports into 826 incidents (767 true) with **93% pairwise precision and 91% recall**.
- **85% fewer alerts:** alerting on every raw report of severity 3+ within 50 km of an asset would send 952 alerts in the week; triage sends **139** (3 flash, 136 alert).
- **Nothing serious missed:** all 24 incidents of true severity 4–5 within 2 km of a client asset were escalated as flash or alert.
- The example brief for 11 December lists 42 incidents near client assets, led by a flash alert for civil unrest 1.3 km from a traveller in Karachi.

![Alert volume and incidents by distance](outputs/chart.png)

## Run
```bash
python risk-alert-triage/analysis.py
pytest -q tests/test_risk_alerts.py
```
Outputs: `daily_brief_example.md`, `outputs/summary.json` (metrics and escalation rules), `outputs/evidence.csv` (one row per incident with nearest asset, distance, score and tier), `outputs/chart.png`.

## Limitations
- Simulated reports; real feeds need language handling (the same event reported in English, Chinese or Arabic) and source reliability scores.
- Distance is straight-line, not travel time; travellers' locations are fixed for the week.
