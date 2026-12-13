"""P07 Liquidity & Asset-Liability Stress Lab (simulated data, seed 3).

Part A - Short-duration liquidity portfolio (GBP 2bn): WAM/WAL, maturity ladder, daily/weekly liquid assets,
         and a 25% redemption stress met by maturities first versus forced early sales.
Part B - Pension asset-liability matching: funding ratio, interest-rate and inflation hedge ratios, and
         funding-ratio sensitivity to rate and inflation shocks.
"""
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "outputs"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(3)

# ---------------- Part A ----------------
AUM = 2_000_000_000
LIMITS = {"WAM_days": 60, "WAL_days": 120, "weekly_liquid_pct": 30}   # typical short-term MMF style limits


def make_portfolio(max_days, cash_share, seed):
    r = np.random.default_rng(seed)
    n = 120
    types = r.choice(["T-bill", "Commercial paper", "Certificate of deposit", "Floating-rate note"], n, p=[0.35, 0.3, 0.2, 0.15])
    days_final = np.where(types == "Floating-rate note", r.integers(90, max_days + 1, n), r.integers(1, max_days + 1, n))
    days_reset = np.where(types == "Floating-rate note", np.minimum(days_final, 30), days_final)
    w = r.dirichlet(np.ones(n)) * (1 - cash_share)
    p = pd.DataFrame({"type": types, "weight": w, "days_to_final": days_final, "days_to_reset": days_reset})
    cash = pd.DataFrame({"type": ["Overnight cash"], "weight": [cash_share], "days_to_final": [1], "days_to_reset": [1]})
    p = pd.concat([cash, p], ignore_index=True)
    p["value_gbp"] = p.weight * AUM
    return p


def redemption_cost(port, outflow, horizon_days, spread_shock_bp=25, bid_ask_bp=3):
    """Meet outflow from cash and maturities within horizon; sell the shortest remaining paper for the rest."""
    available = port.loc[port.days_to_final <= horizon_days, "value_gbp"].sum()
    gap = max(outflow - available, 0)
    sell = port[port.days_to_final > horizon_days].sort_values("days_to_final")
    cost, remaining = 0.0, gap
    for r in sell.itertuples():
        if remaining <= 0:
            break
        amt = min(r.value_gbp, remaining)
        cost += amt * (bid_ask_bp + spread_shock_bp * r.days_to_final / 365) / 1e4
        remaining -= amt
    return available, gap, cost


rows, ladders = [], {}
for name, (max_days, cash_share, seed) in {"Current": (396, 0.10, 3), "Rebalanced": (120, 0.28, 4)}.items():
    port = make_portfolio(max_days, cash_share, seed)
    wam = float((port.weight * port.days_to_reset).sum())
    wal = float((port.weight * port.days_to_final).sum())
    buckets = pd.cut(port.days_to_final, [0, 1, 7, 30, 90, 180, 397], labels=["O/N", "2-7d", "8-30d", "31-90d", "91-180d", "181-397d"])
    lad = (port.groupby(buckets, observed=False).value_gbp.sum() / AUM * 100).round(1)
    ladders[name] = lad
    avail5, gap5, cost5 = redemption_cost(port, 0.25 * AUM, 5)
    rows.append({"portfolio": name, "WAM_days": round(wam, 1), "WAL_days": round(wal, 1),
                 "daily_liquid_pct": lad["O/N"], "weekly_liquid_pct": round(lad["O/N"] + lad["2-7d"], 1),
                 "redemption_25pct_5d_gap_gbp_m": round(gap5 / 1e6, 1),
                 "forced_sale_cost_gbp_k": round(cost5 / 1e3, 1)})
A = pd.DataFrame(rows)
A.to_csv(OUT / "liquidity_metrics_and_stress.csv", index=False)
pd.DataFrame(ladders).to_csv(OUT / "maturity_ladder_pct.csv")
stress, ladder_pct = A, pd.DataFrame(ladders)

# ---------------- Part B ----------------
L_PV, L_DUR, L_INF_SHARE = 1_000e6, 18.0, 0.60       # liabilities: PV, modified duration, share inflation-linked
ASSETS = {"LDI / gilts": (520e6, 32.0, 0.55), "Growth assets": (330e6, 0.0, 0.0), "Credit": (90e6, 6.0, 0.0)}
A_PV = sum(v[0] for v in ASSETS.values())
a_dv01 = sum(v[0] * v[1] for v in ASSETS.values()) / 1e4
l_dv01 = L_PV * L_DUR / 1e4
a_ie01 = sum(v[0] * v[1] * v[2] for v in ASSETS.values()) / 1e4
l_ie01 = L_PV * L_DUR * L_INF_SHARE / 1e4


def funding_ratio(dr_bp=0, dinf_bp=0, growth_ret=0.0):
    liab = L_PV - l_dv01 * dr_bp + l_ie01 * dinf_bp
    assets = A_PV - a_dv01 * dr_bp + a_ie01 * dinf_bp + ASSETS["Growth assets"][0] * growth_ret
    return assets / liab


scen = pd.DataFrame([
    ("Base", 0, 0, 0.0), ("Rates -100bp", -100, 0, 0.0), ("Rates +100bp", 100, 0, 0.0),
    ("Inflation +100bp", 0, 100, 0.0), ("Equity -25% and rates -50bp", -50, 0, -0.25),
], columns=["scenario", "rates_bp", "inflation_bp", "growth_return"])
scen["funding_ratio_pct"] = [round(funding_ratio(r, i, g) * 100, 1) for _, _, r, i, g in scen.itertuples()]
B = pd.Series({"assets_gbp_m": A_PV / 1e6, "liabilities_gbp_m": L_PV / 1e6, "funding_ratio_pct": round(A_PV / L_PV * 100, 1),
               "interest_hedge_ratio_pct": round(a_dv01 / l_dv01 * 100, 1), "inflation_hedge_ratio_pct": round(a_ie01 / l_ie01 * 100, 1),
               "asset_dv01_gbp_k": round(a_dv01 / 1e3, 1), "liability_dv01_gbp_k": round(l_dv01 / 1e3, 1)})
scen.to_csv(OUT / "pension_alm_scenarios.csv", index=False)
B.to_csv(OUT / "pension_alm_metrics.csv", header=["value"])

print(A.to_string(index=False)); print(ladder_pct); print(B); print(scen.to_string(index=False))
