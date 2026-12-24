# Regeneration Scheme: Economic Impact

**Question:** How many of a scheme's jobs are truly additional?

**Data:** A fictional mixed-use scheme in London: offices, workshops, shops, a hotel and 520 homes. All assumptions are illustrative.

## Method
1. Turn floorspace into gross jobs using job densities and occupancy.
2. Subtract displaced jobs and existing jobs lost, then add supply-chain and spending effects.
3. Estimate jobs taken by borough residents after leakage.
4. Discount added value over 10 years at 3.5%, the Green Book rate.
5. Run 20,000 simulations to show a range, and build the calculation in Excel.

## Results
- **2,054 gross jobs become 1,207 additional jobs (59%).** The 80% range is 898 to 1,397.
- **About 941 would go to borough residents.**
- **Added value:** £105m a year, or £788m over 10 years in present value (80% range £601m to £905m).
- **Displacement matters most.** It moves the result by up to 430 jobs, more than any other assumption.
- **Offices drive the result:** 77% of additional direct jobs.
- **Construction** supports 1,211 job-years, kept separate because they are temporary.

## Recommendations
- Report additional jobs and a range, not the gross number alone.
- Put research effort into displacement, for example vacancy and rents in nearby offices.
- Consider a local employment agreement: leakage decides how much benefit stays in the borough.

![Chart](outputs/chart.png)

## Limitations
- Job densities, displacement and multipliers are illustrative and must be replaced with published guidance and local data (for example ONS and NOMIS) for real use.
- The homes' effect is limited to resident spending and is shown separately in the outputs.

## Run
```bash
python regeneration-economic-impact/analysis.py
```
