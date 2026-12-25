"""Portfolio transfer operations: which transfers are stuck, why, and what can be cleared automatically? (simulated data)

Cash and stock transfers into an investment platform from eight brokers. SQL compares what the client asked for, what the broker sent and what was booked.
Run: python portfolio-transfer-operations/analysis.py
"""
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402

OUT = HERE / "outputs"; SEED, N, NOW = 29, 6400, 120; BROKERS = [f"Broker {x}" for x in "ABCDEFGH"]; LIMIT = {"Cash": 21, "Stock": 30}   # calendar days (cash: 15 working days)
CAUSES = ["Name or account mismatch", "Wrong security code", "Quantity mismatch", "Residual cash missing", "Fractional shares not transferable", "Corporate action in transit"]


def simulate(seed=SEED):
    r = np.random.default_rng(seed); kind = np.where(r.random(N) < .55, "Stock", "Cash"); b = r.choice(BROKERS, N, p=[.22, .18, .15, .13, .11, .09, .07, .05]); start = np.sort(r.integers(0, NOW, N)); q = np.where(kind == "Stock", r.lognormal(4, 1, N), 0).round(4); q = np.where(r.random(N) < .35, q, np.floor(q)) + (kind == "Stock")
    price = r.lognormal(3.2, .8, N).round(2); cash = np.where(kind == "Cash", r.lognormal(8.6, .9, N), np.where(r.random(N) < .5, r.lognormal(3.5, 1, N), 0)).round(2); isin = np.where(kind == "Stock", [f"GB{x:010d}" for x in r.integers(1, 900, N)], ""); d = pd.DataFrame({"transfer_id": [f"T{50000 + i}" for i in range(N)], "broker": b, "kind": kind, "start_day": start, "isin": isin, "qty": q, "price": price, "cash": cash})
    d[["sent_isin", "sent_qty", "sent_cash"]] = d[["isin", "qty", "cash"]]; d["sent_name_ok"] = 1; d["split_ratio"] = 1.0; d["cause"] = ""; bad = r.random(N) < np.where(b == "Broker C", .27, .10); st = kind == "Stock"
    for i in np.flatnonzero(bad):
        c = r.choice(CAUSES, p=[.2, .16, .16, .2, .18, .1]) if st[i] else r.choice([CAUSES[0], CAUSES[3]])
        if b[i] == "Broker C" and st[i] and r.random() < .6: c = CAUSES[1]
        if c == CAUSES[4] and q[i] == np.floor(q[i]): d.loc[i, "qty"] = q[i] = q[i] + .37; d.loc[i, "sent_qty"] = q[i]
        if c == CAUSES[3] and cash[i] == 0: d.loc[i, "cash"] = cash[i] = 42.5
        if c == CAUSES[0]: d.loc[i, "sent_name_ok"] = 0
        elif c == CAUSES[1]: d.loc[i, "sent_isin"] = "US" + isin[i][2:]
        elif c == CAUSES[2]: d.loc[i, "sent_qty"] = q[i] + r.choice([-1, 1, 2]) * max(1, round(q[i] * .1))
        elif c == CAUSES[3]: d.loc[i, "sent_cash"] = 0
        elif c == CAUSES[4]: d.loc[i, "sent_qty"] = np.floor(q[i])
        else: d.loc[i, "split_ratio"] = 4.0; d.loc[i, "sent_qty"] = q[i] * 4
        d.loc[i, "cause"] = c
    fix = {CAUSES[0]: 14, CAUSES[1]: 13, CAUSES[2]: 15, CAUSES[3]: 7, CAUSES[4]: 6, CAUSES[5]: 8}; days = r.gamma(6, 1.7, N) + st * r.gamma(3, 1.6, N) + d.cause.map(fix).fillna(0).values * r.gamma(4, .25, N); d["done_day"] = np.where(start + days <= NOW, start + days, np.nan); return d


SQL = """
select *, case when sent_name_ok = 0 then 'Name or account mismatch' when kind = 'Stock' and isin <> sent_isin then 'Wrong security code'
  when split_ratio <> 1 and abs(sent_qty - qty * split_ratio) < 0.001 then 'Corporate action in transit'
  when kind = 'Stock' and sent_qty = cast(qty as int) and qty <> sent_qty then 'Fractional shares not transferable'
  when abs(sent_qty - qty) > 0.001 then 'Quantity mismatch' when abs(sent_cash - cash) > 0.01 then 'Residual cash missing' else '' end as finding from transfers"""
ACTION = {CAUSES[0]: ("Ask client to confirm details", "Client support", 0), CAUSES[1]: ("Send corrected code to broker", "Transfers", 1), CAUSES[2]: ("Query position with broker", "Transfers", 0), CAUSES[3]: ("Chase broker for cash", "Transfers", 1), CAUSES[4]: ("Sell fraction and move as cash", "Dealing", 1), CAUSES[5]: ("Apply ratio and book", "Corporate actions", 1)}


def main():
    d = simulate(); con = sqlite3.connect(":memory:"); d.to_sql("transfers", con, index=False); x = pd.read_sql(SQL, con); x["limit"] = x.kind.map(LIMIT); x["days"] = x.done_day.fillna(NOW) - x.start_day; x["open"] = x.done_day.isna(); x["late"] = x.days > x.limit; due = ~x.open | x.late; ex = x.finding != ""; OUT.mkdir(parents=True, exist_ok=True)
    x["value"] = x.qty * x.price + x.cash; q = x[x.open & ex].copy(); q["action"] = q.finding.map(lambda c: ACTION[c][0]); q["owner"] = q.finding.map(lambda c: ACTION[c][1]); q["automatic"] = q.finding.map(lambda c: ACTION[c][2]); q["days_left"] = q.limit - q.days; q = q.sort_values(["days_left", "value"], ascending=[True, False]); q[["transfer_id", "broker", "kind", "finding", "action", "owner", "automatic", "days_left", "value"]].round(2).to_csv(OUT / "open_exceptions.csv", index=False)
    b = x[due].groupby("broker").agg(transfers=("late", "size"), late_pct=("late", lambda s: 100 * s.mean())); b["exception_pct"] = 100 * x.groupby("broker").finding.apply(lambda s: (s != "").mean()); C = x.broker == "Broker C"; cl = x[due & (x.finding == "")]; f = x[ex].groupby("finding").agg(count=("days", "size"), late_pct=("late", lambda s: 100 * s.mean()), median_days=("days", "median")).sort_values("count", ascending=False)
    cc = x[C & ex]; auto = x[ex].finding.map(lambda c: ACTION[c][2]); same = b.exception_pct.drop("Broker C").mean()
    M = {"transfers": N, "exceptions": int(ex.sum()), "exception_pct": 100 * ex.mean(), "correct_pct": 100 * (x.finding == d.cause).mean(), "late_pct": 100 * x[due].late.mean(), "late_clean_pct": 100 * cl.late.mean(), "late_exception_pct": 100 * x[due & ex].late.mean(), "share_late_exceptions_pct": 100 * (x.late & ex).sum() / x.late.sum(), "broker_c_exception_pct": b.exception_pct["Broker C"], "other_exception_pct": same, "broker_c_code_share_pct": 100 * (cc.finding == CAUSES[1]).mean(), "broker_c_late_pct": b.late_pct["Broker C"], "rule_based_pct": 100 * auto.mean(), "open": int(x.open.sum()), "open_exceptions": len(q), "open_over_limit": int((x.open & x.late).sum()), "due_5_days": int(((q.days_left >= 0) & (q.days_left <= 5)).sum()), "open_exception_value_m": q.value.sum() / 1e6}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); g = f.sort_values("count"); ax[0].barh(g.index, g["count"], color="#2b5c8a"); ax[0].set_title("Exceptions by cause"); ax[0].tick_params(axis="y", labelsize=8); ax[1].bar([k[-1] for k in b.index], b.exception_pct, color=["#c44" if k == "Broker C" else "#2b5c8a" for k in b.index]); ax[1].set(title="Transfers with an exception (%)", xlabel="Sending broker"); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Portfolio Transfer Operations", "Stuck transfers, causes and next actions", M, f.round(1).reset_index(), [], chart); return M, f, b


if __name__ == "__main__":
    m, f, b = main(); [print(k, round(float(v), 2)) for k, v in m.items()]; print(f.round(1)); print(b.round(1))
