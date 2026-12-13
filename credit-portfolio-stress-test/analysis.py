"""See README.md in this folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
from portfolio_common import CCF, LGD_CARD  # noqa: E402


def credit_stress_test(out):
    from sklearn.ensemble import HistGradientBoostingClassifier
    d, X, m, Xt, yt = fit_pd(7)
    p = m.predict_proba(Xt)[:, 1]
    Xtr = X.drop(Xt.index); ytr = d.default.drop(Xt.index)
    p_train = m.predict_proba(Xtr)[:, 1]
    gbm = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=300, random_state=7).fit(Xtr, ytr)
    auc_gbm = roc_auc_score(yt, gbm.predict_proba(Xt)[:, 1])
    logit = np.log(p / (1 - p)); slope = LogisticRegression(C=1e6).fit(logit.reshape(-1, 1), yt).coef_[0, 0]
    coefs = pd.Series(m.named_steps["logisticregression"].coef_[0], index=X.columns).sort_values(key=np.abs, ascending=False)
    fpr, tpr, _ = roc_curve(yt, p)
    dt = d.loc[Xt.index]
    e = ead(dt).values
    el = lambda q: float(np.sum(q * LGD_CARD * e))
    # stress 1 (mild): a random 10% of accounts fall one month behind on their latest payment, re-scored
    rng = np.random.default_rng(3); hit = rng.random(len(dt)) < 0.10
    s1 = dt.copy(); s1.loc[hit, "PAY_0"] = (s1.loc[hit, "PAY_0"].clip(lower=0) + 1).clip(upper=8)
    p1 = m.predict_proba(credit_features(s1))[:, 1]
    # stress 2 (severe): every account falls one month behind and balances rise 15% (capped at the limit)
    s1s = dt.copy(); s1s["PAY_0"] = (s1s.PAY_0.clip(lower=0) + 1).clip(upper=8)
    s2 = s1s.copy(); s2["BILL_AMT1"] = np.minimum(s2.BILL_AMT1 * 1.15, s2.LIMIT_BAL)
    p2 = m.predict_proba(credit_features(s2))[:, 1]
    e2 = ead(s2).values
    cal = pd.DataFrame({"pd": p, "y": yt.values}).assign(decile=pd.qcut(p, 10, labels=range(1, 11)))
    cal = cal.groupby("decile", observed=True).agg(accounts=("y", "size"), predicted_pd=("pd", "mean"),
                                                   observed_default=("y", "mean")).reset_index()
    base, el1, el2 = el(p), el(p1), float(np.sum(p2 * LGD_CARD * e2))
    return save(out, "Credit Portfolio Stress Test",
                "PD model and model-based stress test on 30,000 real credit-card accounts (Taiwan, NT$).",
                {"accounts": len(d), "test_accounts": len(yt), "test_auc": roc_auc_score(yt, p),
                 "gini": 2 * roc_auc_score(yt, p) - 1, "ks": float(np.max(tpr - fpr)), "brier": brier_score_loss(yt, p),
                 "observed_default_rate": float(yt.mean()), "mean_pd": float(p.mean()),
                 "exposure_ntd": float(e.sum()), "base_el_ntd": base, "base_el_pct": base / e.sum() * 100,
                 "mild_el_ntd": el1, "mild_uplift_pct": (el1 / base - 1) * 100,
                 "severe_el_ntd": el2, "severe_uplift_pct": (el2 / base - 1) * 100,
                 "severe_mean_pd": float(p2.mean()), "gbm_auc": auc_gbm, "train_auc": roc_auc_score(ytr, p_train),
                 "psi_train_vs_test": psi(p_train, p), "calibration_slope": slope}, cal, ["UCI Default"],
                line_chart(cal.decile.astype(int), [cal.predicted_pd.values, cal.observed_default.values],
                           ["predicted PD", "observed default rate"], "Risk decile (1 = lowest)", "Default rate",
                           "Calibration on the hold-out sample"),
                extra={"top_drivers": coefs.head(5).round(3).to_dict(),
                       "assumptions": {"LGD": LGD_CARD, "CCF": CCF, "currency": "NT$",
                                       "excluded_features": "SEX, MARRIAGE, EDUCATION, AGE (fair-lending reasons)"}})


if __name__ == "__main__":
    result = credit_stress_test(Path(__file__).resolve().parent / "outputs")
    print(result["title"] + ": " + result["headline"])
    for k, v in result["metrics"].items():
        print(f"  {k}: {v}")
