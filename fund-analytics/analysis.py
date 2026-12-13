"""P10 Portfolio & Fund Analytics (simulated data, seed 19).

Compares three global-equity funds (index tracker, active, low-volatility factor) over ten years of monthly
returns against a benchmark: return, volatility, Sharpe ratio, maximum drawdown, tracking error,
information ratio, downside capture, and the effect of fees and share class on GBP 100k over ten years.
"""
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "outputs"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(19)
M, RF = 120, 0.03 / 12
dates = pd.period_range("2016-01", periods=M, freq="M")
bench = rng.standard_t(5, M) * 0.042 / np.sqrt(5 / 3) + 0.0075
bench[50:54] -= 0.06                                                    # a sharp sell-off
FUNDS = {  # (beta, monthly alpha before fees, idiosyncratic vol, OCF retail, OCF institutional)
    "Index tracker": (1.00, 0.0000, 0.002, 0.0020, 0.0012),
    "Active global": (1.05, 0.0012, 0.018, 0.0085, 0.0065),
    "Low-volatility factor": (0.70, 0.0010, 0.012, 0.0035, 0.0025),
}
rows, nav = [], {}
for name, (beta, alpha, idio, ocf_r, ocf_i) in FUNDS.items():
    gross = alpha + beta * bench + rng.normal(0, idio, M)
    for cls, ocf in [("Retail", ocf_r), ("Institutional", ocf_i)]:
        r = gross - ocf / 12
        wealth = np.cumprod(1 + r)
        dd = wealth / np.maximum.accumulate(wealth) - 1
        active = r - bench
        down = bench < 0
        rows.append({"fund": name, "share_class": cls, "OCF_pct": ocf * 100,
                     "ann_return_pct": (wealth[-1] ** (12 / M) - 1) * 100,
                     "ann_vol_pct": r.std(ddof=1) * np.sqrt(12) * 100,
                     "sharpe": (r.mean() - RF) / r.std(ddof=1) * np.sqrt(12),
                     "max_drawdown_pct": dd.min() * 100,
                     "tracking_error_pct": active.std(ddof=1) * np.sqrt(12) * 100,
                     "information_ratio": active.mean() / active.std(ddof=1) * np.sqrt(12),
                     "downside_capture_pct": r[down].mean() / bench[down].mean() * 100,
                     "value_of_100k_gbp": 100_000 * wealth[-1]})
        if cls == "Retail":
            nav[name] = wealth
bw = np.cumprod(1 + bench)
rows.append({"fund": "Benchmark", "share_class": "-", "OCF_pct": 0, "ann_return_pct": (bw[-1] ** (12 / M) - 1) * 100,
             "ann_vol_pct": bench.std(ddof=1) * np.sqrt(12) * 100, "sharpe": (bench.mean() - RF) / bench.std(ddof=1) * np.sqrt(12),
             "max_drawdown_pct": (bw / np.maximum.accumulate(bw) - 1).min() * 100, "value_of_100k_gbp": 100_000 * bw[-1]})
T = pd.DataFrame(rows).round(2)
T.to_csv(OUT / "fund_comparison.csv", index=False)
fee = T[T.share_class != "-"].pivot(index="fund", columns="share_class", values="value_of_100k_gbp")
fee["institutional_minus_retail_gbp"] = fee.Institutional - fee.Retail
fee.round(0).to_csv(OUT / "share_class_fee_impact.csv")
print(T.to_string(index=False)); print(fee.round(0))
