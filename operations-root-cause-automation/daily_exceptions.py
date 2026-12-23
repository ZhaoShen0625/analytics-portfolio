"""Daily exception list: which open jobs need action today, why, and who should act.

Run every morning on the job export:
    python daily_exceptions.py jobs.csv --now 1700 --out exceptions.csv
"""
import argparse

import numpy as np
import pandas as pd

RISK_LIMIT = .35


def stage_at(d, now):
    return np.select([d.info_complete_h > now, d.quoted_h > now, d.assigned_h > now, d.completed_h > now], ["Intake", "Quoting", "Assignment", "Work"], "Done")


def build_list(jobs, history, age_h=None, target_h=72, now=None):
    """Risk = share of past jobs at the same stage and age that finished late. Uses only what is known at the time."""
    j = jobs.copy(); t = j.created_h + age_h if age_h is not None else pd.Series(now, j.index); age = t - j.created_h; j["stage"] = stage_at(j, t); j["age_h"] = age
    late = (history.completed_h - history.created_h > target_h).values; table = {}
    for a in np.unique(np.clip((age // 12) * 12, 0, target_h)):
        st = stage_at(history, history.created_h + a); table.update({(a, s): late[st == s].mean() if (st == s).sum() >= 30 else late.mean() for s in ("Intake", "Quoting", "Assignment", "Work")})
    j["risk"] = [0.0 if s == "Done" else 1.0 if g > target_h else table[min((g // 12) * 12, target_h), s] for g, s in zip(age, j.stage)]
    j["at_risk"] = j.risk >= RISK_LIMIT
    j["action"] = j.stage.map({"Intake": "Ask customer for the missing details", "Quoting": "Send the quote today", "Assignment": "Assign a supplier today", "Work": "Confirm finish time with supplier", "Done": ""})
    j["owner"] = j.stage.map({"Intake": "Customer team", "Quoting": "Pricing", "Assignment": "Supplier team", "Work": "Supplier team", "Done": ""})
    return j[["job_id", "region", "supplier", "stage", "age_h", "risk", "at_risk", "action", "owner"]]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__); p.add_argument("jobs"); p.add_argument("--now", type=float, required=True); p.add_argument("--target", type=float, default=72); p.add_argument("--out", default="exceptions.csv"); a = p.parse_args()
    d = pd.read_csv(a.jobs); need = {"job_id", "created_h", "info_complete_h", "quoted_h", "assigned_h", "completed_h", "region", "supplier"}
    if need - set(d.columns): raise SystemExit(f"Missing columns: {sorted(need - set(d.columns))}")
    seen = d[d.created_h <= a.now]; e = build_list(seen[seen.completed_h > a.now], seen[seen.completed_h <= a.now], now=a.now, target_h=a.target)
    e = e[e.at_risk].sort_values(["risk", "age_h"], ascending=False); e.round(2).to_csv(a.out, index=False); print(f"{len(e)} jobs need action. By owner: {e.owner.value_counts().to_dict()}. Saved to {a.out}")
