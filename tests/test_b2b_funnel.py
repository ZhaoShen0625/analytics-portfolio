"""Checks for b2b-partner-funnel-analytics."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
D = json.loads((ROOT / "b2b-partner-funnel-analytics" / "outputs" / "summary.json").read_text())


def test_hygiene_checks_find_injected_problems():
    m = D["metrics"]
    assert m["check_duplicate_records"] == 90 and m["raw_records"] - m["clean_records"] == 90
    assert m["check_partner_source_without_partner"] > 0 and m["check_won_without_arr"] > 0


def test_scorecard_is_consistent():
    sc = pd.read_csv(ROOT / "b2b-partner-funnel-analytics" / "outputs" / "evidence.csv")
    assert abs(sc.arr_share.sum() - 1) < 1e-2
    assert (sc.won <= sc.opps).all() and (sc.opps <= sc.leads).all()
    assert list(sc.arr_rank) == sorted(sc.arr_rank)


def test_story_holds():
    m = D["metrics"]
    assert m["partner_share_of_arr"] > 2 * m["partner_share_of_leads"]
    assert m["forecast_mape_hist"] < m["forecast_mape_rep"] and m["forecast_bias_rep"] > 0
    assert m["dormant_partners"] >= 6
