"""See README.md in this folder."""
import json, sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
from portfolio_common import CACHE  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs"
START, END = "2015-01-01", "2026-09-30"     # fixed window so results are reproducible


def french(zipname):
    z = zipfile.ZipFile(CACHE / zipname)
    raw = z.read(z.namelist()[0]).decode("latin1").splitlines()
    h = next(i for i, l in enumerate(raw) if l.strip()[:8].isdigit()) - 1
    rows = []
    for l in raw[h + 1:]:
        p = l.split(",")
        if len(p[0].strip()) != 8 or not p[0].strip().isdigit():
            break
        rows.append(p)
    df = pd.DataFrame(rows, columns=["date"] + [c.strip() for c in raw[h].split(",")[1:]])
    df["date"] = pd.to_datetime(df.date.str.strip())
    return df.set_index("date").astype(float) / 100


def ols(y, X, lags=10):
    b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ b; n, k = X.shape
    XtXi = np.linalg.inv(X.T @ X); se = np.sqrt(np.diag(e @ e / (n - k) * XtXi))
    S = (X * e[:, None]).T @ (X * e[:, None])
    for l in range(1, lags + 1):
        G = (X[l:] * e[l:, None]).T @ (X[:-l] * e[:-l, None]); S += (1 - l / (lags + 1)) * (G + G.T)
    nw = np.sqrt(np.diag(XtXi @ S @ XtXi))
    u = e ** 2; bu = np.linalg.lstsq(X, u, rcond=None)[0]
    bp = n * (1 - np.sum((u - X @ bu) ** 2) / np.sum((u - u.mean()) ** 2))
    return b, se, nw, bp, 1 - e @ e / np.sum((y - y.mean()) ** 2)


def main():
    f = french("ff_factors_daily.zip").loc[START:END]
    ind = french("ff_10_industries_daily.zip").reindex(f.index).dropna(); f = f.loc[ind.index]
    X = np.column_stack([np.ones(len(f)), f["Mkt-RF"], f.SMB, f.HML]); tr = (f.index < "2022-01-01")
    crash = (f.index >= "2020-02-20") & (f.index <= "2020-03-23")
    res, roll = {}, {}
    for name in ind.columns:
        y = ind[name].values - f.RF.values
        b, se, nw, bp, r2 = ols(y, X)
        bt = np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]; et = y[~tr] - X[~tr] @ bt
        rb = [np.linalg.lstsq(X[i - 252:i], y[i - 252:i], rcond=None)[0][1] for i in range(252, len(y), 21)]
        roll[name] = rb
        res[name] = {"excess_return_ann": y.mean() * 252, "alpha_ann": b[0] * 252, "market_contrib_ann": b[1] * f["Mkt-RF"].mean() * 252,
                     "beta_mkt": b[1], "beta_smb": b[2], "beta_hml": b[3], "t_alpha_ols": b[0] / se[0], "t_alpha_nw": b[0] / nw[0],
                     "nw_to_ols_se_hml": nw[3] / se[3], "breusch_pagan": bp, "bp_reject_5pct": bool(bp > 7.815),
                     "r2_in_sample": r2, "r2_out_of_sample": 1 - et @ et / np.sum((y[~tr] - y[~tr].mean()) ** 2),
                     "rolling_beta_min": min(rb), "rolling_beta_max": max(rb),
                     "crash_actual": float(np.prod(1 + ind[name].values[crash]) - 1),
                     "crash_fitted": float(np.prod(1 + X[crash] @ b + f.RF.values[crash]) - 1)}
    pd.DataFrame(res).T.round(4).to_csv(OUT / "evidence.csv")
    m = {"days": len(f), "start": str(f.index.min().date()), "end": str(f.index.max().date()),
         "bp_rejections": int(sum(v["bp_reject_5pct"] for v in res.values())),
         "max_nw_to_ols_se_hml": max(v["nw_to_ols_se_hml"] for v in res.values()),
         "tech": res["HiTec"], "energy": res["Enrgy"], "utilities": res["Utils"]}
    fig, ax = plt.subplots(figsize=(7.5, 3.6)); dates = f.index[252::21][:len(roll["HiTec"])]
    for k, lab in [("HiTec", "Tech"), ("Enrgy", "Energy"), ("Utils", "Utilities")]:
        ax.plot(dates, roll[k], label=lab)
    ax.axhline(1, color="grey", lw=.8, ls="--")
    ax.set(ylabel="Rolling 1-year market beta", title="Factor loadings are not stable for every industry")
    ax.legend(frameon=False, fontsize=8); ax.grid(alpha=.2); ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(OUT / "chart.png", dpi=160); plt.close(fig)
    (OUT / "summary.json").write_text(json.dumps({"metrics": m}, indent=1, default=float))
    print(json.dumps(m, indent=1, default=float))


if __name__ == "__main__":
    main()
