"""P02 Private Credit Underwriting & Cash-Flow Waterfall (simulated data, seed 21).

Part A - Loan tape of 150 senior secured loans (GBP 500m) funded by a senior note (70%) and a junior tranche
         (30%). Monte Carlo defaults with quarterly cash flows; senior/junior waterfall; IRRs in a base case and
         a downside (higher defaults, lower and slower recoveries).
Part B - Direct-lending underwriting of one mid-market borrower: five-year debt projection, net leverage,
         interest cover and covenant headroom, base vs downside EBITDA.
"""
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "outputs"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(21)


def irr(cfs, periods_per_year=4):
    lo, hi = -0.99, 1.0
    t = np.arange(len(cfs))
    f = lambda r: np.sum(cfs / (1 + r) ** (t / periods_per_year))
    if f(lo) * f(hi) > 0:
        return np.nan
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(lo) * f(mid) > 0 else (lo, mid)
    return mid


# ---------------- Part A ----------------
N, POOL, Q = 150, 500e6, 20                     # 150 loans, 5-year term, quarterly
BASE_RATE = 0.0425                               # SONIA, held flat
rating = rng.choice(["B+", "B", "B-"], N, p=[0.3, 0.5, 0.2])
pd_annual = pd.Series(rating).map({"B+": 0.025, "B": 0.040, "B-": 0.065}).to_numpy()
margin = pd.Series(rating).map({"B+": 0.050, "B": 0.0575, "B-": 0.0675}).to_numpy()
size = rng.dirichlet(np.ones(N) * 3) * POOL
tape = pd.DataFrame({"loan_id": [f"L{i:03d}" for i in range(N)], "rating": rating, "commitment_gbp": size.round(0),
                     "margin": margin, "annual_pd": pd_annual})
tape.to_csv(OUT / "loan_tape.csv", index=False)
SENIOR_SHARE, SENIOR_COUPON = 0.70, BASE_RATE + 0.0225


def simulate(pd_mult, recovery, recovery_lag_q, n_paths=2000):
    q_pd = 1 - (1 - np.minimum(pd_annual * pd_mult, 0.99)) ** 0.25
    res = []
    for _ in range(n_paths):
        alive = np.ones(N, bool)
        pool_cf = np.zeros(Q + 1 + recovery_lag_q)
        pool_cf[0] = -POOL
        for q in range(1, Q + 1):
            d = alive & (rng.random(N) < q_pd)
            alive &= ~d
            pool_cf[q] += (size[alive] * (BASE_RATE + margin[alive]) / 4).sum()
            pool_cf[q + recovery_lag_q] += (size[d] * recovery).sum()
            if q == Q:
                pool_cf[q] += size[alive].sum()
        # waterfall: senior interest, then senior principal at maturity, residual to junior
        sen = np.zeros_like(pool_cf); jun = np.zeros_like(pool_cf)
        sen[0], jun[0] = -SENIOR_SHARE * POOL, -(1 - SENIOR_SHARE) * POOL
        sen_bal = SENIOR_SHARE * POOL
        for q in range(1, len(pool_cf)):
            cash = pool_cf[q]
            interest = sen_bal * SENIOR_COUPON / 4
            pay_i = min(cash, interest); cash -= pay_i; sen[q] += pay_i
            if q >= Q:                                   # principal from maturity onwards (incl. late recoveries)
                pay_p = min(cash, sen_bal); cash -= pay_p; sen[q] += pay_p; sen_bal -= pay_p
            jun[q] += cash
        res.append((irr(pool_cf), irr(sen), irr(jun), 1 - (size * 0).sum()))
    r = np.array(res)[:, :3]
    return r


cases = {"Base": (1.0, 0.65, 4), "Downside": (1.75, 0.45, 6)}
rows = []
for name, (m, rec, lag) in cases.items():
    r = simulate(m, rec, lag)
    rows.append({"case": name, "pd_multiplier": m, "recovery": rec, "recovery_lag_quarters": lag,
                 "pool_irr_median": np.nanmedian(r[:, 0]), "senior_irr_median": np.nanmedian(r[:, 1]),
                 "senior_irr_p5": np.nanpercentile(r[:, 1], 5), "junior_irr_median": np.nanmedian(r[:, 2]),
                 "junior_irr_p5": np.nanpercentile(r[:, 2], 5)})
A = pd.DataFrame(rows)
A.round(4).to_csv(OUT / "waterfall_irr.csv", index=False)

# ---------------- Part B ----------------
years = np.arange(2027, 2032)
ebitda_base = 40e6 * 1.04 ** np.arange(5)
capex, tax_rate = 0.25, 0.25
debt0, rate = 180e6, BASE_RATE + 0.0575          # unitranche: SONIA + 575bp
COV_LEV, COV_ICR = 5.5, 2.0


def project(ebitda):
    debt, rows = debt0, []
    for y, e in zip(years, ebitda):
        interest = debt * rate
        fcf = e * (1 - capex) - interest - max(e - interest - e * 0.1, 0) * tax_rate
        sweep = max(fcf, 0) * 0.5                # 50% excess cash sweep
        debt = max(debt - 0.01 * debt0 - sweep, 0)
        rows.append({"year": y, "ebitda_m": e / 1e6, "interest_m": interest / 1e6, "fcf_m": fcf / 1e6,
                     "net_debt_m": debt / 1e6, "net_leverage_x": debt / e, "interest_cover_x": e / interest})
    df = pd.DataFrame(rows)
    df["ebitda_headroom_lev_pct"] = (1 - (df.net_debt_m / COV_LEV) / df.ebitda_m) * 100
    return df


base = project(ebitda_base)
down = project(ebitda_base * np.array([0.85, 0.80, 0.80, 0.82, 0.85]))
base.round(2).to_csv(OUT / "borrower_base.csv", index=False)
down.round(2).to_csv(OUT / "borrower_downside.csv", index=False)
B = pd.Series({
    "opening_leverage_x": round(debt0 / 40e6, 2),
    "base_min_headroom_pct": round(base.ebitda_headroom_lev_pct.min(), 1),
    "base_leverage_y5_x": round(base.net_leverage_x.iloc[-1], 2),
    "down_peak_leverage_x": round(down.net_leverage_x.max(), 2),
    "down_min_icr_x": round(down.interest_cover_x.min(), 2),
    "down_min_headroom_pct": round(down.ebitda_headroom_lev_pct.min(), 1),
    "down_covenant_breach": bool((down.net_leverage_x > COV_LEV).any() or (down.interest_cover_x < COV_ICR).any()),
})
B.to_csv(OUT / "underwriting_summary.csv", header=["value"])
print(A.round(4).to_string(index=False)); print(base.round(2).to_string(index=False)); print(down.round(2).to_string(index=False)); print(B)
