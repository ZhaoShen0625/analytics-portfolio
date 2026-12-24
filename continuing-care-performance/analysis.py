"""NHS continuing healthcare assessments: are decisions made within 28 days, and where do cases wait? (simulated data, no real patients)

Steps: SQL data-quality rules -> fair performance measure (open cases included) -> where the days go -> formula-driven Excel report.
Run: python continuing-care-performance/analysis.py
"""
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402
from common.xl import book, put  # noqa: E402

OUT = HERE / "outputs"; SEED, N, END, DAYS, TARGET = 19, 5200, pd.Timestamp("2026-11-30"), 28, 80
AREAS = {"Area A": 1.0, "Area B": .85, "Area C": 1.05, "Area D": .9, "Area E": 1.9, "Area F": 1.0}   # wait for the social care assessor


def simulate(seed=SEED):
    r = np.random.default_rng(seed); a = r.choice(list(AREAS), N, p=[.2, .18, .17, .17, .16, .12]); m = np.array([AREAS[x] for x in a]); s = pd.Timestamp("2025-12-01") + pd.to_timedelta(r.integers(0, 365, N), "D")
    docs = r.random(N) < .24; s1 = r.gamma(2, 2, N) + docs * r.gamma(3, 3, N); s2 = r.gamma(2.2, 3.6, N) * m; s3 = r.gamma(2, 1.5, N); s4 = r.gamma(2, 2.0, N); t = np.ceil(np.c_[s1, s1 + s2, s1 + s2 + s3, s1 + s2 + s3 + s4])
    d = pd.DataFrame({"referral_id": [f"CC{100000 + i}" for i in range(N)], "area": a, "referral_date": s}); names = ["evidence_complete", "assessor_booked", "assessment_held", "decision_made"]
    for i, n in enumerate(names): x = s + pd.to_timedelta(t[:, i], "D"); d[n] = x.where(x <= END)
    d["outcome"] = np.where(d.decision_made.isna(), "", r.choice(["Eligible", "Not eligible"], N, p=[.27, .73])); d["issue"] = ""; ok = np.flatnonzero(d.decision_made.notna()); k = r.permutation(ok); q = np.split(k[:178], [48, 90, 128])
    d.loc[q[0], "decision_made"] = d.loc[q[0], "referral_date"] - pd.to_timedelta(r.integers(1, 200, len(q[0])), "D"); d.loc[q[0], "issue"] = "Decision before referral"; d.loc[q[1], "assessment_held"] = pd.NaT; d.loc[q[1], "issue"] = "Decision with no assessment date"
    d.loc[q[2], "area"] = d.loc[q[2], "area"].str.upper().str.replace(" ", ""); d.loc[q[2], "issue"] = "Unknown area code"; d.loc[q[3], "outcome"] = ""; d.loc[q[3], "issue"] = "Decision with no outcome"; du = d.iloc[r.choice(k[178:], 66, replace=False)].assign(issue="Duplicate referral"); return pd.concat([d, du], ignore_index=True)


RULES = """
with x as (select rowid as rid, *, row_number() over (partition by referral_id order by rowid) as copy from referrals)
select rid, case when copy > 1 then 'Duplicate referral' when decision_made < referral_date then 'Decision before referral'
  when decision_made is not null and assessment_held is null then 'Decision with no assessment date'
  when area not in ('Area A','Area B','Area C','Area D','Area E','Area F') then 'Unknown area code'
  when decision_made is not null and outcome = '' then 'Decision with no outcome' else '' end as rule from x order by rid"""


def quality(d):
    con = sqlite3.connect(":memory:"); e = d.copy()
    for c in e.columns:
        if str(e[c].dtype).startswith("datetime"): e[c] = e[c].dt.strftime("%Y-%m-%d").where(e[c].notna(), None)
    e.to_sql("referrals", con, index=False); return pd.read_sql(RULES, con).rule.values


def performance(d):
    """Completed-only looks at decided cases. The fair measure also counts open cases already past 28 days as late."""
    w = (d.decision_made - d.referral_date).dt.days; age = (END - d.referral_date).dt.days; done = d.decision_made.notna(); ok = done & (w <= DAYS); due = done | (age > DAYS); return pd.Series({"completed_only": 100 * ok.sum() / done.sum(), "fair": 100 * ok.sum() / due.sum(), "open": (~done).sum(), "open_over": (~done & (age > DAYS)).sum()})


def workbook(path, c):
    wb = book(); f = lambda x: None if pd.isna(x) else x.to_pydatetime(); rows = []; n = len(c) + 1
    for i, r in enumerate(c.itertuples(), 2): rows.append([r.referral_id, r.area, f(r.referral_date), f(r.evidence_complete), f(r.assessor_booked), f(r.assessment_held), f(r.decision_made), f'=IF(G{i}="",Report!$B$1-C{i},G{i}-C{i})', f'=IF(G{i}="",IF(H{i}>Report!$D$1,"Open: over limit","Open: in time"),IF(H{i}>Report!$D$1,"Late","On time"))', f'=TEXT(C{i},"yyyy-mm")'])
    dt = {k: "dd mmm yyyy" for k in range(3, 8)}; put(wb, "Referrals", ["Referral", "Area", "Referred", "Evidence complete", "Assessor booked", "Assessment held", "Decision", "Days", "Status", "Month"], rows, dt | {8: "0"}, first=14); S = "Referrals!"; cn = lambda a, s: f'COUNTIFS({S}$B$2:$B${n},{a},{S}$I$2:$I${n},"{s}")'
    rp = [["Area", "On time", "Late", "Open: over limit", "Open: in time", "Completed only %", "Fair measure %", "Meets target?"]] + [[a, *("=" + cn(f"A{i}", s) for s in ("On time", "Late", "Open: over limit", "Open: in time")), f"=B{i}/(B{i}+C{i})", f"=B{i}/(B{i}+C{i}+D{i})", f'=IF(G{i}*100>=$F$1,"Yes","No")'] for i, a in enumerate(AREAS, 3)]
    rp.append(["All areas", *(f"=SUM({k}3:{k}8)" for k in "BCDE"), "=B9/(B9+C9)", "=B9/(B9+C9+D9)", '=IF(G9*100>=$F$1,"Yes","No")']); ws = put(wb, "Report", ["Report date", END.to_pydatetime(), "Limit (days)", DAYS, "Target %", TARGET], rp, {6: "0.0%", 7: "0.0%"}); ws["B1"].number_format = "dd mmm yyyy"; wb.move_sheet("Report", -1); wb.save(path)


def main():
    d = simulate(); d["rule"] = quality(d); bad = d.rule != ""; fixable = d.rule == "Unknown area code"; d.loc[fixable, "area"] = "Area " + d.loc[fixable, "area"].str[-1]; drop = d.rule.isin(["Duplicate referral", "Decision before referral"]); c = d[~drop].reset_index(drop=True); OUT.mkdir(parents=True, exist_ok=True); workbook(OUT / "continuing_care_report.xlsx", c)
    P = performance(c); A = c.groupby("area").apply(performance, include_groups=False).reset_index(); st = ["referral_date", "evidence_complete", "assessor_booked", "assessment_held", "decision_made"]; nm = ["Collect evidence", "Wait for assessor", "Hold assessment", "Make decision"]; z = c.dropna(subset=st); L = pd.DataFrame({n: (z[b] - z[a]).dt.days for n, a, b in zip(nm, st, st[1:])}); late = L.sum(axis=1) > DAYS; G = L.groupby(late).mean(); ex = G.loc[True] - G.loc[False]
    e = z.area == "Area E"; full = z.assign(total=L.sum(axis=1)); fix = L.astype(float); fix.loc[e, "Wait for assessor"] = fix.loc[e, "Wait for assessor"] * L.loc[~e, "Wait for assessor"].mean() / L.loc[e, "Wait for assessor"].mean(); before, after = 100 * (full.total <= DAYS).mean(), 100 * (fix.sum(axis=1) <= DAYS).mean(); due = c[c.decision_made.isna()].assign(age=lambda x: (END - x.referral_date).dt.days); soon = due[(due.age <= DAYS) & (due.age > DAYS - 7)]
    M = {"rows": len(d), "issues_found": int(bad.sum()), "issues_planted": int((d.issue != "").sum()), "correct": int((d.rule == d.issue).sum() - (d.issue == "").sum()), "removed": int(drop.sum()), "corrected": int(fixable.sum()), "queried": int(d.rule.isin(["Decision with no assessment date", "Decision with no outcome"]).sum()), "cases": len(c), **P.to_dict(), "wait_share_of_excess_pct": 100 * ex["Wait for assessor"] / ex.sum(), "assessor_wait_E": L.loc[e, "Wait for assessor"].mean(), "assessor_wait_other": L.loc[~e, "Wait for assessor"].mean(), "E_fair": A.set_index("area").fair["Area E"], "E_share_late_pct": 100 * e[late].mean(), "E_share_cases_pct": 100 * e.mean(), "before_fix": before, "after_fix": after, "due_next_7_days": len(soon)}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); w = .38; i = np.arange(len(A)); ax[0].bar(i - w / 2, A.completed_only, w, label="Completed cases only"); ax[0].bar(i + w / 2, A.fair, w, label="Including overdue open cases"); ax[0].axhline(TARGET, color="k", ls=":", label="Target (assumed)"); ax[0].set_xticks(i, A.area); ax[0].set_ylim(0, 119); ax[0].legend(frameon=False, fontsize=8, ncol=2); ax[0].set_title("Decisions within 28 days (%)"); G.rename(index={False: "On time", True: "Late"}).plot.barh(stacked=True, ax=ax[1]); ax[1].legend(frameon=False, fontsize=8); ax[1].set(title="Average days by stage", ylabel=""); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Continuing Care Performance", "Decisions within 28 days and where cases wait", M, A.round(2), [], chart); return M, A


if __name__ == "__main__":
    m, A = main(); [print(k, round(float(v), 2)) for k, v in m.items()]; print(A.round(1))
