"""Monthly management accounts for an international payments company: why did revenue miss budget, and will cash hold? (simulated data)

Steps: processor-to-ledger reconciliation -> budget variance and revenue bridge -> driver-based forecast (back-tested) -> cash runway.
Run: python payments-management-accounts/analysis.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402
from common.xl import book, put  # noqa: E402

OUT = HERE / "outputs"; SEED = 23; MONTHS = pd.period_range("2024-12", "2026-11", freq="M")
MK = {"UK": (410, .0061, .013, 1.), "Germany": (260, .0058, .017, .86), "France": (190, .0060, .012, .86), "Poland": (120, .0049, .024, .20), "US": (230, .0072, .009, .79)}    # start volume £m, take rate, growth, budget FX rate
OPEX = {"People": 2.26, "Technology": .87, "Marketing": .46, "Premises and other": .35}


def simulate(seed=SEED):
    r = np.random.default_rng(seed); rows = []; season = {11: 1.13, 12: 1.17, 1: .93, 2: .95}
    for k, (v0, tr, g, fx) in MK.items():
        for i, m in enumerate(MONTHS):
            se = season.get(m.month, 1); bv = v0 * (1 + g) ** i * se; late = max(0, i - 17); big = 1.045 ** late if k == "Poland" else 1; cut = (1 - .012 * late) if k in ("UK", "Germany") else 1; f = fx * (1 - (.007 * late if k == "US" else 0) + r.normal(0, .003))
            local = v0 / fx * (1 + g) ** i * se * big * r.normal(1, .015); rows.append((k, m, bv, tr, fx, local, tr * cut * r.normal(1, .006), f, .52 + r.normal(0, .004) + (.012 if k == "US" else 0)))
    d = pd.DataFrame(rows, columns=["market", "month", "b_vol", "b_rate", "b_fx", "local", "rate", "fx", "cost_share"]); d["vol"] = d.local * d.fx; d["rev"] = d.vol * d.rate; d["b_rev"] = d.b_vol * d.b_rate; d["cos"] = d.rev * d.cost_share; d["b_cos"] = d.b_rev * .52
    o = pd.DataFrame([(k, m, v * (1.006) ** i, v * 1.006 ** i * r.normal(1, .012) * (1.09 if k == "Technology" and i > 18 else 1) * (.86 if k == "Marketing" and i > 20 else 1)) for k, v in OPEX.items() for i, m in enumerate(MONTHS)], columns=["line", "month", "budget", "actual"])
    n = 4200; p = pd.DataFrame({"batch": np.arange(n), "market": r.choice(list(MK), n, p=[.34, .22, .16, .1, .12 + .06]), "processor": r.lognormal(7.2, .8, n).round(2)}); p["ledger"] = p.processor; p["cause"] = ""; pick = r.permutation(n)
    for c, a, b in (("Fee posted twice", 0, 14), ("Missing from ledger", 14, 35), ("Next-month cut-off", 35, 80), ("Wrong FX rate", 80, 102)): p.loc[pick[a:b], "cause"] = c
    p.loc[p.cause == "Fee posted twice", "ledger"] *= 2; p.loc[p.cause.isin(["Missing from ledger", "Next-month cut-off"]), "ledger"] = 0; w = p.cause == "Wrong FX rate"; p.loc[w, "ledger"] = (p.processor[w] * 1.16).round(2); p["posted_next_month"] = p.cause == "Next-month cut-off"; return d, o, p


def reconcile(p):
    x = p.assign(diff=(p.ledger - p.processor).round(2)); ratio = x.ledger / x.processor; x["found"] = np.select([x["diff"].abs() < .01, x.ledger.eq(0) & x.posted_next_month, x.ledger.eq(0), ratio.sub(2).abs() < .001], ["", "Next-month cut-off", "Missing from ledger", "Fee posted twice"], "Wrong FX rate"); return x


def bridge(d, months):
    """Volume, mix, take rate and FX effects against budget. Adds up exactly."""
    x = d[d.month.isin(months)].groupby("market").agg(bv=("b_vol", "sum"), br=("b_rev", "sum"), vol=("vol", "sum"), rev=("rev", "sum")); x["cc"] = d[d.month.isin(months)].assign(c=lambda z: z.local * z.b_fx).groupby("market").c.sum(); B, R = x.bv.sum(), x.br.sum(); rb = x.br / x.bv; ra = x.rev / x.vol
    return pd.Series({"Volume": (x.cc.sum() - B) * R / B, "Market mix": (x.cc * rb).sum() - x.cc.sum() * R / B, "Take rate": (x.cc * (ra - rb)).sum(), "FX": ((x.vol - x.cc) * ra).sum()})


def forecast(d, origin, h):
    """Volume per market: last 12 months' seasonality with recent growth. Take rate: last 3 months' level and trend."""
    tot = 0; flat = 0
    for _, g in d[d.month <= origin].groupby("market"):
        g = g.sort_values("month"); v = g.vol.values; gr = np.log(v[-3:].sum() / v[-15:-12].sum()) / 12 if len(v) >= 15 else .012; r3 = g.rate.values[-3:]; tr = np.clip((r3[-1] - r3[0]) / 2, -.0001, 0); fut = np.array([v[-12 + i] * np.exp(12 * gr) if i < 12 else np.nan for i in range(h)]); tot = tot + fut * (r3.mean() + tr * (np.arange(h) + 1) * .5); flat = flat + g.rev.values[-3:].mean()
    return tot, np.full(h, flat)


def workbook(path, d, o, x):
    wb = book(); cur, ytd = MONTHS[-1], MONTHS[-11:]; q = d[d.month.isin(ytd)]; n = len(q) + 1; e = o[o.month.isin(ytd)]; m = len(e) + 1
    put(wb, "Revenue data", ["Market", "Month", "Budget volume £m", "Budget take rate", "Actual volume £m", "Actual take rate", "Budget cost share", "Actual cost share"], [[r.market, str(r.month), round(r.b_vol, 4), r.b_rate, round(r.vol, 4), round(r.rate, 8), .52, round(r.cost_share, 6)] for r in q.itertuples()], {4: "0.00%", 6: "0.00%", 7: "0.0%", 8: "0.0%"}); put(wb, "Cost data", ["Line", "Month", "Budget £m", "Actual £m"], [[r.line, str(r.month), round(r.budget, 4), round(r.actual, 4)] for r in e.itertuples()])
    R = "'Revenue data'!"; C = "'Cost data'!"; rows = []
    def pair(col):
        a, b = ("C", "D") if col == "B" else ("E", "F"); s = "G" if col == "B" else "H"; mm = f"({R}$B$2:$B${n}=Report!$H$1)"; return [f"=SUMPRODUCT({mm}*{R}{a}$2:{a}${n}*{R}{b}$2:{b}${n})", f"=SUMPRODUCT({mm}*{R}{a}$2:{a}${n}*{R}{b}$2:{b}${n}*{R}{s}$2:{s}${n})", f"=SUMPRODUCT({R}{a}$2:{a}${n}*{R}{b}$2:{b}${n})", f"=SUMPRODUCT({R}{a}$2:{a}${n}*{R}{b}$2:{b}${n}*{R}{s}$2:{s}${n})"]
    b, a = pair("B"), pair("A"); rows += [["Net revenue", a[0], b[0], None, a[2], b[2], None], ["Cost of sales", a[1], b[1], None, a[3], b[3], None], ["Gross profit", "=B2-B3", "=C2-C3", None, "=E2-E3", "=F2-F3", None]]
    for i, k in enumerate(OPEX, 5): rows.append([k, f'=SUMIFS({C}$D$2:$D${m},{C}$A$2:$A${m},A{i},{C}$B$2:$B${m},$H$1)', f'=SUMIFS({C}$C$2:$C${m},{C}$A$2:$A${m},A{i},{C}$B$2:$B${m},$H$1)', None, f"=SUMIFS({C}$D$2:$D${m},{C}$A$2:$A${m},A{i})", f"=SUMIFS({C}$C$2:$C${m},{C}$A$2:$A${m},A{i})", None])
    rows.append(["EBITDA", "=B4-SUM(B5:B8)", "=C4-SUM(C5:C8)", None, "=E4-SUM(E5:E8)", "=F4-SUM(F5:F8)", None])
    for i, r in enumerate(rows, 2): sg = "-" if r[0] in ("Cost of sales", *OPEX) else ""; r[3] = f"={sg}(B{i}-C{i})"; r[6] = f"={sg}(E{i}-F{i})"
    ws = put(wb, "Report", ["£m (variance: + is better)", "Month actual", "Month budget", "Variance", "YTD actual", "YTD budget", "YTD variance", str(cur)], rows, {i: "#,##0.00;(#,##0.00);-" for i in range(2, 8)}); wb.move_sheet("Report", -2)
    y = x[x["diff"].abs() >= .01]; put(wb, "Reconciliation", ["Batch", "Market", "Processor £", "Ledger £", "Difference £", "Cause", "Action"], [[f"B{r.batch:05d}", r.market, r.processor, r.ledger, f"=D{i}-C{i}", r.found, {"Next-month cut-off": "Accrue this month", "Missing from ledger": "Post journal", "Fee posted twice": "Reverse one entry"}.get(r.found, "Rebook at month-end rate")] for i, r in enumerate(y.itertuples(), 2)], {3: "#,##0.00", 4: "#,##0.00", 5: "#,##0.00"}); wb.save(path)


def main():
    d, o, p = simulate(); OUT.mkdir(parents=True, exist_ok=True); x = reconcile(p); workbook(OUT / "management_accounts.xlsx", d, o, x); cur, ytd = MONTHS[-1:], MONTHS[-11:]; q = d[d.month.isin(ytd)]; e = o[o.month.isin(ytd)]; br = bridge(d, ytd); bc = bridge(d, cur); xx = x[x["diff"].abs() >= .01]
    errs = []
    for k in range(15, 21):
        a = d.groupby("month").rev.sum().values[k + 1:k + 4]; f, fl = forecast(d, MONTHS[k], 3); errs.append((np.abs(f - a).sum(), np.abs(fl - a).sum(), a.sum()))
    E = np.array(errs).sum(0); fc, _ = forecast(d, MONTHS[-1], 12); ox = o[o.month == MONTHS[-1]].actual.sum() * 1.006 ** np.arange(1, 13); mg = 1 - (q.cos.sum() / q.rev.sum()); eb = fc * mg - ox; capex = .35; tax = .05
    base = 9.5 + np.cumsum(eb - capex - tax); down = 9.5 + np.cumsum(fc * (1 - .02 * np.arange(1, 13)) * mg - ox - capex - tax); act = q.rev.sum() * mg - e.actual.sum(); bud = q.b_rev.sum() * .48 - e.budget.sum()
    M = {"ytd_revenue": q.rev.sum(), "ytd_budget": q.b_rev.sum(), "ytd_variance": q.rev.sum() - q.b_rev.sum(), "ytd_variance_pct": 100 * (q.rev.sum() / q.b_rev.sum() - 1), "ytd_ebitda": act, "ytd_budget_ebitda": bud, "month_revenue": d[d.month == cur[0]].rev.sum(), "month_budget": d[d.month == cur[0]].b_rev.sum(), **{f"ytd {k}": v for k, v in br.items()}, **{f"month {k}": v for k, v in bc.items()}, "volume_vs_budget_pct": 100 * (q.vol.sum() / q.b_vol.sum() - 1),
        "batches": len(x), "breaks": len(xx), "breaks_gross": xx["diff"].abs().sum(), "breaks_net": xx["diff"].sum(), "cause_accuracy_pct": 100 * (xx.found == xx.cause).mean(), "timing_breaks": int((xx.found == "Next-month cut-off").sum()), "journals": int((xx.found != "Next-month cut-off").sum()), "wape_driver_pct": 100 * E[0] / E[2], "wape_flat_pct": 100 * E[1] / E[2], "forecast_12m": fc.sum(), "cash_open": 9.5, "cash_low_base": base.min(), "cash_low_down": down.min(), "down_month_below_6": int(np.argmax(down < 6) + 1) if (down < 6).any() else 0, "tech_over": e[e.line == "Technology"].actual.sum() - e[e.line == "Technology"].budget.sum(), "marketing_over": e[e.line == "Marketing"].actual.sum() - e[e.line == "Marketing"].budget.sum()}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); s = pd.concat([pd.Series({"Budget": q.b_rev.sum()}), br]); st = np.r_[0, s.cumsum().values[:-1]]; ax[0].bar(s.index, s.values, bottom=st, color=["#777"] + ["#2b5c8a" if v > 0 else "#c44" for v in br]); ax[0].bar(["Actual"], [q.rev.sum()], color="#777"); ax[0].set_ylim(q.b_rev.sum() * .97, q.b_rev.sum() * 1.02); ax[0].set_title("YTD net revenue bridge (£m)"); ax[1].plot(range(1, 13), base, "o-", label="Base"); ax[1].plot(range(1, 13), down, "o-", label="Take rate keeps falling"); ax[1].axhline(6, ls=":", color="k", label="Minimum cash (assumed)"); ax[1].set(title="Cash balance, next 12 months (£m)", xlabel="Month"); ax[1].legend(frameon=False); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Payments Management Accounts", "Why revenue missed budget and whether cash holds", M, pd.concat([br.rename("ytd"), bc.rename("month")], axis=1).round(4).reset_index(), [], chart); return M, x


if __name__ == "__main__":
    [print(k, round(float(v), 3)) for k, v in main()[0].items()]
