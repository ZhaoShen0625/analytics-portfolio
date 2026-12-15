"""See README.md in this folder. Simulated CRM export (fixed seed) shaped like a Salesforce report: partners,
campaigns and leads with stage dates. Every number is reproducible."""
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403

rng = np.random.default_rng(55)
COUNTRIES = {"UK": ("UKI", 0.48), "Ireland": ("UKI", 0.12), "Sweden": ("Nordics", 0.14), "Norway": ("Nordics", 0.09),
             "Denmark": ("Nordics", 0.10), "Finland": ("Nordics", 0.07)}
SOURCES = {"Inbound": 0.34, "Outbound": 0.22, "Partner": 0.28, "Campaign": 0.16}
STAGES = ["Lead", "MQL", "SQL", "Opportunity", "Won"]


def make_crm():
    n_p = 30
    p_country = rng.choice(list(COUNTRIES), n_p, p=[v[1] for v in COUNTRIES.values()])
    partners = pd.DataFrame({"partner_id": [f"P{i:02d}" for i in range(1, n_p + 1)], "country": p_country,
                             "tier": rng.choice(["Gold", "Silver", "Registered"], n_p, p=[0.2, 0.35, 0.45]),
                             "type": rng.choice(["Reseller", "Referral", "Tech integration"], n_p, p=[0.4, 0.35, 0.25])})
    # partner productivity is very uneven (a few partners bring most deals)
    partners["quality"] = np.minimum(rng.lognormal(0, 0.55, n_p) * partners.tier.map({"Gold": 2.0, "Silver": 1.2, "Registered": 0.6}), 3.0)
    partners.loc[rng.choice(n_p, 6, replace=False), "dormant_from"] = "2026-05-01"
    camps = pd.DataFrame({"campaign_id": [f"C{i:02d}" for i in range(1, 13)],
                          "channel": ["Event", "Event", "Event", "Webinar", "Webinar", "Webinar", "Paid social", "Paid social",
                                      "Paid social", "Partner co-marketing", "Partner co-marketing", "Partner co-marketing"],
                          "cost_gbp": [42000, 35000, 28000, 6000, 5000, 4500, 22000, 18000, 15000, 9000, 8000, 7000]})
    n = 6000
    created = pd.to_datetime("2025-01-01") + pd.to_timedelta(rng.integers(0, 700, n), unit="D")
    src = rng.choice(list(SOURCES), n, p=list(SOURCES.values()))
    country = rng.choice(list(COUNTRIES), n, p=[v[1] for v in COUNTRIES.values()])
    leads = pd.DataFrame({"lead_id": np.arange(1, n + 1), "created": created, "source": src, "country": country})
    leads["region"] = leads.country.map({k: v[0] for k, v in COUNTRIES.items()})
    leads["partner_id"] = None; leads["campaign_id"] = None
    pm = leads.source == "Partner"
    w = partners.quality / partners.quality.sum()
    leads.loc[pm, "partner_id"] = rng.choice(partners.partner_id, pm.sum(), p=w)
    dorm = leads.partner_id.map(partners.set_index("partner_id").dormant_from).notna() & (leads.created >= "2026-05-01")
    leads = leads[~dorm].reset_index(drop=True)                      # dormant partners stop sending leads
    cm = leads.source == "Campaign"
    leads.loc[cm, "campaign_id"] = rng.choice(camps.campaign_id, cm.sum(), p=[.06, .06, .05, .12, .11, .1, .12, .1, .09, .07, .06, .06])
    # stage progression: conversion depends on source, partner quality, region and channel
    base = {"Inbound": [.55, .5, .6, .28], "Outbound": [.35, .45, .55, .22], "Partner": [.7, .62, .66, .36], "Campaign": [.45, .42, .52, .24]}
    q = leads.partner_id.map(partners.set_index("partner_id").quality).fillna(1.0)
    chan = leads.campaign_id.map(camps.set_index("campaign_id").channel)
    reached = np.zeros(len(leads), int)
    for k in range(4):
        p = np.array([base[s][k] for s in leads.source]) * np.where(leads.source == "Partner", np.clip(0.75 + 0.15 * q, 0.6, 1.35), 1.0)
        p *= np.where(leads.region == "Nordics", 1.06, 1.0)
        p *= np.where((chan == "Event") & (k == 3), 1.35, np.where((chan == "Paid social") & (k >= 2), 0.7, 1.0))
        adv = (reached == k) & (rng.random(len(leads)) < np.clip(p, 0, 0.95))
        reached[adv] += 1
    leads["stage_reached"] = [STAGES[r] for r in reached]
    lost = (reached == 3)
    leads["status"] = np.where(reached == 4, "Closed Won", np.where(lost, "Closed Lost", "Open/Disqualified"))
    leads["cycle_days"] = np.where(reached >= 3, rng.gamma(4, 14, len(leads)).round(), np.nan)
    leads["closed"] = leads.created + pd.to_timedelta(leads.cycle_days.fillna(0), unit="D")
    arr = rng.lognormal(np.log(9000), 0.6, len(leads)) * np.where(leads.source == "Partner", 1.15, 1.0)
    leads["arr_gbp"] = np.where(reached == 4, arr.round(-2), np.nan)
    # reps' stage probabilities on opportunities (set before the outcome is known) are optimistic
    leads["rep_probability"] = np.where(reached >= 3, np.clip(rng.normal(0.55, 0.15, len(leads)), 0.1, 0.9), np.nan)
    # CRM hygiene problems a real export has
    bad = rng.random(len(leads))
    leads.loc[(leads.source == "Partner") & (bad < 0.06), "partner_id"] = None                     # partner not tagged
    leads.loc[(leads.status == "Closed Won") & (bad > 0.97), "arr_gbp"] = np.nan                   # won without amount
    leads["company_key"] = leads.lead_id
    dup = leads.sample(90, random_state=3).copy(); dup["lead_id"] = np.arange(len(leads) + 1, len(leads) + 91)
    leads = pd.concat([leads, dup], ignore_index=True)                                             # the same company entered twice
    return partners, camps, leads


SQL_CHECKS = {
    "duplicate_records": "SELECT COUNT(*) - COUNT(DISTINCT company_key || '-' || created || '-' || source) FROM leads",
    "partner_source_without_partner": "SELECT COUNT(*) FROM leads WHERE source = 'Partner' AND partner_id IS NULL",
    "won_without_arr": "SELECT COUNT(*) FROM leads WHERE status = 'Closed Won' AND arr_gbp IS NULL",
    "campaign_source_without_campaign": "SELECT COUNT(*) FROM leads WHERE source = 'Campaign' AND campaign_id IS NULL",
}
SQL_PARTNERS = """
WITH p AS (
  SELECT partner_id,
         COUNT(*) AS leads,
         SUM(CASE WHEN stage_reached IN ('Opportunity', 'Won') THEN 1 ELSE 0 END) AS opps,
         SUM(CASE WHEN status = 'Closed Won' THEN 1 ELSE 0 END) AS won,
         SUM(COALESCE(arr_gbp, 0)) AS arr_won,
         AVG(CASE WHEN status = 'Closed Won' THEN cycle_days END) AS won_cycle_days,
         MAX(created) AS last_lead
  FROM clean WHERE partner_id IS NOT NULL GROUP BY partner_id)
SELECT p.*, ROUND(won * 1.0 / NULLIF(opps, 0), 3) AS win_rate,
       RANK() OVER (ORDER BY arr_won DESC) AS arr_rank
FROM p ORDER BY arr_won DESC
"""


def run(out):
    partners, camps, leads = make_crm()
    con = sqlite3.connect(":memory:")
    leads.assign(created=leads.created.dt.strftime("%Y-%m-%d"), closed=leads.closed.dt.strftime("%Y-%m-%d")).to_sql("leads", con, index=False)
    checks = {k: int(con.execute(q).fetchone()[0]) for k, q in SQL_CHECKS.items()}
    # clean: drop duplicates, keep untagged partner leads in totals but out of the partner scorecard
    clean = leads.drop_duplicates(subset=["company_key", "created", "source"]).copy()
    clean.assign(created=clean.created.dt.strftime("%Y-%m-%d"), closed=clean.closed.dt.strftime("%Y-%m-%d")).to_sql("clean", con, index=False)

    # 1) funnel by source and region
    def funnel(g):
        r = {s: (g.stage_reached.map(STAGES.index) >= i).mean() for i, s in enumerate(STAGES)}
        return pd.Series({"leads": len(g), "to_sql": r["SQL"], "to_opp": r["Opportunity"], "lead_to_won": r["Won"],
                          "opp_win_rate": r["Won"] / r["Opportunity"], "arr_won": g.arr_gbp.sum()})
    by_src = clean.groupby("source").apply(funnel, include_groups=False)
    by_reg = clean.groupby("region").apply(funnel, include_groups=False)

    # 2) partner scorecard (SQL with a window function)
    sc = pd.read_sql(SQL_PARTNERS, con).merge(partners.drop(columns="quality"), on="partner_id")
    sc["arr_share"] = sc.arr_won / sc.arr_won.sum()
    top_n = max(1, round(0.2 * len(sc))); top_share = sc.nlargest(top_n, "arr_won").arr_won.sum() / sc.arr_won.sum()
    asof = clean.created.max()
    sc["days_since_last_lead"] = (asof - pd.to_datetime(sc.last_lead)).dt.days
    dormant = sc[sc.days_since_last_lead > 150]
    tier_tbl = sc.groupby("tier").agg(partners=("partner_id", "count"), arr_won=("arr_won", "sum"), win_rate=("win_rate", "mean"))

    # 3) campaign ROI
    cw = clean[clean.campaign_id.notna()].groupby("campaign_id").agg(leads=("lead_id", "count"),
            opps=("stage_reached", lambda s: s.isin(["Opportunity", "Won"]).sum()), won=("status", lambda s: (s == "Closed Won").sum()),
            arr=("arr_gbp", "sum")).reset_index().merge(camps, on="campaign_id")
    ch = cw.groupby("channel")[["cost_gbp", "leads", "opps", "won", "arr"]].sum()
    ch["cost_per_opp"] = ch.cost_gbp / ch.opps; ch["cac"] = ch.cost_gbp / ch.won; ch["arr_per_gbp"] = ch.arr / ch.cost_gbp

    # 4) bookings forecast backtest: rep probabilities vs historical stage conversion, by quarter
    clean["q_created"] = clean.created.dt.to_period("Q")
    rows = []
    quarters = sorted(clean.q_created.unique())[2:-1]
    for qtr in quarters:
        hist = clean[clean.q_created < qtr]
        hist_win = (hist.stage_reached == "Won").sum() / hist.stage_reached.isin(["Opportunity", "Won"]).sum()
        book = clean[clean.q_created == qtr]
        opps = book[book.stage_reached.isin(["Opportunity", "Won"])]
        avg_arr = hist.arr_gbp.mean()
        actual = book.arr_gbp.sum()
        rep = opps.rep_probability.sum() * avg_arr
        hst = len(opps) * hist_win * avg_arr
        rows.append({"quarter": str(qtr), "actual": actual, "rep_weighted": rep, "historical_rate": hst})
    fc = pd.DataFrame(rows)
    mape = {k: float((fc[k] / fc.actual - 1).abs().mean()) for k in ["rep_weighted", "historical_rate"]}
    bias = {k: float((fc[k] / fc.actual - 1).mean()) for k in ["rep_weighted", "historical_rate"]}

    def chart(path):
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
        ax = axes[0]; s = sc.sort_values("arr_won", ascending=False)
        cum = s.arr_won.cumsum() / s.arr_won.sum()
        ax.bar(range(len(s)), s.arr_won / 1000, color=np.where(s.days_since_last_lead > 150, "#c9483c", "#142033"))
        ax2 = ax.twinx(); ax2.plot(range(len(s)), cum * 100, color="#f0b429", lw=2); ax2.set_ylim(0, 105); ax2.set_ylabel("cumulative %")
        ax.set(title="ARR won by partner (£k); red = no lead in 150+ days", xticks=[])
        ax = axes[1]; c = ch.sort_values("arr_per_gbp")
        ax.barh(c.index, c.arr_per_gbp, color="#142033"); ax.set(title="First-year ARR per £1 of campaign spend")
        for a in [axes[0], axes[1]]: a.spines[["top", "right"]].set_visible(False)
        fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig)

    return save(out, "B2B Partner Funnel and CRM Analytics",
                "CRM hygiene checks in SQL, funnel conversion by source and region, a partner scorecard, campaign ROI and a backtested bookings forecast.",
                {"raw_records": len(leads), "clean_records": len(clean), **{f"check_{k}": v for k, v in checks.items()},
                 "partners": len(sc), "top20pct_partner_arr_share": top_share, "dormant_partners": len(dormant),
                 "dormant_partner_arr_last_year": float(dormant.arr_won.sum()),
                 "partner_lead_to_won": by_src.loc["Partner", "lead_to_won"], "inbound_lead_to_won": by_src.loc["Inbound", "lead_to_won"],
                 "partner_share_of_leads": by_src.loc["Partner", "leads"] / len(clean), "partner_share_of_arr": by_src.loc["Partner", "arr_won"] / by_src.arr_won.sum(),
                 "nordics_opp_win_rate": by_reg.loc["Nordics", "opp_win_rate"], "uki_opp_win_rate": by_reg.loc["UKI", "opp_win_rate"],
                 "event_arr_per_gbp": ch.loc["Event", "arr_per_gbp"], "webinar_arr_per_gbp": ch.loc["Webinar", "arr_per_gbp"],
                 "paid_social_arr_per_gbp": ch.loc["Paid social", "arr_per_gbp"], "cosell_arr_per_gbp": ch.loc["Partner co-marketing", "arr_per_gbp"],
                 "forecast_mape_rep": mape["rep_weighted"], "forecast_mape_hist": mape["historical_rate"],
                 "forecast_bias_rep": bias["rep_weighted"], "forecast_bias_hist": bias["historical_rate"]},
                sc.round(3), [], chart,
                extra={"funnel_by_source": by_src.round(3).reset_index().to_dict("records"), "funnel_by_region": by_reg.round(3).reset_index().to_dict("records"),
                       "tiers": tier_tbl.round(3).reset_index().to_dict("records"), "channels": ch.round(2).reset_index().to_dict("records"),
                       "forecast_backtest": fc.round(0).to_dict("records"), "dormant_partner_ids": dormant.partner_id.tolist(),
                       "sql_checks": SQL_CHECKS, "data": "simulated CRM export, seed 55"})


if __name__ == "__main__":
    import json
    r = run(HERE / "outputs")
    print(json.dumps(r["metrics"], indent=1))
    for k in ["funnel_by_source", "funnel_by_region", "tiers", "channels", "forecast_backtest"]:
        print(k); print(pd.DataFrame(r[k]).to_string())
