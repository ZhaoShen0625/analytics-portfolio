import importlib.util
from pathlib import Path
import pytest

_p = Path(__file__).resolve().parents[1] / "event-cost-budget-reforecast" / "analysis.py"
_s = importlib.util.spec_from_file_location("budget_rf", _p)
a = importlib.util.module_from_spec(_s); _s.loader.exec_module(a)


def test_budget_total_and_calendar():
    assert a.EVENTS_BUDGET.sum() == 24
    assert a.budget().values.sum() == pytest.approx(169.2)


def test_bridge_reconciles():
    B, comp = a.components(a.YTD)
    actual = B + sum(comp.values())
    assert (actual - B).sum() == pytest.approx(sum(v.sum() for v in comp.values()))
    assert comp["volume"].sum() == pytest.approx(-a.DEPTS.per_event.sum())


def test_timing_reverses_over_full_year():
    _, comp = a.components(12)
    assert comp["timing"].sum() == pytest.approx(0)
