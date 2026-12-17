import importlib.util
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

_p = Path(__file__).resolve().parents[1] / "rail-bookings-metrics-layer" / "analysis.py"
_s = importlib.util.spec_from_file_location("rail_metrics", _p)
a = importlib.util.module_from_spec(_s); _s.loader.exec_module(a)


@pytest.fixture(scope="module")
def con():
    cust, raw, fx = a.simulate()
    c = sqlite3.connect(":memory:")
    cust.to_sql("raw_customers", c, index=False); raw.to_sql("raw_bookings", c, index=False); fx.to_sql("raw_fx_rates", c, index=False)
    a.build(c)
    return c


def test_models_build_in_dependency_order():
    order, _ = a.model_order()
    assert order.index("stg_bookings") < order.index("int_bookings_gbp") < order.index("fct_bookings") < order.index("dim_customers")


def test_all_data_tests_pass(con):
    t = a.run_tests(con)
    assert len(t) == 16 and (t.failing_rows == 0).all()


def test_staging_removes_duplicates_and_test_accounts(con):
    raw = con.execute("select count(distinct booking_id) from raw_bookings b join raw_customers c using (customer_id) "
                      "where record_type='booking' and c.email not like '%@test.%'").fetchone()[0]
    held = con.execute("select count(*) from stg_bookings_quarantine").fetchone()[0]
    assert 0 < held < 100
    assert con.execute("select count(*) from fct_bookings").fetchone()[0] == raw - held


def test_bridge_components_add_up(con):
    mm = pd.read_sql("select * from mart_market_month", con)
    b = a.gtv_bridge(mm, pd.read_sql("select * from stg_fx_rates", con))
    assert ((b.gtv_curr - b.gtv_prior) - b[["volume", "mix", "price", "fx"]].sum(axis=1)).abs().max() < 1e-6
    assert b.loc["UK", "fx"] == pytest.approx(0)


def test_strike_month_is_the_only_flag(con):
    mm = pd.read_sql("select * from mart_market_month", con)
    _, _, flags = a.anomalies(mm)
    assert list(flags.index) == [(a.STRIKE, "UK")]
