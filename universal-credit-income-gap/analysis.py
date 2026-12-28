"""Universal Credit calculator with the published 2026/27 rates, used to find households missing support in a simulated council file."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
import sqlite3  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs"
SOURCE = "https://www.gov.uk/government/publications/benefit-and-pension-rates-2027-to-2028/proposed-benefit-and-pension-rates-2027-to-2028"
R = {"2026/27": dict(single=424.90, single_u25=338.58, couple=666.97, couple_u25=528.34, child1_old=351.88, child=303.94, health=217.26, wa_high=710., wa_low=427.),
     "2027/28": dict(single=443.21, single_u25=353.87, couple=695.71, couple_u25=551.11, child1_old=364.20, child=314.58, health=217.26, wa_high=735., wa_low=442.)}
TAPER, WAGE, WEEKS = .55, 12.71, 52 / 12        # share of pay withdrawn; National Living Wage from April 2026
N, SEED = 8000, 61


def take_home(gross):
    """Monthly pay after income tax and National Insurance for one earner under the higher-rate threshold."""
    y = np.asarray(gross, float) * 12; return (y - .20 * np.maximum(y - 12570, 0) - .08 * np.maximum(y - 12570, 0)) / 12


def award(couple, under25, kids, old_first, rent, health, net, year="2026/27", child_limit=False):
    """Monthly Universal Credit. Works on single values or arrays. Assumes no savings, other income or benefit cap."""
    r = R[year]; couple, under25, kids, old_first, rent, health, net = map(np.asarray, (couple, under25, kids, old_first, rent, health, net))
    std = np.where(couple, np.where(under25, r["couple_u25"], r["couple"]), np.where(under25, r["single_u25"], r["single"]))
    k = np.minimum(kids, 2) if child_limit else kids
    child = np.where(k > 0, np.where(old_first, r["child1_old"], r["child"]) + (k - 1) * r["child"], 0)
    top = std + child + rent + np.where(health, r["health"], 0)
    wa = np.where((kids > 0) | health, np.where(rent > 0, r["wa_low"], r["wa_high"]), 0)
    return np.maximum(top - TAPER * np.maximum(net - wa, 0), 0)


def council_file():
    """Simulated households with the award on file. Some awards are wrong in known ways."""
    g = np.random.default_rng(SEED); n = N; c = g.random(n) < .38; u = g.random(n) < .12
    kids = np.where(u, g.choice([0, 1, 2], n, p=[.6, .3, .1]), g.choice([0, 1, 2, 3, 4], n, p=[.36, .22, .24, .12, .06])); old = (kids > 0) & (g.random(n) < .35) & ~u
    rent = np.where(g.random(n) < .78, np.round(g.normal(560 + 90 * np.minimum(kids, 3), 90, n)).clip(300, 1150), 0); h = g.random(n) < .14; hrs = np.where(h | (g.random(n) < .35), 0, g.choice([8, 16, 20, 25, 30, 37], n)); net = take_home(hrs * WEEKS * WAGE)
    d = pd.DataFrame(dict(household=np.arange(1, n + 1), couple=c, under25=u, kids=kids, old_first=old, rent=rent, health=h, hours=hrs, net_pay=net.round(2)))
    a = ("couple", "under25", "kids", "old_first", "rent", "health", "net_pay"); true = award(*[d[x].to_numpy() for x in a]); file = true.copy(); why = np.array(["Correct"] * n, object); z = g.random(n)
    def plant(mask, name, val): m = mask & (why == "Correct"); file[m] = val[m]; why[m] = name
    z0 = [d[x].to_numpy() for x in a]
    plant((kids > 2) & (z < .16), "Third child missing", award(*z0, child_limit=True))
    plant((rent > 0) & (z > .97), "Rent support missing", award(*z0[:4], np.zeros(n), h, net))
    plant(h & (g.random(n) < .12), "Health support missing", award(*z0[:5], np.zeros(n, bool), net))
    plant((net > 0) & (g.random(n) < .03), "Pay out of date", award(*z0[:6], net * 1.35))
    plant((true > 0) & (g.random(n) < .05), "Not claiming", np.zeros(n))
    d["file_award"] = np.round(file, 2); d["planted"] = np.where(np.abs(file - true) < .01, "Correct", why); return d


def diagnose(r):
    """Try each known cause in turn and keep the one that reproduces the award on file."""
    a = [r.couple, r.under25, r.kids, r.old_first, r.rent, r.health, r.net_pay]; t = lambda v: abs(float(v) - r.file_award) < .02
    if t(award(*a)): return "Correct"
    if r.file_award == 0: return "Not claiming"
    if r.kids > 2 and t(award(*a, child_limit=True)): return "Third child missing"
    if r.rent > 0 and t(award(*a[:4], 0, *a[5:])): return "Rent support missing"
    if r.health and t(award(*a[:5], False, a[6])): return "Health support missing"
    return "Pay out of date" if r.net_pay > 0 else "Refer to adviser"


def main():
    d = council_file(); a = [d[x].to_numpy() for x in ("couple", "under25", "kids", "old_first", "rent", "health", "net_pay")]
    d["due"] = award(*a).round(2); d["gap"] = (d.due - d.file_award).round(2); d["cause"] = d.apply(diagnose, axis=1); d["after_april"] = award(*a, year="2027/28").round(2)
    con = sqlite3.connect(":memory:"); d.astype({c: int for c in ("couple", "under25", "old_first", "health")}).to_sql("households", con, index=False)
    t = pd.read_sql("""SELECT cause, COUNT(*) AS households, ROUND(AVG(gap), 0) AS average_monthly_gap, ROUND(12 * SUM(gap) / 1e6, 2) AS yearly_gap_gbp_m
                       FROM households WHERE cause <> 'Correct' GROUP BY cause ORDER BY yearly_gap_gbp_m DESC""", con)
    big = pd.read_sql("SELECT SUM(gap) AS g FROM (SELECT gap FROM households WHERE cause <> 'Correct' ORDER BY gap DESC LIMIT (SELECT COUNT(*) / 5 FROM households WHERE cause <> 'Correct'))", con).g[0]
    miss = d[d.cause != "Correct"]; H = np.arange(0, 41); curves = {}
    for nm, z in {"Single parent, two children, renting": (False, False, 2, False, 700, False), "Couple, one earner, three children, renting": (True, False, 3, False, 780, False), "Single adult, renting": (False, False, 0, False, 550, False)}.items():
        net = take_home(H * WEEKS * WAGE); curves[nm] = net + award(*z, net)
    sp = curves["Single parent, two children, renting"]; w = H * WEEKS * WAGE; keep = lambda c, i, j: (c[j] - c[i]) / (w[j] - w[i])
    m = {"households": N, "flagged": len(miss), "flagged_share": len(miss) / N, "yearly_gap_m": 12 * miss.gap.sum() / 1e6, "average_gap_month": miss.gap.mean(), "third_child_households": int((d.cause == "Third child missing").sum()), "third_child_gap": float(miss[miss.cause == "Third child missing"].gap.mean()),
         "cause_correct": float((d.cause == d.planted).mean()), "top_fifth_share": big / miss.gap.sum(), "single_parent_0h": sp[0], "single_parent_16h": sp[16], "single_parent_30h": sp[30], "keep_per_pound_16_30": keep(sp, 16, 30), "keep_first_7h": keep(sp, 0, 7), "april_average_rise": float((d.after_april - d.due)[d.due > 0].mean()), "april_rise_pct": float((d.after_april.sum() / d.due.sum() - 1))}
    fig, ax = plt.subplots(1, 2, figsize=(11.5, 4.2))
    for (k, v), c in zip(curves.items(), ["#C44E52", "#1F3B4D", "#9DB4C0"]): ax[0].plot(H, v, color=c, label=k)
    ax[0].legend(frameon=False, fontsize=8); ax[0].set_title("Monthly income (£) by hours worked at £12.71", fontsize=10); ax[0].set_xlabel("Hours a week"); s = t.sort_values("yearly_gap_gbp_m"); ax[1].barh(s.cause, s.yearly_gap_gbp_m, color="#1F3B4D"); ax[1].set_title("Support missing each year (£m), by cause", fontsize=10); fig.tight_layout()
    save(OUT, "Universal Credit Income Gap", "Calculator with published rates, applied to a simulated council file of 8,000 households.", m, t, [], lambda p: fig.savefig(p, dpi=130), {"rates": SOURCE}); return m, t, d


if __name__ == "__main__":
    m, t, _ = main(); print(t.to_string())
    for k, v in m.items(): print(k, round(v, 4))
