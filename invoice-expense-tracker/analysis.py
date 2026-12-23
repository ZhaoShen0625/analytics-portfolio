"""Invoice, expense and payment tracker for a small company (simulated data).

Question: which invoices and expenses can be paid, which need a query, and does every payment match a record?
Builds an Excel tracker (all checks are formulas) and tests it against a separate Python version.
Run: python invoice-expense-tracker/analysis.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402

OUT = HERE / "outputs"
SEED, TODAY = 12, pd.Timestamp("2026-12-18")
POLICY = {"Travel": 250, "Meals": 45, "Software": 150, "Equipment": 300, "Training": 400}


def simulate(seed=SEED):
    rng = np.random.default_rng(seed); n = 320; sup = [f"Supplier {c}" for c in "ABCDEFGHJKLMNPQRSTUV"]
    v = pd.DataFrame({"invoice_id": [f"INV-{1001 + i}" for i in range(n)], "supplier": rng.choice(sup, n), "invoice_date": TODAY - pd.to_timedelta(rng.integers(5, 150, n), "D"), "terms_days": rng.choice([14, 30, 45], n, p=[.2, .6, .2])})
    v["supplier_ref"] = [f"{s[-1]}{rng.integers(10000, 99999)}" for s in v.supplier]; v["amount"] = np.round(rng.lognormal(6.4, .9, n), 2); v["po_amount"] = v.amount
    dup = rng.choice(np.arange(40, n), 9, replace=False)                                   # same supplier reference entered twice
    for k in dup:
        o = rng.integers(0, 40); v.loc[k, ["supplier", "supplier_ref", "amount", "po_amount"]] = v.loc[o, ["supplier", "supplier_ref", "amount", "po_amount"]].values
    rest = np.setdiff1d(np.arange(40, n), dup); mis = rng.choice(rest, 14, replace=False); v.loc[mis, "amount"] = (v.po_amount[mis].astype(float) * rng.uniform(1.05, 1.3, 14)).round(2); nop = rng.choice(np.setdiff1d(rest, mis), 11, replace=False); v.loc[nop, "po_amount"] = np.nan
    e = pd.DataFrame({"claim_id": [f"EXP-{501 + i}" for i in range(260)], "employee": [f"Employee {k}" for k in rng.integers(1, 36, 260)], "category": rng.choice(list(POLICY), 260, p=[.35, .35, .12, .1, .08])})
    e["amount"] = (e.category.map(POLICY) * rng.uniform(.1, .98, 260)).round(2); o = rng.choice(260, 17, replace=False); e.loc[o, "amount"] = (e.amount[o] * 0 + e.category[o].map(POLICY) * rng.uniform(1.05, 1.9, 17)).round(2); e["receipt"] = np.where(rng.random(260) < .08, "No", "Yes")
    due = v.invoice_date + pd.to_timedelta(v.terms_days, "D"); paid = (due < TODAY) & (rng.random(n) < .82) & ~v.index.isin(np.r_[mis, nop]) & ~v.index.isin(dup[:6])
    b = v[paid][["invoice_id", "amount"]].rename(columns={"invoice_id": "reference"}).reset_index(drop=True); b["amount"] = b.amount.astype(float); w = rng.choice(len(b), 4, replace=False); b.loc[w, "amount"] = (b.amount[w] + rng.choice([-50, 27, 90], 4)).round(2)
    b = pd.concat([b, pd.DataFrame({"reference": ["INV-9001", "MISC 14", "INV-10O7"], "amount": [410.0, 88.5, 632.1]})], ignore_index=True); b.insert(0, "payment_id", [f"PAY-{7001 + i}" for i in range(len(b))]); return v.astype({"amount": float, "po_amount": float}), e, b


def check(v, e, b):
    v = v.copy(); v["due_date"] = v.invoice_date + pd.to_timedelta(v.terms_days, "D"); v["paid"] = v.invoice_id.map(b.groupby("reference").amount.sum()).fillna(0); v["duplicate"] = v.duplicated(["supplier", "supplier_ref", "amount"])
    v["status"] = np.select([v.duplicate & (v.paid > 0), v.duplicate, (v.paid > 0) & ((v.paid - v.amount).abs() > .01), v.paid > 0, v.po_amount.isna(), (v.amount - v.po_amount) > .01, v.due_date < TODAY], ["Duplicate paid: recover", "Duplicate: do not pay", "Paid wrong amount", "Paid", "Query: no purchase order", "Query: above purchase order", "Overdue: pay now"], "Approved: not yet due")
    v["days_overdue"] = np.where(v.status.str.startswith(("Overdue", "Query")) & (v.due_date < TODAY), (TODAY - v.due_date).dt.days, 0)
    e = e.copy(); e["status"] = np.select([e.receipt == "No", e.amount > e.category.map(POLICY)], ["Hold: no receipt", "Hold: over policy"], "Pay"); b = b.assign(matched=np.where(b.reference.isin(v.invoice_id), "Matched", "No invoice found")); return v, e, b


def workbook(path, v, e, b):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook(); H, B, I, F = Font(name="Arial", bold=True, color="FFFFFF"), Font(name="Arial"), Font(name="Arial", color="0000FF"), PatternFill("solid", fgColor="1F3B4D")
    def put(name, head, rows, inp=(), dates=()):
        ws = wb.create_sheet(name); ws.append(head); [ws.append(r) for r in rows]
        for row in ws.iter_rows():
            for c in row:
                c.font = I if c.column in inp else B
                if c.column in dates and c.row > 1: c.number_format = "dd mmm yyyy"
        for c in ws[1]: c.font, c.fill = H, F; ws.column_dimensions[c.column_letter].width = 18
        ws.freeze_panes = "A2"; return ws
    put("Settings", ["Category", "Policy limit £", "", "Report date"], [[k, x] + (["", TODAY.to_pydatetime()] if i == 0 else []) for i, (k, x) in enumerate(POLICY.items())], (2, 4), (4,)); nv, nb, ne = len(v) + 1, len(b) + 1, len(e) + 1
    st = lambda i: (f'=IF(J{i}="Yes",IF(I{i}>0,"Duplicate paid: recover","Duplicate: do not pay"),IF(I{i}>0,IF(ABS(I{i}-F{i})>0.01,"Paid wrong amount","Paid"),IF(G{i}="","Query: no purchase order",IF(F{i}-G{i}>0.01,"Query: above purchase order",IF(H{i}<Settings!$D$2,"Overdue: pay now","Approved: not yet due")))))')
    put("Invoices", ["Invoice", "Supplier", "Supplier ref", "Invoice date", "Terms (days)", "Amount £", "Purchase order £", "Due date", "Paid £", "Duplicate?", "Status", "Days overdue"],
        [[r.invoice_id, r.supplier, r.supplier_ref, r.invoice_date.to_pydatetime(), int(r.terms_days), r.amount, None if np.isnan(r.po_amount) else r.po_amount, f"=D{i}+E{i}", f"=SUMIFS(Payments!$C$2:$C${nb},Payments!$B$2:$B${nb},A{i})", f'=IF(COUNTIFS(B$2:B{i},B{i},C$2:C{i},C{i},F$2:F{i},F{i})>1,"Yes","No")', st(i), f'=IF(AND(OR(LEFT(K{i},7)="Overdue",LEFT(K{i},5)="Query"),H{i}<Settings!$D$2),Settings!$D$2-H{i},0)'] for i, r in enumerate(v.itertuples(), 2)], (4, 5, 6, 7), (4, 8))
    put("Expenses", ["Claim", "Employee", "Category", "Amount £", "Receipt", "Status"], [[r.claim_id, r.employee, r.category, r.amount, r.receipt, f'=IF(E{i}="No","Hold: no receipt",IF(D{i}>INDEX(Settings!$B$2:$B$6,MATCH(C{i},Settings!$A$2:$A$6,0)),"Hold: over policy","Pay"))'] for i, r in enumerate(e.itertuples(), 2)], (4, 5))
    put("Payments", ["Payment", "Reference", "Amount £", "Check"], [[r.payment_id, r.reference, r.amount, f'=IF(COUNTIF(Invoices!$A$2:$A${nv},B{i})>0,"Matched","No invoice found")'] for i, r in enumerate(b.itertuples(), 2)], (2, 3))
    lab = ["Paid", "Approved: not yet due", "Overdue: pay now", "Query: no purchase order", "Query: above purchase order", "Duplicate: do not pay", "Duplicate paid: recover", "Paid wrong amount"]
    rows = [[k, f"=COUNTIF(Invoices!$K$2:$K${nv},A{i})", f"=SUMIFS(Invoices!$F$2:$F${nv},Invoices!$K$2:$K${nv},A{i})"] for i, k in enumerate(lab, 2)] + [["Expense claims on hold", f'=COUNTIF(Expenses!$F$2:$F${ne},"Hold*")', f'=SUMIFS(Expenses!$D$2:$D${ne},Expenses!$F$2:$F${ne},"Hold*")'], ["Payments with no invoice", f'=COUNTIF(Payments!$D$2:$D${nb},"No invoice found")', f'=SUMIFS(Payments!$C$2:$C${nb},Payments!$D$2:$D${nb},"No invoice found")']]
    ws = put("Summary", ["Status", "Count", "Value £"], rows); ws.column_dimensions["A"].width = 32
    for i in range(2, len(rows) + 2): ws.cell(i, 3).number_format = "£#,##0.00"
    del wb["Sheet"]; wb.move_sheet("Summary", -4); wb.save(path)


def main():
    v0, e0, b0 = simulate(); v, e, b = check(v0, e0, b0); OUT.mkdir(parents=True, exist_ok=True); workbook(OUT / "invoice_expense_tracker.xlsx", v0, e0, b0); s = v.groupby("status").amount.agg(["size", "sum"]); q = v[~v.status.isin(["Paid", "Approved: not yet due", "Overdue: pay now"])]; od = v[v.status.str.startswith("Overdue")]; h = e[e.status != "Pay"]; g = lambda k, c: s.loc[k, c] if k in s.index else 0
    M = {"invoices": len(v), "invoice_value_gbp": v.amount.sum(), "claims": len(e), "payments": len(b), "exceptions": len(q), "exception_value_gbp": q.amount.sum(), "ready_or_done_pct": 100 * (1 - len(q) / len(v)), "duplicates_stopped": int(g("Duplicate: do not pay", "size")), "duplicates_stopped_gbp": g("Duplicate: do not pay", "sum"), "duplicates_paid": int(g("Duplicate paid: recover", "size")), "duplicates_paid_gbp": g("Duplicate paid: recover", "sum"),
         "no_po": int(g("Query: no purchase order", "size")), "above_po": int(g("Query: above purchase order", "size")), "wrong_amount": int(g("Paid wrong amount", "size")), "overdue": len(od), "overdue_gbp": od.amount.sum(), "overdue_over_30": int((od.days_overdue > 30).sum()), "claims_held": len(h), "claims_held_gbp": h.amount.sum(), "no_receipt": int((e.status == "Hold: no receipt").sum()), "over_policy": int((e.status == "Hold: over policy").sum()), "unmatched_payments": int((b.matched != "Matched").sum())}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); x = s["size"].drop("Paid").sort_values(); ax[0].barh(x.index, x.values, color=["#69c" if k.startswith(("Approved", "Overdue")) else "#c44" for k in x.index]); ax[0].set_title("Unpaid invoices and exceptions (count)")
        a = pd.cut(od.days_overdue, [0, 15, 30, 60, 200], labels=["1-15", "16-30", "31-60", "Over 60"]); od.groupby(a, observed=False).amount.sum().plot.bar(ax=ax[1], rot=0, color="#2b5c8a"); ax[1].set(title="Overdue and clear to pay, by days late (£)", xlabel=""); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Invoice and Expense Tracker", "What can be paid and what needs a query", M, s.reset_index().round(2), [], chart); q[["invoice_id", "supplier", "amount", "status", "days_overdue"]].to_csv(OUT / "invoice_exceptions.csv", index=False); return M, s


if __name__ == "__main__":
    for r in main(): print(r)
