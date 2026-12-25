import importlib.util
from pathlib import Path

import numpy as np
import pytest

R = Path(__file__).resolve().parents[1]


def load(folder):
    s = importlib.util.spec_from_file_location(folder.replace("-", "_"), R / folder / "analysis.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def test_capital_formula_is_positive_and_rises_with_lgd():
    a = load("credit-model-independent-validation"); p = np.array([.005, .02, .1, .3]); assert (a.capital(p) > 0).all(); assert np.allclose(a.capital(p, .9), 2 * a.capital(p, .45)); assert 12.5 * a.capital(.01) == pytest.approx(.4577, abs=.001)   # Basel II Annex 5 example, other retail


def test_transfer_causes_match_simulation():
    a = load("portfolio-transfer-operations"); d = a.simulate(); con = a.sqlite3.connect(":memory:"); d.to_sql("transfers", con, index=False); assert (a.pd.read_sql(a.SQL, con).finding == d.cause).all()


def test_depreciation_never_exceeds_cost():
    a = load("month-end-close-workbook"); fa, *_ = a.simulate(); acc, mth = a.depreciation(fa); assert (acc <= fa.cost + 1e-9).all() and (mth >= 0).all() and (acc[fa.disposed == 1] == 0).all()


def test_schedule_matches_longest_path_and_slack():
    a = load("transformation-pmo-tracker"); es, ef, slack, end = a.schedule({k: v[0] for k, v in a.PLAN.items()}); assert end == 82 and min(slack.values()) == 0; late = {k: v[0] for k, v in a.PLAN.items()}; late["Build finance link"] += slack["Build finance link"]; assert a.schedule(late)[3] == end


def test_heat_pump_break_even_gives_zero_saving():
    a = load("heat-pump-policy-costing"); e, g = a.CAP["Jan-Mar 2027"]; b, h = a.running(e, g, scop=a.break_even(e, g)); assert b == pytest.approx(h); assert a.policy("Raise grant to £9,000")["extra"] > 0 > a.policy("Cut grant to £5,000")["extra"]
