"""Generate a SIMULATED consumer-loan application book with a fixed random seed.

Two tables are written to data/:
  applications.csv  - what is known at the application date (the only inputs the model may use)
  performance.csv   - what happens after the loan is booked (labels and post-origination fields)

All data are synthetic. Nothing here describes a real lender or real customers.
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_APPS = 24_000
START = "2023-01-01"
END = "2024-12-31"          # last application date
OBS_END = "2025-12-31"      # performance observed up to here, so every loan has a full 12 months

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def pricing_apr(score: np.ndarray) -> np.ndarray:
    """Current (simulated) risk-based pricing grid: lower bureau score -> higher APR."""
    apr = np.select(
        [score >= 750, score >= 700, score >= 650, score >= 600, score >= 550],
        [0.089, 0.119, 0.159, 0.209, 0.269],
        default=0.329,
    )
    return apr


def make_data(seed: int = SEED, n: int = N_APPS) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)

    days = pd.date_range(START, END, freq="D")
    app_date = pd.to_datetime(rng.choice(days, size=n))

    income = np.round(rng.lognormal(mean=np.log(34_000), sigma=0.45, size=n), -2)
    debt_monthly = np.round(np.clip(rng.gamma(2.0, 180, size=n), 0, None), 0)
    emp_years = np.clip(np.round(rng.exponential(5.0, size=n), 1), 0, 40)
    homeowner = rng.binomial(1, 0.38, size=n)
    purpose = rng.choice(["debt_consolidation", "car", "home_improvement", "other"],
                         p=[0.45, 0.2, 0.2, 0.15], size=n)
    prior_arrears = rng.poisson(0.25, size=n)            # missed payments on bureau, last 24m
    score = np.clip(np.round(rng.normal(665, 65, size=n) - 25 * prior_arrears), 450, 850)

    amount = np.round(np.clip(rng.lognormal(np.log(7_500), 0.55, size=n), 1_000, 25_000), -2)
    term = rng.choice([12, 24, 36, 48, 60], p=[0.1, 0.25, 0.3, 0.2, 0.15], size=n)
    apr = pricing_apr(score)

    monthly_rate = apr / 12
    instalment = amount * monthly_rate / (1 - (1 + monthly_rate) ** -term)
    dti = (debt_monthly * 12 + instalment * 12) / income

    apps = pd.DataFrame({
        "application_id": [f"A{100000 + i}" for i in range(n)],
        "application_date": app_date.normalize(),
        "annual_income": income,
        "monthly_debt": debt_monthly,
        "employment_years": emp_years,
        "homeowner": homeowner,
        "purpose": purpose,
        "bureau_score": score,
        "prior_arrears_24m": prior_arrears,
        "loan_amount": amount,
        "term_months": term,
        "apr": apr,
        "instalment": np.round(instalment, 2),
        "debt_to_income": np.round(dti, 4),
    }).sort_values("application_date").reset_index(drop=True)

    # --- True (unobserved) 12-month default probability ---
    months_since_start = ((apps.application_date - pd.Timestamp(START)).dt.days / 30.4).to_numpy()
    macro = 0.012 * months_since_start                   # credit conditions slowly worsen over 2023-24
    logit = (
        -2.25
        - 0.018 * (apps.bureau_score.to_numpy() - 665)
        + 2.6 * (apps.debt_to_income.to_numpy() - 0.30)
        - 0.05 * apps.employment_years.to_numpy()
        - 0.25 * apps.homeowner.to_numpy()
        + 0.35 * apps.prior_arrears_24m.to_numpy()
        + 0.25 * (apps.purpose.to_numpy() == "debt_consolidation")
        + 0.004 * (apps.term_months.to_numpy() - 36)
        + macro
    )
    pd12 = 1 / (1 + np.exp(-logit))
    default = rng.binomial(1, pd12)
    default_month = np.where(default == 1, rng.integers(1, 13, size=n), 0)  # month of default within 12m

    # Post-origination fields: NOT allowed in the model (they are unknown when we decide).
    arrears_m6 = np.where((default == 1) & (default_month <= 6), 1, rng.binomial(1, 0.03, size=n))
    perf = pd.DataFrame({
        "application_id": apps.application_id,
        "observation_end": pd.Timestamp(OBS_END),
        "default_12m": default,
        "default_month": default_month,
        "in_arrears_month6": arrears_m6,
        "true_pd_12m": np.round(pd12, 5),   # kept only to check calibration of the simulation
    })
    return apps, perf


if __name__ == "__main__":
    DATA_DIR.mkdir(exist_ok=True)
    apps, perf = make_data()
    apps.to_csv(DATA_DIR / "applications.csv", index=False)
    perf.to_csv(DATA_DIR / "performance.csv", index=False)
    print(f"Wrote {len(apps):,} simulated applications; 12m default rate {perf.default_12m.mean():.2%}")
