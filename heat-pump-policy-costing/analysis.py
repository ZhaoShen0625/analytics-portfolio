"""Heat pump policy costing: does a heat pump cut bills today, and which policy buys the most extra installations? (public inputs, stated assumptions)

Public inputs: Ofgem price cap unit rates, Boiler Upgrade Scheme grant and median cost. Behavioural response is an assumption with a range.
Run: python heat-pump-policy-costing/analysis.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402
from common.xl import book, put  # noqa: E402

OUT = HERE / "outputs"; SEED, SIMS = 17, 20_000
CAP = {"Oct-Dec 2026": (.2632, .0797), "Jan-Mar 2027": (.3269, .1096)}        # GBP/kWh electricity, gas; Ofgem price cap, direct debit
SRC = {"Ofgem price cap": "https://www.ofgem.gov.uk/energy-price-cap", "Boiler Upgrade Scheme statistics": "https://www.gov.uk/government/collections/boiler-upgrade-scheme-statistics"}
A = dict(gas_use=9_500, boiler_eff=.85, scop=2.9, gas_standing=.2965, cost=12_826, grant=7_500, boiler=3_000, base=60_000, elasticity=-.6, running=-.5, gas_co2=.183, elec_co2=.12, peak_kw=1.7, life=15, rate=.035)
RANGE = {"elasticity": (-1.0, -.3), "running": (-.9, -.2), "base": (48_000, 75_000)}


def running(elec, gas, scop=None, a=A):
    """Yearly heating cost: gas boiler (with standing charge saved on disconnection) and heat pump."""
    heat = a["gas_use"] * a["boiler_eff"]; return a["gas_use"] * gas + 365 * a["gas_standing"], heat / (a["scop"] if scop is None else scop) * elec


def break_even(elec, gas, a=A, standing=True): return a["gas_use"] * a["boiler_eff"] * elec / (a["gas_use"] * gas + (365 * a["gas_standing"] if standing else 0))


def policy(name, a=A):
    """First-year installations, public cost and share of spending on homes that would have installed anyway."""
    g0, (e, g) = a["grant"], CAP["Jan-Mar 2027"]; net0 = a["cost"] - g0; b, h0 = running(e, g, a=a); grant, disc = {"Raise grant to £9,000": (9_000, 0), "Cut grant to £5,000": (5_000, 0), "5p/kWh off heat pump electricity": (g0, .05)}[name]
    up = ((a["cost"] - grant) / net0) ** a["elasticity"] * (running(e - disc, g, a=a)[1] / h0) ** a["running"]; n = a["base"] * up; kwh = a["gas_use"] * a["boiler_eff"] / a["scop"]; pv = sum(disc * kwh / (1 + a["rate"]) ** t for t in range(1, a["life"] + 1)); cost = n * (grant + pv) - a["base"] * g0; extra = n - a["base"]
    return dict(policy=name, installs=n, extra=extra, public_cost_m=cost / 1e6, cost_per_extra=cost / extra, paid_anyway_pct=100 * a["base"] * (grant + pv - g0) / cost)


def workbook(path):
    wb = book(); e, g = CAP["Jan-Mar 2027"]; put(wb, "Inputs", ["Input", "Value", "Source or status"], [["Electricity £/kWh", e, "Ofgem price cap, Jan-Mar 2027"], ["Gas £/kWh", g, "Ofgem price cap, Jan-Mar 2027"], ["Gas standing charge £/day", A["gas_standing"], "Ofgem price cap, Jan-Mar 2027"], ["Gas use kWh a year", A["gas_use"], "Ofgem typical use"], ["Median heat pump cost £", A["cost"], "Boiler Upgrade Scheme, Jul-Sep 2026"], ["Current grant £", A["grant"], "Boiler Upgrade Scheme"], ["Boiler efficiency", A["boiler_eff"], "Assumption"], ["Heat pump efficiency (SCOP)", A["scop"], "Assumption"], ["Installations a year now", A["base"], "Assumption"], ["Response to upfront cost", A["elasticity"], "Assumption"], ["Response to running cost", A["running"], "Assumption"], ["Discount rate", A["rate"], "Green Book"], ["Years of support", A["life"], "Assumption"]], width=34)
    I = "Inputs!$B$"; rows = []
    for i, (n, gr, d) in enumerate([("Raise grant to £9,000", 9_000, 0), ("Cut grant to £5,000", 5_000, 0), ("5p/kWh off heat pump electricity", 7_500, .05)], 2):
        rows.append([n, gr, d, f"={I}5*{I}8/{I}9", f"=IF(C{i}=0,0,-PV({I}13,{I}14,C{i}*D{i}))", f"={I}10*(({I}6-B{i})/({I}6-{I}7))^{I}11*(({I}2-C{i})/{I}2)^{I}12", f"=F{i}-{I}10", f"=F{i}*(B{i}+E{i})-{I}10*{I}7", f"=H{i}/G{i}"])
    put(wb, "Policies", ["Policy", "Grant £", "Discount £/kWh", "Heat pump kWh", "PV of discount £", "Installations", "Extra installations", "Public cost £", "Cost per extra £"], rows, {k: "#,##0" for k in (2, 4, 5, 6, 7, 8, 9)}, first=36)
    put(wb, "Running costs", ["Item", "£ a year"], [["Gas boiler", f"={I}5*{I}3+365*{I}4"], ["Heat pump", f"={I}5*{I}8/{I}9*{I}2"], ["Saving", "=B2-B3"], ["Break-even efficiency", f"={I}5*{I}8*{I}2/B2"]], {2: "#,##0.00"}); wb.save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True); workbook(OUT / "policy_costing.xlsx"); P = pd.DataFrame([policy(n) for n in ("Raise grant to £9,000", "5p/kWh off heat pump electricity", "Cut grant to £5,000")]); r = np.random.default_rng(SEED); sim = {n: [] for n in P.policy[:2]}
    D = {k: r.uniform(*v, SIMS) for k, v in RANGE.items()}
    for n in sim: x = policy(n, {**A, **D}); sim[n] = x["cost_per_extra"]
    win = float(np.mean(sim["5p/kWh off heat pump electricity"] < sim["Raise grant to £9,000"])); R = {k: running(*v) for k, v in CAP.items()}; e, g = CAP["Jan-Mar 2027"]; heat = A["gas_use"] * A["boiler_eff"]; co2 = (A["gas_use"] * A["gas_co2"] - heat / A["scop"] * A["elec_co2"]) / 1e3
    M = {"saving_oct": R["Oct-Dec 2026"][0] - R["Oct-Dec 2026"][1], "saving_jan": R["Jan-Mar 2027"][0] - R["Jan-Mar 2027"][1], "boiler_jan": R["Jan-Mar 2027"][0], "pump_jan": R["Jan-Mar 2027"][1], "ratio_oct": CAP["Oct-Dec 2026"][0] / CAP["Oct-Dec 2026"][1], "ratio_jan": e / g, "breakeven_oct": break_even(*CAP["Oct-Dec 2026"]), "breakeven_jan": break_even(e, g), "breakeven_jan_no_standing": break_even(e, g, standing=False), "breakeven_jan_vat": break_even(e * 1.05, g), "net_cost": A["cost"] - A["grant"], "premium_over_boiler": A["cost"] - A["grant"] - A["boiler"], "payback_years": (A["cost"] - A["grant"] - A["boiler"]) / (R["Jan-Mar 2027"][0] - R["Jan-Mar 2027"][1]), "co2_saved_t": co2, "peak_mw_per_100k": 100_000 * A["peak_kw"] / 1e3, "discount_cheaper_pct": 100 * win}
    for x in P.itertuples(): k = x.policy; M[k] = {"extra": x.extra, "public_cost_m": x.public_cost_m, "cost_per_extra": x.cost_per_extra, "paid_anyway_pct": x.paid_anyway_pct}
    for n in sim: M[n + " range"] = {"p10": float(np.quantile(sim[n], .1)), "p90": float(np.quantile(sim[n], .9))}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); s = np.linspace(2, 4.2, 60)
        for (k, v), c in zip(CAP.items(), ("#c98", "#2b5c8a")): ax[0].plot(s, running(*v)[0] - running(*v, scop=s)[1], color=c, label=k)
        ax[0].axhline(0, color="k", lw=.8); ax[0].set(title="Yearly saving against a gas boiler (£)", xlabel="Heat pump efficiency (SCOP)"); ax[0].legend(frameon=False, title="Price cap"); ax[1].boxplot([v / 1e3 for v in sim.values()], orientation="horizontal", whis=(10, 90), showfliers=False); ax[1].set_yticks([1, 2], ["Raise grant\nto £9,000", "5p/kWh off\nelectricity"]); ax[1].set_title("Public cost per extra installation (£000, 80% range)"); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Heat Pump Policy Costing", "Bills today and the cost of two policies", M, P.round(1), [], chart, {"public_data_sources": SRC, "assumptions": A}); return M, P


if __name__ == "__main__":
    m, p = main(); [print(k, v) for k, v in m.items()]; print(p.round(1).to_string())
