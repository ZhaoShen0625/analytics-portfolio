"""See README.md in this folder. Case study: a fictional portfolio of six buyout LP interests, priced as a
secondary buyer would, with cash flows projected by the Takahashi-Alexander (Yale) model."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403

AS_OF = 2026
# commitment (EUR m), vintage, share of commitment called, DPI and RVPI on paid-in capital
FUNDS = pd.DataFrame([
    ("Fund A", 2015, 40, 0.97, 1.35, 0.42),
    ("Fund B", 2017, 50, 0.93, 0.88, 0.95),
    ("Fund C", 2018, 30, 0.90, 0.52, 1.18),
    ("Fund D", 2019, 60, 0.84, 0.30, 1.27),
    ("Fund E", 2020, 40, 0.72, 0.10, 1.22),
    ("Fund F", 2021, 50, 0.58, 0.03, 1.12),
], columns=["fund", "vintage", "commitment", "called_pct", "dpi", "rvpi"])
FUNDS["paid_in"] = FUNDS.commitment * FUNDS.called_pct
FUNDS["distributed"] = FUNDS.paid_in * FUNDS.dpi
FUNDS["nav"] = FUNDS.paid_in * FUNDS.rvpi
FUNDS["unfunded"] = FUNDS.commitment - FUNDS.paid_in
FUNDS["tvpi"] = FUNDS.dpi + FUNDS.rvpi

SCENARIOS = {  # yearly NAV growth, mark-down of reported NAV at closing, speed of distributions
    "Base": {"growth": 0.08, "markdown": 0.00, "bow": 2.5},
    "Downside": {"growth": 0.00, "markdown": 0.15, "bow": 3.5},
    "Upside": {"growth": 0.12, "markdown": 0.00, "bow": 2.0},
}
RC = 0.35      # share of remaining unfunded called each year
LIFE = 12      # fund life used for the distribution rate; funds are wound up by age 15


def project_fund(f, sc, years=15):
    """Takahashi-Alexander: calls = RC x unfunded; distributions = RD(age) x NAV, RD rising with age."""
    nav, unf, rows = f.nav * (1 - sc["markdown"]), f.unfunded, []
    for t in range(1, years + 1):
        age = AS_OF + t - f.vintage
        call = RC * unf if age < 15 else 0.0
        unf -= call
        rd = 1.0 if age >= 15 else min((age / LIFE) ** sc["bow"], 1.0)
        grown = nav * (1 + sc["growth"])
        dist = rd * grown
        nav = grown - dist + call
        rows.append({"t": t, "call": call, "dist": dist, "nav": nav})
        if age >= 15:
            break
    return pd.DataFrame(rows)


def irr(cfs):
    """Annual IRR by bisection on NPV (cfs[0] at time 0)."""
    def npv(r): return sum(c / (1 + r) ** i for i, c in enumerate(cfs))
    lo, hi = -0.99, 2.0
    if npv(lo) * npv(hi) > 0:
        return float("nan")
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if npv(mid) > 0 else (lo, mid)
    return (lo + hi) / 2


def buyer_flows(funds, sc, price_pct, deferred=0.0):
    """Price paid as % of reported NAV at closing; `deferred` share of the price is paid a year later."""
    T = 16
    flows = np.zeros(T)
    for _, f in funds.iterrows():
        p = project_fund(f, sc)
        for _, r in p.iterrows():
            flows[int(r.t)] += r.dist - r.call
    price = price_pct * funds.nav.sum()
    flows[0] -= price * (1 - deferred)
    flows[1] -= price * deferred
    return flows


def solve_price(funds, sc, target, deferred=0.0):
    lo, hi = 0.2, 1.5
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if irr(buyer_flows(funds, sc, mid, deferred)) > target else (lo, mid)
    return (lo + hi) / 2


def run(out):
    base, down, up = SCENARIOS["Base"], SCENARIOS["Downside"], SCENARIOS["Upside"]
    target = 0.15
    bid = solve_price(FUNDS, base, target)
    bid_rounded = np.floor(bid * 100) / 100           # bid a round number at or below the 15% price
    irrs = {k: irr(buyer_flows(FUNDS, v, bid_rounded)) for k, v in SCENARIOS.items()}
    moic = {k: (lambda f: f[f > 0].sum() / -f[f < 0].sum())(buyer_flows(FUNDS, v, bid_rounded)) for k, v in SCENARIOS.items()}
    deferred_irr = irr(buyer_flows(FUNDS, base, bid_rounded, deferred=0.5))
    down_bid = solve_price(FUNDS, down, 0.10)

    # price each fund on its own at the same 15% target
    per_fund = []
    for _, f in FUNDS.iterrows():
        one = FUNDS[FUNDS.fund == f.fund]
        per_fund.append({"fund": f.fund, "vintage": int(f.vintage), "nav": round(f.nav, 1), "unfunded": round(f.unfunded, 1),
                         "unfunded_to_nav": round(f.unfunded / f.nav, 2), "dpi": f.dpi, "tvpi": round(f.tvpi, 2),
                         "price_for_15pct": round(solve_price(one, base, target), 3)})
    pf = pd.DataFrame(per_fund)

    # sensitivity: buyer IRR by price and NAV growth
    prices = [0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.00]
    growths = [0.0, 0.04, 0.08, 0.12]
    grid = pd.DataFrame([[irr(buyer_flows(FUNDS, dict(base, growth=g), p)) for p in prices] for g in growths],
                        index=[f"{int(g * 100)}%" for g in growths], columns=[f"{int(p * 100)}%" for p in prices])

    cum = np.cumsum(buyer_flows(FUNDS, base, bid_rounded))
    breakeven = int(np.argmax(cum > 0)) if (cum > 0).any() else None
    nav0, unf0 = FUNDS.nav.sum(), FUNDS.unfunded.sum()

    def chart(path):
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
        ax = axes[0]
        for k, col in [("Base", "#142033"), ("Downside", "#c9483c"), ("Upside", "#3fb68b")]:
            ax.plot(range(16), np.cumsum(buyer_flows(FUNDS, SCENARIOS[k], bid_rounded)), marker="o", ms=3, color=col, label=k)
        ax.axhline(0, color="0.6", lw=.8)
        ax.set(title=f"Buyer cumulative cash flow at {bid_rounded:.0%} of NAV (€m)", xlabel="Years after closing")
        ax.legend(frameon=False, fontsize=8)
        ax = axes[1]
        ax.scatter(pf.unfunded_to_nav, pf.price_for_15pct * 100, s=60, color="#f0b429", edgecolor="#142033")
        for _, r in pf.iterrows():
            ax.annotate(f"{r.fund[-1]} ({r.vintage})", (r.unfunded_to_nav, r.price_for_15pct * 100), xytext=(5, 4), textcoords="offset points", fontsize=8)
        ax.set(title="Price for a 15% IRR, by fund (% of NAV)", xlabel="Unfunded / NAV")
        for a in axes: a.grid(alpha=.2); a.spines[["top", "right"]].set_visible(False)
        fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig)

    return save(out, "LP Secondaries Pricing", "Prices a six-fund buyout LP portfolio as a secondary buyer, with Takahashi-Alexander cash flows and scenarios.",
                {"nav_eur_m": nav0, "unfunded_eur_m": unf0, "portfolio_dpi": FUNDS.distributed.sum() / FUNDS.paid_in.sum(),
                 "portfolio_tvpi": (FUNDS.distributed.sum() + nav0) / FUNDS.paid_in.sum(),
                 "bid_pct_nav_15pct": bid, "bid_used": bid_rounded, "price_eur_m": bid_rounded * nav0,
                 "irr_base": irrs["Base"], "irr_downside": irrs["Downside"], "irr_upside": irrs["Upside"],
                 "moic_base": moic["Base"], "moic_downside": moic["Downside"], "irr_with_half_deferred": deferred_irr,
                 "bid_for_10pct_in_downside": down_bid, "breakeven_year_base": breakeven},
                pf, [], chart,
                extra={"funds": FUNDS.round(3).to_dict("records"), "scenarios": SCENARIOS, "irr_grid_growth_by_price": grid.round(4).to_dict(),
                       "data": "case study: fictional funds"})


if __name__ == "__main__":
    import json
    r = run(HERE / "outputs")
    print(json.dumps(r["metrics"], indent=1))
    print(pd.DataFrame(r["irr_grid_growth_by_price"]).round(3).to_string())
    print(pd.read_csv(HERE / "outputs" / "evidence.csv").to_string())
