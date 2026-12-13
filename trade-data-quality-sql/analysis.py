"""P05 Commodity Trade Data Quality Monitor (simulated data, seed 13).

5,000 crude-oil cargo records from three data sources with injected issues: duplicates, missing fields,
late-arriving records, impossible values, arrival-before-departure (time-zone) errors and volume revisions.
SQL rules (sqlite3) flag each issue; precision and recall are measured against the injected truth, and
issues are summarised by source for root-cause follow-up.
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "outputs"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(13)
N = 5000
VESSEL_CAP = {"Aframax": 800_000, "Suezmax": 1_000_000, "VLCC": 2_200_000}     # barrels

vessel = rng.choice(list(VESSEL_CAP), N, p=[0.45, 0.35, 0.2])
dep = pd.Timestamp("2026-06-01") + pd.to_timedelta(rng.integers(0, 120 * 24, N), unit="h")
arr = dep + pd.to_timedelta(rng.integers(5 * 24, 40 * 24, N), unit="h")
df = pd.DataFrame({
    "record_id": np.arange(N), "cargo_id": [f"C{i:05d}" for i in range(N)],
    "source": rng.choice(["AIS feed", "Port agent", "Customs"], N, p=[0.5, 0.3, 0.2]),
    "vessel_class": vessel, "load_port": rng.choice(["Ras Tanura", "Basrah", "Houston", "Primorsk", "Bonny"], N),
    "discharge_port": rng.choice(["Rotterdam", "Ningbo", "Sikka", "Ulsan", "Trieste"], N),
    "departure": dep, "arrival": arr,
    "volume_bbl": (np.array([VESSEL_CAP[v] for v in vessel]) * rng.uniform(0.75, 0.98, N)).round(-3),
    "received_at": arr + pd.to_timedelta(rng.integers(1, 48, N), unit="h"),
})
truth = []
def inject(kind, share, fn):
    idx = rng.choice(df.index[df.record_id < N], int(N * share), replace=False)
    for i in idx:
        fn(i); truth.append((int(df.at[i, "record_id"]), kind))

def setv(col, fn):
    def f(i):
        df.loc[i, col] = fn(i)
    return f


inject("Missing field", 0.02, setv("discharge_port", lambda i: None))
inject("Impossible volume", 0.01, setv("volume_bbl", lambda i: df.at[i, "volume_bbl"] * 3))
inject("Arrival before departure", 0.01, setv("arrival", lambda i: df.at[i, "departure"] - pd.Timedelta(hours=7)))
inject("Late record", 0.03, setv("received_at", lambda i: df.at[i, "arrival"] + pd.Timedelta(days=5)))
# duplicates and revisions add new rows referring to existing cargoes
extra = []
for kind, share in [("Duplicate", 0.02), ("Revision", 0.015)]:
    for i in rng.choice(N, int(N * share), replace=False):
        row = df.loc[i].copy(); row["record_id"] = N + len(extra)
        if kind == "Revision":
            row["volume_bbl"] = round(row["volume_bbl"] * rng.uniform(0.9, 0.97), -3)
            row["received_at"] = row["received_at"] + pd.Timedelta(days=2)
        extra.append(row); truth.append((int(row["record_id"]), kind))
df = pd.concat([df, pd.DataFrame(extra)], ignore_index=True)
df["capacity"] = df.vessel_class.map(VESSEL_CAP)

con = sqlite3.connect(":memory:")
d = df.copy()
for c in ["departure", "arrival", "received_at"]:
    d[c] = d[c].astype(str)
d.to_sql("cargo", con, index=False)
RULES = {
    "Missing field": "SELECT record_id FROM cargo WHERE discharge_port IS NULL OR load_port IS NULL",
    "Impossible volume": "SELECT record_id FROM cargo WHERE volume_bbl > capacity OR volume_bbl <= 0",
    "Arrival before departure": "SELECT record_id FROM cargo WHERE arrival < departure",
    "Late record": "SELECT record_id FROM cargo WHERE julianday(received_at) - julianday(arrival) > 3",
    "Duplicate": """SELECT record_id FROM (SELECT record_id, ROW_NUMBER() OVER (PARTITION BY cargo_id, volume_bbl, arrival
                     ORDER BY record_id) AS rn FROM cargo) WHERE rn > 1""",
    "Revision": """SELECT record_id FROM (SELECT record_id, volume_bbl, LAG(volume_bbl) OVER (PARTITION BY cargo_id ORDER BY received_at, record_id) AS prev
                    FROM cargo) WHERE prev IS NOT NULL AND volume_bbl <> prev""",
}
flags = pd.concat([pd.read_sql(q, con).assign(rule=k) for k, q in RULES.items()], ignore_index=True)
T = pd.DataFrame(truth, columns=["record_id", "kind"])
rows = []
for k in RULES:
    f = set(flags.loc[flags.rule == k, "record_id"]); t = set(T.loc[T.kind == k, "record_id"])
    rows.append({"rule": k, "injected": len(t), "flagged": len(f), "true_positives": len(f & t),
                 "precision": round(len(f & t) / max(len(f), 1), 3), "recall": round(len(f & t) / max(len(t), 1), 3)})
Q = pd.DataFrame(rows)
Q.to_csv(OUT / "rule_performance.csv", index=False)
by_src = flags.merge(df[["record_id", "source"]], on="record_id").pivot_table(index="rule", columns="source", values="record_id", aggfunc="count", fill_value=0)
by_src.to_csv(OUT / "issues_by_source.csv")
flags.merge(df, on="record_id").to_csv(OUT / "exception_log.csv", index=False)
# false positives that are knock-on effects of another injected issue (copies of bad rows, corrupted arrival times)
inj_ids = set(T.record_id)
fp = flags.merge(T, on="record_id", how="left")
fp = fp[fp.kind != fp.rule]
clean_false_flags = int((~fp.record_id.isin(inj_ids)).sum())
head = pd.Series({"false_flags_on_clean_records": clean_false_flags,"records": len(df), "issues_injected": len(T), "issues_flagged": len(flags),
                  "overall_precision": round(Q.true_positives.sum() / Q.flagged.sum(), 3),
                  "overall_recall": round(Q.true_positives.sum() / Q.injected.sum(), 3),
                  "clean_record_rate": round(1 - flags.record_id.nunique() / len(df), 3)})
head.to_csv(OUT / "headline.csv", header=["value"])
print(Q.to_string(index=False)); print(by_src); print(head)
