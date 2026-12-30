import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

R = Path(__file__).resolve().parents[1]


def load(folder):
    s = importlib.util.spec_from_file_location(folder.replace("-", "_"), R / folder / "analysis.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


@pytest.mark.parametrize("e", [{"type": "split", "ticker": "A", "ratio": 4}, {"type": "special dividend", "ticker": "A", "cash": 3.}, {"type": "rights issue", "ticker": "A", "ratio": .5, "price": 60.}, {"type": "spin-off", "ticker": "A", "value": 20., "new": "N"}, {"type": "cash takeover", "ticker": "A"}])
def test_corporate_actions_leave_level_unchanged(e):
    a = load("index-rebalance-engine"); p, n = pd.Series({"A": 100., "B": 50.}), pd.Series({"A": 10., "B": 30.}); d = (p * n).sum() / 1000; p2, n2, d2 = a.divisor_step(p, n, d, e); assert (p2 * n2).sum() / d2 == pytest.approx(1000)
    if e["type"] == "split": assert d2 == pytest.approx(d)
    if e["type"] == "rights issue": assert p2["A"] == pytest.approx((100 + .5 * 60) / 1.5)


def test_index_uses_no_future_prices():
    a = load("index-rebalance-engine"); a.SIZE, a.KEEP = 5, 7; g = np.random.default_rng(0); i = pd.bdate_range("2014-01-01", periods=420); px = pd.DataFrame(50 * np.exp(np.cumsum(g.normal(0, .01, (420, 12)), 0)), i, list("ABCDEFGHIJKL")); val = px * g.uniform(1, 9, 12)
    x = a.run(px, val, True)[0]; px2 = px.copy(); px2.iloc[-1] *= 3; y = a.run(px2, val, True)[0]; assert np.allclose(x.iloc[:-1], y.iloc[:-1])


def test_survey_statistics():
    a = load("public-spending-survey"); lo, hi = a.wilson(50, 100); assert lo == pytest.approx(.4038, abs=1e-3) and hi == pytest.approx(.5962, abs=1e-3); assert a.bh([.001, .04, .03, .5]).tolist() == [True, False, False, False]


def test_cash_variance_and_bank():
    a = load("parcel-network-treasury"); d, inv, c = a.history(); t, b, act, _ = a.variance(d); assert t.to_numpy().sum() == pytest.approx(act - b); led, bk, truth, new = a.bank(c); m = a.reconcile(led, bk); assert (m.result.reindex(truth.index) == truth).all() and set(m.index[m.result == "Not in cash book"]) == new
    x, _ = a.forecast(d, inv, c, 40); c2 = c.copy(); c2.loc[c2.week > 40, a.ITEMS] = 0; y, _ = a.forecast(d[d.week <= 40], inv[inv.index <= 40], c2, 40); assert np.allclose(x.net, y.net)
