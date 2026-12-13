"""P09 Insurance Portfolio Performance Analytics (simulated data, seed 17).

Policy-level book for four specialty lines over 2024-2025: earned premium, claim frequency, severity and
loss ratio by line, decomposition of the change in portfolio loss ratio into business-mix and in-line
performance effects, and account concentration.
"""
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "outputs"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(17)
LINES = {  # policies, mean premium, claim frequency, mean severity (2024); 2025 changes applied below
    "Marine": (900, 60_000, 0.10, 330_000),
    "Property": (1400, 45_000, 0.08, 300_000),
    "Casualty": (1100, 50_000, 0.06, 480_000),
    "Cyber": (600, 35_000, 0.05, 330_000),
}
CHANGE_2025 = {"Marine": (1.00, 1.05, 1.00), "Property": (1.00, 1.15, 1.10),   # (policy growth, freq x, sev x)
               "Casualty": (1.00, 1.00, 1.05), "Cyber": (2.00, 1.25, 1.00)}
rows = []
for year in [2024, 2025]:
    for line, (n, prem, freq, sev) in LINES.items():
        g, fx, sx = CHANGE_2025[line] if year == 2025 else (1, 1, 1)
        k = int(n * g)
        premium = rng.lognormal(np.log(prem), 0.6, k)
        claims_n = rng.poisson(freq * fx, k)
        sizes = [rng.lognormal(np.log(sev * sx) - 0.5, 1.0, c) for c in claims_n]
        incurred = np.array([x.sum() for x in sizes])
        large = np.array([x[x > 2_000_000].sum() for x in sizes])            # large losses above GBP 2m
        rows.append(pd.DataFrame({"year": year, "line": line, "account": rng.integers(0, 400, k),
                                  "earned_premium": premium, "claims": claims_n, "incurred": incurred,
                                  "large_loss": large}))
pol = pd.concat(rows, ignore_index=True)
seg = pol.groupby(["year", "line"]).agg(policies=("claims", "size"), earned_premium=("earned_premium", "sum"),
                                        claims=("claims", "sum"), incurred=("incurred", "sum"),
                                        large_loss=("large_loss", "sum"))
seg["frequency"] = seg.claims / seg.policies
seg["severity"] = seg.incurred / seg.claims
seg["loss_ratio"] = seg.incurred / seg.earned_premium
seg["attritional_lr"] = (seg.incurred - seg.large_loss) / seg.earned_premium
seg["large_loss_lr"] = seg.large_loss / seg.earned_premium
seg["premium_share"] = seg.earned_premium / seg.groupby(level=0).earned_premium.transform("sum")
seg.round(4).to_csv(OUT / "segment_kpis.csv")

lr = pol.groupby("year").apply(lambda g: g.incurred.sum() / g.earned_premium.sum(), include_groups=False)
s24, s25 = seg.loc[2024], seg.loc[2025]
mix = ((s25.premium_share - s24.premium_share) * s24.loss_ratio).sum()
perf = (s25.premium_share * (s25.loss_ratio - s24.loss_ratio)).sum()
decomp = pd.Series({"loss_ratio_2024": lr[2024], "loss_ratio_2025": lr[2025], "change_pts": (lr[2025] - lr[2024]) * 100,
                    "mix_effect_pts": mix * 100, "in_line_performance_pts": perf * 100})
decomp.round(3).to_csv(OUT / "loss_ratio_bridge.csv", header=["value"])
acc = pol[pol.year == 2025].groupby("account").earned_premium.sum().sort_values(ascending=False)
conc = pd.Series({"top10_accounts_premium_share": acc.head(10).sum() / acc.sum(), "accounts": len(acc)})
conc.round(4).to_csv(OUT / "concentration.csv", header=["value"])
print(seg[["policies", "frequency", "severity", "loss_ratio", "attritional_lr", "large_loss_lr", "premium_share"]].round(3)); print(decomp.round(2)); print(conc.round(3))
