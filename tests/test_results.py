"""Checks that the published results are reproduced. Run each project first."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "common"))
from portfolio_common import fred_returns, kupiec  # noqa: E402


def metrics(folder):
    return json.loads((ROOT / folder / "outputs" / "summary.json").read_text())["metrics"]


def test_no_impossible_returns():
    r, dq = fred_returns()
    assert dq["non_positive_prices_removed"] >= 1
    assert (r > -1).all().all()


def test_kupiec_matches_textbook_value():
    lr, p = kupiec(250, 10)
    assert abs(lr - 12.96) < 0.05 and p < 0.001


def test_market_risk_results():
    m = metrics("market-risk-engine")
    assert 1.2 < m["es_to_var"] < 2.5 and m["backtest_days"] == 1705


def test_var_validation_prefers_filtered_hs():
    assert metrics("var-model-validation")["best_model"] == "Filtered HS"


def test_credit_model_is_calibrated():
    m = metrics("credit-portfolio-stress-test")
    assert 0.7 < m["test_auc"] < 0.85
    assert abs(m["mean_pd"] - m["observed_default_rate"]) < 0.02
    assert m["severe_uplift_pct"] > m["mild_uplift_pct"] > 0


def test_customer_value_beats_churn_only():
    m = metrics("customer-value-prioritisation")
    assert m["top20pct_share_of_value_at_risk"] > 3 * m["churn_only_top20pct_share"]


def test_recurring_revenue_results():
    m = metrics("recurring-revenue-cohorts")
    assert m["customers"] == 4291 and abs(m["nrr_q1_to_q4"] - 1.288) < 0.005 and abs(m["q1_to_q4_logo_churn"] - 0.366) < 0.005


def test_factor_attribution_results():
    m = metrics("factor-attribution-diagnostics")
    assert m["days"] == 2953 and m["bp_rejections"] == 5 and abs(m["tech"]["t_alpha_nw"] - 2.75) < 0.02


def test_cre_model_results():
    m = metrics("cre-office-investment-model")
    assert abs(m["base"]["lev_irr"] - 0.0746) < 0.001 and abs(m["base"]["price"] - 42.31) < 0.01
