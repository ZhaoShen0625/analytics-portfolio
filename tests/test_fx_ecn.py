"""Checks for fx-ecn-execution-quality: the analysis recovers what the simulation built in."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = json.loads((ROOT / "fx-ecn-execution-quality" / "outputs" / "summary.json").read_text())


def test_one_sided_last_look_is_detected():
    a = D["last_look_asymmetry"]
    assert a["LP3 non-bank"]["reject_rate_market_moved_against_taker"] == 0
    assert a["LP3 non-bank"]["reject_rate_market_moved_for_taker"] > 0.5
    assert abs(a["LP2 bank"]["reject_rate_market_moved_for_taker"] - a["LP2 bank"]["reject_rate_market_moved_against_taker"]) < 0.05


def test_all_in_cost_reorders_lps():
    lp = {r["lp_routed"]: r for r in D["lp_scorecard"]}
    assert lp["LP3 non-bank"]["all_in_taker_cost"] > 1.5 * lp["LP5 bank (firm)"]["all_in_taker_cost"]


def test_toxic_segment_and_flag():
    seg = {r["segment"]: r for r in D["segment_markouts"]}
    assert seg["Latency-sensitive fund"]["lp_markout_1s"] < 0 < seg["Corporate hedger"]["lp_markout_1s"]
    assert D["metrics"]["toxic_flag_auc"] > 0.65
    assert D["metrics"]["top_decile_lp_markout_1s"] < 0 < D["metrics"]["other_lp_markout_1s"]
