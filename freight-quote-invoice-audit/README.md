# Freight Quoting and Invoice Audit

**Question:** Are freight quotes priced within the margin policy, and are carrier invoices correct before they are paid?

**Data:** Simulated air, road and sea shipments: 900 bookings, 914 carrier invoices (£560k) and a rate card for five carriers.

## Method
1. Work out chargeable weight: the higher of actual weight and volume weight for the transport mode.
2. Price each booking from the rate card, handling fee and fuel surcharge, then compare the quote with the minimum margin for its mode.
3. Compare each invoice with the expected cost and classify differences: weight, rate, fuel surcharge or duplicate.
4. Hold invoices more than £5 and 1% over the expected cost.
5. Build the same checks in Excel (8,159 formulas) with editable policy cells. Totals match the Python results.

## Results
- **Margin policy:** 152 quotes (17%) were below policy, a shortfall of £17.6k. Quoting on actual rather than chargeable weight caused 71 of them and £14.1k of the shortfall.
- **Invoices:** 64 held, worth £14.6k of overbilling, including 14 duplicates.
- **Accuracy:** the check found 50 of 57 billing errors with no correct invoice held. The rest were below the tolerance.
- **Carrier D:** 18% of its invoices were held against 4% for the others. It sent 20% of invoices but 38% of the overbilling.

## Recommendations
- Make chargeable weight a required step in the quote template.
- Require approval for any discount below the minimum margin.
- Check invoices before payment and raise Carrier D's error rate at its next review.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- Volume weight factors and margins are illustrative and vary by carrier and contract.

## Run
```bash
python freight-quote-invoice-audit/analysis.py
```

The weekly procedure is in [SOP.md](SOP.md).
