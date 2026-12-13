"""Black-76 pricing, Greeks and VaR for a book of options on oil futures (simulated positions).

1. Price each option with Black-76 and compute delta, gamma, vega and theta analytically.
2. Check the pricer: put-call parity and finite-difference Greeks must match the analytic values.
3. One-day 99% VaR three ways: delta-normal, delta-gamma Monte Carlo and full revaluation Monte Carlo,
   to show how a short-gamma book is under-stated by a linear (delta-only) measure.
4. Stress: futures -/+20% combined with implied volatility +/-10 points.
Outputs go to outputs/ (CSV tables and two charts).
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import norm

OUT = Path(__file__).resolve().parent / "outputs"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(42)

F0, VOL, R = 80.0, 0.35, 0.04       # Brent futures price ($/bbl), implied volatility, discount rate
LOT = 1_000                         # barrels per contract
BOOK = pd.DataFrame([               # type, strike, years to expiry, contracts (+ long / - short)
    ("call", 85, 0.25, 200),
    ("put", 70, 0.25, -300),
    ("call", 95, 0.50, -250),
    ("put", 75, 0.50, 150),
    ("future", None, 0.50, -60),
], columns=["type", "strike", "T", "contracts"])


def black76(kind, F, K, T, vol, r=R):
    if kind == "future":
        return F
    d1 = (np.log(F / K) + 0.5 * vol**2 * T) / (vol * np.sqrt(T))
    d2 = d1 - vol * np.sqrt(T)
    df = np.exp(-r * T)
    if kind == "call":
        return df * (F * norm.cdf(d1) - K * norm.cdf(d2))
    return df * (K * norm.cdf(-d2) - F * norm.cdf(-d1))


def greeks(kind, F, K, T, vol, r=R):
    if kind == "future":
        return dict(delta=1.0, gamma=0.0, vega=0.0, theta=0.0)
    d1 = (np.log(F / K) + 0.5 * vol**2 * T) / (vol * np.sqrt(T))
    d2 = d1 - vol * np.sqrt(T)
    df = np.exp(-r * T)
    delta = df * norm.cdf(d1) if kind == "call" else -df * norm.cdf(-d1)
    gamma = df * norm.pdf(d1) / (F * vol * np.sqrt(T))
    vega = df * F * norm.pdf(d1) * np.sqrt(T)                     # per 1.00 vol
    price = black76(kind, F, K, T, vol, r)
    theta = -(df * F * norm.pdf(d1) * vol / (2 * np.sqrt(T))) + r * price   # per year, dV/dt
    return dict(delta=delta, gamma=gamma, vega=vega, theta=theta)


def book_value(F, vol=VOL, dt=0.0):
    return sum(r.contracts * LOT * black76(r.type, F, r.strike, max(r.T - dt, 1e-6), vol) for r in BOOK.itertuples())


def main():
    # 1. prices and Greeks per position
    rows = []
    for r in BOOK.itertuples():
        g = greeks(r.type, F0, r.strike, r.T, VOL)
        px = black76(r.type, F0, r.strike, r.T, VOL)
        rows.append(dict(type=r.type, strike=r.strike, T=r.T, contracts=r.contracts, price=px,
                         delta_bbl=g["delta"] * r.contracts * LOT, gamma_bbl=g["gamma"] * r.contracts * LOT,
                         vega_per_vol_pt=g["vega"] * r.contracts * LOT / 100, theta_per_day=g["theta"] * r.contracts * LOT / 365))
    pos = pd.DataFrame(rows)
    pos.loc["book"] = pos[["delta_bbl", "gamma_bbl", "vega_per_vol_pt", "theta_per_day"]].sum()
    pos.round(4).to_csv(OUT / "options_positions_greeks.csv")

    # 2. checks: put-call parity and finite-difference Greeks
    K, T = 85, 0.25
    parity_gap = black76("call", F0, K, T, VOL) - black76("put", F0, K, T, VOL) - np.exp(-R * T) * (F0 - K)
    h = 0.01
    g = greeks("call", F0, K, T, VOL)
    fd_delta = (black76("call", F0 + h, K, T, VOL) - black76("call", F0 - h, K, T, VOL)) / (2 * h)
    fd_gamma = (black76("call", F0 + h, K, T, VOL) - 2 * black76("call", F0, K, T, VOL) + black76("call", F0 - h, K, T, VOL)) / h**2
    fd_vega = (black76("call", F0, K, T, VOL + 1e-4) - black76("call", F0, K, T, VOL - 1e-4)) / 2e-4
    checks = pd.DataFrame([
        ("put-call parity gap ($/bbl)", parity_gap, 0.0),
        ("delta: analytic vs finite difference", g["delta"], fd_delta),
        ("gamma: analytic vs finite difference", g["gamma"], fd_gamma),
        ("vega: analytic vs finite difference", g["vega"], fd_vega),
    ], columns=["check", "analytic", "numerical"])
    checks["abs_diff"] = (checks.analytic - checks.numerical).abs()
    assert checks.abs_diff.max() < 1e-4
    checks.to_csv(OUT / "options_pricer_checks.csv", index=False)

    # 3. one-day 99% VaR
    sig_d = VOL / np.sqrt(252)
    delta_b, gamma_b = pos.loc["book", "delta_bbl"], pos.loc["book", "gamma_bbl"]
    v0 = book_value(F0)
    var_dn = 2.326 * abs(delta_b) * F0 * sig_d
    z = rng.standard_normal(200_000)
    dF = F0 * (np.exp(-0.5 * sig_d**2 + sig_d * z) - 1)
    pnl_dg = delta_b * dF + 0.5 * gamma_b * dF**2
    pnl_full = np.array([book_value(F0 + x, dt=1 / 252) for x in dF[:20_000]]) - v0
    var = pd.DataFrame([
        ("delta-normal", var_dn),
        ("delta-gamma Monte Carlo", -np.quantile(pnl_dg, 0.01)),
        ("full revaluation Monte Carlo (20,000 paths)", -np.quantile(pnl_full, 0.01)),
    ], columns=["method", "var_99_1d_usd"])
    var.round(0).to_csv(OUT / "options_var_comparison.csv", index=False)

    # 4. stress grid: futures move x implied-vol move
    grid = []
    for mv in (-0.20, -0.10, 0.0, 0.10, 0.20):
        for dv in (-0.10, 0.0, 0.10):
            grid.append(dict(futures_move=mv, vol_change_pts=dv * 100, pnl_usd=book_value(F0 * (1 + mv), VOL + dv) - v0))
    stress = pd.DataFrame(grid)
    stress.round(0).to_csv(OUT / "options_stress_grid.csv", index=False)

    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    b = ax.barh(["Delta-normal", "Delta-gamma MC", "Full revaluation MC"], var.var_99_1d_usd.values / 1e3, color="#2b5c8a")
    for r_, v in zip(b, var.var_99_1d_usd.values / 1e3):
        ax.annotate(f"${v:,.0f}k", (r_.get_width(), r_.get_y() + r_.get_height() / 2), va="center", fontsize=8)
    ax.set(xlabel="One-day 99% VaR ($k)", title="Linear VaR understates a short-gamma options book")
    ax.spines[["top", "right"]].set_visible(False); fig.tight_layout(); fig.savefig(OUT / "var_comparison.png", dpi=160); plt.close(fig)
    piv = stress.pivot(index="futures_move", columns="vol_change_pts", values="pnl_usd") / 1e3
    fig, ax = plt.subplots(figsize=(6, 3.8))
    im = ax.imshow(piv.values, cmap="RdBu", aspect="auto", vmin=-abs(piv.values).max(), vmax=abs(piv.values).max())
    ax.set_xticks(range(len(piv.columns)), [f"{c:+.0f} vol pts" for c in piv.columns])
    ax.set_yticks(range(len(piv.index)), [f"{i:+.0%}" for i in piv.index])
    for i in range(piv.shape[0]):
        for j in range(piv.shape[1]):
            ax.text(j, i, f"{piv.values[i, j]:,.0f}", ha="center", va="center", fontsize=8)
    ax.set(xlabel="Implied volatility change", ylabel="Futures move", title="Stress P&L ($k)")
    fig.colorbar(im, ax=ax, shrink=.8); fig.tight_layout(); fig.savefig(OUT / "stress_grid.png", dpi=160); plt.close(fig)

    print(pos.round(2).to_string()); print(checks.to_string()); print(var.round(0).to_string())
    print(stress.pivot(index="futures_move", columns="vol_change_pts", values="pnl_usd").round(0).to_string())
    print("book value", round(v0))


if __name__ == "__main__":
    main()
