"""See README.md in this folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
from portfolio_common import CCF, LGD_CARD  # noqa: E402


def customer_value_prioritisation(out):
    d = retail(); cut = d.InvoiceDate.min() + pd.Timedelta(days=250)
    a, b = d[d.InvoiceDate < cut], d[d.InvoiceDate >= cut]; last = a.InvoiceDate.max()
    x = a.groupby("CustomerID").agg(recency=("InvoiceDate", lambda z: (last - z.max()).days),
                                    frequency=("InvoiceNo", "nunique"), monetary=("revenue", "sum"))
    x["retained"] = x.index.isin(b.CustomerID.unique()).astype(int)
    feats = np.c_[x.recency, np.log1p(x.frequency), np.log1p(x.monetary)]
    tr, te, yt, yv, mt, mv = train_test_split(feats, x.retained, x.monetary, test_size=.3, random_state=10, stratify=x.retained)
    p = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1500)).fit(tr, yt).predict_proba(te)[:, 1]
    risk = pd.DataFrame({"p_retain": p, "value": mv.values, "retained": yv.values})
    risk["value_at_risk"] = (1 - risk.p_retain) * risk.value
    risk["decile"] = pd.qcut(risk.value_at_risk.rank(method="first"), 10, labels=False) + 1
    ev = risk.groupby("decile").agg(customers=("value", "size"), retention_rate=("retained", "mean"),
                                    value_at_risk=("value_at_risk", "sum")).reset_index().sort_values("decile", ascending=False)
    top2 = ev.head(2).value_at_risk.sum() / ev.value_at_risk.sum()
    churn_only = risk.sort_values("p_retain").head(int(.2 * len(risk))).value_at_risk.sum() / risk.value_at_risk.sum()
    return save(out, "Customer Value Prioritisation",
                "Ranked real wholesale customers by retention probability x value, tested on a later period.",
                {"customers": len(x), "test_customers": len(risk), "auc": roc_auc_score(yv, p),
                 "base_retention_pct": x.retained.mean() * 100,
                 "top20pct_share_of_value_at_risk": top2 * 100, "churn_only_top20pct_share": churn_only * 100},
                ev, ["UCI Online Retail"],
                bar_chart(ev.decile, (ev.value_at_risk / ev.value_at_risk.sum() * 100).values, "Value-at-risk decile (10 = highest)",
                          "Share of value at risk (%)", "Where the value at risk sits", "{:.0f}%"))


if __name__ == "__main__":
    result = customer_value_prioritisation(Path(__file__).resolve().parent / "outputs")
    print(result["title"] + ": " + result["headline"])
    for k, v in result["metrics"].items():
        print(f"  {k}: {v}")
