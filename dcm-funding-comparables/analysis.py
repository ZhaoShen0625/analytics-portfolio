"""P08 Fixed Income Research & Funding Comparables (simulated market data, seed 11).

Part A - Bank senior funding: fit an issuer spread curve over SONIA mid-swaps from comparable bonds,
         price a new 7-year GBP issue (fair value + new-issue premium) and compare it with a EUR issue
         swapped back to GBP via cross-currency basis.
Part B - Sovereign relative value: rank three emerging-market sovereigns on reserves, external debt and
         current account, and compare USD bond spreads with a fundamentals-implied spread.
"""
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "outputs"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(11)


def ns(t, b0, b1, b2, tau):
    """Nelson-Siegel yield (decimal) for maturity t in years."""
    x = t / tau
    return b0 + b1 * (1 - np.exp(-x)) / x + b2 * ((1 - np.exp(-x)) / x - np.exp(-x))


def price(coupon, y, t, freq=1):
    n = int(round(t * freq))
    cf = np.full(n, coupon / freq * 100)
    cf[-1] += 100
    times = np.arange(1, n + 1) / freq
    return float(np.sum(cf / (1 + y / freq) ** (times * freq)))


def dv01(coupon, y, t):
    return (price(coupon, y - 0.0001, t) - price(coupon, y + 0.0001, t)) / 2


# ---------------- Part A: GBP vs EUR funding for a UK bank (senior preferred) ----------------
GBP_SWAP = dict(b0=0.0405, b1=0.0010, b2=-0.0040, tau=2.0)     # SONIA mid-swap curve (simulated)
EUR_SWAP = dict(b0=0.0265, b1=-0.0040, b2=-0.0030, tau=2.0)    # EURIBOR/ESTR mid-swap curve (simulated)
XCCY_BASIS_BP = {3: -8, 5: -10, 7: -11, 10: -12}               # EUR->GBP basis, bp (negative = cost to swap EUR into GBP)

comps = pd.DataFrame({
    "bond": ["Issuer 2029", "Issuer 2031", "Issuer 2033", "Issuer 2036", "Peer A 2031", "Peer B 2033"],
    "currency": ["GBP", "GBP", "GBP", "GBP", "GBP", "GBP"],
    "years": [3.0, 5.0, 7.0, 10.0, 5.0, 7.0],
    "coupon": [0.0450, 0.0475, 0.0500, 0.0525, 0.0480, 0.0510],
})
true_spread = 0.0060 + 0.0035 * np.log(comps.years)              # issuer curve in decimal
comps["spread_bp"] = np.round((true_spread + rng.normal(0, 0.0004, len(comps))) * 1e4, 1)
comps.loc[comps.bond.str.startswith("Peer"), "spread_bp"] += [6.0, 9.0]
comps["swap_rate"] = ns(comps.years, **GBP_SWAP)
comps["yield"] = comps.swap_rate + comps.spread_bp / 1e4
comps["price"] = [price(c, y, t) for c, y, t in zip(comps.coupon, comps["yield"], comps.years)]
comps["dv01_per_100"] = [dv01(c, y, t) for c, y, t in zip(comps.coupon, comps["yield"], comps.years)]
comps.round(4).to_csv(OUT / "gbp_comparables.csv", index=False)

own = comps[comps.bond.str.startswith("Issuer")]
b, a = np.polyfit(np.log(own.years), own.spread_bp, 1)
NIP_BP = 10
rows = []
for t in [5, 7, 10]:
    fair = a + b * np.log(t)
    gbp_all_in = ns(t, **GBP_SWAP) * 1e4 + fair + NIP_BP
    eur_spread = fair + 4                                           # EUR investors ask ~4bp more for a UK bank
    eur_swapped_to_gbp = ns(t, **GBP_SWAP) * 1e4 + eur_spread + NIP_BP - XCCY_BASIS_BP[t]
    rows.append({"tenor_y": t, "fair_spread_ms_bp": round(fair, 1), "new_issue_premium_bp": NIP_BP,
                 "gbp_reoffer_spread_bp": round(fair + NIP_BP, 1), "gbp_all_in_yield_pct": round(gbp_all_in / 100, 3),
                 "eur_spread_bp": round(eur_spread + NIP_BP, 1), "eur_swapped_to_gbp_pct": round(eur_swapped_to_gbp / 100, 3),
                 "gbp_cheaper_by_bp": round(eur_swapped_to_gbp - gbp_all_in, 1)})
A = pd.DataFrame(rows)
A.to_csv(OUT / "new_issue_pricing.csv", index=False)

# ---------------- Part B: sovereign relative value ----------------
sov = pd.DataFrame({
    "sovereign": ["Sovereign A", "Sovereign B", "Sovereign C"],
    "reserves_months_imports": [7.5, 3.2, 5.1],
    "external_debt_pct_gdp": [38, 72, 55],
    "current_account_pct_gdp": [1.2, -4.8, -1.5],
    "usd_10y_spread_bp": [210, 540, 420],
})
z = lambda s: (s - s.mean()) / s.std(ddof=0)
sov["risk_score"] = (-z(sov.reserves_months_imports) + z(sov.external_debt_pct_gdp) - z(sov.current_account_pct_gdp)) / 3
k = np.polyfit(sov.risk_score, sov.usd_10y_spread_bp, 1)
sov["fundamental_spread_bp"] = np.polyval(k, sov.risk_score).round(0)
sov["rich_cheap_bp"] = sov.usd_10y_spread_bp - sov.fundamental_spread_bp
sov["downside_spread_bp_if_reserves_-2m"] = (np.polyval(k, sov.risk_score + 2 / sov.reserves_months_imports.std(ddof=0) / 3)).round(0)
sov.round(2).to_csv(OUT / "sovereign_relative_value.csv", index=False)

print(comps[["bond", "years", "spread_bp", "yield", "price", "dv01_per_100"]].round(3).to_string(index=False))
print(f"issuer spread curve: {a:.1f} + {b:.1f}*ln(T) bp")
print(A.to_string(index=False))
print(sov.round(2).to_string(index=False))
