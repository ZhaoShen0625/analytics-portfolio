"""Renewables and infrastructure M&A: what is a portfolio of three power assets worth, and what can a bidder afford? (fictional assets)

Sum-of-the-parts DCF with contracted and merchant cash flows discounted separately, debt sized on DSCR, and the price that gives a 10% equity IRR.
Run: python renewables-infrastructure-valuation/analysis.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402
from common.xl import book, put  # noqa: E402

OUT = HERE / "outputs"; YEARS = np.arange(2027, 2052)
A = dict(cpi=.02, power=62., tax=.25, r_con=.065, r_mer=.09, dscr_con=1.35, dscr_mer=2.00, debt_rate=.06)   # power: GBP/MWh in 2026 money
# MW, load factor, contract price (2026 money), last contract year, capture rate after contract, opex GBPk/MW, end of life, capex still to spend GBPm, tax pool GBPm
ASSETS = {"Offshore wind (CfD)": (300, .43, 88., 2036, .82, 98., 2047, 0., 340.), "Onshore wind (part contracted)": (120, .29, 74., 2031, .86, 52., 2042, 0., 60.), "Battery (in construction)": (100, None, 74., 2034, 1., 14., 2042, 38., 52.)}
BATTERY_MERCHANT = 63.                          # GBPk per MW a year in 2026 money


def flows(n, a=A, over=None):
    mw, lf, cp, last, cap, opex, end, capex, pool = ASSETS[n]; rows = []; life = 15
    for i, y in enumerate(YEARS):
        ix = (1 + a["cpi"]) ** (y - 2026); on = y <= end and not (lf is None and y == 2027); con = y <= last
        rev = 0 if not on else (mw * cp * ix / 1e3 if con else mw * BATTERY_MERCHANT * a["power"] / 62 * ix / 1e3) if lf is None else mw * lf * 8760 * (cp if con else a["power"] * cap) * ix / 1e6
        ox = mw * opex * ix / 1e3 if on else 0; cx = capex if i == 0 else 0; dep = pool / life if i < life else 0; tax = max(0, rev - ox - dep) * a["tax"]; rows.append((y, con, rev, ox, cx, tax, rev - ox - cx - tax))
    return pd.DataFrame(rows, columns=["year", "contracted", "revenue", "opex", "capex", "tax", "fcf"])


def ev(n, a=A):
    f = flows(n, a); t = f.year - 2026; r = np.where(f.contracted, a["r_con"], a["r_mer"]); return (f.fcf / (1 + r) ** t).where(f.contracted, 0).sum(), (f.fcf / (1 + r) ** t).where(~f.contracted, 0).sum()


def debt(a=A):
    """Debt capacity: cash flow / DSCR, discounted at the debt rate, to 2042."""
    F = [flows(n, a) for n in ASSETS]; con = sum(np.where(f.contracted, f.fcf + f.capex, 0) for f in F); mer = sum(np.where(~f.contracted, f.fcf, 0) for f in F); s = np.where(YEARS <= 2042, con / a["dscr_con"] + mer / a["dscr_mer"], 0); return s, (s / (1 + a["debt_rate"]) ** (YEARS - 2026)).sum()


def equity_irr(price, a=A):
    s, d = debt(a); cf = sum(flows(n, a).fcf.values for n in ASSETS) - s; x = np.r_[-(price - d), cf]; return brentq(lambda r: (x / (1 + r) ** np.arange(len(x))).sum(), -.5, 1)


def workbook(path):
    wb = book(); put(wb, "Inputs", ["Assumption", "Value"], [["Inflation", A["cpi"]], ["Power price 2026 £/MWh", A["power"]], ["Tax rate", A["tax"]], ["Discount rate: contracted", A["r_con"]], ["Discount rate: merchant", A["r_mer"]], ["Battery merchant £k/MW", BATTERY_MERCHANT]], width=14)
    put(wb, "Assets", ["Asset", "MW", "Load factor", "Contract price", "Last contract year", "Capture rate", "Opex £k/MW", "End of life", "Capex to spend £m", "Tax pool £m"], [[n, v[0], v[1] if v[1] else "Battery", *v[2:]] for n, v in ASSETS.items()])
    for k, n in enumerate(ASSETS, 2):
        rows = []
        for i, y in enumerate(YEARS, 2):
            g = lambda c: f"Assets!${c}${k}"; ix = f"(1+Inputs!$B$2)^(A{i}-2026)"; bat = ASSETS[n][1] is None; on = f"AND(A{i}<={g('H')},{'A%d>2027' % i if bat else 'TRUE'})"; con = f"A{i}<={g('E')}"
            rev = f"IF({on},{g('B')}*IF({con},{g('D')},Inputs!$B$7*Inputs!$B$3/62)*{ix}/1000,0)" if bat else f"IF({on},{g('B')}*{g('C')}*8760*IF({con},{g('D')},Inputs!$B$3*{g('F')})*{ix}/1000000,0)"
            rows.append([int(y), "=" + rev, f"=IF({on},{g('B')}*{g('G')}*{ix}/1000,0)", f"=IF(A{i}=2027,{g('I')},0)", f"=MAX(0,B{i}-C{i}-IF(A{i}<2042,{g('J')}/15,0))*Inputs!$B$4", f"=B{i}-C{i}-D{i}-E{i}", f"=1/(1+IF({con},Inputs!$B$5,Inputs!$B$6))^(A{i}-2026)", f"=F{i}*G{i}", f'=IF({con},"Contracted","Merchant")'])
        put(wb, n.split(" (")[0], ["Year", "Revenue £m", "Opex £m", "Capex £m", "Tax £m", "Free cash flow £m", "Discount factor", "Present value £m", "Phase"], rows, {i: "#,##0.0" for i in (2, 3, 4, 5, 6, 8)} | {7: "0.000"})
    put(wb, "Valuation", ["Asset", "Contracted £m", "Merchant £m", "Enterprise value £m"], [[n, f"=SUMIF('{t}'!I2:I26,\"Contracted\",'{t}'!H2:H26)", f"=SUMIF('{t}'!I2:I26,\"Merchant\",'{t}'!H2:H26)", f"=B{i}+C{i}"] for i, (n, t) in enumerate(((n, n.split(" (")[0]) for n in ASSETS), 2)] + [["Portfolio", "=SUM(B2:B4)", "=SUM(C2:C4)", "=SUM(D2:D4)"]], {2: "#,##0.0", 3: "#,##0.0", 4: "#,##0.0"}, 20); wb.move_sheet("Valuation", -5); wb.save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True); workbook(OUT / "renewables_valuation.xlsx"); v = pd.DataFrame([(n, *ev(n)) for n in ASSETS], columns=["asset", "contracted", "merchant"]); v["ev"] = v.contracted + v.merchant; E = v.ev.sum(); s, D = debt(); hi = brentq(lambda p: equity_irr(p) - .10, D + 20, 3 * E)
    tot = lambda a: sum(sum(ev(n, a)) for n in ASSETS); S = {"Power price ±10%": (tot({**A, "power": A["power"] * .9}), tot({**A, "power": A["power"] * 1.1})), "Discount rates ±1pt": (tot({**A, "r_con": .075, "r_mer": .10}), tot({**A, "r_con": .055, "r_mer": .08})), "Inflation ±0.5pt": (tot({**A, "cpi": .015}), tot({**A, "cpi": .025}))}
    one = (A["r_con"] * v.contracted.sum() + A["r_mer"] * v.merchant.sum()) / E; single = tot({**A, "r_con": .075, "r_mer": .075}); eb = sum((flows(n).revenue - flows(n).opex)[1] for n in ASSETS); lo = {**A, "power": A["power"] * .8}
    M = {"ev": E, "contracted_share_pct": 100 * v.contracted.sum() / E, "merchant_ev": v.merchant.sum(), "ebitda_2028": eb, "ev_ebitda_2028": E / eb, "debt_capacity": D, "gearing_pct": 100 * D / E, "equity_irr_at_ev_pct": 100 * equity_irr(E), "price_for_10pct_irr": hi, "irr_power_minus20_pct": 100 * equity_irr(hi, lo), "debt_power_minus20": debt(lo)[1], "single_rate_ev": single, "single_rate_gap": single - E, "offshore_drop_2037_pct": 100 * (1 - flows("Offshore wind (CfD)").revenue[10] / flows("Offshore wind (CfD)").revenue[9])}
    for r in v.itertuples(): M[r.asset] = r.ev
    for k, (a, b) in S.items(): M[k + " low"], M[k + " high"] = a - E, b - E

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); F = {n: flows(n) for n in ASSETS}; con = sum(np.where(f.contracted, f.fcf + f.capex, 0) for f in F.values()); mer = sum(np.where(~f.contracted, f.fcf, 0) for f in F.values()); ax[0].bar(YEARS, con, label="Contracted"); ax[0].bar(YEARS, mer, bottom=con, label="Merchant"); ax[0].plot(YEARS, s, "k", label="Debt service capacity"); ax[0].set_title("Cash flow before capex (£m)"); ax[0].legend(frameon=False)
        for i, (k, (a, b)) in enumerate(S.items()): ax[1].barh(i, a - E, color="#c44"); ax[1].barh(i, b - E, color="#2b5c8a")
        ax[1].set_yticks(range(3), list(S)); ax[1].axvline(0, color="k", lw=.8); ax[1].set_title("Change in enterprise value (£m)"); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Renewables Portfolio Valuation", "What three power assets are worth", M, v.round(2), [], chart); return M, v


if __name__ == "__main__":
    m, v = main(); [print(k, round(float(x), 2)) for k, x in m.items()]; print(v)
