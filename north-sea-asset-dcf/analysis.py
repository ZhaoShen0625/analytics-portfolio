"""P04 North Sea Energy Asset Valuation (simulated asset, simplified UK fiscal terms).

Annual post-tax DCF for a hypothetical oil field tie-back: production profile, Brent price, opex, capex and
decommissioning; simplified ring-fence tax (30% CT + 10% SC) plus a 38% Energy Profits Levy to 2029.
Outputs NPV10, IRR, breakeven Brent price, a sensitivity table and the maximum acquisition price at a
12% hurdle rate.
"""
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "outputs"
OUT.mkdir(exist_ok=True)
YEARS = np.arange(2027, 2041)
BASE = dict(brent=70.0, prod_scale=1.0, capex_scale=1.0, decom_scale=1.0, opex_per_boe=18.0)
PROFILE_KBOED = np.array([0, 9, 16, 16, 14.5, 12.5, 10.8, 9.2, 7.8, 6.6, 5.6, 4.8, 4.0, 0])   # production, kboe/d
CAPEX_M = np.array([300, 220, 40, 20, 20, 15, 15, 10, 10, 5, 5, 0, 0, 0])               # USD m
DECOM_M = 280                                                                           # USD m, in final year
FIXED_OPEX_M = 35


def cashflows(brent, prod_scale, capex_scale, decom_scale, opex_per_boe):
    prod_mmboe = PROFILE_KBOED * prod_scale * 365 / 1000
    revenue = prod_mmboe * brent * 0.97                          # small discount to Brent
    opex = prod_mmboe * opex_per_boe + np.where(prod_mmboe > 0, FIXED_OPEX_M, 0)
    capex = CAPEX_M * capex_scale
    decom = np.zeros(len(YEARS)); decom[-1] = DECOM_M * decom_scale
    pretax = revenue - opex - capex - decom
    # Ring-fence CT + SC (40%) with full capex expensing and loss carry-forward; EPL 38% on profits to 2029
    tax_rt, loss = np.zeros(len(YEARS)), 0.0
    for i, p in enumerate(pretax):
        base = p + loss
        if base > 0:
            tax_rt[i], loss = 0.40 * base, 0.0
        else:
            tax_rt[i], loss = 0.0, base
    tax_rt[-1] = -0.40 * decom[-1] if decom[-1] > 0 else tax_rt[-1]   # decommissioning relief (loss carried back)
    epl = np.where((YEARS <= 2029) & (revenue - opex > 0), 0.38 * np.maximum(revenue - opex - capex, 0), 0)
    post = pretax - tax_rt - epl
    return pd.DataFrame({"year": YEARS, "production_mmboe": prod_mmboe, "revenue_m": revenue, "opex_m": opex,
                         "capex_m": capex, "decom_m": decom, "tax_rf_m": tax_rt, "epl_m": epl, "post_tax_cf_m": post})


def npv(cf, r):
    return float(np.sum(cf / (1 + r) ** (np.arange(len(cf)) + 0.5)))   # mid-year discounting from 1 Jan 2027


def irr(cf):
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if npv(cf, mid) > 0 else (lo, mid)
    return mid


base = cashflows(**BASE)
base.round(1).to_csv(OUT / "base_case_cashflows.csv", index=False)
cf = base.post_tax_cf_m.to_numpy()
lo, hi = 20.0, 150.0
for _ in range(100):
    mid = (lo + hi) / 2
    lo, hi = (mid, hi) if npv(cashflows(**{**BASE, "brent": mid}).post_tax_cf_m.to_numpy(), 0.10) < 0 else (lo, mid)
breakeven = mid

sens = []
for label, change in [("Brent -$10", {"brent": 60}), ("Brent +$10", {"brent": 80}), ("Production -15%", {"prod_scale": 0.85}),
                      ("Production +15%", {"prod_scale": 1.15}), ("Capex +20%", {"capex_scale": 1.2}),
                      ("Decommissioning +30%", {"decom_scale": 1.3}), ("Opex +$4/boe", {"opex_per_boe": 22})]:
    v = npv(cashflows(**{**BASE, **change}).post_tax_cf_m.to_numpy(), 0.10)
    sens.append({"case": label, "npv10_usd_m": round(v, 0), "change_vs_base_usd_m": round(v - npv(cf, 0.10), 0)})
S = pd.DataFrame(sens).sort_values("change_vs_base_usd_m")
S.to_csv(OUT / "sensitivities.csv", index=False)
downside = npv(cashflows(**{**BASE, "brent": 60, "prod_scale": 0.85}).post_tax_cf_m.to_numpy(), 0.12)
head = pd.Series({
    "reserves_mmboe": round(base.production_mmboe.sum(), 1),
    "npv10_usd_m": round(npv(cf, 0.10), 0),
    "post_tax_irr_pct": round(irr(cf) * 100, 1),
    "breakeven_brent_npv10_usd": round(breakeven, 1),
    "max_bid_at_12pct_hurdle_usd_m": round(npv(cf, 0.12), 0),
    "walk_away_price_downside_usd_m": round(downside, 0),
    "npv_per_boe_usd": round(npv(cf, 0.10) / base.production_mmboe.sum(), 2),
})
head.to_csv(OUT / "valuation_summary.csv", header=["value"])
print(base.round(1).to_string(index=False)); print(S.to_string(index=False)); print(head)
