"""Operations root cause and automation: why are jobs finishing late, and what is worth fixing first? (simulated data)

A small service platform moves each job through intake, quoting, supplier assignment and completion.
Steps: SQL stage timings -> like-for-like comparison of causes -> size each fix -> test an automated daily exception list.
Run: python operations-root-cause-automation/analysis.py
"""
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE))
from common.portfolio_common import plt, save  # noqa: E402
from daily_exceptions import build_list  # noqa: E402

OUT = HERE / "outputs"
SEED, N, TARGET_H = 31, 9000, 72


def simulate(seed=SEED):
    rng = np.random.default_rng(seed); region = rng.choice(["North", "South", "East", "West"], N, p=[.3, .3, .2, .2])
    channel = np.where(rng.random(N) < np.where(region == "West", .75, .35), "Phone", "Web")               # West relies on phone intake
    missing = rng.random(N) < np.where(channel == "Phone", .42, .08)                                       # phone jobs often lack photos or details
    supplier = rng.choice(["S1", "S2", "S3", "S4", "S5"], N, p=[.25, .25, .2, .18, .12]); start = np.sort(rng.uniform(0, 84 * 24, N)); friday = ((start // 24) % 7 == 4) & (start % 24 > 14)
    intake = rng.gamma(2, 2, N) + missing * rng.gamma(3, 9, N); quote = rng.gamma(2, 4, N); assign = rng.gamma(2, 5, N) + friday * rng.uniform(20, 50, N); work = rng.gamma(4, 6, N) * np.where(supplier == "S5", 1.45, 1)
    d = pd.DataFrame({"job_id": np.arange(1, N + 1), "region": region, "channel": channel, "missing_info": missing.astype(int), "supplier": supplier, "friday_pm": friday.astype(int), "created_h": start})
    d["info_complete_h"] = d.created_h + intake; d["quoted_h"] = d.info_complete_h + quote; d["assigned_h"] = d.quoted_h + assign; d["completed_h"] = d.assigned_h + work; return d


SQL = """
select job_id, region, channel, missing_info, supplier, friday_pm, cast(created_h / 168 as int) + 1 as week,
       info_complete_h - created_h as intake, quoted_h - info_complete_h as quoting, assigned_h - quoted_h as assignment,
       completed_h - assigned_h as work, completed_h - created_h as total, completed_h - created_h > {t} as late
from jobs"""


def like_for_like(s, flag, by):
    """Late-rate gap between flagged and other jobs, compared within the same mix of the other causes."""
    g = s.groupby(by + [flag]).late.agg(["mean", "size"]).unstack(flag).dropna(); w = g["size"][1]
    gap = np.average(g["mean"][1] - g["mean"][0], weights=w); return gap, gap * w.sum()                   # gap, late jobs avoided if fixed


def main():
    d = simulate(); con = sqlite3.connect(":memory:"); d.to_sql("jobs", con, index=False); s = pd.read_sql(SQL.format(t=TARGET_H), con)
    s["west"] = (s.region == "West").astype(int); s["s5"] = (s.supplier == "S5").astype(int); s["phone"] = (s.channel == "Phone").astype(int); late = s.late.sum()
    gaps = {"Missing information at intake": like_for_like(s, "missing_info", ["region", "supplier", "friday_pm"]), "Friday afternoon hand-off": like_for_like(s, "friday_pm", ["missing_info", "supplier"]),
            "Slowest supplier (S5)": like_for_like(s, "s5", ["missing_info", "friday_pm"]), "West region": like_for_like(s, "west", ["missing_info", "supplier", "friday_pm"])}
    raw = {"Missing information at intake": "missing_info", "Friday afternoon hand-off": "friday_pm", "Slowest supplier (S5)": "s5", "West region": "west"}
    t = pd.DataFrame([{"cause": k, "raw_gap_pts": 100 * (s[s[raw[k]] == 1].late.mean() - s[s[raw[k]] == 0].late.mean()), "like_for_like_gap_pts": 100 * v[0], "late_jobs_linked": v[1], "share_of_late_pct": 100 * v[1] / late} for k, v in gaps.items()])
    # daily exception list, tested on the last two weeks: what would it have shown 24 hours after each job was created?
    test = d[d.created_h >= 70 * 24]; hist = d[d.completed_h < 70 * 24]; e = build_list(test, hist, age_h=24, target_h=TARGET_H); truth = (test.completed_h - test.created_h > TARGET_H).values; f = e.at_risk.values
    W = s[s.west == 1]; M = {"jobs": len(s), "late_pct": 100 * s.late.mean(), "target_h": TARGET_H, "west_late_pct": 100 * W.late.mean(), "other_late_pct": 100 * s[s.west == 0].late.mean(), "phone_missing_pct": 100 * s[s.phone == 1].missing_info.mean(), "web_missing_pct": 100 * s[s.phone == 0].missing_info.mean(),
        "median_total_missing_h": s[s.missing_info == 1].total.median(), "median_total_complete_h": s[s.missing_info == 0].total.median(), "test_jobs": len(test), "test_late": int(truth.sum()), "listed": int(f.sum()), "listed_share_pct": 100 * f.mean(), "recall_pct": 100 * (f & truth).sum() / truth.sum(), "precision_pct": 100 * (f & truth).sum() / f.sum(), "base_rate_pct": 100 * truth.mean()}
    for r in t.itertuples(): M[r.cause] = {"raw": r.raw_gap_pts, "adjusted": r.like_for_like_gap_pts, "late_jobs": r.late_jobs_linked, "share": r.share_of_late_pct}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); y = np.arange(len(t))[::-1]; ax[0].barh(y + .2, t.raw_gap_pts, .38, label="Simple comparison"); ax[0].barh(y - .2, t.like_for_like_gap_pts, .38, label="Like for like"); ax[0].set_yticks(y, t.cause); ax[0].set_title("Extra late rate (percentage points)"); ax[0].legend(frameon=False, fontsize=8)
        ax[1].barh(y, t.share_of_late_pct, color="#2b5c8a"); ax[1].set_yticks(y, [""] * len(t)); ax[1].set_title("Late jobs linked to each cause (% of all late jobs)"); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Operations Root Cause and Automation", "Why jobs finish late", M, t.round(2), [], chart); e[e.at_risk].sort_values("risk", ascending=False).round(3).head(50).to_csv(OUT / "example_exception_list.csv", index=False); d.round(2).to_csv(OUT / "jobs.csv", index=False)
    return M, t


if __name__ == "__main__":
    for r in main(): print(r)
