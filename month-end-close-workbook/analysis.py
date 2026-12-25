"""Month-end close for a services company: which balances are supported, and what must be posted before the books close? (simulated ledger)

Covers balance sheet reconciliations, suspense clearing, the fixed asset register, expense approvals and the VAT return. All checks are Excel formulas.
Run: python month-end-close-workbook/analysis.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402
from common.xl import book, put  # noqa: E402

OUT = HERE / "outputs"; SEED, END = 14, pd.Timestamp("2026-11-30"); TOL = 1.0
LIFE = {"Laptops": 36, "Furniture": 60, "Office fit-out": 120}; LIMIT = {"Travel": 300, "Client meals": 80, "Software": 200, "Training": 500}


def simulate(seed=SEED):
    r = np.random.default_rng(seed); n = 140; c = r.choice(list(LIFE), n, p=[.7, .22, .08]); fa = pd.DataFrame({"asset": [f"FA{1000 + i}" for i in range(n)], "category": c, "bought": pd.to_datetime([END - pd.DateOffset(months=int(m)) for m in r.integers(0, 70, n)]).to_period("M").to_timestamp(), "cost": np.round(np.where(c == "Laptops", r.normal(1250, 180, n), np.where(c == "Furniture", r.normal(620, 200, n).clip(150), r.normal(18_000, 5_000, n).clip(6_000))), 2)})
    fa["life"] = fa.category.map(LIFE); fa["disposed"] = 0; fa.loc[r.choice(n, 5, replace=False), "disposed"] = 1
    m = 640; net = np.round(r.lognormal(6.6, 1, m), 2); typ = r.choice(["Sale", "Purchase"], m, p=[.66, .34]); rate = np.where(r.random(m) < .85, .20, 0.); vat = np.round(net * rate, 2); bad = r.choice(np.flatnonzero(rate > 0), 9, replace=False); vat[bad] = np.round(net[bad] / 6, 2); v = pd.DataFrame({"ref": [f"V{7000 + i}" for i in range(m)], "type": typ, "net": net, "rate": rate, "vat": vat})   # nine lines: VAT worked out as if net included it
    e = pd.DataFrame({"claim": [f"EX{300 + i}" for i in range(210)], "category": r.choice(list(LIMIT), 210, p=[.45, .3, .15, .1])}); e["amount"] = (e.category.map(LIMIT) * r.uniform(.08, 1.12, 210)).round(2); e["receipt"] = np.where(r.random(210) < .07, "No", "Yes")
    k = 46; s = pd.DataFrame({"item": [f"SU{100 + i}" for i in range(k)], "amount": np.round(r.lognormal(6, 1, k) * r.choice([-1, 1], k), 2), "age_days": r.integers(1, 160, k)}); s["match"] = r.choice(["Customer receipt", "Supplier refund", "Payroll", "Bank charge", ""], k, p=[.42, .18, .12, .14, .14]); return fa, v, e, s


def depreciation(fa):
    months = (END.year - fa.bought.dt.year) * 12 + END.month - fa.bought.dt.month + 1; used = months.clip(upper=fa.life); acc = np.where(fa.disposed == 1, 0, fa.cost * used / fa.life); mth = np.where((fa.disposed == 1) | (months > fa.life), 0, fa.cost / fa.life); return acc, mth


def ledger(fa, v, e, s):
    """Ledger balances and the independent evidence for each, with typical month-end differences."""
    acc, mth = depreciation(fa); live = fa.disposed == 0; late = fa.index[live & (fa.bought >= END.to_period("M").to_timestamp())]; vs = v.vat[v.type == "Sale"].sum() - v.vat[v.type == "Purchase"].sum(); true = np.round(v.net * v.rate, 2); tv = true[v.type == "Sale"].sum() - true[v.type == "Purchase"].sum()
    return pd.DataFrame([("Bank", 412_880.35, 409_514.35, "Two unpresented payments", "Timing"), ("Trade debtors", 686_204.10, 686_204.10, "", ""), ("Fixed assets: cost", fa.cost.sum(), fa.cost[live].sum(), "Disposals not removed", "Journal"), ("Accumulated depreciation", -acc.sum() + mth.sum(), -acc.sum(), "November charge not posted", "Journal"), ("Prepayments", 58_400.00, 51_900.00, "Insurance release missed", "Journal"), ("Trade creditors", -233_710.88, -241_930.88, "Supplier invoice not posted", "Journal"), ("Accruals", -96_250.00, -96_250.00, "", ""), ("VAT control", -vs, -tv, "VAT calculated on the wrong base", "Journal"), ("Payroll control", -48_116.72, -48_116.72, "", ""), ("Suspense", s.amount.sum(), 0.0, "Unallocated items", "Clear")], columns=["account", "ledger", "evidence", "reason", "type"]).round(2)


def workbook(path, fa, v, e, s, L):
    wb = book(); m = "#,##0.00;(#,##0.00);-"; put(wb, "Settings", ["Setting", "Value"], [["Month end", END.to_pydatetime()], ["Tolerance £", TOL], *[[f"Limit: {k}", x] for k, x in LIMIT.items()]])["B2"].number_format = "dd mmm yyyy"
    nf, nv, ne, ns = len(fa) + 1, len(v) + 1, len(e) + 1, len(s) + 1
    put(wb, "Fixed assets", ["Asset", "Category", "Bought", "Cost £", "Life (months)", "Disposed", "Months used", "Accumulated £", "This month £", "Net book value £"], [[a.asset, a.category, a.bought.to_pydatetime(), a.cost, int(a.life), int(a.disposed), f"=(YEAR(Settings!$B$2)-YEAR(C{i}))*12+MONTH(Settings!$B$2)-MONTH(C{i})+1", f"=IF(F{i}=1,0,D{i}*MIN(G{i},E{i})/E{i})", f"=IF(OR(F{i}=1,G{i}>E{i}),0,D{i}/E{i})", f"=IF(F{i}=1,0,D{i}-H{i})"] for i, a in enumerate(fa.itertuples(), 2)], {3: "dd mmm yyyy", 4: m, 8: m, 9: m, 10: m}, first=12)
    put(wb, "VAT lines", ["Reference", "Type", "Net £", "Rate", "VAT posted £", "VAT expected £", "Check"], [[a.ref, a.type, a.net, a.rate, a.vat, f"=ROUND(C{i}*D{i},2)", f'=IF(ABS(E{i}-F{i})>0.01,"Wrong VAT","OK")'] for i, a in enumerate(v.itertuples(), 2)], {3: m, 4: "0%", 5: m, 6: m}, first=12); V = "'VAT lines'!"; sm = lambda c, t: f'=SUMIFS({V}${c}$2:${c}${nv},{V}$B$2:$B${nv},"{t}")'
    put(wb, "VAT return", ["Box", "Amount £"], [["1 VAT due on sales", sm("F", "Sale")], ["3 Total VAT due", "=B2"], ["4 VAT reclaimed on purchases", sm("F", "Purchase")], ["5 Net VAT to pay", "=B3-B4"], ["6 Total sales excluding VAT", sm("C", "Sale").replace("=", "=ROUND(") + ",0)"], ["7 Total purchases excluding VAT", sm("C", "Purchase").replace("=", "=ROUND(") + ",0)"]], {2: m}, first=36)
    put(wb, "Expenses", ["Claim", "Category", "Amount £", "Receipt", "Decision"], [[a.claim, a.category, a.amount, a.receipt, f'=IF(D{i}="No","Return: no receipt",IF(C{i}>INDEX(Settings!$B$4:$B$7,MATCH("Limit: "&B{i},Settings!$A$4:$A$7,0)),"Refer: over limit","Approve"))'] for i, a in enumerate(e.itertuples(), 2)], {3: m}, first=12)
    put(wb, "Suspense", ["Item", "Amount £", "Age (days)", "Matched to", "Action"], [[a.item, a.amount, int(a.age_days), a.match, f'=IF(D{i}<>"","Clear to "&D{i},IF(C{i}>60,"Escalate","Investigate"))'] for i, a in enumerate(s.itertuples(), 2)], {2: m}, 24, 12)
    ev = {"Fixed assets: cost": f"=SUMIFS('Fixed assets'!$D$2:$D${nf},'Fixed assets'!$F$2:$F${nf},0)", "Accumulated depreciation": f"=-SUM('Fixed assets'!$H$2:$H${nf})", "VAT control": "=-'VAT return'!B5"}
    put(wb, "Balance sheet", ["Account", "Ledger £", "Evidence £", "Difference £", "Status", "Reason", "Treatment"], [[a.account, f"=SUM(Suspense!$B$2:$B${ns})" if a.account == "Suspense" else a.ledger, ev.get(a.account, a.evidence), f"=B{i}-C{i}", f'=IF(ABS(D{i})<=Settings!$B$3,"Agreed","Difference")', a.reason, a.type] for i, a in enumerate(L.itertuples(), 2)], {2: m, 3: m, 4: m}, 22, 28); wb.move_sheet("Balance sheet", -6); wb.save(path)


def main():
    fa, v, e, s = simulate(); L = ledger(fa, v, e, s); OUT.mkdir(parents=True, exist_ok=True); workbook(OUT / "month_end_close.xlsx", fa, v, e, s, L); acc, mth = depreciation(fa); L["difference"] = (L.ledger - L.evidence).round(2); d = L[L.difference.abs() > TOL]; j = d[d.type == "Journal"].set_index("account").difference; exp = np.select([e.receipt == "No", e.amount > e.category.map(LIMIT)], ["Return", "Refer"], "Approve"); wrong = (v.vat - np.round(v.net * v.rate, 2)).abs() > .01
    pl = -(mth.sum() + (L.ledger - L.evidence)[4] + (L.ledger - L.evidence)[5]); um = s.match == ""
    M = {"accounts": len(L), "agreed": int((L.difference.abs() <= TOL).sum()), "differences": len(d), "journals": len(j), "depreciation_month": mth.sum(), "disposal_cost": j["Fixed assets: cost"], "prepayment": j["Prepayments"], "creditor": j["Trade creditors"], "profit_effect_before_disposals": pl, "vat_lines": len(v), "vat_wrong": int(wrong.sum()), "vat_error": float((v.vat - np.round(v.net * v.rate, 2)).abs().sum()), "vat_to_pay": -L.set_index("account").evidence["VAT control"], "claims": len(e), "approve": int((exp == "Approve").sum()), "return": int((exp == "Return").sum()), "refer": int((exp == "Refer").sum()), "suspense_items": len(s), "suspense_gross": s.amount.abs().sum(), "suspense_net": s.amount.sum(), "suspense_matched": int((~um).sum()), "suspense_old_unmatched": int((um & (s.age_days > 60)).sum()), "assets": len(fa), "disposals": int(fa.disposed.sum())}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); x = L[L.account != "x"]; c = {"": "#9ab", "Timing": "#c98", "Journal": "#c44", "Clear": "#e9a"}; ax[0].barh(x.account[::-1], x.difference.abs()[::-1], color=[c[k] for k in x.type[::-1]]); ax[0].set_title("Ledger against evidence: difference (£)"); g = s.assign(b=pd.cut(s.age_days, [0, 30, 60, 90, 200], labels=["0-30", "31-60", "61-90", "Over 90"]), m=np.where(um, "Not matched", "Matched")); g.assign(a=g.amount.abs()).pivot_table(index="b", columns="m", values="a", aggfunc="sum", observed=False).plot.bar(stacked=True, ax=ax[1], rot=0, color=["#2b5c8a", "#c44"]); ax[1].set(title="Suspense items by age in days (£, gross)", xlabel=""); ax[1].legend(frameon=False, title=""); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Month-End Close Workbook", "Balances supported and journals needed", M, L, [], chart); return M, L


if __name__ == "__main__":
    m, L = main(); [print(k, round(float(x), 2)) for k, x in m.items()]; print(L.to_string())
