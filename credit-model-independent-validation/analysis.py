"""Independent validation of a credit PD model: is it fit for use, and what do its weaknesses cost in capital? (real loan data)

Data: 4,454 consumer loans (28% bad) from the CreditScoring teaching data set. The 'submitted' model is a deliberately simple one built here so it can be challenged.
Steps: re-perform -> data and concept review -> discrimination, calibration and segments -> challenger -> sensitivity -> capital effect -> findings.
Run: python credit-model-independent-validation/analysis.py
"""
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta, norm
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import CACHE, plt, save  # noqa: E402

OUT = HERE / "outputs"; URL = "https://raw.githubusercontent.com/gastonstat/CreditScoring/master/CreditScoring.csv"; MISSING, SEED, LGD = 99999999, 11, .45
RAW = ["Seniority", "Time", "Age", "Expenses", "Income", "Assets", "Debt", "Amount", "Price", "Records"]


def load():
    p = CACHE / "loans_creditscoring.csv"
    if not p.exists(): CACHE.mkdir(parents=True, exist_ok=True); urllib.request.urlretrieve(URL, p)
    d = pd.read_csv(p, sep=None, engine="python"); d.columns = [c.strip().strip('"') for c in d.columns]; d = d[d.Status > 0].reset_index(drop=True); d["bad"] = (d.Status == 2).astype(int); d["test"] = np.random.default_rng(SEED).random(len(d)) < .35; return d


def fixed_features(d):
    """Missing codes treated as missing; affordability and loan-to-price added. Age and marital status left out."""
    x = d[RAW].replace(MISSING, np.nan).copy(); g = pd.DataFrame(index=d.index); g["income_missing"] = x.Income.isna() | (x.Income == 0); inc = x.Income.where(x.Income > 0); med = inc[~d.test].median(); inc = inc.fillna(med); pay = x.Amount / x.Time; g["log_seniority"] = np.log1p(x.Seniority); g["records"] = x.Records - 1; g["spare_income"] = ((inc - x.Expenses - pay) / 100).clip(-3, 5); g["loan_to_price"] = (x.Amount / x.Price).clip(0, 1.2); g["log_assets"] = np.log1p(x.Assets.fillna(0)); g["log_amount"] = np.log(x.Amount)
    for j in (2, 3, 4): g[f"job_{j}"] = d.Job == j
    g["renter_or_other"] = d.Home != 2; return g.astype(float)


def capital(pd_, lgd=LGD):
    """Basel IRB capital requirement for other retail exposures, as a share of exposure."""
    p = np.clip(pd_, .0005, .999); k = (1 - np.exp(-35 * p)) / (1 - np.exp(-35)); r = .03 * k + .16 * (1 - k); return lgd * norm.cdf((norm.ppf(p) + np.sqrt(r) * norm.ppf(.999)) / np.sqrt(1 - r)) - lgd * p


def auc_ci(y, p, n=1000):
    r = np.random.default_rng(1); i = r.integers(0, len(y), (n, len(y))); return np.quantile([roc_auc_score(y[k], p[k]) for k in i], [.025, .975])


def grades(y, p, edges):
    g = pd.DataFrame({"y": y, "p": p, "grade": pd.cut(p, edges, labels=range(1, len(edges)), include_lowest=True)}).groupby("grade", observed=True).agg(loans=("y", "size"), bads=("y", "sum"), predicted=("p", "mean")).reset_index(); g["observed"] = g.bads / g.loans; g["jeffreys_p"] = beta.cdf(g.predicted, g.bads + .5, g.loans - g.bads + .5); return g


def main():
    d = load(); tr, te = ~d.test, d.test; y = d.bad.values; sub = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000)).fit(d[RAW][tr], y[tr]); d["p_sub"] = sub.predict_proba(d[RAW])[:, 1]; X = fixed_features(d); fix = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000)).fit(X[tr], y[tr]); d["p_fix"] = fix.predict_proba(X)[:, 1]
    gb = HistGradientBoostingClassifier(max_depth=3, learning_rate=.05, max_iter=120, random_state=1).fit(X[tr], y[tr]); d["p_gb"] = gb.predict_proba(X)[:, 1]; t = d[te]; yt = t.bad.values; code = (d[["Income", "Assets", "Debt"]] == MISSING).any(axis=1); inc_code = d.Income == MISSING; auc = {k: roc_auc_score(yt, t[k]) for k in ("p_sub", "p_fix", "p_gb")}; ci = auc_ci(yt, t.p_fix.values); cs = auc_ci(yt, t.p_sub.values)
    lg = np.log(t.p_fix / (1 - t.p_fix)); slope = LogisticRegression(C=1e6).fit(lg.values.reshape(-1, 1), yt).coef_[0, 0]; ed = np.r_[0, np.quantile(d.p_fix[tr], [.2, .4, .6, .8]), 1]; G = grades(yt, t.p_fix.values, ed); seg = pd.DataFrame([(n, m.sum(), t.bad[m].mean(), t.p_sub[m].mean(), t.p_fix[m].mean(), roc_auc_score(t.bad[m], t.p_sub[m]), roc_auc_score(t.bad[m], t.p_fix[m])) for n, m in {"Fixed job": t.Job == 1, "Part-time": t.Job == 2, "Freelance": t.Job == 3, "Under 2 years in job": t.Seniority < 2, "Credit record": t.Records == 2, "No credit record": t.Records == 1}.items()], columns=["segment", "loans", "observed", "submitted_pd", "corrected_pd", "submitted_auc", "corrected_auc"])
    s = d.astype({"Income": float}); real = (s.Income != MISSING) & (s.Income > 0); s.loc[real, "Income"] = s.Income[real] * .85; ps = fix.predict_proba(fixed_features(s).assign(income_missing=X.income_missing))[:, 1]; w = t.Amount / t.Amount.sum(); cap = {k: float((capital(t[k]) * w).sum()) for k in ("p_sub", "p_fix")}; pt = seg.set_index("segment")
    M = {"loans": len(d), "bad_rate_pct": 100 * y.mean(), "test_loans": int(te.sum()), "missing_code_loans": int(code.sum()), "income_code_loans": int(inc_code.sum()), "income_code_bad_pct": 100 * d.bad[inc_code].mean(), "income_code_pd_submitted_pct": 100 * d.p_sub[inc_code].mean(), "income_code_pd_corrected_pct": 100 * d.p_fix[inc_code].mean(), "auc_submitted": auc["p_sub"], "auc_submitted_low": cs[0], "auc_submitted_high": cs[1], "auc_corrected": auc["p_fix"], "auc_low": ci[0], "auc_high": ci[1], "auc_gbm": auc["p_gb"], "calibration_slope": slope, "observed_test_pct": 100 * yt.mean(), "corrected_pd_pct": 100 * t.p_fix.mean(), "grades_failing_jeffreys": int((G.jeffreys_p < .05).sum()), "parttime_observed_pct": 100 * pt.observed["Part-time"], "parttime_submitted_pct": 100 * pt.submitted_pd["Part-time"], "parttime_corrected_pct": 100 * pt.corrected_pd["Part-time"], "income_shock_pd_uplift_pct": 100 * (ps[te].mean() / t.p_fix.mean() - 1), "capital_submitted_pct": 100 * cap["p_sub"], "capital_corrected_pct": 100 * cap["p_fix"], "assets_std": float(d.Assets.std())}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.7)); q = seg.iloc[[0, 1, 2, 3, 4]]; i = np.arange(len(q)); [ax[0].bar(i + o, 100 * q[c], .26, label=l, color=k) for o, c, l, k in ((-.27, "observed", "Observed", "#333"), (0, "submitted_pd", "Submitted model", "#c98"), (.27, "corrected_pd", "Corrected model", "#2b5c8a"))]; ax[0].set_xticks(i, [s.replace(" 2 years", "\n2 years").replace("Credit ", "Credit\n") for s in q.segment], fontsize=8); ax[0].set_ylim(0, 78); ax[0].legend(frameon=False, fontsize=8, ncol=3, loc="upper center"); ax[0].set_title("Default rate by segment, hold-out loans (%)")
        lo, hi = beta.ppf(.05, G.bads + .5, G.loans - G.bads + .5), beta.ppf(.95, G.bads + .5, G.loans - G.bads + .5); g = G.grade.astype(int); ax[1].errorbar(g, 100 * G.observed, yerr=[100 * (G.observed - lo), 100 * (hi - G.observed)], fmt="o", capsize=3, color="#333", label="Observed (90% interval)"); ax[1].plot(g, 100 * G.predicted, "s--", color="#2b5c8a", label="Corrected model"); ax[1].set_xticks(g); ax[1].set(title="Calibration by risk grade (%)", xlabel="Grade (5 = highest risk)"); ax[1].legend(frameon=False, fontsize=8); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Independent Validation of a Credit PD Model", "Re-performance, challenge and capital effect on real loans", M, G.round(4), [], chart, {"public_data_sources": {"CreditScoring (G. Sanchez)": URL}}); seg.round(4).to_csv(OUT / "segments.csv", index=False); return M, G, seg


if __name__ == "__main__":
    m, g, s = main(); [print(k, round(float(v), 3)) for k, v in m.items()]; print(g.round(3)); print(s.round(3).to_string())
