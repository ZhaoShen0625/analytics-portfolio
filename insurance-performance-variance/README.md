# Insurance Portfolio Performance Analytics

Simulated data (seed 17). Run: `python insurance-performance-variance/analysis.py`

The book is about 4,000–5,000 policies a year across four specialty lines (Marine, Property, Casualty, Cyber) for 2024 and 2025. Claim counts are Poisson and claim sizes are lognormal. Losses above £2m are split out as large losses, separately from attritional losses.

## Results
- **Loss ratio rose from 43.7% to 49.4% (+5.8 points).**
  - **Mix effect: +1.6 points.** Cyber premium doubled (its share went from 11% to 20%), and Cyber carried a high 2024 loss ratio.
  - **In-line performance: +4.2 points.**
    - **Casualty:** loss ratio 37% → 71%, of which 23 points are large losses; the attritional loss ratio is also up 11 points.
    - **Property:** attritional loss ratio up 8 points, as claim frequency rose from 7.6% to 9.1%.
- **Cyber** improved from 60% to 27%. This is because 2025 had no large losses, so it should not be read as a lasting improvement.
- **Concentration:** the top 10 of 400 accounts hold 4.9% of premium, so account concentration is low.

**Recommendation:** in Casualty, separate large-loss volatility from attritional deterioration before re-pricing. In Property, investigate the rise in claim frequency (exposure, terms or new business). Do not treat Cyber's 2025 result as a lasting improvement.

**Limitations.** Simulated data; losses are on an incurred basis with no development or IBNR, and rate change is not separated from exposure change.
