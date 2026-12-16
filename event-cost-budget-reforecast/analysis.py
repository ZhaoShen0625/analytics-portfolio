"""Department cost budgets, monthly variance reporting and a Q3 reforecast for a global live-events business.

Case study with simulated data (fictional company running a 24-event international calendar).
Question: departments are £m over budget at the end of September. How much of that is real overspend,
how much is timing that will reverse, and what will the full year land at?
Also writes a formula-driven Excel model (outputs/budget_reforecast_model.xlsx).
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import save  # noqa: E402

OUT = Path(__file__).parent / "outputs"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
EVENTS_BUDGET = np.array([0, 0, 2, 3, 3, 3, 3, 2, 3, 2, 2, 1])          # 24 events
EVENTS_ACTUAL = EVENTS_BUDGET.copy(); EVENTS_ACTUAL[3] -= 1              # April event cancelled
YTD = 9                                                                  # actuals to end of September
FX_BUDGET, FX_ACTUAL = 1.30, 1.24                                        # USD per GBP; GBP weakened from April
FX_FROM = 3

# department: fixed £m per month, variable £m per event, USD share of cost, price uplift from May
DEPTS = pd.DataFrame([
    ("Event Operations",      0.55, 1.10, 0.35, 0.00),
    ("Logistics & Freight",   0.30, 1.60, 0.60, 0.12),   # fuel surcharge
    ("TV Production",         0.70, 0.90, 0.30, 0.00),
    ("Broadcast Technology",  0.60, 0.35, 0.20, 0.00),
    ("Marketing",             0.40, 0.25, 0.15, 0.00),
    ("Hospitality",           0.20, 0.80, 0.40, 0.06),   # catering and venue inflation
    ("Licensing & Commercial",0.35, 0.05, 0.10, 0.00),
    ("Corporate & IT",        0.90, 0.00, 0.05, 0.00)],
    columns=["dept", "fixed", "per_event", "usd_share", "price_uplift"])
# items recorded in the variance log
MKT_DEFERRED = {4: -0.9, 5: -0.9}           # Q2 campaign moved to Q4 (May, Jun): timing
MKT_CATCHUP = {9: 0.9, 10: 0.9}             # spent in Oct and Nov
ONE_OFF = {("TV Production", 6): 1.5}       # camera upgrade brought forward, July
CANCEL_FEE = {("Event Operations", 3): 0.4} # cancellation fees for the April event


def budget():
    b = np.outer(DEPTS.fixed, np.ones(12)) + np.outer(DEPTS.per_event, EVENTS_BUDGET)
    return pd.DataFrame(b, index=DEPTS.dept, columns=MONTHS)


def components(n_months=12, events=EVENTS_ACTUAL, fx=FX_ACTUAL, with_timing=True, seed=3):
    """Actual cost by driver, built as budget plus each logged driver (so the bridge reconciles exactly)."""
    rng = np.random.default_rng(seed)
    B = budget().values[:, :n_months]
    comp = {k: np.zeros_like(B) for k in ["volume", "fx", "price", "timing", "one_off", "other"]}
    for i, d in DEPTS.iterrows():
        for m in range(n_months):
            vol = d.per_event * (events[m] - EVENTS_BUDGET[m])
            base = B[i, m] + vol
            price = d.per_event * events[m] * d.price_uplift if m >= 4 else 0.0
            fxe = (base + price) * d.usd_share * (FX_BUDGET / fx - 1) if m >= FX_FROM else 0.0
            comp["volume"][i, m] = vol
            comp["price"][i, m] = price
            comp["fx"][i, m] = fxe
            comp["one_off"][i, m] = ONE_OFF.get((d.dept, m), 0) + CANCEL_FEE.get((d.dept, m), 0)
            if d.dept == "Marketing" and with_timing:
                comp["timing"][i, m] = MKT_DEFERRED.get(m, 0) + MKT_CATCHUP.get(m, 0)
            comp["other"][i, m] = rng.normal(0, 0.02) * B[i, m]
    return B, comp


def run():
    Bdf = budget()
    B9, comp9 = components(YTD)
    A9 = B9 + sum(comp9.values())
    actual = pd.DataFrame(A9, index=DEPTS.dept, columns=MONTHS[:YTD])
    ytd = pd.DataFrame({"budget": B9.sum(1), "actual": A9.sum(1)}, index=DEPTS.dept)
    for k, v in comp9.items():
        ytd[k] = v.sum(1)
    ytd["variance"] = ytd.actual - ytd.budget
    ytd["variance_pct"] = ytd.variance / ytd.budget
    ytd["rag"] = np.where(ytd.variance_pct.abs() > .05, "Red", np.where(ytd.variance_pct.abs() > .02, "Amber", "Green"))
    # Reforecast Oct-Dec: calendar volumes known, current FX rate held, price uplift continues, Marketing catch-up
    B12, comp12 = components(12, seed=3)
    rest = {k: v[:, YTD:].sum(1) for k, v in comp12.items() if k != "other"}
    rf_rest = B12[:, YTD:].sum(1) + sum(rest.values())
    fy = pd.DataFrame({"budget": B12.sum(1), "outturn": A9.sum(1) + rf_rest}, index=DEPTS.dept)
    fy["variance"] = fy.outturn - fy.budget
    fy_bridge = {k: comp9[k].sum() + (rest[k].sum() if k in rest else 0) for k in comp9}
    tot = ytd[["budget", "actual", "variance"]].sum()
    hedge_saving = fy_bridge["fx"] - comp9["fx"].sum()          # Q4 FX cost avoidable with a forward at budget rate

    def chart(path):
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        keys = ["volume", "price", "fx", "one_off", "timing", "other"]
        labels = ["Volume (cancelled event)", "Price (fuel, hospitality)", "FX (weaker £)", "One-offs", "Timing (Marketing)", "Other"]
        vals = [comp9[k].sum() for k in keys]
        fig, ax = plt.subplots(figsize=(8.5, 4))
        cum = 0
        for i, (l, v) in enumerate(zip(labels, vals)):
            ax.bar(i, v, bottom=cum if v >= 0 else cum + v, color="#c0504d" if v > 0 else "#4f81bd")
            ax.text(i, cum + v + (0.15 if v >= 0 else -0.35), f"{v:+.1f}", ha="center", fontsize=8)
            cum += v
        ax.bar(len(vals), cum, color="#7f7f7f"); ax.text(len(vals), cum + .15, f"{cum:+.1f}", ha="center", fontsize=8)
        ax.set_xticks(range(len(vals) + 1)); ax.set_xticklabels(labels + ["YTD variance"], rotation=20, ha="right", fontsize=8)
        ax.axhline(0, color="k", lw=.6); ax.set_ylabel("£m vs budget (Jan–Sep)")
        ax.set_title("Year-to-date cost variance by driver (case study)")
        fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)

    metrics = {
        "fy_budget": B12.sum(), "ytd_budget": tot.budget, "ytd_actual": tot.actual, "ytd_variance": tot.variance,
        "ytd_variance_pct": tot.variance / tot.budget,
        **{f"ytd_{k}": comp9[k].sum() for k in comp9},
        "ytd_underlying_overspend": comp9["fx"].sum() + comp9["price"].sum() + comp9["one_off"].sum() + comp9["other"].sum(),
        "red_departments": int((ytd.rag == "Red").sum()),
        "fy_outturn": fy.outturn.sum(), "fy_variance": fy.variance.sum(), "fy_variance_pct": fy.variance.sum() / B12.sum(),
        **{f"fy_{k}": fy_bridge[k] for k in fy_bridge},
        "q4_fx_cost_avoidable_by_hedge": hedge_saving,
        "logistics_fy_variance": fy.loc["Logistics & Freight", "variance"]}
    ev = ytd.reset_index().round(3)
    d = save(OUT, "Department Cost Budget, Variance Reporting and Q3 Reforecast",
             f"YTD costs look on budget (£{tot.variance:+.1f}m) only because a cancelled event (£{comp9['volume'].sum():.1f}m) and deferred "
             f"marketing (£{comp9['timing'].sum():.1f}m) offset £{comp9['fx'].sum()+comp9['price'].sum()+comp9['one_off'].sum()+comp9['other'].sum():.1f}m "
             f"of underlying overspend; FY outturn £{fy.outturn.sum():.1f}m, "
             f"£{fy.variance.sum():+.1f}m vs £{B12.sum():.1f}m budget.", metrics, ev, [], chart,
             {"full_year": fy.reset_index().round(3).to_dict("records"),
              "note": "Fictional company and simulated data."})
    write_excel(Bdf, actual)
    return d, ytd, fy


def write_excel(Bdf, actual):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.formatting.rule import CellIsRule
    from openpyxl.styles import PatternFill
    wb = Workbook(); blue = Font(name="Arial", color="0000FF"); bold = Font(name="Arial", bold=True)
    gbp, pct = '£#,##0.00"m";(£#,##0.00"m");-', "0.0%"
    n = len(DEPTS); cols = [chr(ord("B") + i) for i in range(12)]

    ws = wb.active; ws.title = "Inputs"
    ws["A1"] = "Inputs (blue = input). Fictional live-events business, £m"; ws["A1"].font = bold
    ws["A3"], ws["B3"] = "Budget FX rate (USD per GBP)", FX_BUDGET
    ws["A4"], ws["B4"] = "Current FX rate (USD per GBP)", FX_ACTUAL
    ws["A6"], ws["B6"], ws["C6"], ws["D6"], ws["E6"] = "Department", "Fixed per month", "Cost per event", "USD share", "Price uplift"
    for i, d in DEPTS.iterrows():
        r = 7 + i
        ws.cell(r, 1, d.dept)
        for j, v in enumerate([d.fixed, d.per_event, d.usd_share, d.price_uplift], start=2):
            c = ws.cell(r, j, v); c.font = blue; c.number_format = gbp if j < 4 else pct
    ws["A16"] = "Events per month (budget calendar)"; ws["A17"] = "Events per month (current calendar)"
    for m in range(12):
        ws.cell(15, 2 + m, MONTHS[m]).font = bold
        ws.cell(16, 2 + m, int(EVENTS_BUDGET[m])).font = blue
        ws.cell(17, 2 + m, int(EVENTS_ACTUAL[m])).font = blue
    ws["A19"], ws["B19"] = "Marketing catch-up in Oct–Dec (deferred Q2 campaign)", sum(MKT_CATCHUP.values())
    for c in ("B3", "B4", "B19"): ws[c].font = blue
    ws["B19"].number_format = gbp
    ws.column_dimensions["A"].width = 46

    b = wb.create_sheet("Budget")
    b["A1"] = "Budget = fixed + cost per event x budgeted events"; b["A1"].font = bold
    b.cell(2, 1, "Department").font = bold
    for m in range(12): b.cell(2, 2 + m, MONTHS[m]).font = bold
    b.cell(2, 14, "Full year").font = bold
    for i in range(n):
        r = 3 + i; b.cell(r, 1, f"=Inputs!A{7+i}")
        for m, col in enumerate(cols):
            b[f"{col}{r}"] = f"=Inputs!$B${7+i}+Inputs!$C${7+i}*Inputs!{col}$16"; b[f"{col}{r}"].number_format = gbp
        b.cell(r, 14, f"=SUM(B{r}:M{r})").number_format = gbp
    b.cell(3 + n, 1, "Total").font = bold
    for col in cols + ["N"]:
        b[f"{col}{3+n}"] = f"=SUM({col}3:{col}{2+n})"; b[f"{col}{3+n}"].number_format = gbp

    a = wb.create_sheet("Actuals")
    a["A1"] = "Actual cost Jan–Sep (from the ledger; simulated)"; a["A1"].font = bold
    a.cell(2, 1, "Department").font = bold
    for m in range(YTD): a.cell(2, 2 + m, MONTHS[m]).font = bold
    for i, (dept, row) in enumerate(actual.iterrows()):
        a.cell(3 + i, 1, dept)
        for m in range(YTD):
            c = a.cell(3 + i, 2 + m, round(float(row.iloc[m]), 4)); c.font = blue; c.number_format = gbp

    rp = wb.create_sheet("YTD report")
    hdr = ["Department", "YTD budget", "YTD actual", "Variance", "Variance %", "RAG"]
    for j, h in enumerate(hdr, start=1): rp.cell(1, j, h).font = bold
    for i in range(n):
        r = 2 + i
        rp.cell(r, 1, f"=Budget!A{3+i}")
        rp.cell(r, 2, f"=SUM(Budget!B{3+i}:J{3+i})").number_format = gbp
        rp.cell(r, 3, f"=SUM(Actuals!B{3+i}:J{3+i})").number_format = gbp
        rp.cell(r, 4, f"=C{r}-B{r}").number_format = gbp
        rp.cell(r, 5, f"=IF(B{r}=0,0,D{r}/B{r})").number_format = pct
        rp.cell(r, 6, f'=IF(ABS(E{r})>0.05,"Red",IF(ABS(E{r})>0.02,"Amber","Green"))')
    t = 2 + n
    rp.cell(t, 1, "Total").font = bold
    for j, col in ((2, "B"), (3, "C"), (4, "D")):
        rp.cell(t, j, f"=SUM({col}2:{col}{t-1})").number_format = gbp
    rp.cell(t, 5, f"=D{t}/B{t}").number_format = pct
    rp.conditional_formatting.add(f"F2:F{t-1}", CellIsRule(operator="equal", formula=['"Red"'], fill=PatternFill("solid", fgColor="F4CCCC")))
    rp.column_dimensions["A"].width = 26

    rf = wb.create_sheet("Reforecast")
    hdr = ["Department", "YTD actual", "Oct–Dec budget", "Oct–Dec reforecast", "FY outturn", "FY budget", "FY variance"]
    for j, h in enumerate(hdr, start=1): rf.cell(1, j, h).font = bold
    for i in range(n):
        r, ir = 2 + i, 7 + i
        rf.cell(r, 1, f"=Budget!A{3+i}")
        rf.cell(r, 2, f"='YTD report'!C{r}").number_format = gbp
        rf.cell(r, 3, f"=SUM(Budget!K{3+i}:M{3+i})").number_format = gbp
        # remaining months: calendar volume, price uplift on event costs, FX at current rate on the USD share
        vol = f"(3*Inputs!$B${ir}+Inputs!$C${ir}*SUM(Inputs!K$17:M$17)*(1+Inputs!$E${ir}))"
        extra = '+IF(A{r}="Marketing",Inputs!$B$19,0)'.format(r=r)
        rf.cell(r, 4, f"={vol}*(1+Inputs!$D${ir}*(Inputs!$B$3/Inputs!$B$4-1)){extra}").number_format = gbp
        rf.cell(r, 5, f"=B{r}+D{r}").number_format = gbp
        rf.cell(r, 6, f"=Budget!N{3+i}").number_format = gbp
        rf.cell(r, 7, f"=E{r}-F{r}").number_format = gbp
    rf.cell(t, 1, "Total").font = bold
    for col in "BCDEFG":
        rf[f"{col}{t}"] = f"=SUM({col}2:{col}{t-1})"; rf[f"{col}{t}"].number_format = gbp
    rf.column_dimensions["A"].width = 26
    for sh in wb.worksheets:
        for row in sh.iter_rows():
            for c in row:
                if c.font.color is None or c.font.color.rgb in (None, "FF000000"):
                    c.font = Font(name="Arial", bold=c.font.bold)
    OUT.mkdir(exist_ok=True); wb.save(OUT / "budget_reforecast_model.xlsx")


if __name__ == "__main__":
    import json
    d, ytd, fy = run()
    print(d["headline"]); print(json.dumps(d["metrics"], indent=1)); print(ytd.round(2)); print(fy.round(2))
