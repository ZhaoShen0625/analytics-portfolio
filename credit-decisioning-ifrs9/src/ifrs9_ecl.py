"""IFRS 9 expected credit loss (ECL) for the P01 loan book.

Book: out-of-time loans (Jul-Dec 2024 applications) approved under the recommended PD cut-off.
Reporting date: six months after each loan's origination.

Staging
  Stage 3  defaulted in months 1-6 (credit-impaired)
  Stage 2  not defaulted, but 30+ days past due at month 6 (significant increase in credit risk backstop)
  Stage 1  everything else
Measurement
  Stage 1  12-month ECL       sum over months 7-18 of  PD(m) x LGD x EAD(m) x discount(m)
  Stage 2  lifetime ECL       same sum over months 7 to maturity
  Stage 3  LGD x balance at default
  Monthly hazard from the scorecard PD; for Stage 2 it is multiplied by an arrears uplift estimated
  on the 2023 development cohort only (no look-ahead). Discounting at each loan's effective interest rate.
  Forward-looking information: three macro scenarios (probability-weighted hazard multipliers).

Usage: python src/ifrs9_ecl.py   (after generate_data.py; it refits the same scorecard)
"""
from pathlib import Path

import numpy as np
import pandas as pd

from credit_npv import FEATURES, _schedule, fit_scorecard, load

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)

LGD = 0.65
REPORT_M = 6                      # reporting date, months after origination
CUTOFF = 0.21                     # recommended PD cut-off from the decision analysis
SCENARIOS = {"upside": (0.30, 0.80), "base": (0.50, 1.00), "downside": (0.20, 1.60)}  # weight, hazard multiplier


def arrears_uplift(dev: pd.DataFrame) -> float:
    """Hazard ratio, months 7-12, for loans in arrears at month 6 vs not, among loans alive at month 6.
    Uses the 2023 development cohort only. Hazards are scaled by each group's mean model PD so the ratio
    measures the extra risk the arrears flag carries beyond the scorecard."""
    alive = dev[~dev.default_month.between(1, REPORT_M)].copy()
    alive["late_default"] = alive.default_month.between(REPORT_M + 1, 12).astype(int)
    out = {}
    for flag, g in alive.groupby("in_arrears_month6"):
        obs = g.late_default.mean()
        h_model = 1 - (1 - g.pd_hat) ** (1 / 12)
        exp = (1 - (1 - h_model) ** 6).mean()       # model-implied 6-month default probability
        out[flag] = obs / exp
    return out[1] / out[0]


def loan_ecl(amount, apr, term, pd12, mult, months):
    """ECL at the reporting date over the given number of future months (capped at maturity)."""
    _, bal = _schedule(amount, apr, term)
    h = min(1 - (1 - pd12) ** (1 / 12), 1.0) * mult
    h = min(h, 0.99)
    r = apr / 12
    ecl, surv = 0.0, 1.0
    last = min(term, REPORT_M + months)
    for m in range(REPORT_M + 1, last + 1):
        p = surv * h
        surv -= p
        ecl += p * LGD * bal[m - 1] / (1 + r) ** (m - REPORT_M)
    return ecl


def stage_book(book: pd.DataFrame) -> pd.DataFrame:
    b = book.copy()
    b["stage"] = np.where(b.default_month.between(1, REPORT_M), 3,
                          np.where(b.in_arrears_month6 == 1, 2, 1))
    b["ead"] = [(_schedule(r.loan_amount, r.apr, r.term_months)[1][
        int(r.default_month) - 1 if r.stage == 3 else REPORT_M]) for r in b.itertuples()]
    return b


def measure(b: pd.DataFrame, uplift: float, hazard_mult: float, stage2_horizon="lifetime") -> pd.Series:
    ecl = []
    for r in b.itertuples():
        if r.stage == 3:
            ecl.append(LGD * r.ead)
        elif r.stage == 2:
            months = 12 if stage2_horizon == "12m" else 10_000
            ecl.append(loan_ecl(r.loan_amount, r.apr, r.term_months, r.pd_hat, uplift * hazard_mult, months))
        else:
            ecl.append(loan_ecl(r.loan_amount, r.apr, r.term_months, r.pd_hat, hazard_mult, 12))
    return pd.Series(ecl, index=b.index)


def main():
    df = load(ROOT / "data")
    model = fit_scorecard(df[df["sample"] == "development"])
    df["pd_hat"] = model.predict_proba(df[FEATURES])[:, 1]
    dev = df[df["sample"] == "development"]
    uplift = arrears_uplift(dev)

    book = stage_book(df[(df["sample"] == "out_of_time") & (df.pd_hat <= CUTOFF)])

    # probability-weighted ECL across macro scenarios
    per_scn = {k: measure(book, uplift, m) for k, (w, m) in SCENARIOS.items()}
    book["ecl"] = sum(SCENARIOS[k][0] * per_scn[k] for k in SCENARIOS)
    book["ecl_base"] = per_scn["base"]

    by_stage = book.groupby("stage").agg(loans=("ead", "size"), exposure_gbp=("ead", "sum"),
                                         ecl_gbp=("ecl", "sum"))
    by_stage.loc["Total"] = by_stage.sum()
    by_stage["coverage_pct"] = by_stage.ecl_gbp / by_stage.exposure_gbp * 100
    by_stage["share_of_loans_pct"] = by_stage.loans / by_stage.loc["Total", "loans"] * 100
    by_stage.round(2).to_csv(OUT / "ifrs9_ecl_by_stage.csv")

    # scenario table and sensitivities
    perf = book.stage < 3
    s3 = book.loc[~perf, "ecl"].sum()
    rows = []
    for k, (w, m) in SCENARIOS.items():
        rows.append({"scenario": k, "weight": w, "hazard_multiplier": m, "total_ecl_gbp": per_scn[k].sum(),
                     "coverage_pct": per_scn[k].sum() / book.ead.sum() * 100})
    rows.append({"scenario": "probability-weighted", "weight": 1.0, "hazard_multiplier": np.nan,
                 "total_ecl_gbp": book.ecl.sum(), "coverage_pct": book.ecl.sum() / book.ead.sum() * 100})
    s2_12m = sum(SCENARIOS[k][0] * measure(book[book.stage == 2], uplift, m, "12m") for k, (w, m) in SCENARIOS.items())
    rows.append({"scenario": "sensitivity: Stage 2 on 12-month ECL (cliff effect removed)", "weight": np.nan,
                 "hazard_multiplier": np.nan,
                 "total_ecl_gbp": book.ecl.sum() - book.loc[book.stage == 2, "ecl"].sum() + s2_12m.sum(),
                 "coverage_pct": np.nan})
    scn = pd.DataFrame(rows)
    scn.loc[scn.coverage_pct.isna() & scn.weight.isna(), "coverage_pct"] = scn.total_ecl_gbp / book.ead.sum() * 100
    scn.round(4).to_csv(OUT / "ifrs9_scenarios.csv", index=False)

    # back-test: model-implied vs observed default in months 7-12, by stage (performing book)
    bt = []
    for st in (1, 2):
        g = book[book.stage == st]
        mult = uplift if st == 2 else 1.0
        h = np.minimum((1 - (1 - g.pd_hat) ** (1 / 12)) * mult, 0.99)
        bt.append({"stage": st, "loans": len(g), "predicted_6m_default_pct": (1 - (1 - h) ** 6).mean() * 100,
                   "observed_6m_default_pct": g.default_month.between(REPORT_M + 1, 12).mean() * 100})
    bt = pd.DataFrame(bt)
    bt.round(2).to_csv(OUT / "ifrs9_backtest.csv", index=False)

    with open(OUT / "ifrs9_assumptions.txt", "w") as f:
        f.write(f"Reporting date: month {REPORT_M} after origination\nBook: out-of-time loans approved at PD <= {CUTOFF:.0%}\n"
                f"LGD: {LGD:.0%}; discounting at each loan's APR (effective interest rate)\n"
                f"Stage 2 trigger: 30+ days past due at month {REPORT_M} (backstop)\n"
                f"Arrears hazard uplift (development cohort only): {uplift:.2f}x\n"
                f"Scenarios (weight, hazard multiplier): {SCENARIOS}\n")
    print(f"arrears uplift {uplift:.2f}x")
    print(by_stage.round(2).to_string())
    print(scn.round(3).to_string())
    print(bt.round(2).to_string())


if __name__ == "__main__":
    main()
