"""Fund distribution review: where assets, sales and fees changed for a simulated asset manager, against target and market."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
import xl  # noqa: E402

OUT, SEED, Q = Path(__file__).resolve().parent / "outputs", 41, 8
COUNTRY = {"France": (9.8, .012, 0), "Italy": (7.4, .020, 0), "UK": (6.1, .004, 1), "Germany": (5.2, .010, 0), "Switzerland": (3.6, .008, 1), "Spain": (2.9, .022, 0), "Nordics": (2.4, .015, 1), "Middle East": (1.8, .030, 1)}   # € billion, planned quarterly growth, other currency
FUND = {"Active equity": (.46, .0068, .021), "Fixed income": (.31, .0036, .009), "Private assets": (.08, .0115, .017), "Index and ETF": (.15, .0012, .022)}   # share, yearly fee, market return a quarter


def data(seed=SEED):
    g = np.random.default_rng(seed); mk = {f: g.normal(m, .012, Q) for f, (_, _, m) in FUND.items()}; fx = g.normal(-.002, .012, Q); r = []
    for c, (a0, plan, other) in COUNTRY.items():
        for f, (s, fee, _) in FUND.items():
            a = a0 * s * 1000 * g.uniform(.85, 1.15)
            for q in range(Q):
                tilt = {"Active equity": -.018, "Fixed income": .012, "Private assets": .035, "Index and ETF": .030}[f]; shock = -.075 if (c == "UK" and f == "Active equity" and q >= 5) else 0
                gross = a * max(plan + tilt / 2 + .055 + g.normal(0, .006), .01); red = a * (.055 - tilt / 2 - shock + g.normal(0, .005)); m = a * mk[f][q]; x = a * fx[q] * other; end = a + gross - red + m + x
                r.append([c, f, q + 1, a, gross, -red, m, x, end, a * plan, (a + end) / 2 * fee / 4, a * (plan + tilt / 2 + .004)]); a = end
    return pd.DataFrame(r, columns=["country", "fund", "quarter", "opening", "sales", "redemptions", "market", "currency", "closing", "target", "fees", "market_flow"]).assign(net=lambda t: t.sales + t.redemptions)


def bridge(d, by=None):
    x = d[d.quarter > Q - 4]; k = [by] if by else []; first, last = x[x.quarter == Q - 3], x[x.quarter == Q]; f = lambda t, c: t.groupby(by)[c].sum() if by else pd.Series({"Total": t[c].sum()})
    return pd.DataFrame({"opening": f(first, "opening"), **{c: f(x, c) for c in ("sales", "redemptions", "market", "currency")}, "closing": f(last, "closing"), "target": f(x, "target"), "fees": f(x, "fees"), "market_flow": f(x, "market_flow")})


def fee_mix(d):
    """Change in the average fee over a year, split into mix (what clients hold) and rate. Fees per fund type are fixed, so it is all mix."""
    a, b = d[d.quarter == Q - 4], d[d.quarter == Q]; w = lambda t: t.groupby("fund").closing.sum() / t.closing.sum(); fee = pd.Series({k: v[1] for k, v in FUND.items()}); return (w(a) * fee).sum() * 1e4, (w(b) * fee).sum() * 1e4


def flags(b):
    net = b.sales + b.redemptions; return pd.DataFrame({"net_flow": net, "target": b.target, "gap": net - b.target, "flow_rate": net / b.opening, "market_rate": b.market_flow / b.opening}).assign(flag=lambda t: np.where(t.net_flow < 0, "Losing money", np.where(t.gap < 0, "Below target", "On target")))


def workbook(path, d):
    wb = xl.book(); x = d[d.quarter > Q - 4]; raw = [[r.country, r.fund, int(r.quarter), *[round(float(r[c]), 2) for c in ("opening", "sales", "redemptions", "market", "currency", "target", "fees")]] for _, r in x.iterrows()]; n = len(raw) + 1; xl.put(wb, "Data", ["Country", "Fund", "Quarter", "Opening (€m)", "Sales", "Redemptions", "Market", "Currency", "Target", "Fees"], raw, {i: "#,##0.0" for i in range(4, 11)}, first=16); r0 = int(x.quarter.min())
    for sheet, key, col in (("By country", list(COUNTRY), "A"), ("By fund", list(FUND), "B")):
        S = lambda c, i: f"=SUMIFS(Data!${c}$2:${c}${n},Data!${col}$2:${col}${n},$A{i})"; rows = [[k, f"=SUMIFS(Data!$D$2:$D${n},Data!${col}$2:${col}${n},$A{i},Data!$C$2:$C${n},{r0})", S("E", i), S("F", i), S("G", i), S("H", i), f"=SUM(B{i}:F{i})", f"=C{i}+D{i}", S("I", i), f"=H{i}-I{i}", f"=H{i}/B{i}", S("J", i), f'=IF(H{i}<0,"Losing money",IF(J{i}<0,"Below target","On target"))'] for i, k in enumerate(key, 2)]; e = len(key) + 1
        rows.append(["Total", *[f"=SUM({c}2:{c}{e})" for c in "BCDEFGHIJ"], f"=H{e+1}/B{e+1}", f"=SUM(L2:L{e})", ""]); xl.put(wb, sheet, [sheet[3:].capitalize(), "Opening", "Sales", "Redemptions", "Market", "Currency", "Closing", "Net flow", "Target", "Gap", "Net flow rate", "Fees", "Status"], rows, {**{i: "#,##0" for i in range(2, 11)}, 11: "0.0%", 12: "#,##0.0"}, first=16)
    wb.save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True); d = data(); t, c, f = bridge(d), bridge(d, "country"), bridge(d, "fund"); k = flags(c); fk = flags(f); workbook(OUT / "distribution_review.xlsx", d); tot = t.iloc[0]; net = tot.sales + tot.redemptions; f0, f1 = fee_mix(d); uk = d[(d.country == "UK") & (d.fund == "Active equity") & (d.quarter > Q - 4)].net.sum()
    out = {"opening_bn": tot.opening / 1e3, "closing_bn": tot.closing / 1e3, "growth": tot.closing / tot.opening - 1, "net_flow_m": net, "target_m": tot.target, "gap_m": net - tot.target, "market_m": tot.market, "currency_m": tot.currency, "check_m": tot.opening + net + tot.market + tot.currency - tot.closing, "share_of_growth_from_market": tot.market / (tot.closing - tot.opening), "fees_m": tot.fees, "fee_start_bp": f0, "fee_end_bp": f1, "uk_net_m": k.at["UK", "net_flow"], "uk_equity_net_m": uk, "uk_gap_m": k.at["UK", "gap"], "countries_below": int((k.gap < 0).sum()), "gap_without_uk_equity_m": net - uk - (tot.target - d[(d.country == "UK") & (d.fund == "Active equity") & (d.quarter > Q - 4)].target.sum()), **{f"net_{i}": v for i, v in fk.net_flow.items()}}
    fig, ax = plt.subplots(1, 2, figsize=(11.5, 4)); s = k.sort_values("gap"); ax[0].barh(s.index, s.gap, color=np.where(s.gap < 0, "#C44E52", "#1F3B4D")); ax[0].axvline(0, color="k", lw=.6); ax[0].set_title("Net sales against target, last four quarters (€m)", fontsize=10); ax[1].bar(fk.index, fk.net_flow, color=np.where(fk.net_flow < 0, "#C44E52", "#1F3B4D")); ax[1].axhline(0, color="k", lw=.6); ax[1].set_title("Net sales by fund type (€m)", fontsize=10); ax[1].tick_params(axis="x", labelsize=8); fig.tight_layout()
    save(OUT, "Fund Distribution Review", "Assets, net sales and fees by country and fund type for a simulated asset manager.", out, k.round(3).reset_index(), [], lambda p: fig.savefig(p, dpi=130)); return out, k, fk


if __name__ == "__main__":
    o, k, f = main(); print(k.round(3).to_string()); print(f.round(3).to_string()); [print(a, round(b, 3)) for a, b in o.items()]
