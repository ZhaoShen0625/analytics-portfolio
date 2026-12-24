"""Regeneration scheme: how many jobs and how much economic value are truly additional? (fictional scheme, illustrative assumptions)

Gross jobs from floorspace -> less existing jobs, displacement and leakage -> plus supply-chain effects -> GVA over 10 years -> range from simulation.
Run: python regeneration-economic-impact/analysis.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402
from common.xl import book, put  # noqa: E402

OUT = HERE / "outputs"; SEED, SIMS = 5, 20_000
# use: floorspace sqm (net), sqm per full-time-equivalent job, occupancy, displacement, GVA per job GBP
USES = {"Offices": (21_000, 12.0, .88, .45, 92_000), "Workshops and studios": (6_500, 40.0, .92, .25, 58_000), "Shops and cafes": (4_200, 18.0, .90, .70, 36_000), "Hotel": (7_800, 48.0, .95, .50, 34_000)}
S = dict(existing_jobs=410, relocate=.60, leakage=.22, multiplier=1.29, homes=520, spend_home=16_500, local_spend=.35, new_residents=.55, turnover_job=95_000, build_cost=212e6, turnover_build_job=175_000, build_leak=.40, discount=.035, persistence=10)
RANGE = {"density": (.85, 1.2), "occupancy": (.9, 1.05), "displacement": (.7, 1.35), "leakage": (.75, 1.3), "multiplier": (.94, 1.06), "gva": (.9, 1.1)}


def model(k=None, s=S):
    k = {x: 1. for x in RANGE} | (k or {}); g = {u: a / (d * k["density"]) * min(1, o * k["occupancy"]) for u, (a, d, o, *_ ) in USES.items()}; dis = {u: min(.95, v[3] * k["displacement"]) for u, v in USES.items()}; gross = sum(g.values()); lost = s["existing_jobs"] * (1 - s["relocate"])
    ad = sum(g[u] * (1 - dis[u]) for u in g); net_dir = ad - lost; mul = 1 + (s["multiplier"] - 1) * k["multiplier"] if k["multiplier"] != 1 else s["multiplier"]; net = net_dir * mul; local = net * (1 - min(.9, s["leakage"] * k["leakage"])); gv = sum(g[u] * (1 - dis[u]) * USES[u][4] for u in g) * k["gva"]; gva = (gv - lost * 48_000) * mul
    ann = sum(1 / (1 + s["discount"]) ** t for t in range(4, 4 + s["persistence"])); spend = s["homes"] * s["spend_home"] * s["local_spend"] * s["new_residents"]; return dict(gross=gross, displaced=gross - ad, existing=lost, net_direct=net_dir, net_total=net, net_local=local, gross_gva=sum(g[u] * USES[u][4] for u in g) * k["gva"], net_gva=gva, pv_gva=gva * ann, resident_spend=spend, spend_jobs=spend / s["turnover_job"], build_years=s["build_cost"] / s["turnover_build_job"], build_local=s["build_cost"] / s["turnover_build_job"] * (1 - s["build_leak"]))


def workbook(path):
    wb = book(); put(wb, "Assumptions", ["Assumption (illustrative)", "Value"], [["Existing jobs on site", S["existing_jobs"]], ["Share of existing jobs that relocate nearby", S["relocate"]], ["Leakage outside the borough", S["leakage"]], ["Supply-chain and spending multiplier", S["multiplier"]], ["Discount rate (Green Book)", S["discount"]], ["GVA per existing job £", 48_000], ["Years counted", S["persistence"]]], first=46)
    put(wb, "Impact", ["Use", "Floorspace sqm", "Sqm per job", "Occupancy", "Displacement", "GVA per job £", "Gross jobs", "Displaced jobs", "Additional jobs", "Additional GVA £"], [[u, *v, f"=B{i}/C{i}*D{i}", f"=G{i}*E{i}", f"=G{i}-H{i}", f"=I{i}*F{i}"] for i, (u, v) in enumerate(USES.items(), 2)] + [["Total", None, None, None, None, None, "=SUM(G2:G5)", "=SUM(H2:H5)", "=SUM(I2:I5)", "=SUM(J2:J5)"]], {7: "#,##0", 8: "#,##0", 9: "#,##0", 10: "#,##0", 4: "0%", 5: "0%"})
    put(wb, "Summary", ["Step", "Jobs or £"], [["Gross jobs", "=Impact!G6"], ["Less displaced from nearby", "=-Impact!H6"], ["Less existing jobs lost", "=-Assumptions!B2*(1-Assumptions!B3)"], ["Net direct jobs", "=SUM(B2:B4)"], ["Net jobs with multiplier", "=B5*Assumptions!B5"], ["Net jobs for borough residents", "=B6*(1-Assumptions!B4)"], ["Net GVA a year £", "=(Impact!J6+B4*Assumptions!B7)*Assumptions!B5"], ["Present value over 10 years £", "=PV(Assumptions!B6,Assumptions!B8,-B8)/(1+Assumptions!B6)^3"]], {2: "#,##0;(#,##0)"}, first=40); wb.move_sheet("Summary", -2); wb.save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True); workbook(OUT / "economic_impact.xlsx"); b = model(); r = np.random.default_rng(SEED); draws = {k: r.triangular(lo, 1, hi, SIMS) for k, (lo, hi) in RANGE.items()}; sim = pd.DataFrame([{x: v for x, v in model({k: draws[k][i] for k in RANGE}).items() if x in ("net_total", "net_local", "pv_gva")} for i in range(SIMS)]); q = sim.quantile([.1, .5, .9])
    sens = pd.DataFrame([(k, model({k: lo})["net_total"] - b["net_total"], model({k: hi})["net_total"] - b["net_total"]) for k, (lo, hi) in RANGE.items() if k not in ("gva", "leakage")], columns=["assumption", "low", "high"]); sens["size"] = sens[["low", "high"]].abs().max(axis=1); sens = sens.sort_values("size")
    M = {**b, "net_to_gross_pct": 100 * b["net_total"] / b["gross"], "net_p10": q.net_total[.1], "net_p90": q.net_total[.9], "pv_p10": q.pv_gva[.1], "pv_p90": q.pv_gva[.9], "local_p10": q.net_local[.1], "local_p90": q.net_local[.9], "office_share_net_pct": 100 * (USES["Offices"][0] / 12 * .88 * .55) / (b["gross"] - b["displaced"]), "shop_displacement_pct": 70}; M["top_driver"] = sens.assumption.iloc[-1]

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); x = [("Gross", b["gross"]), ("Displaced", -b["displaced"]), ("Existing\njobs lost", -b["existing"]), ("Multiplier", b["net_total"] - b["net_direct"])]; cum = 0
        for n, v in x: ax[0].bar(n, v, bottom=cum, color="#777" if n == "Gross" else "#c44" if v < 0 else "#2b5c8a"); cum += v
        ax[0].bar("Net jobs", b["net_total"], color="#1F3B4D"); ax[0].bar("Borough\nresidents", b["net_local"], color="#7aa6c2"); ax[0].set_title("From gross to net jobs"); ax[0].tick_params(axis="x", labelsize=8); ax[1].barh(sens.assumption, sens.low, color="#c98"); ax[1].barh(sens.assumption, sens.high, color="#69a"); ax[1].axvline(0, color="k", lw=.8); ax[1].set_title("Change in net jobs: low and high value of each assumption"); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Regeneration Economic Impact", "Gross jobs against additional jobs", M, sens.round(1), [], chart); return M, sens


if __name__ == "__main__":
    m, s = main(); [print(k, v if isinstance(v, str) else round(float(v), 2)) for k, v in m.items()]; print(s)
