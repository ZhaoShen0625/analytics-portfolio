"""What do people want government to spend more on, and which differences between groups are real? Real survey of 2,348 adults."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
import statsmodels.formula.api as smf  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs"
URL = "https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/master/csv/stevedata/gss_spending.csv"
Q = {"nateduc": "Education", "natheal": "Health", "natenvir": "Environment", "natdrug": "Drug addiction", "natchld": "Child care", "natsoc": "Social security", "natcrime": "Crime", "natroad": "Roads and bridges", "natsci": "Science", "natmass": "Public transport", "natpark": "Parks", "natspac": "Space"}


def load():
    f = CACHE / "rd_gss_spending.csv"
    if not f.exists(): f.parent.mkdir(parents=True, exist_ok=True); pd.read_csv(URL).to_csv(f, index=False)
    d = pd.read_csv(f); d["age_group"] = pd.cut(d.age, [17, 34, 54, 120], labels=["18-34", "35-54", "55+"]); d["graduate"] = np.where(d.degree.isna(), np.nan, d.degree >= 3); return d


def wilson(k, n, z=1.96):
    p = k / n; c = (p + z * z / 2 / n) / (1 + z * z / n); h = z * np.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / (1 + z * z / n); return c - h, c + h


def bh(p, q=.05):
    """Benjamini-Hochberg: keeps the share of false findings at 5% when many differences are tested."""
    p = np.asarray(p); o = np.argsort(p); ok = p[o] <= q * np.arange(1, len(p) + 1) / len(p); k = ok.nonzero()[0].max() + 1 if ok.any() else 0; r = np.zeros(len(p), bool); r[o[:k]] = True; return r


def gap(d, col, g, a, b):
    x, y = (d.loc[d[g] == v, col].dropna() == 1 for v in (a, b)); p1, p2, n1, n2 = x.mean(), y.mean(), len(x), len(y); pp = (x.sum() + y.sum()) / (n1 + n2); z = (p1 - p2) / np.sqrt(pp * (1 - pp) * (1 / n1 + 1 / n2)); se = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2); return p1, p2, p1 - p2, p1 - p2 - 1.96 * se, p1 - p2 + 1.96 * se, 2 * stats.norm.sf(abs(z))


def main():
    d = load(); rows = []
    for c, n in Q.items(): s = d[c].dropna(); lo, hi = wilson((s == 1).sum(), len(s)); rows.append([n, len(s), (s == 1).mean(), lo, hi, (s == -1).mean(), d[c].isna().mean()])
    t = pd.DataFrame(rows, columns=["topic", "answers", "too_little", "low", "high", "too_much", "no_answer"]).sort_values("too_little", ascending=False); g = []
    for c, n in Q.items():
        for lab, k, a, b in (("18-34 v 55+", "age_group", "18-34", "55+"), ("Women v men", "sex", 1, 0), ("Graduates v others", "graduate", 1., 0.)): g.append([n, lab, *gap(d, c, k, a, b)])
    g = pd.DataFrame(g, columns=["topic", "groups", "first", "second", "gap", "low", "high", "p"]); g["real"] = bh(g.p); g["below_5pct"] = g.p < .05; g = g.sort_values("p"); big = g[g.real].reindex(g[g.real].gap.abs().sort_values(ascending=False).index)
    x = d.dropna(subset=["natsoc", "age", "sex", "graduate", "rincom16"]).assign(y=lambda z: (z.natsoc == 1).astype(int), grad=lambda z: z.graduate.astype(float)); f = smf.logit("y ~ grad + sex + age + rincom16", x).fit(disp=0); me = f.get_margeff().summary_frame()
    m = {"respondents": len(d), "topics": len(Q), "duplicate_ids": int(d.id.duplicated().sum()), "missing_age": int(d.age.isna().sum()), "missing_income_share": d.rincom16.isna().mean(), "top_topic_share": t.too_little.iloc[0], "tests": len(g), "significant_plain": int(g.below_5pct.sum()), "significant_corrected": int(g.real.sum()), "dropped_by_correction": int(g.below_5pct.sum() - g.real.sum()),
         "social_security_graduate_gap": float(g[(g.topic == "Social security") & (g.groups == "Graduates v others")].gap.iloc[0]), "same_gap_after_controls": float(me.loc["grad", "dy/dx"]), "controls_p": float(f.pvalues["grad"]), "controls_n": len(x), "typical_margin": float(((t.high - t.low) / 2).mean())}
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.4)); s = t[::-1]; ax[0].barh(s.topic, s.too_little * 100, xerr=[(s.too_little - s.low) * 100, (s.high - s.too_little) * 100], color="#1F3B4D", ecolor="#C44E52", capsize=2); ax[0].set_title("Say the country spends too little (%)", fontsize=10)
    b = big.head(8)[::-1]; ax[1].barh(b.topic + ": " + b.groups, b.gap * 100, xerr=[(b.gap - b.low) * 100, (b.high - b.gap) * 100], color="#9DB4C0", ecolor="#C44E52", capsize=2); ax[1].axvline(0, color="k", lw=.6); ax[1].tick_params(axis="y", labelsize=8); ax[1].set_title("Largest reliable differences between groups (points)", fontsize=10); fig.tight_layout()
    save(OUT, "Public Spending Survey", "Priorities and reliable group differences from a real survey of 2,348 adults.", m, t.round(4), [], lambda p: fig.savefig(p, dpi=130), {"data": URL}); g.round(4).to_csv(OUT / "differences.csv", index=False); return m, t, big


if __name__ == "__main__":
    m, t, big = main(); print(t.round(3).to_string()); print(big.head(10).round(3).to_string())
    for k, v in m.items(): print(k, v)
