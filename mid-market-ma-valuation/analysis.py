"""Sell-side M&A valuation of a UK mid-market business (case study, fictional company and illustrative market data).

Question: what is Fernhill Compliance Services worth to a buyer, and what price range should the
seller's adviser recommend?  Steps: quality of earnings -> equity bridge -> DCF -> trading comps ->
precedent transactions -> LBO affordability -> strategic buyer accretion -> football field.
Also writes a formula-driven Excel model (outputs/valuation_model.xlsx).
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import brentq

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import save  # noqa: E402

OUT = Path(__file__).parent / "outputs"

# ---------------- 1. Quality of earnings (FY2026, £m) ----------------
REPORTED_EBITDA = 22.4
QOE = [  # (adjustment, £m, reason)
    ("IFRS 16 rent put back as an operating cost", -2.6, "deals are priced on pre-IFRS 16 EBITDA; leases then stay out of net debt"),
    ("Restructuring of the Midlands branches", 1.2, "one-off; branches closed in Q2, no repeat cost"),
    ("Aborted acquisition costs", 0.5, "one-off adviser fees"),
    ("Release of bad-debt provision", -0.7, "non-recurring gain"),
    ("Founder salary to market rate", -0.3, "founder paid £0.15m vs £0.45m market for a CEO"),
    ("Bolt Lift Services, 6 months pre-acquisition", 0.8, "pro forma full year for the July 2026 bolt-on"),
]
REVENUE_LTM = 124.0
ADJ_EBITDA = REPORTED_EBITDA + sum(a for _, a, _ in QOE)

# ---------------- 2. Equity bridge (debt and debt-like items, £m) ----------------
NWC_PEG, NWC_ACTUAL = 14.0, 12.6          # peg = trailing 12-month average working capital
BRIDGE = [
    ("Term loan", 48.0), ("RCF drawn", 6.0), ("Cash", -9.5),
    ("Deferred consideration (Bolt)", 3.2), ("Pension deficit, after tax", 2.1),
    ("Unpaid restructuring accrual", 0.8), ("Working capital below peg", NWC_PEG - NWC_ACTUAL),
]
NET_DEBT = sum(v for _, v in BRIDGE)

# ---------------- 3. DCF ----------------
YEARS = [2027, 2028, 2029, 2030, 2031]
GROWTH = [0.080, 0.070, 0.065, 0.060, 0.050]
MARGIN = [0.176, 0.180, 0.183, 0.185, 0.185]
DA, CAPEX, TAX = 0.025, 0.030, 0.25
NWC_PCT = NWC_PEG / REVENUE_LTM
RF, ERP, BETA_U, SIZE, KD, DV, G, EXIT_MULT = 0.045, 0.055, 0.85, 0.020, 0.075, 0.25, 0.025, 9.5

def wacc(beta_u=BETA_U, dv=DV):
    beta_l = beta_u * (1 + (1 - TAX) * dv / (1 - dv))
    ke = RF + beta_l * ERP + SIZE
    return (1 - dv) * ke + dv * KD * (1 - TAX), beta_l, ke

def forecast():
    rev, nwc_prev, rows = REVENUE_LTM, NWC_PEG, []
    for y, g, m in zip(YEARS, GROWTH, MARGIN):
        rev *= 1 + g
        ebitda, da = rev * m, rev * DA
        nwc = rev * NWC_PCT
        ufcf = (ebitda - da) * (1 - TAX) + da - rev * CAPEX - (nwc - nwc_prev)
        rows.append(dict(year=y, revenue=rev, ebitda=ebitda, ebit=ebitda - da, ufcf=ufcf))
        nwc_prev = nwc
    return pd.DataFrame(rows)

FC = forecast()
T = np.arange(1, 6) - 0.5      # mid-year convention, valuation date 31 Dec 2026

def dcf_ev(w, g=G, exit_mult=None):
    pv = np.sum(FC.ufcf / (1 + w) ** T)
    last = FC.iloc[-1]
    tv = exit_mult * last.ebitda if exit_mult else last.ufcf * (1 + g) / (w - g)
    return pv + tv / (1 + w) ** 5, tv / (1 + w) ** 5

# ---------------- 4/5. Illustrative market data ----------------
COMPS = pd.DataFrame({   # listed testing, inspection and certification peers (anonymised, illustrative)
    "peer": [f"Peer {c}" for c in "ABCDEFGH"],
    "size": ["Large", "Large", "Large", "Mid", "Mid", "Mid", "Small", "Small"],
    "ev_ebitda_ntm": [13.8, 12.9, 12.1, 11.2, 10.6, 10.1, 9.4, 8.8],
    "ebitda_growth": [0.06, 0.05, 0.05, 0.07, 0.06, 0.05, 0.08, 0.04]})
PRIVATE_DISCOUNT = 0.10       # smaller, private, less liquid than the listed peers
PRECEDENTS = pd.DataFrame({   # UK compliance / TIC deals 2021-26 (anonymised, illustrative), EV / LTM EBITDA
    "deal": [f"Deal {i}" for i in range(1, 11)],
    "year": [2021, 2021, 2022, 2022, 2023, 2023, 2024, 2025, 2025, 2026],
    "buyer": ["Sponsor", "Strategic", "Sponsor", "Strategic", "Sponsor", "Strategic", "Sponsor", "Strategic", "Sponsor", "Strategic"],
    "ev_ltm_ebitda": [12.5, 13.0, 11.8, 12.2, 9.6, 10.4, 10.2, 11.0, 10.5, 11.4]})

# ---------------- 6. LBO affordability ----------------
LEV, RATE, FEES, HOLD = 5.0, 0.085, 0.025, 5

def lbo_irr(mult):
    ev = mult * ADJ_EBITDA
    debt = LEV * ADJ_EBITDA
    equity = ev * (1 + FEES) - debt
    for _, r in FC.iterrows():
        debt -= max(r.ufcf - debt * RATE * (1 - TAX), 0)   # cash sweep after tax-effected interest
    exit_eq = mult * FC.iloc[-1].ebitda - debt
    return (exit_eq / equity) ** (1 / HOLD) - 1

def max_multiple(target):
    return brentq(lambda m: lbo_irr(m) - target, 6, 20)

# ---------------- 7. Strategic buyer accretion ----------------
ACQ_NI, ACQ_SHARES, ACQ_PRICE = 100.0, 200.0, 8.00    # listed acquirer, P/E 16x (illustrative)
DEBT_SHARE, ACQ_KD, SYNERGIES = 0.60, 0.065, 3.0

def accretion(ev, synergies=SYNERGIES):
    funding = ev * (1 + FEES)
    new_debt, new_shares = funding * DEBT_SHARE, funding * (1 - DEBT_SHARE) / ACQ_PRICE
    ni = ACQ_NI + (FC.iloc[0].ebit + synergies) * (1 - TAX) - new_debt * ACQ_KD * (1 - TAX)
    return (ni / (ACQ_SHARES + new_shares)) / (ACQ_NI / ACQ_SHARES) - 1


def run():
    w, beta_l, ke = wacc()
    ev_g, pv_tv = dcf_ev(w)
    ev_x, _ = dcf_ev(w, exit_mult=EXIT_MULT)
    grid = pd.DataFrame({f"g={g:.1%}": [dcf_ev(ww, g)[0] for ww in (w - .01, w - .005, w, w + .005, w + .01)]
                         for g in (G - .005, G, G + .005)}, index=[f"{x:.1%}" for x in (w - .01, w - .005, w, w + .005, w + .01)])
    ntm = FC.iloc[0].ebitda
    q = COMPS.ev_ebitda_ntm.quantile([.25, .5, .75]) * (1 - PRIVATE_DISCOUNT)
    p = PRECEDENTS.ev_ltm_ebitda.quantile([.25, .5, .75])
    m18, m20, m25 = (max_multiple(x) for x in (0.18, 0.20, 0.25))
    ff = pd.DataFrame([
        ("DCF, perpetuity (WACC ±1%, g ±0.5%)", grid.values.min(), grid.values.max()),
        ("DCF, exit multiple 8.5x–10.5x", dcf_ev(w, exit_mult=8.5)[0], dcf_ev(w, exit_mult=10.5)[0]),
        ("Trading comps, IQR less 10% (x 2027E EBITDA)", q[.25] * ntm, q[.75] * ntm),
        ("Precedent transactions, IQR (x LTM adj. EBITDA)", p[.25] * ADJ_EBITDA, p[.75] * ADJ_EBITDA),
        ("LBO affordability, 25%–18% IRR", m25 * ADJ_EBITDA, m18 * ADJ_EBITDA)],
        columns=["method", "ev_low", "ev_high"])
    ff["mid"] = (ff.ev_low + ff.ev_high) / 2
    # Recommended range: where trading comps and precedents overlap, capped near the top of the standalone DCF
    up5 = lambda x: 5 * np.ceil(x / 5 - 1e-9)
    lo = up5(max(ff.ev_low[2], ff.ev_low[3]))
    hi = up5(min(ff.ev_high[2], ff.ev_high[3], ff.ev_high[0]))
    mid = (lo + hi) / 2
    acc_mid, acc_no = accretion(mid), accretion(mid, 0)
    be_no_syn = brentq(lambda ev: accretion(ev, 0), 100, 600)
    be_syn = brentq(lambda ev: accretion(ev), 100, 800)

    def chart(path):
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(9, 4.2))
        for i, r in ff.iloc[::-1].reset_index(drop=True).iterrows():
            ax.barh(i, r.ev_high - r.ev_low, left=r.ev_low, color="#3b6ea5", height=.55)
            ax.text(r.ev_high + 2, i, f"£{r.ev_low:.0f}m–£{r.ev_high:.0f}m", va="center", fontsize=8)
        ax.axvspan(lo, hi, color="#e8a33d", alpha=.25, label=f"Recommended £{lo:.0f}m–£{hi:.0f}m")
        ax.set_yticks(range(len(ff))); ax.set_yticklabels(ff.method[::-1], fontsize=8)
        ax.set_xlim(150, 285); ax.set_xlabel("Enterprise value, £m")
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), fontsize=8, frameon=False)
        ax.set_title("Fernhill Compliance Services: valuation football field (case study)")
        fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)

    metrics = {
        "reported_ebitda": REPORTED_EBITDA, "adjusted_ebitda": ADJ_EBITDA, "adj_margin": ADJ_EBITDA / REVENUE_LTM,
        "net_debt_and_debt_like": NET_DEBT, "wacc": w, "beta_levered": beta_l, "cost_of_equity": ke,
        "dcf_ev_perpetuity": ev_g, "terminal_share_of_ev": pv_tv / ev_g, "dcf_ev_exit": ev_x,
        "implied_exit_multiple": ev_g / ADJ_EBITDA, "comps_median_after_discount": q[.5], "precedent_median": p[.5],
        "lbo_max_multiple_18": m18, "lbo_max_multiple_20": m20, "lbo_max_multiple_25": m25,
        "rec_ev_low": lo, "rec_ev_high": hi, "rec_mult_low": lo / ADJ_EBITDA, "rec_mult_high": hi / ADJ_EBITDA,
        "rec_equity_low": lo - NET_DEBT, "rec_equity_high": hi - NET_DEBT,
        "eps_accretion_mid_with_synergies": acc_mid, "eps_accretion_mid_no_synergies": acc_no,
        "accretion_breakeven_ev_no_synergies": be_no_syn, "accretion_breakeven_ev_with_synergies": be_syn, "sponsor_irr_at_mid": lbo_irr(mid / ADJ_EBITDA)}
    extra = {"qoe": [dict(item=a, gbp_m=v, reason=r) for a, v, r in QOE],
             "bridge": [dict(item=a, gbp_m=v) for a, v in BRIDGE],
             "forecast": FC.round(2).to_dict("records"), "dcf_sensitivity": grid.round(1).to_dict(),
             "note": "Fictional company; peer and precedent multiples are illustrative, not quoted market data."}
    d = save(OUT, "Mid-Market M&A Valuation: Fernhill Compliance Services",
             f"Adjusted EBITDA £{ADJ_EBITDA:.1f}m (reported £{REPORTED_EBITDA:.1f}m). Recommend EV £{lo:.0f}–{hi:.0f}m "
             f"({lo/ADJ_EBITDA:.1f}–{hi/ADJ_EBITDA:.1f}x), equity £{lo-NET_DEBT:.0f}–{hi-NET_DEBT:.0f}m after £{NET_DEBT:.1f}m of net debt "
             f"and debt-like items.", metrics, ff, [], chart, extra)
    write_excel(w)
    return d


def write_excel(w):
    """Formula-driven model: change any blue input and the valuation recalculates."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook(); blue, bold = Font(name="Arial", color="0000FF"), Font(name="Arial", bold=True)
    base = Font(name="Arial")
    pct, gbp, mx = "0.0%", '£#,##0.0"m";(£#,##0.0"m");-', '0.0"x"'

    ws = wb.active; ws.title = "Inputs"
    inputs = [("LTM revenue", REVENUE_LTM, gbp), ("Reported EBITDA (IFRS 16)", REPORTED_EBITDA, gbp),
              ("Risk-free rate", RF, pct), ("Equity risk premium", ERP, pct), ("Unlevered beta (peers)", BETA_U, "0.00"),
              ("Size premium", SIZE, pct), ("Pre-tax cost of debt", KD, pct), ("Target debt / capital", DV, pct),
              ("Tax rate", TAX, pct), ("Terminal growth", G, pct), ("D&A % revenue", DA, pct),
              ("Capex % revenue", CAPEX, pct), ("NWC peg", NWC_PEG, gbp), ("NWC at completion", NWC_ACTUAL, gbp)]
    ws["A1"], ws["A2"] = "Fernhill Compliance Services – inputs (case study; blue = input)", "All figures £m unless stated"
    ws["A1"].font = bold
    for i, (k, v, f) in enumerate(inputs, start=4):
        ws.cell(i, 1, k).font = base; c = ws.cell(i, 2, v); c.font, c.number_format = blue, f
    R = {k: f"Inputs!$B${i}" for i, (k, _, _) in enumerate(inputs, start=4)}
    ws.column_dimensions["A"].width = 32

    q = wb.create_sheet("QoE")
    q["A1"] = "Quality of earnings bridge"; q["A1"].font = bold
    q["A3"], q["B3"] = "Reported EBITDA", f"={R['Reported EBITDA (IFRS 16)']}"
    for i, (a, v, r) in enumerate(QOE, start=4):
        q.cell(i, 1, a); c = q.cell(i, 2, v); c.font = blue; q.cell(i, 3, r)
    n = 4 + len(QOE)
    q.cell(n, 1, "Adjusted EBITDA").font = bold; q.cell(n, 2, f"=SUM(B3:B{n-1})").font = bold
    q.cell(n + 1, 1, "Margin"); q.cell(n + 1, 2, f"=B{n}/{R['LTM revenue']}").number_format = pct
    for r in range(3, n + 1): q.cell(r, 2).number_format = gbp
    ADJ = f"QoE!$B${n}"
    b0 = n + 3
    q.cell(b0, 1, "Equity bridge: net debt and debt-like items").font = bold
    for i, (a, v) in enumerate(BRIDGE, start=b0 + 1):
        q.cell(i, 1, a)
        c = q.cell(i, 2, f"={R['NWC peg']}-{R['NWC at completion']}" if a.startswith("Working") else v)
        c.font = base if a.startswith("Working") else blue; c.number_format = gbp
    nb = b0 + len(BRIDGE) + 1
    q.cell(nb, 1, "Total").font = bold; q.cell(nb, 2, f"=SUM(B{b0+1}:B{nb-1})").number_format = gbp
    ND = f"QoE!$B${nb}"; q.column_dimensions["A"].width = 44; q.column_dimensions["C"].width = 70

    d = wb.create_sheet("DCF")
    d["A1"] = "DCF – unlevered free cash flow, mid-year convention, valuation date 31 Dec 2026"; d["A1"].font = bold
    labels = ["Year", "Revenue growth", "Revenue", "EBITDA margin", "EBITDA", "D&A", "EBIT", "Tax on EBIT",
              "Capex", "NWC", "Change in NWC", "Unlevered FCF", "Discount period", "Discount factor", "PV of FCF"]
    for i, l in enumerate(labels, start=3): d.cell(i, 1, l)
    cols = "CDEFG"
    d["B5"], d["B12"] = f"={R['LTM revenue']}", f"={R['NWC peg']}"
    for j, (col, y, g, m) in enumerate(zip(cols, YEARS, GROWTH, MARGIN)):
        prev = "B" if j == 0 else cols[j - 1]
        d[f"{col}3"] = str(y)
        d[f"{col}4"] = g; d[f"{col}4"].font = blue
        d[f"{col}5"] = f"={prev}5*(1+{col}4)"
        d[f"{col}6"] = m; d[f"{col}6"].font = blue
        d[f"{col}7"] = f"={col}5*{col}6"
        d[f"{col}8"] = f"={col}5*{R['D&A % revenue']}"
        d[f"{col}9"] = f"={col}7-{col}8"
        d[f"{col}10"] = f"=-{col}9*{R['Tax rate']}"
        d[f"{col}11"] = f"=-{col}5*{R['Capex % revenue']}"
        d[f"{col}12"] = f"={col}5*{R['NWC peg']}/{R['LTM revenue']}"
        d[f"{col}13"] = f"=-({col}12-{prev}12)"
        d[f"{col}14"] = f"={col}9+{col}10+{col}8+{col}11+{col}13"
        d[f"{col}15"] = j + 0.5
        d[f"{col}16"] = f"=1/(1+$B$22)^{col}15"
        d[f"{col}17"] = f"={col}14*{col}16"
        for r in (4, 6): d[f"{col}{r}"].number_format = pct
        for r in (5, 7, 8, 9, 10, 11, 12, 13, 14, 17): d[f"{col}{r}"].number_format = gbp
        d[f"{col}16"].number_format = "0.000"
    for r in (5, 12): d[f"B{r}"].number_format = gbp
    wl = [("Levered beta", f"={R['Unlevered beta (peers)']}*(1+(1-{R['Tax rate']})*{R['Target debt / capital']}/(1-{R['Target debt / capital']}))", "0.00"),
          ("Cost of equity", f"={R['Risk-free rate']}+B19*{R['Equity risk premium']}+{R['Size premium']}", pct),
          ("After-tax cost of debt", f"={R['Pre-tax cost of debt']}*(1-{R['Tax rate']})", pct),
          ("WACC", f"=(1-{R['Target debt / capital']})*B20+{R['Target debt / capital']}*B21", pct),
          ("Sum of PV of FCF", "=SUM(C17:G17)", gbp),
          ("Terminal value (Gordon growth)", f"=G14*(1+{R['Terminal growth']})/(B22-{R['Terminal growth']})", gbp),
          ("PV of terminal value", "=B24/(1+B22)^5", gbp),
          ("Enterprise value", "=B23+B25", gbp),
          ("Terminal value share of EV", "=B25/B26", pct),
          ("Implied EV / LTM adj. EBITDA", f"=B26/{ADJ}", mx),
          ("Less net debt and debt-like items", f"=-{ND}", gbp),
          ("Equity value", "=B26+B29", gbp)]
    for i, (l, f, fmt) in enumerate(wl, start=19):
        d.cell(i, 1, l); c = d.cell(i, 2, f); c.number_format = fmt
    for r in (22, 26, 30): d.cell(r, 1).font = bold; d.cell(r, 2).font = bold
    d["A32"] = "Sensitivity: EV (£m) by WACC (rows) and terminal growth (columns)"; d["A32"].font = bold
    gs = [G - .005, G, G + .005]
    for k, g in enumerate(gs):
        c = d.cell(33, 2 + k, g); c.number_format = pct; c.font = blue
    for i, dw in enumerate([-.01, -.005, 0, .005, .01]):
        r = 34 + i
        c = d.cell(r, 1, f"=$B$22+({dw})"); c.number_format = pct
        for k in range(3):
            col = "BCD"[k]
            d[f"{col}{r}"] = (f"=SUMPRODUCT($C$14:$G$14,1/(1+$A{r})^$C$15:$G$15)"
                              f"+$G$14*(1+{col}$33)/($A{r}-{col}$33)/(1+$A{r})^5")
            d[f"{col}{r}"].number_format = gbp
    d.column_dimensions["A"].width = 36
    for c in "BCDEFG": d.column_dimensions[c].width = 12

    c2 = wb.create_sheet("Comps & precedents")
    c2["A1"] = "Illustrative peer and precedent multiples (anonymised; not quoted market data)"; c2["A1"].font = bold
    c2.append([]); c2.append(["Peer", "Size", "EV / NTM EBITDA", "EBITDA growth"])
    for r in COMPS.itertuples(index=False): c2.append(list(r))
    e = 3 + len(COMPS)
    for r in range(4, e + 1): c2[f"C{r}"].font = blue; c2[f"C{r}"].number_format = mx; c2[f"D{r}"].number_format = pct
    c2[f"A{e+1}"], c2[f"C{e+1}"] = "Median", f"=MEDIAN(C4:C{e})"
    c2[f"A{e+2}"], c2[f"C{e+2}"] = "Private-company discount", PRIVATE_DISCOUNT
    c2[f"C{e+2}"].font = blue; c2[f"C{e+2}"].number_format = pct
    c2[f"A{e+3}"], c2[f"C{e+3}"] = "Implied EV at median (x 2027E EBITDA)", f"=C{e+1}*(1-C{e+2})*DCF!$C$7"
    c2[f"C{e+1}"].number_format = mx; c2[f"C{e+3}"].number_format = gbp
    s = e + 5
    c2[f"A{s}"], c2[f"B{s}"], c2[f"C{s}"], c2[f"D{s}"] = "Deal", "Year", "Buyer", "EV / LTM EBITDA"
    for i, r in enumerate(PRECEDENTS.itertuples(index=False), start=s + 1):
        c2[f"A{i}"], c2[f"B{i}"], c2[f"C{i}"], c2[f"D{i}"] = r.deal, str(r.year), r.buyer, r.ev_ltm_ebitda
        c2[f"D{i}"].font = blue; c2[f"D{i}"].number_format = mx
    t = s + len(PRECEDENTS)
    c2[f"A{t+1}"], c2[f"D{t+1}"] = "Median", f"=MEDIAN(D{s+1}:D{t})"
    c2[f"A{t+2}"], c2[f"D{t+2}"] = "Implied EV at median (x LTM adj. EBITDA)", f"=D{t+1}*{ADJ}"
    c2[f"D{t+1}"].number_format = mx; c2[f"D{t+2}"].number_format = gbp
    c2.column_dimensions["A"].width = 42
    for sh in wb.worksheets:
        for row in sh.iter_rows():
            for c in row:
                if c.font.color is None or c.font.color.rgb in (None, "FF000000"):
                    c.font = Font(name="Arial", bold=c.font.bold)
    OUT.mkdir(exist_ok=True)
    wb.save(OUT / "valuation_model.xlsx")


if __name__ == "__main__":
    import json
    d = run()
    print(d["headline"]); print(json.dumps(d["metrics"], indent=1))
