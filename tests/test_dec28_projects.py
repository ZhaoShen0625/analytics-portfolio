import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

R = Path(__file__).resolve().parents[1]


def load(folder):
    s = importlib.util.spec_from_file_location(folder.replace("-", "_"), R / folder / "analysis.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def fake(n=1500, drift=0.):
    g = np.random.default_rng(1); return pd.DataFrame(g.normal(drift, .01, (n, 4)), index=pd.bdate_range("2010-01-01", periods=n), columns=list("ABCD"))


def test_signal_uses_no_future_data():
    a = load("trend-following-research"); r = fake(); x = a.backtest(r, a.positions(r, 63)); r2 = r.copy(); r2.iloc[-1] = .2; y = a.backtest(r2, a.positions(r2, 63))
    assert np.allclose(x.iloc[:-1], y.iloc[:-1])


def test_trend_wins_when_there_is_a_trend_and_costs_hurt():
    a = load("trend-following-research"); r = fake(drift=.001); w = a.positions(r, 126); assert a.sharpe(a.backtest(r, w)) > .8; assert a.backtest(r, w, 0).mean() > a.backtest(r, w).mean()


def test_more_trials_lower_confidence():
    a = load("trend-following-research"); x = fake()["A"] + .0004; assert a.deflated(x, [0, .5]) > a.deflated(x, [0, .5] * 10)


def test_no_benefit_means_no_gain():
    a = load("health-economic-model"); c = a.compare({**a.BASE, a.K[3]: 1.}); assert c["d_qaly"] == pytest.approx(0, abs=1e-12) and c["d_cost"] > 0


def test_threshold_price_gives_threshold():
    a = load("health-economic-model"); p = a.price_at(35_000); assert a.compare({**a.BASE, a.K[9]: p})["icer"] == pytest.approx(35_000)
