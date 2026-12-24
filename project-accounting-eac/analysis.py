"""Project accounting: is each contract making the margin it reports? (fictional rail engineering contracts, simulated ledger)

Steps: ledger-to-project reconciliation -> percentage-of-completion revenue -> margin change -> contract asset or liability -> loss provision.
Run: python project-accounting-eac/analysis.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402
from common.xl import book, put  # noqa: E402

OUT = HERE / "outputs"; SEED = 8; TOL = 25_000
# contract value, as-sold cost, last month's estimate at completion, share of cost incurred, share billed, hidden cost overrun in the site forecast  (GBPm)
P = {"Signalling upgrade": (18.4, 15.3, 15.6, .62, .70, .00), "Station systems": (9.6, 8.1, 8.2, .81, .74, .035), "Depot equipment": (6.2, 5.2, 5.2, .35, .48, .00), "Train control software": (12.8, 9.9, 10.9, .57, .45, .06), "Level crossings": (4.1, 3.6, 3.7, .92, .95, .00), "Telecoms renewal": (7.5, 6.6, 7.0, .68, .60, .09), "Power supply units": (5.4, 4.5, 4.4, .22, .30, .00), "Maintenance tooling": (2.9, 2.4, 2.4, .50, .52, .01)}
CATS = ["Labour", "Subcontract", "Materials", "Travel and site"]; W = [.42, .31, .22, .05]


def simulate(seed=SEED):
    r = np.random.default_rng(seed); rows = []; j = 0
    for name, (cv, sold, eac, inc, bill, over) in P.items():
        true = eac * (1 + over) * inc * 1e6
        for c, w in zip(CATS, W):
            n = int(r.integers(35, 70)); a = r.lognormal(0, .8, n); a = (a / a.sum() * true * w).round(2)
            for x in a: rows.append((j, name, c, x, x, "")); j += 1
    d = pd.DataFrame(rows, columns=["entry", "project", "category", "project_system", "ledger", "cause"]); k = r.permutation(len(d)); big = [i for i in k if d.project_system[i] > 8_000]
    a, b, c, e = big[:11], big[11:17], big[17:25], big[25:30]; d.loc[a, ["ledger", "cause"]] = [0, "Accrual missing"]; d.loc[b, "cause"] = "Wrong project"; d.loc[c, "cause"] = "Posted twice"; d.loc[e, "cause"] = "Digits swapped"; d.loc[c, "ledger"] *= 2; d["ledger_project"] = d.project; names = list(P)
    for i in b: d.loc[i, "ledger_project"] = names[(names.index(d.project[i]) + 3) % len(names)]
    for i in e:
        s = f"{d.project_system[i]:.0f}"; q = next((z for z in range(len(s) - 1) if s[z] != s[z + 1]), 0); d.loc[i, "ledger"] = float(s[:q] + s[q + 1] + s[q] + s[q + 2:])
    return d


def reconcile(d):
    diff = (d.ledger - d.project_system).round(2); ratio = d.ledger / d.project_system; return np.select([d.ledger_project != d.project, d.ledger.eq(0), (ratio - 2).abs() < 1e-4, (diff.abs() >= 1) & ((diff.round() % 9 == 0) | (diff.abs() > 1))], ["Wrong project", "Accrual missing", "Posted twice", "Digits swapped"], "")


def accounts(cost):
    r = []
    for n, (cv, sold, last, inc, bill, over) in P.items():
        ctd = cost[n] / 1e6; new = last * (1 + over); pct = ctd / new; rev = cv * pct; margin = cv - new; prov = max(0, -margin) * (1 - pct); billed = cv * bill; r.append((n, cv, sold, last, new, ctd, 100 * pct, rev, rev - ctd - prov, prov, billed, rev - billed, 100 * (1 - sold / cv), 100 * (1 - last / cv), 100 * margin / cv))
    return pd.DataFrame(r, columns="project value sold last_eac eac cost pct revenue profit provision billed contract_balance margin_sold margin_last margin_now".split())


def workbook(path, d, a):
    wb = book(); n = len(d) + 1; put(wb, "Cost entries", ["Entry", "Project", "Category", "Project system £", "Ledger £", "Ledger project", "Correct £", "Finding"], [[int(r.entry), r.project, r.category, r.project_system, r.ledger, r.ledger_project, r.project_system, f'=IF(F{i}<>B{i},"Wrong project",IF(E{i}=0,"Accrual missing",IF(ABS(E{i}-2*D{i})<0.05,"Posted twice",IF(ABS(E{i}-D{i})>=1,"Digits swapped",""))))'] for i, r in enumerate(d.itertuples(), 2)], {4: "#,##0.00", 5: "#,##0.00", 7: "#,##0.00"}, first=10); C = "'Cost entries'!"
    rows = [[r.project, r.value, r.sold, r.last_eac, round(r.eac, 4), f"=SUMIFS({C}$G$2:$G${n},{C}$B$2:$B${n},A{i})/1000000", f"=F{i}/E{i}", f"=B{i}*G{i}", f"=MAX(0,E{i}-B{i})*(1-G{i})", f"=H{i}-F{i}-I{i}", round(r.billed, 4), f"=H{i}-K{i}", f'=IF(L{i}>0,"Contract asset","Contract liability")', f"=1-C{i}/B{i}", f"=1-D{i}/B{i}", f"=1-E{i}/B{i}", f'=IF(P{i}<0,"Red",IF(P{i}<O{i}-0.02,"Amber","Green"))'] for i, r in enumerate(a.itertuples(), 2)]; e = len(a) + 2; rows.append(["Total", *(f"=SUM({k}2:{k}{e - 1})" for k in "BCDEF"), None, f"=SUM(H2:H{e - 1})", f"=SUM(I2:I{e - 1})", f"=SUM(J2:J{e - 1})", f"=SUM(K2:K{e - 1})", f"=SUM(L2:L{e - 1})", None, f"=1-C{e}/B{e}", f"=1-D{e}/B{e}", f"=1-E{e}/B{e}", None])
    put(wb, "Projects", ["£m", "Contract value", "As-sold cost", "Last estimate", "New estimate", "Cost to date", "% complete", "Revenue to date", "Loss provision", "Profit to date", "Billed", "Balance", "Type", "Margin: as sold", "Margin: last month", "Margin: now", "Status"], rows, {**{k: "#,##0.00;(#,##0.00);-" for k in (2, 3, 4, 5, 6, 8, 9, 10, 11, 12)}, 7: "0.0%", 14: "0.0%", 15: "0.0%", 16: "0.0%"}, 14); wb.move_sheet("Projects", -1); wb.save(path)


def main():
    d = simulate(); d["found"] = reconcile(d); right = d.groupby("project").project_system.sum(); wrong = d.groupby("ledger_project").ledger.sum(); a = accounts(right); w = accounts(wrong); OUT.mkdir(parents=True, exist_ok=True); workbook(OUT / "project_accounts.xlsx", d, a); err = d[d.found != ""]; old = a.value - a.last_eac; now = a.value - a.eac; loss = a[a.eac > a.value]; fade = (a.margin_now - a.margin_last)
    M = {"projects": len(a), "contract_value_m": a.value.sum(), "entries": len(d), "errors": len(err), "errors_correct": int((err.found == err.cause).sum()), "missed": int(((d.cause != "") & (d.found == "")).sum()), "cost_error_net_k": (wrong.sum() - right.sum()) / 1e3, "cost_error_gross_k": (right - wrong.reindex(right.index)).abs().sum() / 1e3, "margin_last_m": old.sum(), "margin_now_m": now.sum(), "margin_last_pct": 100 * old.sum() / a.value.sum(), "margin_now_pct": 100 * now.sum() / a.value.sum(), "margin_sold_pct": 100 * (1 - a.sold.sum() / a.value.sum()), "revenue_m": a.revenue.sum(), "revenue_if_uncorrected_m": w.revenue.sum(), "contract_assets_m": a.contract_balance.clip(lower=0).sum(), "contract_liabilities_m": -a.contract_balance.clip(upper=0).sum(), "loss_provision_k": 1e3 * a.provision.sum(), "loss_total_k": 1e3 * (loss.eac - loss.value).sum(), "worst_fade_pts": fade.min()}; M["loss_project"] = ", ".join(loss.project); M["worst_fade"] = a.project[fade.idxmin()]; M["largest_unbilled"] = a.project[a.contract_balance.idxmax()]; M["largest_unbilled_m"] = a.contract_balance.max()

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.8)); y = np.arange(len(a))[::-1]
        for c, l, k in (("margin_sold", "As sold", "o"), ("margin_last", "Last month", "s"), ("margin_now", "Now", "D")): ax[0].plot(a[c], y, k, label=l)
        ax[0].hlines(y, a.margin_now, a.margin_sold, color="#ccc", zorder=0); ax[0].axvline(0, color="k", lw=.8); ax[0].set_yticks(y, a.project); ax[0].legend(frameon=False, fontsize=8); ax[0].set_title("Forecast margin (%)"); ax[1].barh(y, a.contract_balance, color=["#c44" if v > 0 else "#2b5c8a" for v in a.contract_balance]); ax[1].set_yticks(y, [""] * len(a)); ax[1].axvline(0, color="k", lw=.8); ax[1].set_title("Earned but not billed (red), billed in advance (blue), £m"); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Project Accounting", "Margin, billing and loss provision on eight contracts", M, a.round(3), [], chart); return M, a, d


if __name__ == "__main__":
    m, a, _ = main(); [print(k, v if isinstance(v, str) else round(float(v), 3)) for k, v in m.items()]; print(a.round(2).to_string())
