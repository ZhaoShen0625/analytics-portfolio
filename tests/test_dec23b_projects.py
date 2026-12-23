import importlib.util
from pathlib import Path

import numpy as np
import pytest

R = Path(__file__).resolve().parents[1]


def load(folder):
    s = importlib.util.spec_from_file_location(folder.replace("-", "_"), R / folder / "analysis.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def test_greeks_match_finite_differences():
    a = load("trading-risk-metrics-monitor"); h = 1e-4
    for k in ("call", "put"):
        f = lambda s, v: a.value(k, .97, .25, s, v); d, g, vega, _ = a.greeks(k, .97, .25, .2)
        assert d == pytest.approx((f(1 + h, .2) - f(1 - h, .2)) / (2 * h), abs=1e-4); assert g == pytest.approx((f(1 + h, .2) - 2 * f(1, .2) + f(1 - h, .2)) / h ** 2, rel=1e-2); assert vega == pytest.approx((f(1, .2 + h) - f(1, .2 - h)) / (2 * h), abs=1e-4)


def test_put_call_parity_and_pnl_explain_adds_up():
    a = load("trading-risk-metrics-monitor"); assert a.value("call", .95, .5, 1.02, .2) - a.value("put", .95, .5, 1.02, .2) == pytest.approx(1.02 - .95)
    m, d = a.main(write=False); parts = d[["delta_pnl", "gamma_pnl", "vega_pnl", "theta_pnl", "unexplained"]].sum(axis=1)
    assert np.allclose(parts, d.pnl); x = d.dropna(); assert np.allclose(x.position_effect + x.market_effect, x.var_change); assert all(m[k]["zone"] == "green" for k in ("Equity", "FX", "Commodities"))


def test_operations_like_for_like_removes_region_effect(tmp_path):
    a = load("operations-root-cause-automation"); a.OUT = tmp_path; tmp_path.mkdir(exist_ok=True); m, _ = a.main()
    assert m["West region"]["raw"] > 5 and abs(m["West region"]["adjusted"]) < 2.5 and m["precision_pct"] > 3 * m["base_rate_pct"]


def test_invoice_checks_find_every_duplicate_and_unmatched_payment():
    a = load("invoice-expense-tracker"); v, e, b = a.check(*a.simulate())
    assert v.duplicate.sum() == 9 and (b.matched != "Matched").sum() == 3 and (v.status == "Query: above purchase order").sum() == 14
