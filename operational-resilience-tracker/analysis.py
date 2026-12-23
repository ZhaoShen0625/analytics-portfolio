"""Operational resilience tracker: impact analysis, recovery test and action log (simulated media company).

Question: which critical activities would not recover in time, what causes it, and are the fixes on track?
Builds an Excel tracker (formulas) and checks it against Python.
Run: python operational-resilience-tracker/analysis.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402

OUT = HERE / "outputs"

SEED = 9
TODAY = pd.Timestamp("2026-12-18")
# activity, owner team, tolerable downtime (hours), systems and sites it depends on
ACT = [("Publish breaking news", "Newsroom", 1, "CMS;Identity;Network"), ("Website and app availability", "Technology", 1, "Cloud hosting;Identity;CDN"),
       ("Print edition production", "Production", 4, "CMS;Page layout;Print partner"), ("Market data pages", "Product", 2, "Market data feed;Cloud hosting"),
       ("Subscriber sign-in", "Technology", 2, "Identity;Cloud hosting"), ("Subscription payments", "Finance", 8, "Payments provider;Billing"),
       ("Customer support", "Customer care", 8, "Telephony;CRM;Identity"), ("Advertising delivery", "Commercial", 8, "Ad server;CDN"),
       ("Payroll", "Finance", 48, "HR system;Bank portal"), ("Journalist travel safety", "Operations", 4, "Travel tracker;Telephony"),
       ("Live events", "Events", 24, "Event platform;Venue"), ("Newsletter sending", "Product", 12, "Email platform;CMS"),
       ("Syndication feeds", "Commercial", 12, "CMS;Network"), ("Office access and security", "Facilities", 12, "Access control;Network"),
       ("Supplier payments", "Finance", 72, "Billing;Bank portal"), ("Data and analytics", "Data", 48, "Cloud hosting;Data warehouse")]
# recovery time shown in the plan and time achieved in the exercise (hours)
SYS = {"CMS": (1, 1.5), "Identity": (1, 3), "Network": (.5, .5), "Cloud hosting": (1, .8), "CDN": (.5, .4), "Page layout": (4, 3), "Print partner": (4, 3.5),
       "Market data feed": (2, 1.6), "Payments provider": (4, 5), "Billing": (8, 7), "Telephony": (2, 6), "CRM": (4, 4), "Ad server": (6, 5), "HR system": (24, 20),
       "Bank portal": (24, 24), "Travel tracker": (4, 3), "Event platform": (12, 10), "Venue": (24, 20), "Email platform": (6, 6), "Access control": (8, 9), "Data warehouse": (24, 30)}


def assess():
    r = pd.DataFrame([(a, t, mtd, s) for a, t, mtd, d in ACT for s in d.split(";")], columns=["activity", "team", "tolerable_h", "dependency"])
    r["plan_h"], r["tested_h"] = r.dependency.map(lambda x: SYS[x][0]), r.dependency.map(lambda x: SYS[x][1])
    g = r.groupby("activity", sort=False).agg(team=("team", "first"), tolerable_h=("tolerable_h", "first"), plan_h=("plan_h", "max"), tested_h=("tested_h", "max")).reset_index()
    g["constraint"] = r.loc[r.groupby("activity", sort=False).tested_h.idxmax()].dependency.values
    g["on_paper"] = np.where(g.plan_h <= g.tolerable_h, "Met", "Gap"); g["in_test"] = np.where(g.tested_h <= g.tolerable_h, "Met", "Gap")
    return r, g


def actions(g, seed=SEED):
    rng = np.random.default_rng(seed); own = ["Technology", "Facilities", "Operations", "Finance", "Newsroom", "HR"]
    n = 46; a = pd.DataFrame({"action_id": [f"A{101 + i}" for i in range(n)], "owner": rng.choice(own, n), "priority": rng.choice(["High", "Medium", "Low"], n, p=[.3, .45, .25]),
                              "due": TODAY + pd.to_timedelta(rng.integers(-60, 75, n), "D"), "source": rng.choice(["Exercise", "Incident", "Audit", "Risk review"], n)})
    a["status"] = np.where(rng.random(n) < np.where(a.due < TODAY, .68, .15), "Closed", "Open")
    a["days_overdue"] = np.where((a.status == "Open") & (a.due < TODAY), (TODAY - a.due).dt.days, 0)
    a["escalate"] = (a.days_overdue > 0) & ((a.priority == "High") | (a.days_overdue > 30))
    return a


def workbook(path, r, g, a):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook(); H, B, I = Font(name="Arial", bold=True, color="FFFFFF"), Font(name="Arial"), Font(name="Arial", color="0000FF"); F = PatternFill("solid", fgColor="1F3B4D")
    def put(name, head, rows, inputs=()):
        ws = wb.create_sheet(name); ws.append(head); [ws.append(list(x)) for x in rows]
        for row in ws.iter_rows():
            for c in row: c.font = I if c.column in inputs else B
        for c in ws[1]: c.font, c.fill = H, F; ws.column_dimensions[c.column_letter].width = 24
        ws.freeze_panes = "A2"; return ws
    put("Systems", ["Dependency", "Planned recovery (h)", "Tested recovery (h)"], [[k, *v] for k, v in SYS.items()], (2, 3)); ns = len(SYS) + 1
    f = lambda i, c: f"=INDEX(Systems!${c}$2:${c}${ns},MATCH(B{i},Systems!$A$2:$A${ns},0))"
    put("Dependencies", ["Activity", "Dependency", "Planned (h)", "Tested (h)"], [[x.activity, x.dependency, f(i, "B"), f(i, "C")] for i, x in enumerate(r.itertuples(), 2)]); nd = len(r) + 1
    mx = lambda i, c: f"=SUMPRODUCT(MAX((Dependencies!$A$2:$A${nd}=A{i})*Dependencies!${c}$2:${c}${nd}))"
    put("Impact_Analysis", ["Activity", "Team", "Tolerable downtime (h)", "Planned recovery (h)", "Tested recovery (h)", "On paper", "In test"],
        [[x.activity, x.team, x.tolerable_h, mx(i, "C"), mx(i, "D"), f'=IF(D{i}<=C{i},"Met","Gap")', f'=IF(E{i}<=C{i},"Met","Gap")'] for i, x in enumerate(g.itertuples(), 2)], (3,)); ng = len(g) + 1
    ws = put("Actions", ["ID", "Owner", "Priority", "Due", "Source", "Status", "Days overdue", "Escalate?"],
             [[x.action_id, x.owner, x.priority, x.due.to_pydatetime(), x.source, x.status, f'=IF(AND(F{i}="Open",D{i}<Summary!$B$1),Summary!$B$1-D{i},0)',
               f'=IF(AND(G{i}>0,OR(C{i}="High",G{i}>30)),"Yes","No")'] for i, x in enumerate(a.itertuples(), 2)], (4, 6)); na = len(a) + 1
    for i in range(2, na + 1): ws.cell(i, 4).number_format = "dd mmm yyyy"; ws.cell(i, 7).number_format = "0"
    ws = put("Summary", ["Review date", TODAY.to_pydatetime()], [["Activities with a gap on paper", f'=COUNTIF(Impact_Analysis!F2:F{ng},"Gap")'], ["Activities with a gap in the test", f'=COUNTIF(Impact_Analysis!G2:G{ng},"Gap")'],
                                                             ["Open actions", f'=COUNTIF(Actions!F2:F{na},"Open")'], ["Overdue actions", f'=COUNTIF(Actions!G2:G{na},">0")'], ["Actions to escalate", f'=COUNTIF(Actions!H2:H{na},"Yes")']])
    ws["B1"].number_format = "dd mmm yyyy"; ws.column_dimensions["A"].width = 36; del wb["Sheet"]; wb.move_sheet("Summary", -4); wb.save(path)


def main():
    r, g = assess(); a = actions(g); OUT.mkdir(parents=True, exist_ok=True); workbook(OUT / "resilience_tracker.xlsx", r, g, a)
    gaps = g[g.in_test == "Gap"]; fix = gaps.constraint.value_counts(); top2 = list(fix.index[:2])
    s2 = {k: (min(v) if k in ("Identity", "Telephony") else v[1]) for k, v in SYS.items()}
    after = r.assign(t=r.dependency.map(s2)).groupby("activity", sort=False).agg(t=("t", "max"), m=("tolerable_h", "first")); op = a[a.status == "Open"]
    M = {"activities": len(g), "dependencies": len(SYS), "gaps_on_paper": int((g.on_paper == "Gap").sum()), "gaps_in_test": len(gaps), "gap_activities": list(gaps.activity), "constraints": fix.to_dict(),
         "gaps_after_fixing_identity_and_telephony": int((after.t > after.m).sum()), "actions": len(a), "open": len(op), "overdue": int((a.days_overdue > 0).sum()), "escalate": int(a.escalate.sum()),
         "overdue_share_top_owner_pct": 100 * a[a.days_overdue > 0].owner.value_counts(normalize=True).iloc[0], "top_overdue_owner": a[a.days_overdue > 0].owner.value_counts().index[0]}

    def chart(path):
        fig, ax = plt.subplots(figsize=(8.5, 4.6)); x = g.assign(q=g.tested_h / g.tolerable_h).sort_values("q")
        ax.barh(x.activity, x.q, color=["#c44" if v > 1 else "#69c" for v in x.q]); ax.axvline(1, color="k", lw=.8); ax.set_title("Tested recovery time as a multiple of tolerable downtime")
        fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Operational Resilience Tracker", "Recovery gaps and action tracking", M, g, [], chart); a.to_csv(OUT / "action_log.csv", index=False)
    return M, g


if __name__ == "__main__":
    for x in main(): print(x)
