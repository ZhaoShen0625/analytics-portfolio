"""Narrative monitoring: coordinated posting and coding reliability (simulated posts on a fictional topic).

Question: in a public debate, which posts look coordinated rather than organic, and how far can manual coding be trusted?
The topic is a fictional city bus-lane consultation. No real accounts, people or posts are used.
Run: python narrative-monitoring/analysis.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402

OUT = HERE / "outputs"

from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors

SEED = 23
NARR = {"Cost": ["the bus lane costs too much", "our council tax pays for this", "money should go to road repairs"], "Safety": ["cyclists are safer with the new lane", "crossings feel safer now", "side streets are less safe"],
        "Trade": ["local shops are losing customers", "deliveries take twice as long", "trade picked up after the change"], "Process": ["nobody asked residents first", "the survey closed too early", "publish the consultation results"]}
OPEN = ["honestly", "i think", "just walked past and", "as a parent", "today again", "not sure but", "my neighbour says", "after reading the plan", "on my way home", "to be fair", "again this week", "for what it is worth"]
TAIL = ["what do others think", "saw it myself on monday", "hope they listen", "near the station at least", "that is my view", "someone should check", "it was fine last year", "happy to be corrected", "rain did not help", "worth a second look", "the kids noticed too", "will write to the council"]
SIM, WINDOW_MIN, MIN_ACCOUNTS, MIN_REPEATS = .75, 30, 5, 2


def simulate(seed=SEED):
    rng = np.random.default_rng(seed); rows = []; mins = 21 * 24 * 60
    for _ in range(7600):
        n = rng.choice(list(NARR), p=[.3, .25, .25, .2]); filler = " ".join(rng.choice([f"street{k}" for k in range(400)], 2))
        rows.append((f"u{rng.integers(0, 3200)}", rng.integers(0, mins), n, f"{rng.choice(OPEN)} {rng.choice(NARR[n])} {filler} {rng.choice(TAIL)}", 0))
    for c in range(4):                                          # four coordinated groups posting near-identical text in bursts
        acc = [f"c{c}_{i}" for i in range(rng.integers(12, 26))]; n = ["Cost", "Process", "Cost", "Trade"][c]
        for _ in range(rng.integers(7, 12)):
            t0 = rng.integers(0, mins - 60); text = f"{rng.choice(NARR[n])} sign petition{c} now {rng.choice(TAIL)}"
            for a in rng.choice(acc, int(len(acc) * .7), replace=False):
                rows.append((a, t0 + rng.integers(0, 25), n, text + " " + rng.choice(["please share", "share this", "pass it on", ""]), 1))
    for _ in range(12):                                         # hard negatives: a headline shared widely by ordinary users
        t0 = rng.integers(0, mins - 600); n = rng.choice(list(NARR)); text = f"council news headline {rng.integers(100, 999)} {rng.choice(NARR[n])}"
        for a in rng.integers(0, 3200, 22): rows.append((f"u{a}", t0 + rng.integers(0, 500), n, text, 0))
    d = pd.DataFrame(rows, columns=["account", "minute", "narrative", "text", "coordinated"]).sort_values("minute").reset_index(drop=True); d.insert(0, "post_id", range(1, len(d) + 1)); return d


def detect(d):
    """Link near-identical posts made close in time by different accounts, then keep groups that repeat the behaviour."""
    X = TfidfVectorizer().fit_transform(d.text); G = NearestNeighbors(metric="cosine", radius=1 - SIM).fit(X).radius_neighbors_graph(X).tocoo()
    m, acc = d.minute.values, d.account.values; ok = (G.row < G.col) & (np.abs(m[G.row] - m[G.col]) <= WINDOW_MIN) & (acc[G.row] != acc[G.col])
    _, lab = connected_components(coo_matrix((np.ones(ok.sum()), (G.row[ok], G.col[ok])), shape=(len(d), len(d))), directed=False)
    b = d.assign(burst=lab); size = b.groupby("burst").account.nunique(); big = b[b.burst.isin(size[size >= MIN_ACCOUNTS].index)]
    rep = big.groupby("account").burst.nunique(); flagged = set(rep[rep >= MIN_REPEATS].index)
    simple = d.text.duplicated(keep=False)                      # comparison rule: flag any repeated text
    return b, big, big.account.isin(flagged).reindex(d.index, fill_value=False), simple


def coding(d, seed=SEED):
    """Two coders label a 400-post sample; Trade and Process are confused more often before the codebook is revised."""
    rng = np.random.default_rng(seed + 1); s = d.sample(400, random_state=seed).narrative.values; k = list(NARR)
    def code(p, conf):
        out = s.copy()
        for i, v in enumerate(s):
            if rng.random() < (conf if v in ("Trade", "Process") else p): out[i] = {"Trade": "Process", "Process": "Trade"}.get(v) if rng.random() < .8 and v in ("Trade", "Process") else rng.choice(k)
        return out
    kap = lambda a, b: ((a == b).mean() - sum((a == c).mean() * (b == c).mean() for c in k)) / (1 - sum((a == c).mean() * (b == c).mean() for c in k))
    r1, r2 = (code(.05, .24), code(.05, .24)), (code(.04, .07), code(.04, .07)); return kap(*r1), kap(*r2), pd.crosstab(r1[0], r1[1])


def main():
    d = simulate(); b, big, flag, simple = detect(d); y = d.coordinated == 1; pr = lambda f: (100 * (f & y).sum() / f.sum(), 100 * (f & y).sum() / y.sum()); k1, k2, ct = coding(d)
    share = lambda x: 100 * x.narrative.value_counts(normalize=True).reindex(list(NARR)); t = pd.DataFrame({"all_posts_pct": share(d), "organic_only_pct": share(d[~flag])}).reset_index()
    M = {"posts": len(d), "accounts": d.account.nunique(), "flagged_posts": int(flag.sum()), "flagged_accounts": d[flag].account.nunique(), "precision_pct": pr(flag)[0], "recall_pct": pr(flag)[1], "simple_precision_pct": pr(simple)[0], "simple_recall_pct": pr(simple)[1],
         "flagged_share_posts_pct": 100 * flag.mean(), "flagged_share_accounts_pct": 100 * d[flag].account.nunique() / d.account.nunique(), "cost_share_all_pct": t.all_posts_pct[0], "cost_share_organic_pct": t.organic_only_pct[0], "kappa_first": k1, "kappa_revised": k2, "coded_sample": 400}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); h = np.arange(0, 22)
        ax[0].hist([d[~flag].minute / 1440, d[flag].minute / 1440], bins=h, stacked=True, color=["#aac", "#c44"], label=["Other posts", "Flagged as coordinated"]); ax[0].set(title="Posts per day", xlabel="Day"); ax[0].legend(frameon=False, fontsize=8)
        x = np.arange(4); ax[1].bar(x - .2, t.all_posts_pct, .4, label="All posts"); ax[1].bar(x + .2, t.organic_only_pct, .4, label="Without flagged posts"); ax[1].set_xticks(x, t.narrative); ax[1].set_title("Share of posts by narrative (%)"); ax[1].legend(frameon=False, fontsize=8)
        fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Narrative Monitoring", "Coordinated posting and coding reliability", M, t.round(2), [], chart); return M, t, ct


if __name__ == "__main__":
    for r in main(): print(r)
