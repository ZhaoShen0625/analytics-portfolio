import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

R = Path(__file__).resolve().parents[1]


def load(folder):
    s = importlib.util.spec_from_file_location(folder.replace("-", "_"), R / folder / "analysis.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def prices():
    a = load("emerging-markets-currency-monitor"); dates = pd.date_range("2008-01-01", periods=30, freq="6MS"); g = np.random.default_rng(1); r = []
    for c in ["USA", *a.EM]:
        lp, fx = np.exp(np.cumsum(g.normal(.02, .03, 30))) * 5, np.exp(np.cumsum(g.normal(.02, .05, 30))) * (1 if c == "USA" else 10); r.append(pd.DataFrame({"date": dates, "iso_a3": c, "name": c, "local_price": lp, "dollar_ex": fx, "USD_adjusted": 0.}))
    return a, pd.concat(r, ignore_index=True)


def test_new_currency_units_do_not_change_results():
    a, d = prices(); p, n = a.panel(d); e = d.copy(); k = (e.iso_a3 == "TUR") & (e.date < "2012-01-01"); e.loc[k, ["local_price", "dollar_ex"]] *= 1e6; q, m = a.panel(e); assert (n, m) == (0, 1); assert np.allclose(p.next_fall, q.next_fall, equal_nan=True) and np.allclose(p.excess_inflation, q.excess_inflation, equal_nan=True)


def test_currency_forecast_uses_no_future_data():
    a, d = prices(); p, _ = a.panel(d); cut = pd.Timestamp("2016-01-01"); e = d.copy(); e.loc[e.date > cut, "dollar_ex"] *= 1.7; q, _ = a.panel(e); f = lambda t: (lambda o: o[o.date <= cut].forecast.to_numpy())(a.backtest(t, ["excess_inflation"])[0]); assert len(f(p)) > 50 and np.allclose(f(p), f(q))


def test_page_test_size():
    a = load("online-store-conversion"); assert a.sample_size(.10, .20) == pytest.approx(3841, abs=5); assert a.sample_size(.10, .10) > 3.5 * a.sample_size(.10, .20)


def test_distribution_bridge_adds_up():
    a = load("fund-distribution-review"); d = a.data(); b = a.bridge(d); t = b.iloc[0]; assert t.opening + t.sales + t.redemptions + t.market + t.currency == pytest.approx(t.closing); assert a.bridge(d, "country").sales.sum() == pytest.approx(t.sales); assert a.flags(a.bridge(d, "country")).gap.idxmin() == "UK"
