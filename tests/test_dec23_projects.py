import importlib.util
from pathlib import Path

import pytest

R = Path(__file__).resolve().parents[1]


def load(folder):
    s = importlib.util.spec_from_file_location(folder.replace("-", "_"), R / folder / "analysis.py")
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


def test_ifrs9_monitoring_finds_defect_and_recalibration_helps(tmp_path):
    a = load("ifrs9-model-monitoring"); a.OUT = tmp_path; m = a.main()[0]
    assert m["ledger_breaks"] == 37 and m["defect_all_stage2"] and m["defect_ecl_gbp"] > 0
    gap = lambda x: abs(x - m["default_rate_q8_pct"])
    assert gap(m["recal_mean_pd_q8_pct"]) < gap(m["mean_pd_q8_pct"])


def test_promotions_recover_simulated_uplift(tmp_path):
    a = load("promotion-effectiveness"); a.OUT = tmp_path; m = a.main()[0]
    for k, t in (("25pct_off", 75), ("half_price", 170), ("any_2_for", 45), ("shelf_label_only", 10)):
        assert m[f"{k}__gross_uplift_pct"] == pytest.approx(t, abs=6)
        assert m[f"{k}__net_uplift_pct"] < m[f"{k}__gross_uplift_pct"]
    assert m["alert_categories"] == [2] and m["first_alert_week"] >= m["competitor_week"]


def test_credit_composite_rating_rule():
    a = load("credit-relative-value-monitor"); import numpy as np, pandas as pd
    d = pd.DataFrame({"sp": [5, 5, np.nan], "moodys": [7, 8, 9], "fitch": [6, np.nan, np.nan]})
    assert list(a.composite(d)) == [6, 8, 9]


def test_freight_audit_has_no_false_holds(tmp_path):
    a = load("freight-quote-invoice-audit"); a.OUT = tmp_path; m = a.main()[0]
    assert m["duplicates"] == 14 and m["false_holds"] == 0 and m["errors_found"] / m["errors_in_data"] > .85


def test_resilience_gaps_only_show_in_exercise():
    _, g = load("operational-resilience-tracker").assess()
    assert (g.on_paper == "Gap").sum() == 0 and (g.in_test == "Gap").sum() == 4


def test_narrative_rule_beats_repeated_text_rule():
    a = load("narrative-monitoring"); d = a.simulate(); _, _, flag, simple = a.detect(d); y = d.coordinated == 1
    assert (flag & y).sum() / flag.sum() > (simple & y).sum() / simple.sum() + .2 and (flag & y).sum() / y.sum() > .9
