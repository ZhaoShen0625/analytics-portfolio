# Music Publishing Catalogue Valuation and Deal Structure

**Case study, simulated royalty data.** A fictional songwriter catalogue of 160 works is for sale. Its royalty statements are simulated month by month for three years across streaming, performance, sync, and physical and download income. Everything is computed in `analysis.py`, and a screening DCF is also built as a formula-driven Excel workbook (`outputs/catalogue_model.xlsx`).

**Question.** The seller asks 16x trailing-twelve-month net publisher's share (LTM NPS), about £59m. What is the catalogue worth, and how should we bid?

## Answer
- **Clean the statements first.** 23,847 royalty lines contain 351 duplicates and 456 lines not matched to any work (£0.21m). Both are removed before valuing, and the unmatched income goes on a claims list.
- **The reported LTM NPS (£3.70m) overstates the run rate by 11%.** One older hit went viral on short-form video in the last six months and added £0.47m of streaming income. Normalising that spike, and averaging lumpy sync income over three years, gives a run rate of £3.32m.
- **Decay depends on age.** Fitted on three years of streaming income, works aged 0–2 years decline 20% a year, works aged 3–5 years 9%, 6–10 years 6%, and 11+ years 3%. Works move into slower bands as they age.
- **Value: £35.7m (9.7x reported LTM, 10.7x run rate)** at an 8.5% discount rate. At the £59.1m ask, the buyer earns only 5.0%. The top 10 works hold 30% of value.
- **Recommendation:** offer £32.9m upfront (the downside-weighted value), plus an earn-out of up to £2.8m, paid only if the viral work's streaming stays above its pre-spike level for 12 months. The seller is paid for the spike only if it lasts.
- **Signing check.** A £400k advance to a new writer recoups in 66 months in the base case. Probability-weighted, 89% is recouped within eight years, so the advance needs a longer term or a lower amount.

![Value by case](outputs/chart.png)

## Method
| Step | What it does |
|---|---|
| Statement checks | Remove duplicate lines, flag income not matched to a work, and split income by source. |
| Decay curves | Fit a log-linear regression of each work's monthly streaming income on time within four age bands, net of 3% streaming-market growth. |
| Run-rate | Last 12 months by work and source, with the viral spike replaced by its pre-spike level and sync income replaced by its three-year average. |
| Projection | Ten years work by work: each work's streaming income decays at its age band's rate (the band changes as it ages) and grows with the market. Performance and sync decay at the same rate; physical and download decline 18% a year. Terminal value with 0% growth. |
| Valuation | Mid-year DCF; IRR at the ask; sensitivities to decay (±25%), market growth (0% / 5%) and discount rate (7.5% / 9.5%). |

## Excel model
The workbook is a screening version of the DCF: run-rate NPS and fitted decay by age band, with a ten-year projection, terminal value, implied multiple and premium of the ask over value (80 live formulas). It gives £36.9m, within 3% of the full work-level model. The gap comes from works ageing into slower-decay bands, which the band-level sheet does not capture. Recalculated in LibreOffice with no formula errors.

## Limitations
- Simulated statements; real diligence would also check rights (term, territory, reversion dates), writer splits and collection-society data.
- One discount rate for every income source; sync is riskier than performance income.

Run: `python analysis.py` · Tests: `pytest tests/test_music_catalogue.py`
