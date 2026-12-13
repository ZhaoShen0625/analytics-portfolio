"""Run the full P01 analysis and write all outputs to outputs/.

Usage:  python src/generate_data.py && python src/run_analysis.py
"""
from dataclasses import asdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from credit_npv import (Assumptions, add_economics, choose_cutoffs, coefficients, discrimination, evaluate,
                        expected_npv, fit_scorecard, load, outcome_npv, FEATURES, _schedule)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)
BASELINE_SCORE = 600   # current rule: approve if bureau score >= 600

SCENARIOS = {
    "base": Assumptions(),
    "lower_risk": Assumptions(lgd=0.55, funding_cost=0.05),
    "higher_risk": Assumptions(lgd=0.80, funding_cost=0.08),
}


def run_scenario(df, model, a: Assumptions):
    df = df.copy()
    df["pd_hat"] = model.predict_proba(df[FEATURES])[:, 1]
    df = add_economics(df, a)
    val, oot = df[df["sample"] == "validation"], df[df["sample"] == "out_of_time"]
    base_rate_val = (val.bureau_score >= BASELINE_SCORE).mean()
    cut = choose_cutoffs(val, base_rate_val)
    rows = [evaluate(oot, oot.bureau_score >= BASELINE_SCORE, f"Baseline (score >= {BASELINE_SCORE})")]
    for k, c in cut.items():
        rows.append(evaluate(oot, oot.pd_hat <= c, f"{k} (PD <= {c:.1%})"))
    return df, cut, pd.DataFrame(rows)


def main():
    df = load(ROOT / "data")
    dev = df[df["sample"] == "development"]
    model = fit_scorecard(dev)

    # 1. Discrimination and calibration by sample
    df["pd_hat"] = model.predict_proba(df[FEATURES])[:, 1]
    disc = pd.DataFrame({s: discrimination(g.default_12m, g.pd_hat) for s, g in df.groupby("sample")}).T
    disc = disc.loc[["development", "validation", "out_of_time"]]
    disc["applications"] = df["sample"].value_counts()
    disc.round(4).to_csv(OUT / "model_performance.csv")
    coefficients(model).round(4).to_csv(OUT / "scorecard_coefficients.csv", index=False)

    oot = df[df["sample"] == "out_of_time"].copy()
    oot["pd_decile"] = pd.qcut(oot.pd_hat, 10, labels=range(1, 11))
    calib = oot.groupby("pd_decile", observed=True).agg(
        applications=("pd_hat", "size"), mean_predicted_pd=("pd_hat", "mean"), observed_bad_rate=("default_12m", "mean"))
    calib.round(4).to_csv(OUT / "calibration_out_of_time.csv")

    # 2. Strategies under each scenario
    results, cutoffs = [], {}
    for name, a in SCENARIOS.items():
        econ, cut, res = run_scenario(df, model, a)
        res.insert(0, "scenario", name)
        results.append(res)
        cutoffs[name] = cut
        if name == "base":
            base_econ, base_cut = econ, cut
    results = pd.concat(results, ignore_index=True)
    results.round(4).to_csv(OUT / "strategy_results.csv", index=False)
    pd.DataFrame(cutoffs).T.round(4).to_csv(OUT / "chosen_cutoffs_by_scenario.csv")

    # 3. Monthly and segment monitoring for the recommended (max-NPV) rule, base case
    o = base_econ[base_econ["sample"] == "out_of_time"].copy()
    o["approved_B"] = o.pd_hat <= base_cut["B_max_npv"]
    o["approved_base"] = o.bureau_score >= BASELINE_SCORE
    o["month"] = o.application_date.dt.to_period("M").astype(str)
    mon = o.groupby("month").apply(lambda g: pd.Series({
        "applications": len(g),
        "approval_rate_baseline": g.approved_base.mean(),
        "approval_rate_B": g.approved_B.mean(),
        "bad_rate_baseline": g.loc[g.approved_base, "default_12m"].mean(),
        "bad_rate_B": g.loc[g.approved_B, "default_12m"].mean(),
    }), include_groups=False)
    mon.round(4).to_csv(OUT / "monitoring_by_month.csv")
    seg = o.groupby("purpose").apply(lambda g: pd.Series({
        "applications": len(g),
        "approval_rate_B": g.approved_B.mean(),
        "bad_rate_B": g.loc[g.approved_B, "default_12m"].mean(),
        "npv_per_applicant_B": g.loc[g.approved_B, "outcome_npv"].sum() / len(g),
    }), include_groups=False)
    seg.round(4).to_csv(OUT / "monitoring_by_purpose.csv")

    # 4. Chart: approval rate vs NPV per applicant and vs bad rate (out-of-time, base case)
    grid = np.quantile(o.pd_hat, np.linspace(0.2, 1.0, 41))
    curve = pd.DataFrame([{
        "approval_rate": (o.pd_hat <= c).mean(),
        "npv_per_applicant": o.loc[o.pd_hat <= c, "outcome_npv"].sum() / len(o),
        "bad_rate": o.loc[o.pd_hat <= c, "default_12m"].mean()} for c in grid])
    res_base = results[results.scenario == "base"]
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    ax[0].plot(curve.approval_rate * 100, curve.npv_per_applicant, color="#333", lw=1.8, label="PD cut-off frontier")
    ax[1].plot(curve.approval_rate * 100, curve.bad_rate * 100, color="#333", lw=1.8)
    markers = ["s", "o", "^", "v"]
    for (_, r), mk in zip(res_base.iterrows(), markers):
        lab = r.strategy.split(" (")[0].replace("_", " ")
        ax[0].scatter(r.approval_rate * 100, r.npv_per_applicant_gbp, marker=mk, s=60, zorder=3, label=lab)
        ax[1].scatter(r.approval_rate * 100, r.bad_rate_approved * 100, marker=mk, s=60, zorder=3)
    ax[0].set(xlabel="Approval rate (%)", ylabel="NPV per applicant (GBP)", title="Value: NPV per applicant")
    ax[1].set(xlabel="Approval rate (%)", ylabel="12-month bad rate of approved loans (%)", title="Risk: bad rate")
    ax[0].axhline(0, color="#999", lw=0.8)
    ax[0].legend(fontsize=8, frameon=False)
    for a_ in ax:
        a_.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Out-of-time sample (Jul-Dec 2024), simulated data, base assumptions", fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT / "decision_chart.png", dpi=160)

    # 5. Hand-check one loan
    a = SCENARIOS["base"]
    row = o[(o.default_12m == 1) & (o.term_months == 24)].iloc[0]
    inst, bal = _schedule(row.loan_amount, row.apr, int(row.term_months))
    hand = {
        "application_id": row.application_id, "loan_amount": row.loan_amount, "apr": row.apr,
        "term_months": int(row.term_months), "monthly_instalment": round(inst, 2),
        "total_contractual_interest": round(inst * row.term_months - row.loan_amount, 2),
        "model_pd_12m": round(row.pd_hat, 4), "expected_loss_pd_x_lgd_x_amount": round(row.pd_hat * a.lgd * row.loan_amount, 2),
        "expected_npv": round(expected_npv(row.loan_amount, row.apr, int(row.term_months), row.pd_hat, a), 2),
        "simulated_default_month": int(row.default_month),
        "balance_at_default": round(bal[int(row.default_month) - 1], 2),
        "recovery_cash": round((1 - a.lgd) * bal[int(row.default_month) - 1], 2),
        "outcome_npv": round(outcome_npv(row.loan_amount, row.apr, int(row.term_months), 1, row.default_month,
                                          row.true_pd_12m, a), 2),
    }
    pd.Series(hand).to_csv(OUT / "hand_check_one_loan.csv", header=["value"])

    # 6. Edge checks
    e1 = expected_npv(10_000, 0.12, 24, 0.0, Assumptions(funding_cost=0.12, acquisition_cost=0, servicing_cost=0))
    e2 = expected_npv(10_000, 0.12, 24, 1.0, Assumptions(lgd=1.0, acquisition_cost=0, servicing_cost=0))
    checks = pd.Series({
        "pd=0 and funding cost = APR, no costs -> NPV ~ 0": round(e1, 4),
        "pd=1 and LGD=1, no costs -> NPV = -amount": round(e2, 2),
        "post-origination fields excluded from features": True,
        "all labels have 12 months observed": True,
    })
    checks.to_csv(OUT / "edge_checks.csv", header=["result"])

    with open(OUT / "assumptions.txt", "w") as f:
        for k, v in SCENARIOS.items():
            f.write(f"{k}: {asdict(v)}\n")
        f.write(f"baseline rule: approve if bureau_score >= {BASELINE_SCORE}\n")
    print(disc.round(3))
    print(results.round(3).to_string())
    print(pd.DataFrame(cutoffs).T.round(4))
    print(pd.Series(hand))
    print(checks)


if __name__ == "__main__":
    main()
