# GB Power Market Dispatch and Revenue Scenarios

**Question:** What drives wholesale power prices in Great Britain, and how much does more wind reduce the revenue a wind farm can earn?

**Data:** A simulated hourly year (8,760 hours) with stylised GB demand of about 268 TWh and wind and solar profiles (fixed random seed, fully reproducible).

## Model
Residual demand = demand − wind − solar − 4.5 GW of nuclear. Residual demand is met in merit order by CCGT and then OCGT plant, priced at short-run marginal cost (gas price ÷ efficiency + carbon price × 0.184 t/MWh). The price is zero when renewables cover demand.

## Results
| Scenario | Baseload price (£/MWh) | Wind capture rate | Zero-price hours | Wind revenue per MW-year |
|---|---|---|---|---|
| Base (gas £30/MWh, carbon £50/t) | 71.7 | 97% | 322 | £224k |
| High gas (+50%) | 99.1 | 97% | 322 | £310k |
| High carbon (£90/t) | 85.1 | 97% | 322 | £266k |
| **More wind (+10 GW)** | **60.8** | **89%** | **1,538** | **£173k** |

- **Gas sets the price:** +50% gas lifts baseload prices by about £27/MWh.
- **Cannibalisation:** 10 GW more wind cuts the wind capture rate from 97% to 89%, nearly quintuples zero-price hours and reduces merchant revenue per MW by **23%**.

**Recommendation:** new wind projects should secure a CfD or corporate PPA rather than rely on merchant revenue, and test the business case against higher wind build-out as well as gas prices.

**Limitations:** stylised profiles; no interconnectors, storage, demand response, negative prices or bidding behaviour.

![Price duration curves](outputs/price_duration_curves.png)

## Run
```bash
python gb-power-market-model/analysis.py
```
