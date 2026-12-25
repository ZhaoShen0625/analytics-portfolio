"""Technology change project: what does the new process save, and will the project finish on time? (fictional client, simulated data)

Business analysis and project office pack: process map with timings, prioritised requirements, linked plan with critical path, risks and a one-page status report.
Run: python transformation-pmo-tracker/analysis.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402
from common.xl import book, put  # noqa: E402

OUT = HERE / "outputs"; SEED, SIMS, TODAY, DEADLINE = 6, 20_000, 38, 95     # working days from project start
CASES = 1_150                                                                # client onboarding cases a year
# step: minutes of work now, waiting days now, share redone, minutes after, waiting days after, share redone after
STEPS = {"Receive request": (12, .5, .02, 4, .1, .01), "Collect documents": (45, 4.5, .31, 20, 2.0, .10), "Check identity": (30, 1.5, .08, 12, .3, .03), "Re-key into finance system": (25, 1.0, .14, 0, 0, 0), "Approve": (15, 3.0, .05, 10, 1.0, .03), "Set up account": (28, 1.0, .06, 18, .5, .03)}
# task: days (planned), depends on, % done, days (latest estimate), owner
PLAN = {"Agree scope": (5, [], 100, 6, "Sponsor"), "Map current process": (10, ["Agree scope"], 100, 10, "Business analyst"), "Write requirements": (12, ["Map current process"], 100, 14, "Business analyst"), "Choose supplier": (15, ["Write requirements"], 40, 19, "Procurement"), "Design data migration": (10, ["Write requirements"], 60, 12, "Data lead"), "Configure system": (20, ["Choose supplier"], 0, 22, "Supplier"), "Build finance link": (12, ["Choose supplier"], 0, 16, "IT"), "Migrate data": (8, ["Design data migration", "Configure system"], 0, 9, "Data lead"), "User testing": (10, ["Migrate data", "Build finance link"], 0, 11, "Business analyst"), "Train staff": (6, ["Configure system"], 0, 6, "Change lead"), "Go live": (2, ["User testing", "Train staff"], 0, 2, "Sponsor")}
RISKS = [("Finance link needs a supplier API that is not confirmed", 4, 4, "IT", 45), ("Supplier choice slips again", 3, 5, "Procurement", 40), ("Duplicate client records in old data", 4, 3, "Data lead", 50), ("Approvers unavailable for testing", 3, 3, "Sponsor", 60), ("Staff keep using the old form", 3, 2, "Change lead", 75), ("Extra reports asked for after sign-off", 2, 3, "Business analyst", 36)]


def schedule(days):
    es, ef = {}, {}
    for k, v in PLAN.items(): es[k] = np.max(np.broadcast_arrays(*[ef[p] for p in v[1]]), axis=0) if v[1] else 0; ef[k] = es[k] + days[k]
    end = ef["Go live"]; lf = {k: end for k in PLAN}
    for k in reversed(list(PLAN)):
        for p in PLAN[k][1]: lf[p] = np.minimum(lf[p], lf[k] - days[k])
    return es, ef, {k: lf[k] - ef[k] for k in PLAN}, end


def requirements(seed=SEED):
    r = np.random.default_rng(seed); src = ["Operations", "Finance", "Compliance", "IT", "Client team"]; p = r.choice(["Must", "Should", "Could", "Won't now"], 54, p=[.41, .3, .2, .09]); d = pd.DataFrame({"id": [f"R{i + 1:02d}" for i in range(54)], "source": r.choice(src, 54), "step": r.choice(list(STEPS), 54, p=[.08, .28, .17, .2, .13, .14]), "priority": p}); d["has_test"] = np.where(r.random(54) < np.where(p == "Must", .82, .6), "Yes", "No"); d["signed_off"] = np.where(r.random(54) < .87, "Yes", "No"); return d


def workbook(path, R):
    wb = book(); n = len(STEPS) + 1; put(wb, "Process", ["Step", "Minutes now", "Wait now (days)", "Redone now", "Minutes after", "Wait after (days)", "Redone after", "Hours a year now", "Hours a year after", "Saved"], [[k, *v, f"=B{i}*(1+D{i})*$M$1/60", f"=E{i}*(1+G{i})*$M$1/60", f"=H{i}-I{i}"] for i, (k, v) in enumerate(STEPS.items(), 2)] + [["Total", f"=SUM(B2:B{n})", f"=SUM(C2:C{n})", None, f"=SUM(E2:E{n})", f"=SUM(F2:F{n})", None, f"=SUM(H2:H{n})", f"=SUM(I2:I{n})", f"=SUM(J2:J{n})"]], {4: "0%", 7: "0%", 8: "#,##0", 9: "#,##0", 10: "#,##0"}); ws = wb["Process"]; ws["L1"], ws["M1"] = "Cases a year", CASES
    row = {k: i for i, k in enumerate(PLAN, 2)}; rows = [[k, v[4], ", ".join(v[1]), v[0], v[3], v[2] / 100, ("=MAX(" + ",".join(f"I{row[p]}" for p in v[1]) + ")") if v[1] else 0, ("=MAX(" + ",".join(f"K{row[p]}" for p in v[1]) + ")") if v[1] else 0, f"=G{row[k]}+D{row[k]}", None, f"=H{row[k]}+E{row[k]}", f"=K{row[k]}-I{row[k]}", f'=IF(F{row[k]}=1,"Done",IF(L{row[k]}>5,"Red",IF(L{row[k]}>0,"Amber","Green")))'] for k, v in PLAN.items()]
    put(wb, "Plan", ["Task", "Owner", "Depends on", "Planned days", "Latest days", "% done", "Planned start", "Latest start", "Planned finish", "", "Latest finish", "Days late", "Status"], rows, {6: "0%"}, 15, 24); put(wb, "Requirements", ["ID", "Source", "Process step", "Priority", "Has a test", "Signed off", "Ready?"], [[*q, f'=IF(AND(E{i}="Yes",F{i}="Yes"),"Ready",IF(D{i}="Must","Fix now","Follow up"))'] for i, q in enumerate(R.itertuples(index=False), 2)], None, 24, 8)
    put(wb, "Risks", ["Risk", "Likelihood (1-5)", "Impact (1-5)", "Score", "Owner", "Review by day", "Level"], [[a, b, c, f"=B{i}*C{i}", o, d, f'=IF(D{i}>=15,"High",IF(D{i}>=8,"Medium","Low"))'] for i, (a, b, c, o, d) in enumerate(RISKS, 2)], None, 18, 56); g = row["Go live"]
    put(wb, "Status", ["Status report", "Value"], [["Day today", TODAY], ["Deadline (day)", DEADLINE], ["Planned finish (day)", f"=Plan!I{g}"], ["Latest finish (day)", f"=Plan!K{g}"], ["Days after deadline", "=MAX(0,B5-B3)"], ["Must-have requirements to fix now", f'=COUNTIF(Requirements!G2:G{len(R) + 1},"Fix now")'], ["High risks", '=COUNTIF(Risks!G2:G7,"High")'], ["Hours saved a year", f"=Process!J{n + 1}"], ["Overall status", '=IF(B6>5,"Red",IF(OR(B6>0,B7>0),"Amber","Green"))']], {2: "#,##0"}, 14, 38); wb.move_sheet("Status", -4); wb.save(path)


def main():
    R = requirements(); OUT.mkdir(parents=True, exist_ok=True); workbook(OUT / "project_tracker.xlsx", R); base = schedule({k: v[0] for k, v in PLAN.items()}); late = {k: v[3] for k, v in PLAN.items()}; es, ef, slack, end = schedule(late); r = np.random.default_rng(SEED); f = {k: (v[3] if v[2] == 100 else r.triangular(.9 * v[3], v[3], 1.35 * v[3], SIMS)) for k, v in PLAN.items()}; _, _, sl, E = schedule(f)
    cut = {**late, "Choose supplier": 15, "User testing": 9}; fix = {k: (f[k] if k not in ("Choose supplier", "User testing") else f[k] * cut[k] / late[k]) for k in PLAN}; E2 = schedule(fix)[3]; now = {k: v[0] * (1 + v[2]) * CASES / 60 for k, v in STEPS.items()}; aft = {k: v[3] * (1 + v[5]) * CASES / 60 for k, v in STEPS.items()}; hn, ha = sum(now.values()), sum(aft.values()); wn, wa = sum(v[1] * (1 + v[2]) for v in STEPS.values()), sum(v[4] * (1 + v[5]) for v in STEPS.values()); must = R[R.priority == "Must"]; gap = must[(must.has_test == "No") | (must.signed_off == "No")]
    M = {"cases": CASES, "hours_now": hn, "hours_after": ha, "hours_saved": hn - ha, "hours_saved_pct": 100 * (1 - ha / hn), "wait_now": wn, "wait_after": wa, "documents_share_wait_pct": 100 * STEPS["Collect documents"][1] * 1.31 / wn, "requirements": len(R), "must": len(must), "must_gaps": len(gap), "planned_finish": base[3], "latest_finish": end, "deadline": DEADLINE, "chance_on_time_pct": 100 * float(np.mean(E <= DEADLINE)), "p80_finish": float(np.quantile(E, .8)), "chance_after_fix_pct": 100 * float(np.mean(E2 <= DEADLINE)), "finance_link_slack": slack["Build finance link"], "high_risks": sum(a[1] * a[2] >= 15 for a in RISKS)}; M["critical_path"] = " > ".join(k for k in PLAN if slack[k] == 0)

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.9)); k = list(PLAN)[::-1]; ax[0].barh(k, [late[x] for x in k], left=[es[x] for x in k], color=["#c44" if slack[x] == 0 else "#7aa6c2" for x in k]); ax[0].axvline(TODAY, color="k", ls=":"); ax[0].axvline(DEADLINE, color="k"); ax[0].set(title="Latest plan (red = critical path)", xlabel="Working day: dotted = today, solid = deadline"); ax[0].tick_params(axis="y", labelsize=8); ax[1].hist(E, 50, alpha=.6, color="#c98", label="Current plan"); ax[1].hist(E2, 50, alpha=.6, color="#2b5c8a", label="With recovery actions"); ax[1].axvline(DEADLINE, color="k"); ax[1].set_title("Simulated finish day"); ax[1].set_yticks([]); ax[1].legend(frameon=False); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Transformation Project Tracker", "Process savings and delivery risk", M, pd.DataFrame({"step": list(STEPS), "hours_now": list(now.values()), "hours_after": list(aft.values())}).round(1), [], chart); return M, R


if __name__ == "__main__":
    [print(k, v if isinstance(v, str) else round(float(v), 2)) for k, v in main()[0].items()]
