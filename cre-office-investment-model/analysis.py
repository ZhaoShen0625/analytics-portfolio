"""Multi-let London office: 5-year hold cash-flow and returns model (illustrative case study)."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parent / "outputs"
# tenants: (passing rent £m, ERV £m, lease expiry year)
T = [(0.62, 0.66, 2), (0.48, 0.55, 3), (0.55, 0.58, 4), (0.40, 0.47, 1), (0.35, 0.39, 6), (0.30, 0.33, 3),
     (0.20, 0.24, 5), (0.15, 0.17, 2)]
def model(exit_yield=0.0625, erv_g=0.025, void=0.5, rent_free=0.5, niy=0.0675, ltv=0.50, rate=0.050,
          capex=1.5, purch_costs=0.068, hold=5):
    rent0 = sum(t[0] for t in T)
    price = rent0 / niy / (1 + purch_costs) * (1)  # net price so that NIY = rent / (price*(1+costs))
    price = rent0 / (niy * (1 + purch_costs))
    total_cost = price * (1 + purch_costs)
    debt = ltv * price; equity = total_cost - debt + debt * 0.01
    noi = []
    for y in range(1, hold + 2):
        r = 0.0; vc = 0.0
        for pr, erv, exp in T:
            erv_y = erv * (1 + erv_g) ** (y - 1)
            if y < exp: r += pr
            elif y == exp:      # lease ends at start of year: void then rent-free then new rent
                vac = min(void, 1); rf = min(rent_free, 1 - vac)
                r += erv_y * max(0, 1 - vac - rf); vc += 0.15 * erv_y * vac
            else:
                yrs_since = y - exp
                lost = max(0, void + rent_free - 1) if yrs_since == 1 else 0
                r += erv_y * (1 - lost)
        nonrec = 0.03 * r
        noi.append(r - nonrec - vc)
    noi = np.array(noi)
    cap = np.zeros(hold); cap[1] = capex
    exit_val = noi[hold] / exit_yield / (1 + purch_costs)   # buyer's costs deducted
    unlev = np.concatenate([[-total_cost], noi[:hold] - cap]); unlev[-1] += exit_val
    interest = debt * rate
    lev = np.concatenate([[-equity], noi[:hold] - cap - interest]); lev[-1] += exit_val - debt
    icr = noi[:hold] / interest
    return dict(price=price, total_cost=total_cost, rent0=rent0, erv0=sum(t[1] for t in T), debt=debt, equity=equity,
                noi=noi.round(3).tolist(), exit_val=exit_val, unlev_irr=_irr(unlev), lev_irr=_irr(lev),
                em=(lev[1:].sum()) / equity, min_icr=icr.min(), min_icr_year=int(icr.argmin()) + 1,
                reversion=sum(t[1] for t in T) / rent0 - 1)
def _irr(cf):
    lo, hi = -0.99, 1.0
    for _ in range(200):
        m = (lo + hi) / 2; v = sum(c / (1 + m) ** i for i, c in enumerate(cf))
        lo, hi = (m, hi) if v > 0 else (lo, m)
    return m


def main():
    base = model()
    ys, gs = [0.0575, 0.06, 0.0625, 0.065, 0.0675], [0.0, 0.01, 0.025, 0.04]
    grid = [[model(exit_yield=y, erv_g=g)["lev_irr"] for g in gs] for y in ys]
    with open(OUT / "sensitivity_levered_irr.csv", "w") as fh:
        fh.write("exit_yield," + ",".join(f"erv_growth_{g:.1%}" for g in gs) + "\n")
        for y, row in zip(ys, grid):
            fh.write(f"{y:.2%}," + ",".join(f"{v:.2%}" for v in row) + "\n")
    down = model(exit_yield=0.07, erv_g=0.0, void=1.0, rent_free=0.75)
    lo, hi = 0.05, 0.10
    for _ in range(60):
        m = (lo + hi) / 2; lo, hi = (m, hi) if model(exit_yield=m)["lev_irr"] > 0.10 else (lo, m)
    lo2, hi2 = 0.06, 0.09
    for _ in range(60):
        n = (lo2 + hi2) / 2; lo2, hi2 = (lo2, n) if model(niy=n)["lev_irr"] > 0.10 else (n, hi2)
    out = {"base": base, "downside": down, "exit_yield_for_10pct_levered_irr": m, "entry_niy_for_10pct_levered_irr": n,
           "price_for_10pct_levered_irr": model(niy=n)["price"]}
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    ax.bar([f"Y{i}" for i in range(1, 7)], base["noi"], color="#2b5c8a")
    ax.set(ylabel="NOI (£m)", title="NOI dips as leases expire, then recovers on reversion")
    ax.spines[["top", "right"]].set_visible(False); fig.tight_layout(); fig.savefig(OUT / "chart.png", dpi=160); plt.close(fig)
    (OUT / "summary.json").write_text(json.dumps({"metrics": out}, indent=1, default=float))
    print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
