"""IFRS 9 model monitoring for a secured property loan book (simulated data).

Question: are the PD and LGD models behind the ECL still fit for use, and is the ECL calculated as documented?
Steps: ledger reconciliation (SQL) -> PD stability, ranking and calibration -> LGD back-test
-> independent re-performance of the ECL calculation -> recalibration and ECL impact.
Run: python ifrs9-model-monitoring/analysis.py
"""
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, psi, save  # noqa: E402

OUT = HERE / "outputs"

from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

SEED, N = 5, 24_000
FEATS = ["ltv", "icr", "arrears_12m", "adverse", "buy_to_let"]
FORCED_SALE_DISCOUNT, SALE_COST = 0.25, 0.04


def simulate(seed=SEED):
    """Loans observed at 8 quarterly snapshots, with a 12-month default outcome. Rates rise from quarter 5."""
    rng = np.random.default_rng(seed)
    q = rng.integers(1, 9, N)
    shock = np.clip(q - 4, 0, None)
    btl = (rng.random(N) < 0.55).astype(int)
    d = pd.DataFrame({
        "loan_id": np.arange(100001, 100001 + N), "quarter": q, "buy_to_let": btl,
        "region": rng.choice(["London", "South", "Midlands", "North"], N, p=[.3, .3, .2, .2]),
        "ltv": np.clip(rng.normal(0.64 + 0.008 * shock, 0.11, N), .2, .95),
        "icr": np.clip(rng.normal(1.75 - 0.09 * shock, 0.35, N), .7, 4),
        "arrears_12m": rng.poisson(0.18 + 0.02 * shock), "adverse": (rng.random(N) < .12).astype(int),
        "balance": np.round(rng.lognormal(12.0, .5, N), 2), "eir": rng.normal(.068, .008, N)})
    # true default process; the rate shock hits buy-to-let borrowers beyond what the inputs capture
    z = -4.35 + 3.2 * (d.ltv - .64) - 1.3 * (d.icr - 1.75) + .85 * d.arrears_12m + .7 * d.adverse + .15 * btl + .24 * shock * btl
    d["default_12m"] = (rng.random(N) < 1 / (1 + np.exp(-z))).astype(int)
    value = d.balance / d.ltv
    fall = np.where(d.region == "London", .37, .24) + rng.normal(0, .06, N)     # London sale discounts are deeper
    d["realised_lgd"] = np.clip(1 - value * (1 - fall) * (1 - SALE_COST) / d.balance, 0, 1)
    d["stage"] = np.where(d.arrears_12m >= 2, 2, 1)
    d["term_years"] = rng.integers(2, 8, N)
    return d


def reconcile(d, seed=SEED):
    """Compare the finance ledger with the model input file in SQL."""
    rng = np.random.default_rng(seed + 1)
    cur = d[d.quarter == 8]
    led = cur[["loan_id", "balance"]].copy()
    inp = led.copy()
    ids = rng.choice(led.index, 37, replace=False)
    inp = inp.drop(ids[:12])                                            # missing from the model input
    inp.loc[ids[12:32], "balance"] *= .9                                # stale balances
    inp = pd.concat([inp, inp.loc[ids[32:]]])                           # duplicates
    con = sqlite3.connect(":memory:")
    led.to_sql("ledger", con, index=False); inp.to_sql("model_input", con, index=False)
    res = pd.read_sql("""
        with m as (select loan_id, count(*) n, max(balance) balance from model_input group by loan_id)
        select case when m.loan_id is null then 'Missing from model input'
                    when m.n > 1 then 'Duplicate in model input'
                    when abs(l.balance - m.balance) > 1 then 'Balance differs' else 'Match' end as result,
               count(*) loans, sum(l.balance) ledger_balance, sum(coalesce(m.balance * m.n, 0)) - sum(l.balance) difference
        from ledger l left join m using (loan_id) group by 1 order by loans desc""", con)
    return res


def pd_monitoring(d):
    dev = d[d.quarter <= 3]
    model = LogisticRegression(C=100, max_iter=2000).fit(dev[FEATS], dev.default_12m)
    d = d.assign(pd_12m=model.predict_proba(d[FEATS])[:, 1])
    base = d[d.quarter <= 3].pd_12m.values
    rows = []
    for q, g in d.groupby("quarter"):
        n, k, p = len(g), g.default_12m.sum(), g.pd_12m.mean()
        rows.append({"quarter": q, "loans": n, "mean_pd_pct": 100 * p, "default_rate_pct": 100 * k / n,
                     "gini_pct": 100 * (2 * roc_auc_score(g.default_12m, g.pd_12m) - 1), "psi": psi(base, g.pd_12m.values),
                     "p_underprediction": float(stats.beta.cdf(p, k + .5, n - k + .5))})     # Jeffreys test
    m = pd.DataFrame(rows)
    m["status"] = np.where(m.p_underprediction < .01, "RED", np.where((m.p_underprediction < .05) | (m.psi > .1), "AMBER", "GREEN"))
    return d, m


def ecl_reference(d, pd_col="pd_12m", discount=None):
    """ECL as documented: 12-month for Stage 1, lifetime for Stage 2, collateral sold after 1 year, discounted at EIR."""
    disc = FORCED_SALE_DISCOUNT if discount is None else discount
    lgd = np.clip(1 - (1 - disc) * (1 - SALE_COST) / d.ltv, 0, 1)
    lgd = np.maximum(lgd, .05)                                                    # documented LGD floor
    years = np.where(d.stage == 2, d.term_years, 1)
    ecl, surv = np.zeros(len(d)), np.ones(len(d))
    for y in range(1, 8):
        live = years >= y
        ecl += live * surv * d[pd_col] * lgd * d.balance / (1 + d.eir) ** (y + 1)
        surv = surv * (1 - d[pd_col])
    return ecl


def ecl_production(d):
    """The 'production' version under test. It contains one defect: the LGD floor is skipped for Stage 2 loans."""
    lgd = np.clip(1 - (1 - FORCED_SALE_DISCOUNT) * (1 - SALE_COST) / d.ltv, 0, 1)
    lgd = np.where(d.stage == 1, np.maximum(lgd, .05), lgd)
    out = np.zeros(len(d)); surv = np.ones(len(d)); years = np.where(d.stage == 2, d.term_years, 1)
    for y in range(1, 8):
        out += (years >= y) * surv * d.pd_12m * lgd * d.balance / (1 + d.eir) ** (y + 1)
        surv = surv * (1 - d.pd_12m)
    return out


def main():
    raw = simulate()
    rec = reconcile(raw)
    d, mon = pd_monitoring(raw)
    late = d[d.quarter >= 6]
    seg = late.groupby("buy_to_let").agg(loans=("pd_12m", "size"), pd=("pd_12m", "mean"), dr=("default_12m", "mean"))
    dl = d[d.default_12m == 1].copy()
    dl["model_lgd"] = np.maximum(np.clip(1 - (1 - FORCED_SALE_DISCOUNT) * (1 - SALE_COST) / dl.ltv, 0, 1), .05)
    lgd = dl.groupby("region").agg(defaults=("balance", "size"), model=("model_lgd", "mean"), realised=("realised_lgd", "mean")) * [1, 100, 100]
    book = d[d.quarter == 8].copy()
    book["ecl_ref"], book["ecl_prod"] = ecl_reference(book), ecl_production(book)
    diff = (book.ecl_ref - book.ecl_prod).abs() > .01
    # recalibrate on quarters 5-7 (intercept and slope by product), then test on quarter 8, which was not used
    book["pd_recal"] = 0.0
    for p in (0, 1):
        tr = d[d.quarter.between(5, 7) & (d.buy_to_let == p)]
        lo = lambda x: np.log(x / (1 - x)).values.reshape(-1, 1)
        r = LogisticRegression(C=1e6).fit(lo(tr.pd_12m), tr.default_12m)
        ix = book.buy_to_let == p
        book.loc[ix, "pd_recal"] = r.predict_proba(lo(book.loc[ix, "pd_12m"]))[:, 1]
    book["ecl_recal"] = ecl_reference(book, "pd_recal")
    m8 = mon.iloc[-1]
    metrics = {
        "loans": len(d), "quarters": 8, "ledger_breaks": int(rec[rec.result != "Match"].loans.sum()),
        "ledger_match_pct": 100 * rec[rec.result == "Match"].loans.sum() / rec.loans.sum(),
        "gini_first3_pct": mon.gini_pct[:3].mean(), "gini_q8_pct": m8.gini_pct, "psi_q8": m8.psi,
        "mean_pd_q8_pct": m8.mean_pd_pct, "default_rate_q8_pct": m8.default_rate_pct,
        "first_red_quarter": int(mon[mon.status == "RED"].quarter.min()),
        "btl_pd_pct": 100 * seg.loc[1, "pd"], "btl_dr_pct": 100 * seg.loc[1, "dr"],
        "owner_pd_pct": 100 * seg.loc[0, "pd"], "owner_dr_pct": 100 * seg.loc[0, "dr"],
        "london_lgd_model_pct": lgd.loc["London", "model"], "london_lgd_realised_pct": lgd.loc["London", "realised"],
        "other_lgd_model_pct": np.average(lgd.drop("London").model, weights=lgd.drop("London").defaults),
        "other_lgd_realised_pct": np.average(lgd.drop("London").realised, weights=lgd.drop("London").defaults),
        "defect_loans": int(diff.sum()), "defect_all_stage2": bool((book[diff].stage == 2).all()),
        "defect_ecl_gbp": book.ecl_ref.sum() - book.ecl_prod.sum(), "book_gbp_m": book.balance.sum() / 1e6,
        "ecl_prod_gbp_k": book.ecl_prod.sum() / 1e3, "ecl_ref_gbp_k": book.ecl_ref.sum() / 1e3, "ecl_recal_gbp_k": book.ecl_recal.sum() / 1e3,
        "recal_mean_pd_q8_pct": 100 * book.pd_recal.mean()}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
        ax[0].plot(mon.quarter, mon.mean_pd_pct, marker="o", label="Predicted PD")
        ax[0].plot(mon.quarter, mon.default_rate_pct, marker="o", label="Observed default rate")
        ax[0].set(title="PD calibration by quarter (%)", xlabel="Snapshot quarter"); ax[0].legend(frameon=False)
        x = np.arange(len(lgd)); ax[1].bar(x - .2, lgd.model, .4, label="Model LGD"); ax[1].bar(x + .2, lgd.realised, .4, label="Realised LGD")
        ax[1].set_xticks(x, lgd.index); ax[1].set_title("LGD back-test by region (%)"); ax[1].legend(frameon=False)
        fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "IFRS 9 Model Monitoring", "PD, LGD and ECL monitoring for a secured property book", metrics, mon.round(4), [], chart)
    rec.round(2).to_csv(OUT / "reconciliation.csv", index=False); lgd.round(2).to_csv(OUT / "lgd_backtest.csv")
    return metrics, mon, rec, lgd


if __name__ == "__main__":
    for r in main():
        print(r)
