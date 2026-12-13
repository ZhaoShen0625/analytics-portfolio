"""P11 Reconciliation, Exception Reporting & Control Testing (simulated data, seed 5).

Internal book vs custodian positions for 20 business days, reconciled in SQL (sqlite3).
Breaks are classified (unsettled trade, price/valuation, missing position, quantity), aged and escalated
against a materiality threshold. A daily exposure report flags limit breaches, and a control test
re-performs a random sample of reconciled items.
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "outputs"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(5)
DAYS = pd.bdate_range("2026-10-01", periods=20)
N_POS = 400
MATERIALITY = 50_000      # GBP
ASSET_CLASS = rng.choice(["Equity", "Govt bond", "Corp bond", "Fund"], size=N_POS, p=[0.4, 0.25, 0.25, 0.1])

base_qty = rng.integers(1_000, 50_000, N_POS)
base_px = np.round(rng.lognormal(np.log(80), 0.5, N_POS), 2)
injected = []
internal, custodian = [], []
for d_i, d in enumerate(DAYS):
    px = np.round(base_px * np.exp(rng.normal(0, 0.01 * (d_i + 1) ** 0.5, N_POS)), 2)
    if d_i >= 14:                                                   # a market move late in the month
        px = np.round(px * np.where(ASSET_CLASS == "Equity", 1.18, 1.0), 2)
    for i in range(N_POS):
        pid = f"P{i:04d}"
        q_int, q_cus, p_int, p_cus = base_qty[i], base_qty[i], px[i], px[i]
        u = rng.random()
        if u < 0.012:                                               # unsettled trade: custodian lags
            q_cus = q_int - rng.integers(100, 2_000); kind = "Unsettled trade"
        elif u < 0.020:                                             # stale / different price
            p_cus = round(p_int * (1 + rng.choice([-1, 1]) * rng.uniform(0.005, 0.03)), 2); kind = "Price difference"
        elif u < 0.023:                                             # missing at custodian
            q_cus = None; kind = "Missing at custodian"
        elif u < 0.026:                                             # booking error
            q_cus = int(q_int * rng.choice([10, 0.1])); kind = "Quantity error"
        else:
            kind = None
        if kind:
            injected.append((d.date().isoformat(), pid, kind))
        internal.append((d.date().isoformat(), pid, ASSET_CLASS[i], int(q_int), float(p_int)))
        if q_cus is not None:
            custodian.append((d.date().isoformat(), pid, int(q_cus), float(p_cus)))

con = sqlite3.connect(":memory:")
pd.DataFrame(internal, columns=["cob", "position_id", "asset_class", "qty", "price"]).to_sql("internal", con, index=False)
pd.DataFrame(custodian, columns=["cob", "position_id", "qty", "price"]).to_sql("custodian", con, index=False)

breaks = pd.read_sql("""
WITH rec AS (
  SELECT i.cob, i.position_id, i.asset_class, i.qty AS qty_int, c.qty AS qty_cus, i.price AS px_int, c.price AS px_cus,
         i.qty * i.price AS mv_int, COALESCE(c.qty * c.price, 0) AS mv_cus
  FROM internal i LEFT JOIN custodian c ON c.cob = i.cob AND c.position_id = i.position_id
)
SELECT *, mv_int - mv_cus AS mv_diff,
  CASE WHEN qty_cus IS NULL THEN 'Missing at custodian'
       WHEN qty_cus <> qty_int AND (qty_cus * 1.0 / qty_int > 5 OR qty_cus * 1.0 / qty_int < 0.2) THEN 'Quantity error'
       WHEN qty_cus <> qty_int THEN 'Unsettled trade'
       WHEN ABS(px_int - px_cus) > 0.005 THEN 'Price difference'
  END AS break_type
FROM rec
WHERE qty_cus IS NULL OR qty_cus <> qty_int OR ABS(px_int - px_cus) > 0.005
""", con)
breaks["material"] = breaks.mv_diff.abs() >= MATERIALITY
breaks["escalate_to"] = np.where(breaks.mv_diff.abs() >= 1_000_000, "Head of Operations",
                         np.where(breaks.material, "Team lead", "Analyst"))

# accuracy of the SQL classification against what was injected
inj = pd.DataFrame(injected, columns=["cob", "position_id", "true_type"])
chk = inj.merge(breaks[["cob", "position_id", "break_type"]], on=["cob", "position_id"], how="left")
detected = chk.break_type.notna().mean()
classified_ok = (chk.break_type == chk.true_type).mean()

summary = breaks.groupby("break_type").agg(count=("mv_diff", "size"), material=("material", "sum"),
                                           abs_value_gbp=("mv_diff", lambda s: s.abs().sum())).round(0)
summary.to_csv(OUT / "break_summary.csv")
breaks.round(2).to_csv(OUT / "daily_break_report.csv", index=False)

# daily exposure report with limit check (SQL window function for day-on-day change)
expo = pd.read_sql("""
SELECT cob, asset_class, SUM(qty * price) AS exposure,
       SUM(qty * price) - LAG(SUM(qty * price)) OVER (PARTITION BY asset_class ORDER BY cob) AS dod_change
FROM internal GROUP BY cob, asset_class ORDER BY cob, asset_class""", con)
day1 = expo[expo.cob == expo.cob.min()].set_index("asset_class").exposure
expo["limit"] = expo.asset_class.map((day1 * 1.10).round(-6))   # limits set at 110% of opening exposure
expo["utilisation"] = expo.exposure / expo["limit"]
expo["breach"] = expo.utilisation > 1
expo.round(2).to_csv(OUT / "exposure_limit_report.csv", index=False)

# control test: re-perform 25 random reconciled items
sample = pd.read_sql("SELECT i.cob, i.position_id, i.qty, i.price, c.qty AS cq, c.price AS cp FROM internal i "
                     "JOIN custodian c USING (cob, position_id)", con).sample(25, random_state=1)
sample["reperformed_ok"] = (sample.qty == sample.cq) | sample.position_id.isin(breaks.position_id)

out = {
    "position_days_reconciled": len(internal),
    "breaks_found": len(breaks),
    "injected_breaks": len(inj),
    "detection_rate": round(detected, 3),
    "correct_classification_rate": round(classified_ok, 3),
    "material_breaks": int(breaks.material.sum()),
    "escalated_to_head_of_ops": int((breaks.escalate_to == "Head of Operations").sum()),
    "limit_breach_days": int(expo.breach.sum()),
    "first_breach": expo.loc[expo.breach, ["cob", "asset_class"]].head(1).to_dict("records"),
    "control_test_sample": 25,
    "control_test_pass": int(sample.reperformed_ok.sum()),
}
pd.Series(out).to_csv(OUT / "headline.csv", header=["value"])
print(summary)
print(pd.Series(out))
