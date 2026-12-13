"""GB Power Market Dispatch & Revenue Scenarios (simulated hourly year, seed 29).

Simplified merit-order model: hourly demand, wind and solar output and must-run nuclear set the residual
demand, which is met by gas (CCGT then OCGT) at short-run marginal cost (fuel / efficiency + carbon).
Outputs baseload price, price duration curve, wind capture price and capture rate, and zero-price hours
under four scenarios.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "outputs"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(29)
H = 8760
t = np.arange(H)
doy, hod = t // 24, t % 24

demand = (30 + 6 * np.cos(2 * np.pi * (doy - 15) / 365)                     # winter peak, GW
          + 5 * np.exp(-((hod - 18) ** 2) / 8) + 3 * np.exp(-((hod - 9) ** 2) / 6) - 4 * (hod < 6)
          + rng.normal(0, 1.2, H))
wind_cf = np.clip(0.36 + 0.12 * np.cos(2 * np.pi * (doy - 15) / 365) + np.cumsum(rng.normal(0, 0.035, H)) % 0.6 - 0.3, 0.02, 0.95)
solar_cf = np.clip(np.sin(np.pi * (hod - 5) / 14) * (0.35 + 0.25 * np.sin(2 * np.pi * (doy - 80) / 365)), 0, None) * (hod >= 5) * (hod <= 19)
NUCLEAR_GW = 4.5
CCGT_GW, CCGT_EFF, OCGT_EFF = 28.0, 0.52, 0.36
EMIS = 0.184                                                                  # tCO2 per MWh of gas burned
VOLL = 1000.0                                                                 # scarcity price, GBP/MWh

SCENARIOS = {
    "Base": dict(gas=30.0, carbon=50.0, wind_gw=32.0, solar_gw=18.0),
    "High gas (+50%)": dict(gas=45.0, carbon=50.0, wind_gw=32.0, solar_gw=18.0),
    "High carbon (GBP 90/t)": dict(gas=30.0, carbon=90.0, wind_gw=32.0, solar_gw=18.0),
    "More wind (+10 GW)": dict(gas=30.0, carbon=50.0, wind_gw=42.0, solar_gw=18.0),
}


def run(gas, carbon, wind_gw, solar_gw):
    wind, solar = wind_cf * wind_gw, solar_cf * solar_gw
    residual = demand - wind - solar - NUCLEAR_GW
    ccgt_cost = (gas + carbon * EMIS) / CCGT_EFF
    ocgt_cost = (gas + carbon * EMIS) / OCGT_EFF
    price = np.where(residual <= 0, 0.0,
             np.where(residual <= CCGT_GW * 0.6, ccgt_cost * 0.95,                # efficient CCGTs at the margin
             np.where(residual <= CCGT_GW, ccgt_cost * 1.08,                       # older CCGTs
             np.where(residual <= CCGT_GW + 6, ocgt_cost, VOLL))))
    base = price.mean()
    capture = (price * wind).sum() / wind.sum()
    return price, {"baseload_price_gbp_mwh": base, "wind_capture_price": capture, "wind_capture_rate_pct": capture / base * 100,
                   "solar_capture_price": (price * solar).sum() / solar.sum(), "zero_price_hours": int((price == 0).sum()),
                   "scarcity_hours": int((price == VOLL).sum()), "ccgt_srmc": ccgt_cost,
                   "wind_revenue_gbp_per_mw_year": (price * wind_cf).sum()}


res, curves = {}, {}
for k, v in SCENARIOS.items():
    p, m = run(**v)
    res[k], curves[k] = m, np.sort(p)[::-1]
R = pd.DataFrame(res).T.round(1)
R.to_csv(OUT / "scenario_results.csv")
pd.DataFrame({"hour": t, "demand_gw": demand.round(2), "wind_cf": wind_cf.round(3), "solar_cf": solar_cf.round(3)}).to_csv(
    OUT / "hourly_inputs.csv", index=False)
fig, ax = plt.subplots(figsize=(9, 4))
for k, c in zip(curves, ["#222", "#c0392b", "#7d3c98", "#1e8449"]):
    ax.plot(np.arange(H) / H * 100, np.minimum(curves[k], 300), label=k, color=c, lw=1.2)
ax.set(xlabel="% of hours in the year", ylabel="GBP/MWh (capped at 300 for display)", title="Price duration curves (simulated GB year)")
ax.legend(frameon=False, fontsize=8); ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(OUT / "price_duration_curves.png", dpi=150)
print(R.to_string()); print("annual demand TWh", round(demand.sum() / 1000, 1), "wind CF", round(wind_cf.mean(), 3))
