import importlib.util
from pathlib import Path
import pytest

_p = Path(__file__).resolve().parents[1] / "mid-market-ma-valuation" / "analysis.py"
_s = importlib.util.spec_from_file_location("ma_val", _p)
a = importlib.util.module_from_spec(_s); _s.loader.exec_module(a)


def test_qoe_and_bridge():
    assert a.ADJ_EBITDA == pytest.approx(21.3)
    assert a.NET_DEBT == pytest.approx(52.0)


def test_dcf_and_wacc():
    w, beta_l, _ = a.wacc()
    assert beta_l == pytest.approx(1.0625)
    ev, pv_tv = a.dcf_ev(w)
    assert 195 < ev < 210 and 0.6 < pv_tv / ev < 0.75
    assert a.dcf_ev(w - 0.01)[0] > ev > a.dcf_ev(w + 0.01)[0]


def test_lbo_solver_hits_target():
    m = a.max_multiple(0.20)
    assert a.lbo_irr(m) == pytest.approx(0.20, abs=1e-6)
    assert a.max_multiple(0.25) < m < a.max_multiple(0.18)


def test_synergies_raise_accretion():
    assert a.accretion(237.5) > a.accretion(237.5, 0) > 0
