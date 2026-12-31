"""What makes an online store visit end in a sale? Real sessions from the UCI Online Shoppers data, with a test plan."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs"
URL = "https://raw.githubusercontent.com/sharmaroshan/Online-Shoppers-Purchasing-Intention/master/online_shoppers_intention.csv"
BEHAVIOUR = ["Administrative", "Administrative_Duration", "Informational", "Informational_Duration", "ProductRelated", "ProductRelated_Duration", "BounceRates", "ExitRates", "SpecialDay"]


def load():
    f = CACHE / "rd_shoppers.csv"
    if not f.exists(): f.parent.mkdir(parents=True, exist_ok=True); pd.read_csv(URL).to_csv(f, index=False)
    d = pd.read_csv(f); n = len(d); d = d.drop_duplicates().reset_index(drop=True); return d, n - len(d)


def rate(d, by):
    g = d.groupby(by, observed=True).Revenue.agg(["size", "mean"]); se = np.sqrt(g["mean"] * (1 - g["mean"]) / g["size"]); return g.assign(low=g["mean"] - 1.96 * se, high=g["mean"] + 1.96 * se)


def sample_size(p, lift, power=.8, alpha=.05):
    """Visits needed in each version to detect a relative lift in the conversion rate."""
    q = p * (1 + lift); z = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power); return int(np.ceil(z ** 2 * (p * (1 - p) + q * (1 - q)) / (q - p) ** 2))


def standardised_gap(d):
    """New against returning visitors, with the same mix of months for both, so season is not mistaken for visitor type."""
    x = d[d.VisitorType != "Other"]; t = x.pivot_table(index="Month", columns="VisitorType", values="Revenue", aggfunc=["mean", "size"]).dropna(); w = t["size"].sum(axis=1) / t["size"].sum().sum(); return ((t["mean"]["New_Visitor"] - t["mean"]["Returning_Visitor"]) * w).sum()


def models(d):
    """Trained on earlier months and tested on November and December, with and without the page value field."""
    te = d.Month.isin(["Nov", "Dec"]); r = {}
    for k, c in {"behaviour only": BEHAVIOUR, "with page value": [*BEHAVIOUR, "PageValues"]}.items():
        m = HistGradientBoostingClassifier(max_depth=4, max_iter=150, learning_rate=.06, random_state=0).fit(d.loc[~te, c], d.Revenue[~te]); r[k] = roc_auc_score(d.Revenue[te], m.predict_proba(d.loc[te, c])[:, 1])
    return r


def main():
    d, dup = load(); base = d.Revenue.mean(); v = rate(d, "VisitorType"); d["depth"] = pd.cut(d.ProductRelated, [-1, 5, 15, 30, 60, 999], labels=["0–5", "6–15", "16–30", "31–60", "Over 60"]); dep = rate(d, "depth"); mo = rate(d, "Month").loc[["Feb", "Mar", "May", "June", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]]; a = models(d); n10 = sample_size(base, .10); per_day = len(d) / 304   # ten months of data
    out = {"sessions": len(d), "duplicates": dup, "conversion": base, "new": v.at["New_Visitor", "mean"], "returning": v.at["Returning_Visitor", "mean"], "gap_same_months": standardised_gap(d), "november": mo.at["Nov", "mean"], "may": mo.at["May", "mean"], "may_sessions": int(mo.at["May", "size"]), "depth_low": dep["mean"].iloc[0], "depth_high": dep["mean"].iloc[-1], "low_depth_share": dep["size"].iloc[0] / len(d), "auc_behaviour": a["behaviour only"], "auc_page_value": a["with page value"], "sales_with_zero_page_value": float((d.PageValues[d.Revenue] == 0).mean()), "no_sale_zero_page_value": float((d.PageValues[~d.Revenue] == 0).mean()),
           "visits_per_version_10pc": n10, "visits_per_version_20pc": sample_size(base, .20)}
    fig, ax = plt.subplots(1, 2, figsize=(11.5, 4))
    for x, t, h in ((ax[0], mo, "Visits that end in a sale, by month (%)"), (ax[1], dep, "By number of product pages viewed (%)")): x.bar(t.index.astype(str), t["mean"] * 100, yerr=1.96 * np.sqrt(t["mean"] * (1 - t["mean"]) / t["size"]) * 100, color="#1F3B4D", ecolor="#9DB4C0"); x.set_title(h, fontsize=10)
    fig.tight_layout(); save(OUT, "Online Store Conversion", "Real store visits: who buys, when, and how large a page test must be.", out, pd.concat({"month": mo, "pages": dep, "visitor": v}).reset_index().round(4), [], lambda f: fig.savefig(f, dpi=130), {"sessions": URL, "original": "https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset"}); return out


if __name__ == "__main__":
    for k, v in main().items(): print(k, round(v, 4))
