"""P06 Counterparty Credit Exposure & Limits (simulated, seed 9).

Three GBP interest-rate swaps with one counterparty are revalued on 2,000 Vasicek short-rate paths
(weekly grid, 10 years). Reports expected exposure (EE), 95% potential future exposure (PFE) and peak PFE
gross vs netted, and with a variation-margin CSA (threshold GBP 2m, 2-week margin period of risk).
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "outputs"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(9)
a, b, sigma, r0 = 0.10, 0.040, 0.010, 0.0425
PATHS, DT, YEARS = 2000, 1 / 52, 10
steps = int(YEARS / DT)
t_grid = np.arange(steps + 1) * DT

r = np.empty((PATHS, steps + 1)); r[:, 0] = r0
for i in range(steps):
    r[:, i + 1] = r[:, i] + a * (b - r[:, i]) * DT + sigma * np.sqrt(DT) * rng.standard_normal(PATHS)


def zcb(rt, tau):
    """Vasicek zero-coupon bond price P(t, t+tau) given short rate rt (vectorised over paths)."""
    B = (1 - np.exp(-a * tau)) / a
    A = np.exp((b - sigma ** 2 / (2 * a ** 2)) * (B - tau) - sigma ** 2 * B ** 2 / (4 * a))
    return A * np.exp(-B * rt)


# Fixed rates set at today's par so each swap starts near zero value
def par_rate(T):
    dfs = np.array([zcb(np.array([r0]), k)[0] for k in range(1, T + 1)])
    return (1 - dfs[-1]) / dfs.sum()


SWAPS = [  # (name, notional, maturity years, +1 = pay fixed / -1 = receive fixed)
    ("Pay fixed 5y", 100e6, 5, +1),
    ("Receive fixed 10y", 50e6, 10, -1),
    ("Pay fixed 3y", 75e6, 3, +1),
]


def swap_value(notional, T, side, K, t, rt, r_reset):
    """Value at time t. Floating leg = (1 + L*1y) * P(t, next) - P(t, T), with L fixed at the last annual reset."""
    pay_times = np.arange(1, T + 1)
    rem = pay_times[pay_times > t + 1e-9]
    if len(rem) == 0:
        return np.zeros_like(rt)
    dfs = np.stack([zcb(rt, x - t) for x in rem])
    L = 1 / zcb(r_reset, 1.0) - 1                       # 1y rate set at the last reset date
    float_leg = (1 + L) * dfs[0] - dfs[-1]
    fixed_leg = K * dfs.sum(axis=0)                      # annual fixed coupons, full-year accrual
    return side * notional * (float_leg - fixed_leg)


vals = {}
for name, N, T, side in SWAPS:
    K = par_rate(T)
    vals[name] = np.stack([swap_value(N, T, side, K, t, r[:, i], r[:, int(round(np.floor(t + 1e-9) / DT))])
                           for i, t in enumerate(t_grid)], axis=1)

gross_exp = sum(np.maximum(v, 0) for v in vals.values())
net_val = sum(vals.values())
net_exp = np.maximum(net_val, 0)
THRESH, MPOR = 2e6, 2                                  # GBP 2m threshold, 2 weekly steps
coll = np.zeros_like(net_val)
coll[:, MPOR:] = np.maximum(net_val[:, :-MPOR] - THRESH, 0)
csa_exp = np.maximum(net_val - coll, 0)

prof = pd.DataFrame({"years": t_grid})
for nm, e in [("gross", gross_exp), ("netted", net_exp), ("netted_csa", csa_exp)]:
    prof[f"EE_{nm}_m"] = e.mean(axis=0) / 1e6
    prof[f"PFE95_{nm}_m"] = np.percentile(e, 95, axis=0) / 1e6
prof.round(3).to_csv(OUT / "exposure_profiles.csv", index=False)

summ = pd.DataFrame({k: {"peak_PFE95_gbp_m": prof[f"PFE95_{k}_m"].max(),
                         "time_of_peak_years": prof.loc[prof[f"PFE95_{k}_m"].idxmax(), "years"],
                         "EPE_gbp_m": prof[f"EE_{k}_m"].mean()} for k in ["gross", "netted", "netted_csa"]}).T.round(2)
summ["peak_PFE_reduction_vs_gross_pct"] = ((1 - summ.peak_PFE95_gbp_m / summ.loc["gross", "peak_PFE95_gbp_m"]) * 100).round(0)
LIMIT = 6e6
summ["within_6m_PFE_limit"] = summ.peak_PFE95_gbp_m <= LIMIT / 1e6
summ.to_csv(OUT / "exposure_summary.csv")

fig, ax = plt.subplots(figsize=(9, 4))
for k, c in [("gross", "#c0392b"), ("netted", "#1b4f72"), ("netted_csa", "#27ae60")]:
    ax.plot(prof.years, prof[f"PFE95_{k}_m"], color=c, label=f"PFE 95% {k.replace('_', ' + ')}")
    ax.plot(prof.years, prof[f"EE_{k}_m"], color=c, ls="--", lw=0.9)
ax.axhline(LIMIT / 1e6, color="#555", lw=0.8, ls=":", label="GBP 6m PFE limit")
ax.set(xlabel="Years", ylabel="GBP m", title="Counterparty exposure: 3 GBP swaps (simulated Vasicek rates; dashed = EE)")
ax.legend(frameon=False, fontsize=8); ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(OUT / "exposure_profiles.png", dpi=150)
print({n: round(par_rate(T) * 100, 3) for n, _, T, _ in SWAPS})
print(summ)
