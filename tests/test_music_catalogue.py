import importlib.util
from pathlib import Path
import pytest

_p = Path(__file__).resolve().parents[1] / "music-catalogue-valuation" / "analysis.py"
_s = importlib.util.spec_from_file_location("music_cat", _p)
a = importlib.util.module_from_spec(_s); _s.loader.exec_module(a)


@pytest.fixture(scope="module")
def data():
    raw, _, _ = a.simulate()
    df, dq = a.clean(raw)
    return df, dq, a.fit_decay(df)


def test_cleaning_removes_duplicates_and_unmatched(data):
    df, dq, _ = data
    assert dq["duplicate_lines"] > 0 and dq["unmatched_lines"] > 0
    assert df.work.notna().all() and not df.duplicated().any()


def test_decay_slower_for_older_works(data):
    _, _, d = data
    assert d["0-2 yrs"] > d["3-5 yrs"] > d["6-10 yrs"] > d["11+ yrs"] > 0


def test_npv_and_irr_consistent(data):
    df, _, d = data
    flows, _, _ = a.project(df, d)
    v = a.npv(flows)
    assert a.irr(v, flows) == pytest.approx(a.DISCOUNT, abs=1e-6)
    assert a.npv(a.project(df, d, decay_mult=1.25)[0]) < v
