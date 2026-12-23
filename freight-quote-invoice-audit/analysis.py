"""Freight quoting, margin policy and carrier invoice audit (simulated data).

Question: are quotes priced within the margin policy, and are carrier invoices correct before they are paid?
Builds an Excel workbook (quote calculator and invoice audit, all formulas) and checks it against Python.
Run: python freight-quote-invoice-audit/analysis.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402

OUT = HERE / "outputs"

SEED, N = 17, 900
MODES = {"Air": 167, "Road": 333, "Sea LCL": 1000}                       # kg per cubic metre used for chargeable weight
MIN_MARGIN = {"Air": .14, "Road": .12, "Sea LCL": .16}
CARRIERS = ["Carrier A", "Carrier B", "Carrier C", "Carrier D", "Carrier E"]
TOL_GBP, TOL_PCT = 5, .01


def simulate(seed=SEED):
    rng = np.random.default_rng(seed)
    lanes = [(m, z) for m in MODES for z in ("UK-EU", "UK-US", "UK-Asia") if not (m == "Road" and z != "UK-EU")]
    base = {("Air", "UK-EU"): 1.35, ("Air", "UK-US"): 2.6, ("Air", "UK-Asia"): 3.1, ("Road", "UK-EU"): .42, ("Sea LCL", "UK-EU"): .11, ("Sea LCL", "UK-US"): .15, ("Sea LCL", "UK-Asia"): .13}
    card = pd.DataFrame([(c, m, z, round(base[m, z] * rng.uniform(.93, 1.09), 3), round(rng.uniform(25, 60), 2), round(rng.uniform(.10, .19), 3))
                         for c in CARRIERS for m, z in lanes], columns=["carrier", "mode", "lane", "rate_per_kg", "handling", "fuel_pct"])
    k = rng.integers(0, len(card), N); s = card.iloc[k].reset_index(drop=True)
    s.insert(0, "booking", [f"BK{50001 + i}" for i in range(N)])
    s["weight_kg"] = np.round(rng.lognormal(5.6, .7, N), 1); s["volume_m3"] = np.round(s.weight_kg / rng.uniform(90, 600, N), 2)
    s["quoted_kg"] = s.weight_kg.where(rng.random(N) < .12, np.maximum(s.weight_kg, s.volume_m3 * s["mode"].map(MODES))).round(1)   # 12% quoted on actual weight only
    cost = s.quoted_kg * s.rate_per_kg * (1 + s.fuel_pct) + s.handling
    s["quote"] = (cost / (1 - s["mode"].map(MIN_MARGIN) - np.where(rng.random(N) < .10, -rng.uniform(.02, .10, N), rng.uniform(.01, .08, N)))).round(2)
    # carrier invoices, mostly right
    ck = np.maximum(s.weight_kg, s.volume_m3 * s["mode"].map(MODES)).round(1)
    inv = pd.DataFrame({"booking": s.booking, "billed_kg": ck, "billed_rate": s.rate_per_kg, "billed_fuel_pct": s.fuel_pct, "billed_handling": s.handling})
    p = np.where(s.carrier == "Carrier D", .16, .04); err = rng.random(N) < p; kind = rng.choice(["weight", "rate", "fuel"], N); truth = np.where(err, kind, "ok")
    inv.loc[truth == "weight", "billed_kg"] = (ck * rng.uniform(1.1, 1.4, N)).round(1)
    inv.loc[truth == "rate", "billed_rate"] = (s.rate_per_kg * rng.uniform(1.06, 1.2, N)).round(3)
    inv.loc[truth == "fuel", "billed_fuel_pct"] = (s.fuel_pct + rng.uniform(.03, .08, N)).round(3)
    inv["amount"] = (inv.billed_kg * inv.billed_rate * (1 + inv.billed_fuel_pct) + inv.billed_handling).round(2)
    dup = inv.sample(14, random_state=seed); inv = pd.concat([inv, dup], ignore_index=True)
    inv.insert(0, "invoice", [f"INV{9001 + i}" for i in range(len(inv))])
    return card, s, inv, pd.Series(truth, s.booking)


def audit(s, inv):
    s = s.copy(); s["chargeable_kg"] = np.maximum(s.weight_kg, s.volume_m3 * s["mode"].map(MODES)).round(1)
    s["expected_cost"] = (s.chargeable_kg * s.rate_per_kg * (1 + s.fuel_pct) + s.handling).round(2)
    s["margin"] = 1 - s.expected_cost / s.quote; s["min_margin"] = s["mode"].map(MIN_MARGIN)
    s["min_quote"] = s.expected_cost / (1 - s.min_margin); s["below_policy"] = s.margin < s.min_margin - 1e-4
    s["cause"] = np.where(~s.below_policy, "", np.where(s.quoted_kg < s.chargeable_kg - .1, "Quoted on actual, not chargeable, weight", "Discount below policy"))
    a = inv.merge(s[["booking", "carrier", "mode", "lane", "chargeable_kg", "rate_per_kg", "fuel_pct", "expected_cost"]], on="booking")
    a["duplicate"] = a.duplicated("booking"); a["over"] = np.where(a.duplicate, a.amount, a.amount - a.expected_cost)
    bad = (a.over > TOL_GBP) & (a.over > TOL_PCT * a.expected_cost)
    a["result"] = np.select([a.duplicate, ~bad, a.billed_kg > a.chargeable_kg + .1, a.billed_rate > a.rate_per_kg + 1e-6, a.billed_fuel_pct > a.fuel_pct + 1e-6],
                            ["Duplicate invoice", "Pay", "Weight overbilled", "Rate above contract", "Fuel surcharge above contract"], "Query")
    return s, a


def workbook(path, card, s, inv):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook(); H, B = Font(name="Arial", bold=True, color="FFFFFF"), Font(name="Arial"); F = PatternFill("solid", fgColor="1F3B4D"); I = Font(name="Arial", color="0000FF")
    def put(name, head, rows, inputs=()):
        ws = wb.create_sheet(name); ws.append(head); [ws.append(list(r)) for r in rows]
        for r in ws.iter_rows():
            for c in r: c.font = I if c.column in inputs else B
        for c in ws[1]: c.font, c.fill = H, F; ws.column_dimensions[c.column_letter].width = 16
        ws.freeze_panes = "A2"; return ws
    put("Policy", ["Mode", "Kg per m3", "Minimum margin", "", "Tolerance £", "Tolerance %"], [[m, MODES[m], MIN_MARGIN[m]] + (["", TOL_GBP, TOL_PCT] if i == 0 else []) for i, m in enumerate(MODES)], (2, 3, 5, 6))
    put("Rate_Card", ["Key", "Carrier", "Mode", "Lane", "Rate per kg", "Handling", "Fuel %"], [[f"{r.carrier}|{r.mode}|{r.lane}", *r] for r in card.itertuples(index=False)], (5, 6, 7))
    n, k = len(s) + 1, len(card) + 1; rows = []
    look = lambda i, c: f"INDEX(Rate_Card!${c}$2:${c}${k},MATCH(B{i}&\"|\"&C{i}&\"|\"&D{i},Rate_Card!$A$2:$A${k},0))"
    pol = lambda i, c: f"INDEX(Policy!${c}$2:${c}$4,MATCH(C{i},Policy!$A$2:$A$4,0))"
    for i, r in enumerate(s.itertuples(index=False), 2):
        rows.append([r.booking, r.carrier, r.mode, r.lane, r.weight_kg, r.volume_m3, f"=ROUND(MAX(E{i},F{i}*{pol(i, 'B')}),1)",
                     f"=ROUND(G{i}*{look(i, 'E')}*(1+{look(i, 'G')})+{look(i, 'F')},2)", r.quote, f"=1-H{i}/I{i}", f"=ROUND(H{i}/(1-{pol(i, 'C')}),2)",
                     f'=IF(J{i}<{pol(i, "C")}-0.0001,"Below policy","OK")'])
    ws = put("Quotes", ["Booking", "Carrier", "Mode", "Lane", "Weight kg", "Volume m3", "Chargeable kg", "Expected cost £", "Quote £", "Margin", "Minimum quote £", "Check"], rows, (5, 6, 9))
    for r in range(2, n + 1): ws.cell(r, 10).number_format = "0.0%"
    rows = []
    for i, r in enumerate(inv.itertuples(index=False), 2):
        rows.append([r.invoice, r.booking, r.amount, f"=INDEX(Quotes!$H$2:$H${n},MATCH(B{i},Quotes!$A$2:$A${n},0))", f'=IF(COUNTIF(B$2:B{i},B{i})>1,"Yes","No")',
                     f'=IF(E{i}="Yes",C{i},C{i}-D{i})', f'=IF(E{i}="Yes","Hold: duplicate",IF(AND(F{i}>Policy!$E$2,F{i}>Policy!$F$2*D{i}),"Hold: query","Pay"))'])
    put("Invoice_Audit", ["Invoice", "Booking", "Amount £", "Expected £", "Duplicate?", "Over £", "Action"], rows, (3,)); m = len(inv) + 1
    ws = put("Summary", ["Check", "Result"], [["Quotes below margin policy", f'=COUNTIF(Quotes!L2:L{n},"Below policy")'], ["Invoices on hold", f'=COUNTIF(Invoice_Audit!G2:G{m},"Hold*")'],
                                          ["Overbilling held £", f'=SUMIFS(Invoice_Audit!F2:F{m},Invoice_Audit!G2:G{m},"Hold*")']]); ws.column_dimensions["A"].width = 32
    del wb["Sheet"]; wb.move_sheet("Summary", -4); wb.save(path)


def main():
    card, s, inv, truth = simulate(); s, a = audit(s, inv); OUT.mkdir(parents=True, exist_ok=True); workbook(OUT / "quote_and_invoice_audit.xlsx", card, s, inv)
    hold = a[a.result != "Pay"]; under = s[s.below_policy]; err = truth[truth != "ok"]; found = a[(~a.duplicate) & a.booking.isin(err.index) & (a.result != "Pay")]
    car = a.groupby("carrier").agg(invoices=("invoice", "size"), held=("result", lambda x: (x != "Pay").sum()), over_gbp=("over", lambda x: x[a.loc[x.index, "result"] != "Pay"].sum())).reset_index()
    car["held_pct"] = 100 * car.held / car.invoices; wt = under.cause.str.startswith("Quoted")
    M = {"bookings": len(s), "invoices": len(inv), "quotes_below_policy": len(under), "below_policy_weight_basis": int(wt.sum()), "below_policy_discount": int((~wt).sum()),
         "margin_shortfall_gbp": (under.min_quote - under.quote).sum(), "weight_basis_shortfall_gbp": (under.min_quote - under.quote)[wt].sum(), "invoices_held": len(hold), "duplicates": int(a.duplicate.sum()), "overbilled_gbp": hold.over.sum(),
         "invoice_total_gbp": a.amount.sum(), "errors_in_data": len(err), "errors_found": len(found), "false_holds": int((hold.booking.isin(truth[truth == "ok"].index) & ~hold.duplicate).sum()),
         "carrier_d_held_pct": car.set_index("carrier").held_pct["Carrier D"], "carrier_d_share_over_pct": 100 * car.set_index("carrier").over_gbp["Carrier D"] / car.over_gbp.sum(),
         "carrier_d_share_invoices_pct": 100 * car.set_index("carrier").invoices["Carrier D"] / len(a), "others_held_pct": 100 * car[car.carrier != "Carrier D"].held.sum() / car[car.carrier != "Carrier D"].invoices.sum()}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); r = hold.groupby("result").over.sum().sort_values()
        ax[0].barh(r.index, r.values, color="#2b5c8a"); ax[0].set_title("Overbilling held, by reason (£)")
        ax[1].bar(car.carrier, car.held_pct, color=["#c44" if c == "Carrier D" else "#aaa" for c in car.carrier]); ax[1].set_title("Invoices held by carrier (%)")
        fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Freight Quoting and Invoice Audit", "Margin policy and carrier invoice checks", M, car.round(2), [], chart)
    hold[["invoice", "booking", "carrier", "amount", "expected_cost", "over", "result"]].round(2).to_csv(OUT / "invoices_on_hold.csv", index=False)
    return M, car, hold.result.value_counts()


if __name__ == "__main__":
    for r in main(): print(r)
