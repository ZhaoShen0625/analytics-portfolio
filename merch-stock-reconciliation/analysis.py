"""Merchandising Stock Reconciliation, Sell-Through and ERP Code Migration (simulated data).

Question: do the ERP and the 3PL warehouse agree on stock, what explains the gaps, which products in the
latest drop are selling through, and is the legacy-to-new SKU mapping safe to migrate?

Outputs an Excel workbook built with lookups, SUMIFS and IF flags (outputs/stock_reconciliation.xlsx),
plus a written SOP for the weekly check (SOP.md).

Run:  python merch-stock-reconciliation/analysis.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import save, plt  # noqa: E402

OUT = HERE / "outputs"
SEED = 21
CATS = {"LEG": ("Leggings", 48), "BRA": ("Sports bras", 34), "TOP": ("Tops", 30), "SHO": ("Shorts", 28), "JKT": ("Outerwear", 85)}
COLOURS = ["BLK", "NVY", "SGE", "MCH"]
SIZES = ["XS", "S", "M", "L", "XL"]
SIZE_W = np.array([0.12, 0.24, 0.30, 0.22, 0.12])
ESCALATE_UNITS, ESCALATE_VALUE = 10, 250      # unexplained gaps at or above either threshold are escalated


def simulate(seed=SEED):
    rng = np.random.default_rng(seed)
    rows = []
    for cat, (name, price) in CATS.items():
        for s in range(1, 9):
            style = f"{cat}{s:03d}"
            drop = "Autumn drop" if s >= 6 else "Core"
            for c in rng.choice(COLOURS, 3 if drop == "Core" else 2, replace=False):
                for z, w in zip(SIZES, SIZE_W):
                    rows.append((f"{style}-{c}-{z}", style, name, drop, c, z, price, w))
    pm = pd.DataFrame(rows, columns=["sku", "style", "category", "drop", "colour", "size", "rrp", "size_w"])
    n = len(pm)
    pm["ean"] = (5060000000000 + rng.choice(10**6, n, replace=False)).astype(str)
    pm["unit_cost"] = (pm.rrp * 0.32).round(2)

    # true physical stock and the two systems' views of it
    true = np.round(rng.gamma(2.0, 30, n) * pm.size_w * 4).astype(int)
    erp = true.copy()
    tpl = true.copy()
    recv = pd.DataFrame(columns=["po", "sku", "qty"])
    # 1. receipts booked at the 3PL in the last 3 days but not yet in the ERP (timing)
    ri = rng.choice(n, 22, replace=False)
    rq = rng.integers(12, 60, 22)
    tpl[ri] += rq
    recv = pd.DataFrame({"po": [f"PO-{7100 + i}" for i in range(22)], "sku": pm.sku.values[ri], "qty": rq, "status": "Received, not booked in ERP"})
    # 2. customer returns restocked at the 3PL, not yet processed in the ERP
    ti = rng.choice(np.setdiff1d(np.arange(n), ri), 35, replace=False)
    tq = rng.integers(1, 6, 35)
    tpl[ti] += tq
    rets = pd.DataFrame({"return_id": [f"RT-{3300 + i}" for i in range(35)], "sku": pm.sku.values[ti], "qty": tq})
    # 3. 3PL file keyed by EAN; a few EANs were keyed wrongly at the 3PL so lines fail the lookup
    tpl_ean = pm.ean.values.copy()
    bad = rng.choice(np.setdiff1d(np.arange(n), np.r_[ri, ti]), 6, replace=False)
    tpl_ean[bad] = [e[:-1] + str((int(e[-1]) + 1) % 10) for e in tpl_ean[bad]]
    # 4. genuine unexplained differences (picking errors, damages, shrinkage)
    ui = rng.choice(np.setdiff1d(np.arange(n), np.r_[ri, ti, bad]), 18, replace=False)
    tpl[ui] += rng.choice([-1, 1], 18, p=[0.8, 0.2]) * rng.integers(1, 30, 18)
    tpl = np.maximum(tpl, 0)
    erp_df = pd.DataFrame({"sku": pm.sku, "erp_on_hand": erp,
                           "last_updated": np.where(rng.random(n) < 0.04, "2026-10-02", "2026-12-14")})
    tpl_df = pd.DataFrame({"ean": tpl_ean, "tpl_on_hand": tpl})

    # in-transit purchase orders
    k = 60
    pi = rng.choice(n, k, replace=False)
    eta = rng.choice(pd.date_range("2026-12-01", "2027-02-15").strftime("%Y-%m-%d"), k)
    eta = np.where(rng.random(k) < 0.08, None, eta)
    po = pd.DataFrame({"po": [f"PO-{7300 + i}" for i in range(k)], "sku": pm.sku.values[pi],
                       "qty": rng.integers(40, 200, k), "eta": eta, "status": "In transit"})

    # 8 weeks of sales; autumn-drop styles have mixed demand
    rate = np.where(pm["drop"] == "Core", 1.0, 1.0) * pm.size_w * 40
    style_pop = pm["style"].map(dict(zip(pm["style"].unique(), rng.lognormal(0, 0.6, pm["style"].nunique())))).values
    sold = rng.poisson(rate * style_pop * 8 / 4)
    pm["units_sold_8w"] = sold
    pm["initial_buy"] = np.where(pm["drop"] == "Autumn drop", np.round(pm.size_w * 220 * rng.uniform(0.9, 1.1, n)).astype(int), 0)
    sales = pm[["sku", "units_sold_8w"]].copy()

    # legacy -> new ERP code mapping for the migration
    mp = pd.DataFrame({"legacy_sku": pm.sku, "new_sku": ["OA-" + s.replace("-", "") for s in pm.sku]})
    unm = rng.choice(n, 5, replace=False)
    mp.loc[unm, "new_sku"] = None
    dup_src = rng.choice(np.setdiff1d(np.arange(n), unm), 3, replace=False)
    extra = mp.iloc[dup_src].copy()
    extra["new_sku"] = extra.new_sku.str[:-1] + "X"                   # same legacy code mapped twice
    clash = rng.choice(np.setdiff1d(np.arange(n), np.r_[unm, dup_src]), 4, replace=False)
    mp.loc[clash[2:], "new_sku"] = mp.loc[clash[:2], "new_sku"].values   # two legacy codes collapse to one new code
    mp = pd.concat([mp, extra], ignore_index=True)
    return pm, erp_df, tpl_df, recv, rets, po, sales, mp


def reconcile(pm, erp, tpl, recv, rets):
    t = tpl.merge(pm[["ean", "sku"]], on="ean", how="left")
    lookup_fail = t[t.sku.isna()]
    r = erp.merge(t.dropna(subset=["sku"])[["sku", "tpl_on_hand"]], on="sku", how="left")
    r["tpl_on_hand"] = r.tpl_on_hand.fillna(0).astype(int)
    r["diff"] = r.tpl_on_hand - r.erp_on_hand
    r = r.merge(recv.groupby("sku").qty.sum().rename("receipts_pending"), on="sku", how="left") \
         .merge(rets.groupby("sku").qty.sum().rename("returns_pending"), on="sku", how="left").fillna({"receipts_pending": 0, "returns_pending": 0})
    r["explained"] = r.receipts_pending + r.returns_pending
    r["unexplained"] = r["diff"] - r.explained
    r = r.merge(pm[["sku", "unit_cost"]], on="sku")
    r["unexplained_value"] = (r.unexplained * r.unit_cost).round(2)
    missing_in_tpl = set(pm.sku) - set(t.sku.dropna())
    r["cause"] = np.select(
        [r.sku.isin(missing_in_tpl), r["diff"] == 0, r.unexplained == 0, r.explained > 0],
        ["EAN lookup failed at 3PL", "Matched", np.where(r.receipts_pending > 0, "Timing: receipt not booked", "Returns not processed"),
         "Partly explained"], "Unexplained")
    r["action"] = np.select(
        [r.cause == "EAN lookup failed at 3PL",
         (r.unexplained.abs() >= ESCALATE_UNITS) | (r.unexplained_value.abs() >= ESCALATE_VALUE),
         r.cause.str.startswith(("Timing", "Returns")), r.unexplained != 0],
        ["Fix EAN in 3PL file, then re-run", "Escalate to warehouse: count request", "Book in ERP", "Monitor next week"], "No action")
    r["stale_erp_record"] = r.last_updated < "2026-11-14"
    return r, lookup_fail


def sell_through(pm):
    d = pm[pm["drop"] == "Autumn drop"].copy()
    g = d.groupby(["style", "category"]).agg(bought=("initial_buy", "sum"), sold=("units_sold_8w", "sum")).reset_index()
    g["sold"] = np.minimum(g.sold, g.bought)
    g["on_hand"] = g.bought - g.sold
    g["sell_through_pct"] = 100 * g.sold / g.bought
    g["weeks_cover"] = np.where(g.sold > 0, g.on_hand / (g.sold / 8), np.inf)
    g["flag"] = np.select([g.sell_through_pct >= 70, g.sell_through_pct < 25], ["Fast: reorder / protect sizes", "Slow: review markdown"], "On track")
    return g.sort_values("sell_through_pct", ascending=False)


def mapping_checks(mp, pm):
    dup_legacy = mp[mp.legacy_sku.duplicated(keep=False)]
    unmapped = mp[mp.new_sku.isna()]
    many_to_one = mp.dropna().groupby("new_sku").legacy_sku.nunique()[lambda s: s > 1]
    missing = set(pm.sku) - set(mp.legacy_sku)
    return {"rows": len(mp), "legacy_codes": int(mp.legacy_sku.nunique()), "unmapped": len(unmapped),
            "legacy_mapped_twice": int(dup_legacy.legacy_sku.nunique()), "new_codes_shared": len(many_to_one),
            "skus_missing_from_map": len(missing)}, unmapped, dup_legacy, many_to_one


def build_workbook(path, pm, erp, tpl, recv, rets, po, st, mapping):
    from openpyxl import Workbook
    from openpyxl.formatting.rule import CellIsRule, FormulaRule
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    hdr = Font(name="Arial", bold=True, color="FFFFFF"); fill = PatternFill("solid", fgColor="1F3B4D")
    blue = Font(name="Arial", color="0000FF"); base = Font(name="Arial")

    def sheet(name, df, widths=None, input_cols=()):
        ws = wb.create_sheet(name)
        ws.append(list(df.columns))
        for c in ws[1]:
            c.font, c.fill = hdr, fill
        for row in df.itertuples(index=False):
            ws.append([None if (isinstance(v, float) and np.isnan(v)) else v for v in row])
        for col in range(1, df.shape[1] + 1):
            ws.column_dimensions[get_column_letter(col)].width = (widths or {}).get(col, 14)
            for r in range(2, len(df) + 2):
                ws.cell(r, col).font = blue if df.columns[col - 1] in input_cols else base
        ws.freeze_panes = "A2"
        return ws

    sheet("Product_Master", pm[["sku", "ean", "style", "category", "drop", "colour", "size", "rrp", "unit_cost"]], {1: 16, 2: 16})
    sheet("ERP_Stock", erp, input_cols=("erp_on_hand",))
    sheet("3PL_Stock", tpl, {1: 16}, input_cols=("tpl_on_hand",))
    sheet("Receipts_Pending", recv[["po", "sku", "qty", "status"]], {4: 28}, input_cols=("qty",))
    sheet("Returns_Pending", rets, input_cols=("qty",))
    sheet("In_Transit", po, input_cols=("qty",))

    # reconciliation sheet: every number after the SKU is a formula
    ws = wb.create_sheet("Stock_Recon", 0)
    cols = ["SKU", "EAN", "Unit cost", "ERP on hand", "3PL on hand", "Difference", "Receipts pending", "Returns pending",
            "Unexplained", "Unexplained value (£)", "Cause", "Action", "In transit"]
    ws.append(cols)
    for c in ws[1]:
        c.font, c.fill = hdr, fill
        c.alignment = Alignment(wrap_text=True)
    n = len(erp)
    np_, ne, nr, nt, ni = len(pm) + 1, len(erp) + 1, len(recv) + 1, len(rets) + 1, len(po) + 1
    for i, sku in enumerate(erp.sku, start=2):
        ws.cell(i, 1, sku).font = base
        f = {
            2: f"=INDEX(Product_Master!$B$2:$B${np_},MATCH(A{i},Product_Master!$A$2:$A${np_},0))",
            3: f"=INDEX(Product_Master!$I$2:$I${np_},MATCH(A{i},Product_Master!$A$2:$A${np_},0))",
            4: f"=INDEX(ERP_Stock!$B$2:$B${ne},MATCH(A{i},ERP_Stock!$A$2:$A${ne},0))",
            5: f'=IFERROR(INDEX(\'3PL_Stock\'!$B$2:$B${len(tpl)+1},MATCH(B{i},\'3PL_Stock\'!$A$2:$A${len(tpl)+1},0)),"NOT FOUND")',
            6: f'=IF(ISNUMBER(E{i}),E{i}-D{i},"")',
            7: f"=SUMIFS(Receipts_Pending!$C$2:$C${nr},Receipts_Pending!$B$2:$B${nr},A{i})",
            8: f"=SUMIFS(Returns_Pending!$C$2:$C${nt},Returns_Pending!$B$2:$B${nt},A{i})",
            9: f'=IF(ISNUMBER(F{i}),F{i}-G{i}-H{i},"")',
            10: f'=IF(ISNUMBER(I{i}),I{i}*C{i},"")',
            11: (f'=IF(NOT(ISNUMBER(E{i})),"EAN lookup failed at 3PL",IF(F{i}=0,"Matched",IF(I{i}=0,'
                 f'IF(G{i}>0,"Timing: receipt not booked","Returns not processed"),IF(G{i}+H{i}>0,"Partly explained","Unexplained"))))'),
            12: (f'=IF(K{i}="EAN lookup failed at 3PL","Fix EAN in 3PL file, then re-run",'
                 f'IF(AND(ISNUMBER(I{i}),OR(ABS(I{i})>=Thresholds!$B$2,ABS(J{i})>=Thresholds!$B$3)),"Escalate to warehouse: count request",'
                 f'IF(OR(K{i}="Timing: receipt not booked",K{i}="Returns not processed"),"Book in ERP",IF(AND(ISNUMBER(I{i}),I{i}<>0),"Monitor next week","No action"))))'),
            13: f'=SUMIFS(In_Transit!$C$2:$C${ni},In_Transit!$B$2:$B${ni},A{i})',
        }
        for c, v in f.items():
            ws.cell(i, c, v).font = base
        ws.cell(i, 3).number_format = "£#,##0.00"; ws.cell(i, 10).number_format = "£#,##0;(£#,##0);-"
    for col, w in zip("ABCDEFGHIJKLM", [16, 16, 9, 9, 9, 10, 9, 9, 10, 11, 26, 34, 9]):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "B2"
    red = PatternFill("solid", fgColor="F8D7DA"); amber = PatternFill("solid", fgColor="FFF3CD")
    ws.conditional_formatting.add(f"L2:L{n+1}", FormulaRule(formula=[f'LEFT(L2,8)="Escalate"'], fill=red))
    ws.conditional_formatting.add(f"L2:L{n+1}", FormulaRule(formula=[f'LEFT(L2,7)="Fix EAN"'], fill=amber))

    th = wb.create_sheet("Thresholds", 1)
    th.append(["Setting", "Value", "Note"]); [setattr(c, "font", Font(name="Arial", bold=True)) for c in th[1]]
    th.append(["Escalate if unexplained units >=", ESCALATE_UNITS, "Edit these yellow cells to change the rules"])
    th.append(["Escalate if unexplained value (£) >=", ESCALATE_VALUE, ""])
    for r in (2, 3):
        th.cell(r, 2).font = blue; th.cell(r, 2).fill = PatternFill("solid", fgColor="FFFF00")
    th.column_dimensions["A"].width = 36; th.column_dimensions["C"].width = 44

    sm = wb.create_sheet("Summary", 0)
    sm.append(["Weekly stock reconciliation: summary", ""]); sm["A1"].font = Font(name="Arial", bold=True, size=13)
    sm.append(["Cause", "SKUs", "Units (3PL − ERP)"])
    for c in sm[2]:
        c.font, c.fill = hdr, fill
    causes = ["Matched", "Timing: receipt not booked", "Returns not processed", "Partly explained", "Unexplained", "EAN lookup failed at 3PL"]
    for j, cause in enumerate(causes, start=3):
        sm.cell(j, 1, cause).font = base
        sm.cell(j, 2, f'=COUNTIF(Stock_Recon!$K$2:$K${n+1},A{j})').font = base
        sm.cell(j, 3, f'=SUMIFS(Stock_Recon!$F$2:$F${n+1},Stock_Recon!$K$2:$K${n+1},A{j})').font = base
    e = 3 + len(causes)
    sm.cell(e, 1, "Total").font = Font(name="Arial", bold=True)
    sm.cell(e, 2, f"=SUM(B3:B{e-1})"); sm.cell(e, 3, f"=SUM(C3:C{e-1})")
    sm.cell(e + 2, 1, "Lines to escalate to the warehouse").font = base
    sm.cell(e + 2, 2, f'=COUNTIF(Stock_Recon!$L$2:$L${n+1},"Escalate*")')
    sm.cell(e + 3, 1, "Value of unexplained gaps (£)").font = base
    sm.cell(e + 3, 2, f'=SUMPRODUCT(--ISNUMBER(Stock_Recon!$J$2:$J${n+1}),Stock_Recon!$J$2:$J${n+1})')
    sm.cell(e + 3, 2).number_format = "£#,##0;(£#,##0);-"
    sm.cell(e + 4, 1, "Units in transit").font = base
    sm.cell(e + 4, 2, f"=SUM(In_Transit!$C$2:$C${ni})")
    sm.cell(e + 5, 1, "POs with no ETA").font = base
    sm.cell(e + 5, 2, f'=COUNTBLANK(In_Transit!$D$2:$D${ni})')
    sm.column_dimensions["A"].width = 34; sm.column_dimensions["B"].width = 12; sm.column_dimensions["C"].width = 18

    stw = wb.create_sheet("Sell_Through")
    stw.append(["Style", "Category", "Bought", "Sold (8 weeks)", "On hand", "Sell-through", "Weeks of cover", "Flag"])
    for c in stw[1]:
        c.font, c.fill = hdr, fill
    for i, r in enumerate(st.itertuples(index=False), start=2):
        stw.append([r.style, r.category, int(r.bought), int(r.sold)])
        stw.cell(i, 3).font = blue; stw.cell(i, 4).font = blue
        stw.cell(i, 5, f"=C{i}-D{i}"); stw.cell(i, 6, f"=IF(C{i}>0,D{i}/C{i},0)"); stw.cell(i, 6).number_format = "0.0%"
        stw.cell(i, 7, f'=IF(D{i}>0,E{i}/(D{i}/8),"n/a")'); stw.cell(i, 7).number_format = "0.0"
        stw.cell(i, 8, f'=IF(F{i}>=0.7,"Fast: reorder / protect sizes",IF(F{i}<0.25,"Slow: review markdown","On track"))')
    stw.column_dimensions["H"].width = 30

    mw = wb.create_sheet("ERP_Code_Map_Checks")
    s, unm, dup, m2o = mapping
    mw.append(["Check", "Count", "What to do"]); [setattr(c, "font", Font(name="Arial", bold=True)) for c in mw[1]]
    for row in [["Legacy codes with no new code", s["unmapped"], "Create new codes before cut-over"],
                ["Legacy codes mapped to two new codes", s["legacy_mapped_twice"], "Keep one mapping; remove the other"],
                ["New codes shared by two legacy codes", s["new_codes_shared"], "Check if products were really merged; otherwise split"],
                ["Products missing from the map", s["skus_missing_from_map"], ""]]:
        mw.append(row)
    mw.column_dimensions["A"].width = 40; mw.column_dimensions["C"].width = 50
    del wb["Sheet"]
    wb.save(path)


def main():
    pm, erp, tpl, recv, rets, po, sales, mp = simulate()
    rec, fail = reconcile(pm, erp, tpl, recv, rets)
    st = sell_through(pm)
    mapping = mapping_checks(mp, pm)
    OUT.mkdir(parents=True, exist_ok=True)
    build_workbook(OUT / "stock_reconciliation.xlsx", pm, erp, tpl, recv, rets, po, st, mapping)
    by = rec.groupby("cause").agg(skus=("sku", "size"), units=("diff", "sum"))
    esc = rec[rec.action.str.startswith("Escalate")]
    mon = rec[rec.action == "Monitor next week"]
    diff_lines = int((rec["diff"] != 0).sum())
    metrics = {
        "skus": len(rec), "lines_with_difference": diff_lines,
        "gross_units_difference": int(rec["diff"].abs().sum()),
        "explained_by_timing_or_returns": int(rec.cause.isin(["Timing: receipt not booked", "Returns not processed"]).sum()),
        "ean_lookup_failures": len(fail), "unexplained_lines": int((rec.cause.isin(["Unexplained", "Partly explained"])).sum()),
        "escalated_lines": len(esc), "escalated_value": float(esc.unexplained_value.abs().sum()),
        "monitor_lines": len(mon), "net_unexplained_units": int(rec.loc[rec.cause.isin(["Unexplained", "Partly explained"]), "unexplained"].sum()),
        "unexplained_value": float(rec.loc[rec.cause.isin(["Unexplained", "Partly explained"]), "unexplained_value"].sum()),
        "stale_erp_records": int(rec.stale_erp_record.sum()), "pos_in_transit": len(po), "pos_no_eta": int(po.eta.isna().sum()),
        "units_in_transit": int(po.qty.sum()),
        "drop_styles": len(st), "fast_styles": int((st.flag.str.startswith("Fast")).sum()), "slow_styles": int((st.flag.str.startswith("Slow")).sum()),
        "drop_sell_through_pct": 100 * st.sold.sum() / st.bought.sum(),
        "best_style_st": st.iloc[0].sell_through_pct, "worst_style_st": st.iloc[-1].sell_through_pct,
        **{f"map_{k}": v for k, v in mapping[0].items()},
    }
    share_explained = 100 * metrics["explained_by_timing_or_returns"] / diff_lines
    metrics["share_of_gaps_timing_or_returns_pct"] = share_explained
    headline = (f"{diff_lines} of {len(rec)} SKUs disagree between ERP and 3PL; {share_explained:.0f}% are timing or returns, "
                f"{len(fail)} are EAN lookup errors, and {len(esc)} lines (£{metrics['escalated_value']:,.0f}) need a warehouse count")

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
        order = ["Timing: receipt not booked", "Returns not processed", "EAN lookup failed at 3PL", "Unexplained"]
        col = {"Timing: receipt not booked": "#69c", "Returns not processed": "#69c", "EAN lookup failed at 3PL": "#e0a030", "Unexplained": "#c44"}
        b = by.reindex(order).fillna(0)
        ax[0].barh(order[::-1], b.skus.values[::-1], color=[col[o] for o in order[::-1]])
        for y, v in enumerate(b.skus.values[::-1]):
            ax[0].text(v + 0.5, y, int(v), va="center", fontsize=8)
        ax[0].set_title(f"SKUs where ERP and 3PL disagree ({int(by.skus.sum() - by.loc['Matched', 'skus'])} of {int(by.skus.sum())})")
        s2 = st.sort_values("sell_through_pct")
        ax[1].barh(s2["style"], s2.sell_through_pct, color=["#c44" if v < 25 else "#2a7" if v >= 70 else "#69c" for v in s2.sell_through_pct])
        ax[1].axvline(25, ls=":", color="k", lw=0.7); ax[1].axvline(70, ls=":", color="k", lw=0.7)
        ax[1].set_title("Autumn drop: 8-week sell-through by style (%)")
        fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)

    evidence = rec[rec.cause != "Matched"][["sku", "erp_on_hand", "tpl_on_hand", "diff", "receipts_pending", "returns_pending",
                                            "unexplained", "unexplained_value", "cause", "action"]]
    save(OUT, "Merchandising Stock Reconciliation and Sell-Through", headline, metrics, evidence, [], chart)
    st.round(1).to_csv(OUT / "sell_through.csv", index=False)
    return metrics, rec, st


if __name__ == "__main__":
    m, r, s = main()
    print({k: round(v, 1) if isinstance(v, float) else v for k, v in m.items()})
    print(r.groupby(["cause", "action"]).size())
    print(s.round(1).to_string())
