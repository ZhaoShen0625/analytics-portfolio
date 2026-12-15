"""See README.md in this folder. Simulated multi-source incident reports (fixed seed) around real city coordinates;
fictional client sites and travellers."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403

rng = np.random.default_rng(77)
CITIES = {  # name: (lat, lon, base incident rate)
    "London": (51.507, -0.128, 1.0), "Paris": (48.857, 2.352, 1.0), "Lagos": (6.524, 3.379, 2.2), "Nairobi": (-1.292, 36.822, 1.8),
    "Johannesburg": (-26.204, 28.047, 1.9), "Dubai": (25.205, 55.271, 0.5), "Istanbul": (41.008, 28.978, 1.3), "Mumbai": (19.076, 72.878, 1.5),
    "Karachi": (24.861, 67.010, 2.0), "Bangkok": (13.756, 100.502, 1.2), "Jakarta": (-6.208, 106.846, 1.4), "Manila": (14.600, 120.984, 1.5),
    "Shanghai": (31.230, 121.474, 0.6), "Hong Kong": (22.320, 114.169, 0.8), "Mexico City": (19.433, -99.133, 1.9), "Bogota": (4.711, -74.072, 1.8),
    "Sao Paulo": (-23.551, -46.633, 1.7), "Cairo": (30.044, 31.236, 1.4), "Warsaw": (52.230, 21.012, 0.6), "Beirut": (33.894, 35.502, 1.8),
}
CATS = {"Terrorism": 4.2, "Armed conflict": 4.0, "Civil unrest": 2.8, "Crime": 2.4, "Natural hazard": 3.2, "Transport disruption": 1.8, "Health": 2.2, "Cyber": 2.6}
CAT_P = [0.05, 0.04, 0.22, 0.27, 0.08, 0.2, 0.07, 0.07]
SOURCES = ["Wire service", "Local media", "Social media", "Government", "Partner network"]
PROX = [(2, 1.0), (10, 0.6), (50, 0.25)]          # km band upper edge, weight
CRIT = {"Office": 1.0, "Data centre": 1.2, "Traveller": 1.3}


def haversine(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = np.sin((lat2 - lat1) * p / 2) ** 2 + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lon2 - lon1) * p / 2) ** 2
    return 2 * 6371 * np.arcsin(np.sqrt(a))


def offset(lat, lon, km, bearing):
    return lat + km / 111 * np.cos(bearing), lon + km / (111 * np.cos(lat * np.pi / 180)) * np.sin(bearing)


def make_assets():
    rows = []
    names = list(CITIES)
    for i, c in enumerate(rng.choice(names, 25, replace=True)):
        lat, lon = offset(CITIES[c][0], CITIES[c][1], rng.uniform(0, 6), rng.uniform(0, 2 * np.pi))
        rows.append({"asset": f"Site {i + 1:02d}", "type": "Data centre" if i % 6 == 0 else "Office", "city": c, "lat": lat, "lon": lon})
    for i in range(40):
        c = rng.choice(names)
        lat, lon = offset(CITIES[c][0], CITIES[c][1], rng.uniform(0, 12), rng.uniform(0, 2 * np.pi))
        rows.append({"asset": f"Traveller {i + 1:02d}", "type": "Traveller", "city": c, "lat": lat, "lon": lon})
    return pd.DataFrame(rows)


def make_reports(days=7):
    inc, rep = [], []
    t0 = pd.Timestamp("2026-12-07")
    iid = 0
    for c, (lat, lon, rate) in CITIES.items():
        for _ in range(rng.poisson(rate * 3.6 * days)):
            iid += 1
            cat = rng.choice(list(CATS), p=CAT_P)
            sev = int(np.clip(round(rng.normal(CATS[cat], 0.9)), 1, 5))
            ilat, ilon = offset(lat, lon, rng.exponential(9), rng.uniform(0, 2 * np.pi))
            t = t0 + pd.Timedelta(minutes=int(rng.uniform(0, days * 1440)))
            inc.append({"incident": iid, "city": c, "category": cat, "severity": sev, "lat": ilat, "lon": ilon, "time": t})
            for k in range(1 + rng.poisson(0.6 + 0.4 * sev)):     # bigger events get more reports
                rlat, rlon = offset(ilat, ilon, rng.exponential(0.8), rng.uniform(0, 2 * np.pi))
                rep.append({"report_id": len(rep) + 1, "incident": iid, "source": rng.choice(SOURCES), "city": c, "category": cat,
                            "severity_reported": int(np.clip(sev + rng.choice([-1, 0, 0, 0, 1]), 1, 5)),
                            "lat": rlat, "lon": rlon, "time": t + pd.Timedelta(minutes=int(abs(rng.normal(0, 45)) + 60 * k * rng.random()))})
    return pd.DataFrame(inc), pd.DataFrame(rep).sort_values("time").reset_index(drop=True)


def dedupe(rep, km=3.0, hours=4.0):
    """Greedy clustering: a report joins the most recent open cluster of the same category within km and hours."""
    cl, centres = np.full(len(rep), -1), []
    for i, r in rep.iterrows():
        best, bd = None, km
        for j, (lat, lon, t, cat, n) in enumerate(centres):
            if cat != r.category or (r.time - t).total_seconds() / 3600 > hours:
                continue
            d = haversine(lat, lon, r.lat, r.lon)
            if d <= bd:
                best, bd = j, d
        if best is None:
            centres.append([r.lat, r.lon, r.time, r.category, 1]); cl[i] = len(centres) - 1
        else:
            lat, lon, t, cat, n = centres[best]
            centres[best] = [(lat * n + r.lat) / (n + 1), (lon * n + r.lon) / (n + 1), max(t, r.time), cat, n + 1]; cl[i] = best
    return cl


def pair_scores(truth, pred):
    """Pairwise precision/recall of a clustering against true incident ids."""
    from collections import Counter
    def pairs(lbl): return sum(v * (v - 1) // 2 for v in Counter(lbl).values())
    both = pairs(list(zip(truth, pred)))
    return both / max(pairs(pred), 1), both / max(pairs(truth), 1)


def action(r):
    if r.tier == "Flash":
        return "Call the traveller now and confirm they are safe." if r.asset_type == "Traveller" else "Call the site security lead now."
    if r.tier == "Alert":
        return "Message the traveller with advice to avoid the area." if r.asset_type == "Traveller" else "Notify the site security lead within the hour."
    return "Include in the daily brief."


def tier(score):
    return "Flash" if score >= 4.0 else "Alert" if score >= 2.0 else "Daily brief" if score >= 0.75 else "Log only"


def run(out):
    assets = make_assets()
    inc, rep = make_reports()
    rep["cluster"] = dedupe(rep)
    prec, rec = pair_scores(rep.incident.tolist(), rep.cluster.tolist())
    ev = rep.groupby("cluster").agg(category=("category", "first"), city=("city", "first"), lat=("lat", "mean"), lon=("lon", "mean"),
                                    first_seen=("time", "min"), reports=("report_id", "count"), sources=("source", "nunique"),
                                    severity=("severity_reported", "median"), incident=("incident", lambda s: s.mode().iloc[0])).reset_index()
    # exposure: nearest asset and risk score
    d = haversine(ev.lat.values[:, None], ev.lon.values[:, None], assets.lat.values[None, :], assets.lon.values[None, :])
    w = np.select([d <= PROX[0][0], d <= PROX[1][0], d <= PROX[2][0]], [PROX[0][1], PROX[1][1], PROX[2][1]], 0.0)
    crit = assets.type.map(CRIT).values[None, :]
    conf = np.where(ev.sources.values >= 2, 1.0, 0.8)[:, None]          # single-source reports count a little less
    score = ev.severity.values[:, None] * w * crit * conf / 1.5
    k = score.argmax(axis=1)
    ev["asset"], ev["asset_type"], ev["distance_km"], ev["score"] = assets.asset.values[k], assets.type.values[k], d[np.arange(len(ev)), k].round(1), score.max(axis=1).round(2)
    ev["assets_within_10km"] = (d <= 10).sum(axis=1)
    ev["tier"] = ev.score.map(tier)

    # baseline: alert on every raw report with severity >= 3 within 50km of any asset
    dr = haversine(rep.lat.values[:, None], rep.lon.values[:, None], assets.lat.values[None, :], assets.lon.values[None, :])
    naive_alerts = int(((rep.severity_reported >= 3) & (dr.min(axis=1) <= 50)).sum())
    triage_alerts = int(ev.tier.isin(["Flash", "Alert"]).sum())
    # did triage catch every truly serious, nearby incident? (true severity >= 4 within 2km of an asset)
    di = haversine(inc.lat.values[:, None], inc.lon.values[:, None], assets.lat.values[None, :], assets.lon.values[None, :]).min(axis=1)
    serious = set(inc.incident[(inc.severity >= 4) & (di <= 2)])
    flagged = set(ev.incident[ev.tier.isin(["Flash", "Alert"])])
    caught = len(serious & flagged) / max(len(serious), 1)

    # daily brief for one day
    day = pd.Timestamp("2026-12-11")
    brief = ev[(ev.first_seen >= day) & (ev.first_seen < day + pd.Timedelta(days=1)) & (ev.tier != "Log only")].sort_values("score", ascending=False)
    lines = [f"# Daily risk brief: {day:%d %b %Y}", "", f"{len(brief)} incidents touched client assets ({(brief.tier == 'Flash').sum()} flash, {(brief.tier == 'Alert').sum()} alert).", ""]
    for _, r in brief.head(8).iterrows():
        lines.append(f"- **{r.tier}: {r.category} in {r.city}** ({r.first_seen:%H:%M} UTC), severity {r.severity:.0f}/5, {r.distance_km} km from {r.asset} ({r.asset_type.lower()}); "
                     f"{r.reports} report{'s' if r.reports > 1 else ''} from {r.sources} source type{'s' if r.sources > 1 else ''}. {action(r)}")
    (HERE / "daily_brief_example.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    tiers = ev.tier.value_counts().reindex(["Flash", "Alert", "Daily brief", "Log only"]).fillna(0).astype(int)

    def chart(path):
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
        ax = axes[0]
        ax.bar(["Raw reports\nsev ≥ 3, ≤ 50 km", "Triaged\nflash + alert"], [naive_alerts, triage_alerts], color=["#9aa8b8", "#142033"])
        for i, v in enumerate([naive_alerts, triage_alerts]): ax.text(i, v + 8, str(v), ha="center", fontweight="bold")
        ax.set(title="Alerts sent to clients in one week")
        ax = axes[1]
        cols = {"Flash": "#c9483c", "Alert": "#f0b429", "Daily brief": "#2b6cb0", "Log only": "#c9d3dd"}
        for t, g in ev.groupby("tier"):
            ax.scatter(g.distance_km.clip(upper=60), g.severity + rng.uniform(-0.15, 0.15, len(g)), s=12, color=cols[t], label=t)
        ax.set(title="Incidents by distance to nearest asset", xlabel="km (capped at 60)", ylabel="severity"); ax.legend(frameon=False, fontsize=8)
        for a in axes: a.spines[["top", "right"]].set_visible(False)
        fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig)

    return save(out, "Risk Alert Triage", "Deduplicates multi-source incident reports, measures distance to client sites and travellers, and escalates by severity and proximity.",
                {"raw_reports": len(rep), "true_incidents": len(inc), "clusters": len(ev), "pair_precision": prec, "pair_recall": rec,
                 "assets": len(assets), "naive_alerts": naive_alerts, "triage_alerts": triage_alerts, "alert_reduction": 1 - triage_alerts / naive_alerts,
                 "flash": int(tiers["Flash"]), "alert": int(tiers["Alert"]), "daily_brief": int(tiers["Daily brief"]), "log_only": int(tiers["Log only"]),
                 "serious_nearby_incidents": len(serious), "serious_caught": caught, "brief_items_example_day": len(brief)},
                ev.drop(columns=["incident"]).assign(first_seen=ev.first_seen.astype(str)).round(3), [], chart,
                extra={"escalation_rules": {"Flash": "score >= 4 (call within 15 minutes)", "Alert": "2 <= score < 4 (message within 1 hour)",
                                            "Daily brief": "0.75 <= score < 2", "Log only": "score < 0.75"},
                       "score": "reported severity x proximity weight (<=2km 1.0, <=10km 0.6, <=50km 0.25) x asset criticality (office 1.0, data centre 1.2, traveller 1.3) x 0.8 if single source, / 1.5",
                       "data": "simulated reports around real city coordinates, seed 77"})


if __name__ == "__main__":
    import json
    r = run(HERE / "outputs")
    print(json.dumps(r["metrics"], indent=1))
