"""Core functions: time split, logistic PD scorecard, loan-level NPV and strategy evaluation."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score, roc_curve
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# Only information available at the application date may enter the model.
NUMERIC = ["bureau_score", "debt_to_income", "annual_income", "employment_years",
           "prior_arrears_24m", "loan_amount", "term_months"]
CATEGORICAL = ["purpose", "homeowner"]
FEATURES = NUMERIC + CATEGORICAL
POST_ORIGINATION = ["default_month", "in_arrears_month6", "true_pd_12m", "observation_end"]

SPLITS = {  # by application date
    "development": ("2023-01-01", "2023-12-31"),
    "validation": ("2024-01-01", "2024-06-30"),
    "out_of_time": ("2024-07-01", "2024-12-31"),
}


@dataclass
class Assumptions:
    """Economic assumptions for NPV. Change these to test sensitivity."""
    lgd: float = 0.65               # loss given default, share of outstanding balance
    funding_cost: float = 0.06      # annual cost of funds, used as discount rate
    acquisition_cost: float = 60.0  # one-off cost per booked loan (GBP)
    servicing_cost: float = 3.0     # monthly cost per performing loan (GBP)
    recovery_lag: int = 6           # months from default to recovery cash


def load(data_dir) -> pd.DataFrame:
    apps = pd.read_csv(data_dir / "applications.csv", parse_dates=["application_date"])
    perf = pd.read_csv(data_dir / "performance.csv", parse_dates=["observation_end"])
    df = apps.merge(perf, on="application_id", validate="one_to_one")
    # Label completeness: every application needs 12 full months of observation.
    assert (df.application_date + pd.DateOffset(months=12) <= df.observation_end).all()
    df["sample"] = None
    for name, (a, b) in SPLITS.items():
        df.loc[df.application_date.between(a, b), "sample"] = name
    assert df["sample"].notna().all()
    return df


def fit_scorecard(train: pd.DataFrame) -> Pipeline:
    assert not set(FEATURES) & set(POST_ORIGINATION), "post-origination field in model"
    pre = ColumnTransformer([
        ("num", StandardScaler(), NUMERIC),
        ("cat", OneHotEncoder(drop="first", handle_unknown="ignore"), CATEGORICAL),
    ])
    model = Pipeline([("pre", pre), ("lr", LogisticRegression(max_iter=1000, C=1.0))])
    model.fit(train[FEATURES], train["default_12m"])
    return model


def coefficients(model: Pipeline) -> pd.DataFrame:
    names = model.named_steps["pre"].get_feature_names_out()
    coef = model.named_steps["lr"].coef_[0]
    return (pd.DataFrame({"feature": names, "coefficient": coef})
            .sort_values("coefficient", key=np.abs, ascending=False).reset_index(drop=True))


def discrimination(y, p) -> dict:
    fpr, tpr, _ = roc_curve(y, p)
    return {"auc": roc_auc_score(y, p), "ks": float(np.max(tpr - fpr)),
            "brier": brier_score_loss(y, p), "observed_bad_rate": float(np.mean(y)),
            "mean_predicted_pd": float(np.mean(p))}


def _schedule(amount, apr, term):
    r = apr / 12
    inst = amount * r / (1 - (1 + r) ** -term)
    bal = np.empty(term + 1)
    bal[0] = amount
    for m in range(1, term + 1):
        bal[m] = bal[m - 1] * (1 + r) - inst
    return inst, np.maximum(bal, 0)


def expected_npv(amount, apr, term, pd12, a: Assumptions) -> float:
    """Ex-ante NPV at origination, using the model PD.

    Constant monthly hazard h implied by the 12-month PD over the whole term (a simplification).
    """
    inst, bal = _schedule(amount, apr, term)
    h = 1 - (1 - pd12) ** (1 / 12)
    d = 1 / (1 + a.funding_cost / 12)
    npv = -amount - a.acquisition_cost
    surv = 1.0
    for m in range(1, term + 1):
        p_def = surv * h
        surv -= p_def
        npv += (surv * (inst - a.servicing_cost)) * d ** m
        npv += p_def * (1 - a.lgd) * bal[m - 1] * d ** (m + a.recovery_lag)
    return npv


def outcome_npv(amount, apr, term, default_12m, default_month, true_pd, a: Assumptions) -> float:
    """NPV under the simulated outcome.

    Months 1-12 follow the observed (simulated) label. For loans still performing at month 12, the
    remaining months use the simulation's true hazard, so long risky loans are not treated as risk-free.
    """
    inst, bal = _schedule(amount, apr, term)
    d = 1 / (1 + a.funding_cost / 12)
    npv = -amount - a.acquisition_cost
    if default_12m:
        m_def = int(default_month)
        for m in range(1, min(m_def - 1, term) + 1):
            npv += (inst - a.servicing_cost) * d ** m
        return npv + (1 - a.lgd) * bal[m_def - 1] * d ** (m_def + a.recovery_lag)
    for m in range(1, min(12, term) + 1):
        npv += (inst - a.servicing_cost) * d ** m
    h = 1 - (1 - true_pd) ** (1 / 12)
    surv = 1.0
    for m in range(13, term + 1):
        p_def = surv * h
        surv -= p_def
        npv += surv * (inst - a.servicing_cost) * d ** m
        npv += p_def * (1 - a.lgd) * bal[m - 1] * d ** (m + a.recovery_lag)
    return npv


def add_economics(df: pd.DataFrame, a: Assumptions) -> pd.DataFrame:
    out = df.copy()
    out["expected_npv"] = [expected_npv(r.loan_amount, r.apr, r.term_months, r.pd_hat, a)
                           for r in out.itertuples()]
    out["outcome_npv"] = [outcome_npv(r.loan_amount, r.apr, r.term_months, r.default_12m, r.default_month,
                                      r.true_pd_12m, a) for r in out.itertuples()]
    out["expected_loss"] = out.pd_hat * a.lgd * out.loan_amount
    return out


def evaluate(df: pd.DataFrame, approve: pd.Series, name: str) -> dict:
    book = df[approve]
    return {
        "strategy": name,
        "applicants": len(df),
        "approved": len(book),
        "approval_rate": len(book) / len(df),
        "bad_rate_approved": book.default_12m.mean() if len(book) else np.nan,
        "expected_loss_gbp": book.expected_loss.sum(),
        "expected_loss_pct_lent": book.expected_loss.sum() / book.loan_amount.sum() if len(book) else np.nan,
        "total_outcome_npv_gbp": book.outcome_npv.sum(),
        "npv_per_applicant_gbp": book.outcome_npv.sum() / len(df),
        "npv_per_loan_gbp": book.outcome_npv.mean() if len(book) else np.nan,
    }


def choose_cutoffs(val: pd.DataFrame, baseline_rate: float) -> dict:
    """Pick three PD cut-offs on the validation sample only."""
    grid = np.round(np.arange(0.02, 0.40, 0.0025), 4)
    npv = [val.loc[val.pd_hat <= c, "outcome_npv"].sum() for c in grid]
    return {
        "A_match_baseline_volume": float(np.quantile(val.pd_hat, baseline_rate)),
        "B_max_npv": float(grid[int(np.argmax(npv))]),
        "C_conservative": float(np.quantile(val.pd_hat, max(baseline_rate - 0.10, 0.05))),
    }
