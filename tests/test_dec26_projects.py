import importlib.util
from pathlib import Path

import numpy as np
import pytest

R = Path(__file__).resolve().parents[1]


def load(folder):
    s = importlib.util.spec_from_file_location(folder.replace("-", "_"), R / folder / "analysis.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def test_forecast_methods_on_a_straight_line():
    a = load("energy-trade-outlook"); v = np.arange(10.); assert np.allclose(a.METHODS["5-year trend"](v, 3), [10, 11, 12]); assert np.allclose(a.METHODS["No change"](v, 2), 9); assert a.METHODS["Damped trend"](v, 3)[-1] < 12


def test_tax_differences_are_fully_explained(tmp_path):
    a = load("international-tax-data-pipeline"); a.OUT = tmp_path; m, e = a.main(); assert m["unexplained_gbp"] < 1e-3 and m["tests_failed"] == 0; assert e.explained.sum() == pytest.approx(e.difference.sum())


def test_screening_clean_and_price():
    a = load("software-acquisition-screening"); d, n = a.clean(a.simulate()); assert len(d) == a.N and d.retention.max() <= 1 and d.arr.max() < 60; c = d.iloc[0].copy(); c[["arr", "growth", "margin"]] = [5., .15, .2]; assert a.irr(12, c, 3.5) > a.irr(15, c, 3.5)


def test_ownership_adds_across_chains():
    a = load("asset-due-diligence-screening"); up = {"A": [("H1", .3), ("H2", .28)], "H1": [("P1", .55)], "H2": [("P1", .6)]}; u, single = a.ultimate("A", up); assert u["P1"] == pytest.approx(.333) and single["P1"] < .25


def test_every_planted_match_is_found(tmp_path):
    a = load("asset-due-diligence-screening"); a.OUT = tmp_path; m, _ = a.main(); assert m["found"] == m["planted"] and m["wrongly_flagged"] <= 1
