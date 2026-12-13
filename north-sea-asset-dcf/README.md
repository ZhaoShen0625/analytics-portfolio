# North Sea Energy Asset Valuation

This values a hypothetical oil-field tie-back with simulated assumptions and **simplified** UK fiscal terms. Run: `python north-sea-asset-dcf/analysis.py`

**Model.** An annual post-tax DCF for 2027–2040, discounted mid-year:
- Production peaks at 16 kboe/d, for 42.6 mmboe of reserves in total.
- Brent at $70, realised at a 3% discount.
- Opex of $18/boe plus $35m a year fixed.
- Capex of $655m, mostly in 2027–28.
- Decommissioning of $280m in 2040, with 40% tax relief.
- Tax: ring-fence CT plus Supplementary Charge at 40%, with full capex expensing and losses carried forward, plus a 38% Energy Profits Levy to 2029.

## Results
| Metric | Value |
|---|---|
| NPV10, post-tax | **$151m** ($3.5/boe) |
| Post-tax IRR | **21.2%** |
| Breakeven Brent (NPV10 = 0) | **$59/bbl** |
| Maximum price at a 12% hurdle | **$117m** |
| Downside (Brent $60, production −15%) at 12% | −$91m |

**Sensitivities (change in NPV10):**

| Driver | Change in NPV10 |
|---|---|
| Brent ±$10 | ∓$135–138m |
| Production ±15% | ∓$104–106m |
| Capex +20% | −$75m |
| Opex +$4/boe | −$56m |
| Decommissioning +30% | −$14m |

**Recommendation:** bid up to about $117m, with part of the price paid as contingent consideration linked to Brent or first-year production. The downside case destroys value, so the seller should share price and reservoir risk. Decommissioning matters less than price and volume because it comes late and receives tax relief.

**Limitations.** Simulated asset; the fiscal regime is simplified (no investment allowance, no PRT, no carry-back limits); flat real prices; no gas or hedging.
