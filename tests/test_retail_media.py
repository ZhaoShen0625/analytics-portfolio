import importlib.util
from pathlib import Path

import pytest

_p = Path(__file__).resolve().parents[1] / "retail-media-campaign-uplift" / "analysis.py"
_s = importlib.util.spec_from_file_location("retail_media", _p)
a = importlib.util.module_from_spec(_s); _s.loader.exec_module(a)


@pytest.fixture(scope="module")
def res():
    m, e = a.main()
    return m


def test_naive_reads_overstate_uplift(res):
    assert res["naive_pre_post_pct"] > 2 * res["did_uplift_pct"]
    assert res["naive_vs_rest_pct"] > 50


def test_did_recovers_simulated_effect(res):
    # simulated effect is ~10% where screens play fully, less where they do not
    assert 6 < res["did_uplift_pct"] < 11
    assert res["did_ci_low"] > 0
    assert res["uplift_high_play_pct"] > res["uplift_low_play_pct"]


def test_placebo_close_to_zero(res):
    assert abs(res["placebo_pct"]) < 2


def test_data_gaps_found(res):
    assert res["duplicate_uploads"] == 60
    assert res["refit_store_zero_weeks"] == 3
