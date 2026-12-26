"""Asset due diligence screening: which fund assets need enhanced checks, and who really owns them? (simulated entities and list)

Ownership chains, name screening against a simulated sanctions and political-exposure list, risk rating and a file-quality review for 420 alternative assets.
Run: python asset-due-diligence-screening/analysis.py
"""
import sys
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402

OUT = HERE / "outputs"; SEED, N = 61, 420; A = "Adel Boris Carla Dario Elena Farid Greta Hugo Irina Jonas Karim Lena Marko Nadia Oscar Petra Ramon Sofia Tomas Vera".split(); B = "Almeida Brandt Castell Dragan Eriksen Fontaine Galanis Haddad Ivanek Jansen Kovalen Lindqvist Moretti Novak Ortega Petrak Quintero Rahmani Sorensen Tavares".split(); COUNTRY = {"Low": ["United Kingdom", "Germany", "Netherlands", "France"], "Medium": ["Country M1", "Country M2", "Country M3"], "High": ["Country H1", "Country H2"]}


def simulate(seed=SEED):
    r = np.random.default_rng(seed); people = [f"{a} {b}" for a in A for b in B]; r.shuffle(people); watch = pd.DataFrame({"name": people[:45], "born": r.integers(1945, 1985, 45), "list": r.choice(["Sanctions", "Political exposure"], 45, p=[.45, .55])}); pool = people[45:]; assets, edges, owners = [], [], []; pid = 0; k = r.permutation(N); planted = {i: "direct" for i in k[:16]} | {i: "split" for i in k[16:26]}; decoy = set(k[26:58])
    def person(name, born):
        nonlocal pid; pid += 1; owners.append((f"P{pid}", name, int(born))); return f"P{pid}"
    typo = lambda s: s if r.random() < .4 else s.replace("a", "aa", 1) if r.random() < .5 else " ".join(s.split()[::-1])
    for i in range(N):
        a = f"A{i:03d}"; risk = r.choice(["Low", "Medium", "High"], p=[.72, .21, .07]); assets.append((a, r.choice(["Private company", "Real estate", "Infrastructure", "Private loan"], p=[.4, .25, .15, .2]), r.choice(COUNTRY[risk]), risk, int(r.random() < .12), *(r.random(4) < [.93, .88, .95, .9]).astype(int)))
        w = watch.sample(1, random_state=int(r.integers(1e9))).iloc[0]; bad = None
        if i in planted: bad = person(typo(w["name"]), w.born)
        if i in decoy: bad = person(w["name"], w.born + r.choice([-1, 1]) * r.integers(6, 25))
        if planted.get(i) == "split": edges += [(f"{a}-H1", a, .30), (f"{a}-H2", a, .28), (bad, f"{a}-H1", .55), (bad, f"{a}-H2", .60), (person(r.choice(pool), r.integers(1945, 1990)), a, .42)]; continue     # 33% in total through two holdings, each under 25%
        n = r.integers(1, 4); share = r.dirichlet(np.ones(n) * 3); first = True
        for j, s in enumerate(share):
            q = bad if bad and first else person(r.choice(pool), r.integers(1945, 1990)); s = max(s, .35) if bad and first else s
            if r.random() < .45: edges += [(f"{a}-S{j}", a, s), (q, f"{a}-S{j}", 1.)]
            else: edges.append((q, a, s))
            first = False
    return pd.DataFrame(assets, columns=["asset", "type", "country", "country_risk", "cash_heavy", "doc_registry", "doc_ownership", "doc_identity", "doc_funds"]), pd.DataFrame(edges, columns=["owner", "owned", "share"]), pd.DataFrame(owners, columns=["person", "name", "born"]), watch, planted, decoy


def ultimate(asset, up):
    """Total share of each person in an asset, multiplied along each chain and added across chains."""
    out, stack = {}, [(asset, 1.)]; paths = {}
    while stack:
        n, s = stack.pop()
        for o, x in up.get(n, []):
            if o.startswith("P"): out[o] = out.get(o, 0) + s * x; paths[o] = max(paths.get(o, 0), s * x)
            else: stack.append((o, s * x))
    return out, paths


def match(name, born, watch, cut=.86):
    k = lambda s: " ".join(sorted(s.lower().split())); best = max(((SequenceMatcher(None, k(name), k(w.name_)).ratio(), w.name_, w.born, w.list_) for w in watch.itertuples()), key=lambda x: x[0]); return (*best, "No match" if best[0] < cut else "Match" if abs(best[2] - born) <= 1 else "Cleared: different birth year")


def main():
    a, e, p, watch, planted, decoy = simulate(); W = watch.rename(columns={"name": "name_", "list": "list_"}); up = {}
    for r in e.itertuples(): up.setdefault(r.owned, []).append((r.owner, r.share))
    P = p.set_index("person"); hits = {x: match(P.name[x] if False else P.loc[x, "name"], P.loc[x, "born"], W) for x in P.index}; exact = set(watch.name); rows = []
    for x in a.asset:
        u, single = ultimate(x, up); own = {k: v for k, v in u.items() if v >= .25}; h = [(k, hits[k]) for k in own if hits[k][4] != "No match"]; true = [k for k, z in h if z[4] == "Match"]; rows.append((x, len(own), max(u.values()), any(z[4].startswith("Cleared") for _, z in h) and not true, "; ".join(sorted({hits[k][3] for k in true})), bool(true) and all(single[k] < .25 for k in true), any(P.loc[k, "name"] in exact for k in own)))
    d = a.merge(pd.DataFrame(rows, columns=["asset", "owners_25", "largest", "cleared", "true_match", "only_combined", "exact_name_hit"]), on="asset"); docs = d[["doc_registry", "doc_ownership", "doc_identity", "doc_funds"]]; d["missing"] = 4 - docs.sum(axis=1); d["points"] = d.country_risk.map({"Low": 0, "Medium": 2, "High": 4}) + 2 * d.cash_heavy + d.missing.clip(upper=2) + 3 * (d.true_match == "Political exposure"); d["rating"] = np.select([d.true_match.str.contains("Sanctions"), d.points >= 4, d.points >= 2], ["Stop and escalate", "High", "Medium"], "Low"); d["next_step"] = d.rating.map({"Stop and escalate": "Freeze onboarding, senior compliance review", "High": "Enhanced checks", "Medium": "Standard checks, review in 12 months", "Low": "Standard checks"}); idx = d.asset.str[1:].astype(int); pl = idx.isin(planted); dc = idx.isin(decoy); found = d.true_match != ""; OUT.mkdir(parents=True, exist_ok=True); d.round(3).to_csv(OUT / "asset_ratings.csv", index=False)
    M = {"assets": N, "people": len(p), "planted": int(pl.sum()), "found": int((found & pl).sum()), "wrongly_flagged": int((found & ~pl).sum()), "exact_name_found": int((d.exact_name_hit & pl).sum()), "false_alerts_exact_names": int((d.exact_name_hit & ~pl).sum()), "cleared_by_birth_year": int(d.cleared.sum()), "found_only_by_combining": int(d.only_combined.sum()), "sanctions": int(d.true_match.str.contains("Sanctions").sum()), "political": int((d.true_match == "Political exposure").sum()), **{f"rated_{k.split()[0].lower()}": int((d.rating == k).sum()) for k in ("Stop and escalate", "High", "Medium", "Low")}, "complete_files_pct": 100 * (d.missing == 0).mean(), "missing_docs": int(d.missing.sum()), "ownership_missing": int((d.doc_ownership == 0).sum()), "high_risk_missing_file": int(((d.rating != "Low") & (d.missing > 0)).sum())}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); v = [("Exact name only", M["exact_name_found"], M["false_alerts_exact_names"]), ("Close names, birth year\nand combined ownership", M["found"], M["wrongly_flagged"])]; y = np.arange(2); ax[0].bar(y - .19, [z[1] for z in v], .38, label="True matches found", color="#2b5c8a"); ax[0].bar(y + .19, [z[2] for z in v], .38, label="False alerts", color="#c98"); ax[0].axhline(M["planted"], color="k", ls=":", label="True matches in the data"); ax[0].set_xticks(y, [z[0] for z in v]); ax[0].set_ylim(0, 42); ax[0].legend(frameon=False, fontsize=8); ax[0].set_title("Screening method"); g = d.rating.value_counts().reindex(["Low", "Medium", "High", "Stop and escalate"]); ax[1].barh(g.index, g.values, color=["#9ab", "#69a", "#c98", "#c44"]); [ax[1].text(n + 3, i, n, va="center") for i, n in enumerate(g.values)]; ax[1].set_title("Assets by risk rating"); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Asset Due Diligence Screening", "Who really owns each asset", M, d.groupby(["type", "rating"]).size().reset_index(name="assets"), [], chart); return M, d


if __name__ == "__main__":
    [print(k, round(float(v), 2)) for k, v in main()[0].items()]
