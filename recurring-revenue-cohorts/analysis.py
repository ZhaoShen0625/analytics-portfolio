"""See README.md in this folder."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403

OUT = Path(__file__).resolve().parent / "outputs"


def main():
    df = retail_raw().copy()
    df["InvoiceNo"] = df.InvoiceNo.astype(str)
    df["rev"] = df.Quantity * df.UnitPrice
    cancel = df.InvoiceNo.str.startswith("C"); nocust = df.CustomerID.isna()
    m = {"lines": len(df), "cancel_lines": int(cancel.sum()), "cancel_value": float(-df.loc[cancel, "rev"].sum()),
         "no_customer_share": float(nocust.mean())}
    d = df[~nocust & (df.UnitPrice > 0)].copy()
    d["m"] = d.InvoiceDate.dt.to_period("M")
    d = d[d.m <= "2011-11"]                      # December 2011 is a partial month
    net = d.groupby(["CustomerID", "m"]).rev.sum().reset_index()
    net = net[net.rev > 0]
    net["cohort"] = net.CustomerID.map(net.groupby("CustomerID").m.min())
    c0 = net[net.cohort == pd.Period("2010-12", "M")]
    ids0 = set(c0[c0.m == "2010-12"].CustomerID); last = c0[c0.m == "2011-11"]
    m["first_cohort_customers"] = len(ids0)
    m["first_cohort_logo_retention"] = len(set(last.CustomerID)) / len(ids0)
    m["first_cohort_revenue_retention"] = float(last.rev.sum() / c0[c0.m == "2010-12"].rev.sum())
    q = lambda a, b: net[net.m.isin(pd.period_range(a, b, freq="M"))].groupby("CustomerID").rev.sum()
    q1, q4 = q("2011-01", "2011-03"), q("2011-09", "2011-11")
    q4a = q4.reindex(q1.index).fillna(0)
    m["q1_customers"] = len(q1); m["q1_to_q4_logo_churn"] = float((q4a == 0).mean())
    m["nrr_q1_to_q4"] = float(q4a.sum() / q1.sum()); m["grr_q1_to_q4"] = float(np.minimum(q4a, q1).sum() / q1.sum())
    tot = net.groupby("CustomerID").rev.sum().sort_values(ascending=False)
    m["customers"] = len(tot)
    m["top1pct_revenue_share"] = float(tot.head(int(len(tot) * .01)).sum() / tot.sum())
    m["top20pct_revenue_share"] = float(tot.head(int(len(tot) * .2)).sum() / tot.sum())
    # cohort retention matrix (logo), cohorts Dec-10 to May-11
    rows = {}
    for co in pd.period_range("2010-12", "2011-05", freq="M"):
        s = net[net.cohort == co]; n = s[s.m == co].CustomerID.nunique()
        rows[str(co)] = [s[s.m == co + k].CustomerID.nunique() / n for k in range(0, 12) if co + k <= pd.Period("2011-11", "M")]
    pd.DataFrame.from_dict(rows, orient="index").round(3).to_csv(OUT / "cohort_retention.csv")
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    for k, v in rows.items():
        ax.plot(range(len(v)), [x * 100 for x in v], marker="o", ms=3, label=k)
    ax.set(xlabel="Months since first purchase", ylabel="Customers active (%)", title="Logo retention by cohort")
    ax.legend(fontsize=7, frameon=False, ncol=2); ax.grid(alpha=.2); ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(OUT / "chart.png", dpi=160); plt.close(fig)
    (OUT / "summary.json").write_text(json.dumps({"metrics": m}, indent=1))
    print(json.dumps(m, indent=1))


if __name__ == "__main__":
    main()
