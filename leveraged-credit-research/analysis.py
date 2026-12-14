"""See README.md in this folder. Case study: a fictional European leveraged-loan issuer and a 15-name
comparable universe (fixed seed). Numbers are illustrative, not market data."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403

EURIBOR = 0.0225
YEARS = list(range(2026, 2031))

# ---------------------------------------------------------------- issuer: Alder Diagnostics (fictional)
HIST = pd.DataFrame({"year": [2023, 2024, 2025], "revenue": [610.0, 655.0, 702.0], "ebitda": [128.0, 140.0, 151.0]}).set_index("year")
CAP = {  # €m at Dec 2025
    "cash": 60.0, "rcf_size": 120.0, "rcf_drawn": 0.0,
    "tlb": 650.0, "tlb_margin": 0.0400, "tlb_amort": 0.01, "tlb_price": 97.75, "tlb_maturity": 2031,
    "notes": 250.0, "notes_coupon": 0.0775, "notes_price": 96.0, "notes_maturity": 2032,
}
CASES = {
    "Base":     {"growth": [0.05, 0.05, 0.045, 0.04, 0.04], "margin": [0.217, 0.220, 0.222, 0.224, 0.225], "rate_shock": 0.0},
    "Downside": {"growth": [-0.10, 0.0, 0.03, 0.03, 0.03], "margin": [0.180, 0.185, 0.195, 0.200, 0.205], "rate_shock": 0.01},
}
COVENANT = 7.25          # springing first-lien net leverage test on the RCF, tested when RCF is >40% drawn
MIN_CASH = 25.0          # operating cash; RCF is drawn below this


def project(case):
    c = CASES[case]
    rev, cash, tlb, rcf = HIST.revenue.iloc[-1], CAP["cash"], CAP["tlb"], CAP["rcf_drawn"]
    rows = []
    for i, y in enumerate(YEARS):
        rev *= 1 + c["growth"][i]
        ebitda = rev * c["margin"][i]
        rate = EURIBOR + c["rate_shock"]
        interest = tlb * (rate + CAP["tlb_margin"]) + CAP["notes"] * CAP["notes_coupon"] + rcf * (rate + 0.035)
        da, capex = 0.05 * rev, 0.045 * rev
        tax = max(0.25 * (ebitda - da - interest), 0)
        wc = 0.10 * (rev - (rows[-1]["revenue"] if rows else HIST.revenue.iloc[-1]))
        fcf = ebitda - interest - capex - tax - wc
        amort = CAP["tlb"] * CAP["tlb_amort"]
        tlb -= amort
        cash += fcf - amort
        if cash < MIN_CASH:                                  # draw the revolver to protect operating cash
            draw = min(MIN_CASH - cash, CAP["rcf_size"] - rcf); rcf += draw; cash += draw
        elif rcf > 0:                                        # repay the revolver first
            rep = min(rcf, cash - MIN_CASH); rcf -= rep; cash -= rep
        gross = tlb + CAP["notes"] + rcf
        rows.append({"year": y, "revenue": rev, "ebitda": ebitda, "margin": ebitda / rev, "cash_interest": interest,
                     "capex": capex, "tax": tax, "fcf": fcf, "cash": cash, "rcf_drawn": rcf, "tlb": tlb,
                     "gross_debt": gross, "net_leverage": (gross - cash) / ebitda,
                     "first_lien_net_leverage": (tlb + rcf - cash) / ebitda, "interest_cover": ebitda / interest,
                     "fcf_to_debt": fcf / gross, "liquidity": cash + CAP["rcf_size"] - rcf,
                     "covenant_tested": rcf > 0.4 * CAP["rcf_size"]})
    return pd.DataFrame(rows).set_index("year")


def recovery(ebitda, multiple=6.5, admin=0.05):
    """Waterfall at default: RCF assumed fully drawn and pari passu with the TLB; notes are unsecured."""
    ev = ebitda * multiple * (1 - admin)
    secured = CAP["rcf_size"] + CAP["tlb"] * (1 - 2 * CAP["tlb_amort"])
    sec_rec = min(ev / secured, 1.0)
    notes_rec = max(min((ev - secured) / CAP["notes"], 1.0), 0.0)
    return {"distressed_ev": ev, "secured_claims": secured, "tlb_recovery": sec_rec, "notes_recovery": notes_rec}


def dm3(margin, price):
    """Loan discount margin to a 3-year life (market convention): margin plus discount amortised over 3 years."""
    return margin * 1e4 + (100 - price) / 3 * 100


def notes_ytm(price, coupon, years):
    lo, hi = 0.0, 0.5
    for _ in range(100):
        y = (lo + hi) / 2
        pv = sum(coupon * 100 / (1 + y) ** t for t in range(1, years + 1)) + 100 / (1 + y) ** years
        lo, hi = (y, hi) if pv > price else (lo, y)
    return y


def universe():
    rng = np.random.default_rng(31)
    sectors = ["Business services", "Healthcare", "Software", "Chemicals", "Consumer", "Building materials", "Telecom",
               "Industrials", "Media", "Packaging", "Education", "Leisure", "Food", "Logistics", "Insurance services"]
    lev = rng.uniform(3.6, 7.4, 15).round(2)
    rating = np.where(lev < 4.6, "B+", np.where(lev < 5.8, "B", np.where(lev < 6.8, "B-", "CCC+")))
    cyc = np.isin(sectors, ["Chemicals", "Consumer", "Building materials", "Leisure", "Media"])
    spread = (120 + 62 * lev + 55 * cyc + rng.normal(0, 28, 15)).round(0)
    df = pd.DataFrame({"issuer": [f"Issuer {chr(65 + i)}" for i in range(15)], "sector": sectors, "rating": rating,
                       "net_leverage": lev, "cyclical": cyc, "dm3_bp": spread})
    return df


def run(out):
    base, down = project("Base"), project("Downside")
    lev0 = (CAP["tlb"] + CAP["notes"] - CAP["cash"]) / HIST.ebitda.iloc[-1]
    ic0 = HIST.ebitda.iloc[-1] / (CAP["tlb"] * (EURIBOR + CAP["tlb_margin"]) + CAP["notes"] * CAP["notes_coupon"])
    trough = down.ebitda.min()
    rec = recovery(trough)
    rec_deep = recovery(trough * 0.85, multiple=5.5)
    tlb_dm = dm3(CAP["tlb_margin"], CAP["tlb_price"])
    n_ytm = notes_ytm(CAP["notes_price"], CAP["notes_coupon"], CAP["notes_maturity"] - 2026)

    u = universe()
    alder = pd.DataFrame([{"issuer": "Alder Diagnostics TLB", "sector": "Healthcare", "rating": "B", "net_leverage": round(lev0, 2),
                           "cyclical": False, "dm3_bp": round(tlb_dm)}])
    X = np.column_stack([np.ones(len(u)), u.net_leverage, u.cyclical.astype(float)])
    beta, *_ = np.linalg.lstsq(X, u.dm3_bp.values, rcond=None)
    fit_alder = beta @ [1, lev0, 0.0]
    u["fair_bp"] = (X @ beta).round(0); u["rich_cheap_bp"] = u.dm3_bp - u.fair_bp
    resid_sd = float(np.std(u.rich_cheap_bp, ddof=3))

    # expected loss check for the TLB: downside probability x loss given default in the downside
    p_default_5y = 0.12
    el_tlb = p_default_5y * (1 - rec["tlb_recovery"]) * 1e4 / 5          # bp per year
    el_notes = p_default_5y * (1 - rec["notes_recovery"]) * 1e4 / 5

    def chart(path):
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
        ax = axes[0]
        for name, d, col in [("Base", base, "#142033"), ("Downside", down, "#c9483c")]:
            ax.plot([2025] + YEARS, [lev0] + list(d.net_leverage), marker="o", color=col, label=name)
        fl0 = (CAP["tlb"] - CAP["cash"]) / HIST.ebitda.iloc[-1]
        ax.plot([2025] + YEARS, [fl0] + list(down.first_lien_net_leverage), color="#c9483c", ls=":", label="Downside, first-lien only")
        ax.axhline(COVENANT, color="#f0b429", ls="--", lw=1.2, label=f"RCF springing test {COVENANT}x (first lien)")
        ax.set(title="Net leverage (x EBITDA)", xticks=[2025] + YEARS); ax.legend(frameon=False, fontsize=8); ax.grid(alpha=.2)
        ax = axes[1]
        ax.scatter(u.net_leverage, u.dm3_bp, c=np.where(u.cyclical, "#9aa8b8", "#142033"), s=28)
        xs = np.linspace(3.4, 7.6, 10)
        ax.plot(xs, beta[0] + beta[1] * xs, color="#142033", lw=1, label="fair value, non-cyclical")
        ax.scatter([lev0], [tlb_dm], s=90, color="#f0b429", edgecolor="#142033", zorder=3, label="Alder TLB")
        ax.set(title="Discount margin vs leverage (bp)", xlabel="Net leverage (x)"); ax.legend(frameon=False, fontsize=8); ax.grid(alpha=.2)
        for a in axes: a.spines[["top", "right"]].set_visible(False)
        fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig)

    ev = pd.concat([base.assign(case="Base"), down.assign(case="Downside")]).reset_index().round(3)
    res = save(out, "Leveraged Credit Research: Alder Diagnostics",
               "Single-name credit memo on a fictional European leveraged-loan issuer: base and downside cases, covenant and liquidity, recovery waterfall and relative value.",
               {"net_leverage_2025": lev0, "interest_cover_2025": ic0, "base_net_leverage_2028": base.loc[2028, "net_leverage"],
                "down_peak_net_leverage": down.net_leverage.max(), "down_min_interest_cover": down.interest_cover.min(),
                "down_min_liquidity": down.liquidity.min(), "down_peak_first_lien_leverage": down.first_lien_net_leverage.max(),
                "covenant_tested_in_downside": bool(down.covenant_tested.any()), "trough_ebitda": trough,
                "tlb_recovery": rec["tlb_recovery"], "notes_recovery": rec["notes_recovery"],
                "tlb_recovery_severe": rec_deep["tlb_recovery"], "notes_recovery_severe": rec_deep["notes_recovery"],
                "tlb_dm3_bp": tlb_dm, "notes_ytm": n_ytm, "fair_dm_bp": fit_alder, "tlb_cheap_bp": tlb_dm - fit_alder,
                "universe_resid_sd_bp": resid_sd, "slope_bp_per_turn": beta[1], "cyclical_premium_bp": beta[2],
                "el_tlb_bp": el_tlb, "el_notes_bp": el_notes, "tlb_yield": EURIBOR + tlb_dm / 1e4,
                "notes_pickup_bp": (n_ytm - EURIBOR - tlb_dm / 1e4) * 1e4, "base_cum_fcf": base.fcf.sum(), "down_cum_fcf": down.fcf.sum()},
               ev, [], chart,
               extra={"capital_structure": CAP, "cases": CASES, "universe": u.round(1).to_dict("records"),
                      "recovery_base": {k: round(v, 3) for k, v in rec.items()}, "recovery_severe": {k: round(v, 3) for k, v in rec_deep.items()},
                      "data": "case study: fictional issuer and simulated comparables, seed 31"})
    write_memo(base, down, res["metrics"])
    return res


def write_memo(base, down, m):
    f = lambda x, d=1: f"{x:.{d}f}"
    txt = f"""# Credit memo: Alder Diagnostics (fictional), €650m TLB and €250m senior notes

**Recommendation: BUY the TLB at {CAP['tlb_price']} (3-year DM {f(m['tlb_dm3_bp'], 0)}bp); AVOID the notes at {CAP['notes_price']} (YTM {f(m['notes_ytm'] * 100, 2)}%).**

| | 2025A | 2028 base | Downside peak / trough |
|---|---|---|---|
| Net leverage | {f(m['net_leverage_2025'], 2)}x | {f(m['base_net_leverage_2028'], 2)}x | {f(m['down_peak_net_leverage'], 2)}x |
| EBITDA / cash interest | {f(m['interest_cover_2025'], 2)}x | {f(base.loc[2028, 'interest_cover'], 2)}x | {f(m['down_min_interest_cover'], 2)}x |
| Liquidity (cash + undrawn RCF) | €{f(CAP['cash'] + CAP['rcf_size'], 0)}m | €{f(base.loc[2028, 'liquidity'], 0)}m | €{f(m['down_min_liquidity'], 0)}m |

**Business.** European outsourced laboratory testing; revenue €{f(HIST.revenue.iloc[-1], 0)}m, EBITDA €{f(HIST.ebitda.iloc[-1], 0)}m (21.5% margin), mostly multi-year contracts with hospitals and pharma.

**Base case.** 4–5% revenue growth and modest margin gains take net leverage from {f(m['net_leverage_2025'], 2)}x to {f(m['base_net_leverage_2028'], 2)}x by 2028; cumulative free cash flow €{f(m['base_cum_fcf'], 0)}m over 2026–30.

**Downside.** Revenue −10% and margin down to 18% in 2026 (loss of a large contract), with Euribor +100bp. Net leverage peaks at {f(m['down_peak_net_leverage'], 2)}x and interest cover troughs at {f(m['down_min_interest_cover'], 2)}x, but liquidity never falls below €{f(m['down_min_liquidity'], 0)}m and the springing RCF covenant ({COVENANT}x first lien) {'is tested' if m['covenant_tested_in_downside'] else 'is never tested'} (first-lien leverage peaks at {f(m['down_peak_first_lien_leverage'], 2)}x).

**Recovery.** At the trough EBITDA of €{f(m['trough_ebitda'], 0)}m and 6.5x, the secured debt (RCF fully drawn, pari with the TLB) recovers {f(m['tlb_recovery'] * 100, 0)}% and the notes {f(m['notes_recovery'] * 100, 0)}%. In a severe case (EBITDA another 15% lower, 5.5x) the TLB still recovers {f(m['tlb_recovery_severe'] * 100, 0)}%, the notes {f(m['notes_recovery_severe'] * 100, 0)}%.

**Relative value.** Across 15 single-B and CCC loan comparables, DM rises {f(m['slope_bp_per_turn'], 0)}bp per turn of leverage, plus {f(m['cyclical_premium_bp'], 0)}bp for cyclical sectors. Fair value for a non-cyclical issuer at Alder's leverage is {f(m['fair_dm_bp'], 0)}bp, so the TLB screens **{f(m['tlb_cheap_bp'], 0)}bp cheap** (about {f(m['tlb_cheap_bp'] / m['universe_resid_sd_bp'], 1)} standard deviations of the comparables' residuals).

**Why the TLB and not the notes.** Assuming a 12% five-year default probability and downside recoveries, expected loss is about {f(m['el_tlb_bp'], 0)}bp a year on the TLB versus {f(m['el_notes_bp'], 0)}bp on the notes. The notes yield only {f(m['notes_pickup_bp'], 0)}bp more than the TLB ({f(m['tlb_yield'] * 100, 2)}%), which does not pay for {f(m['el_notes_bp'] - m['el_tlb_bp'], 0)}bp of extra expected loss and a {f((1 - m['notes_recovery']) * 100, 0)}% loss given default.

**Key risks and what to monitor.** Contract renewals with the top-5 customers; reimbursement rate changes; any debt-funded acquisition that pushes leverage above 6x; quarterly liquidity and RCF usage.
"""
    (HERE / "credit_memo.md").write_text(txt, encoding="utf-8")


if __name__ == "__main__":
    import json
    r = run(HERE / "outputs")
    print(json.dumps(r["metrics"], indent=1))
    print(project("Downside").round(2).to_string())
