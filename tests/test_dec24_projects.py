import importlib.util
from pathlib import Path

import numpy as np
import pytest

R = Path(__file__).resolve().parents[1]


def load(folder):
    s = importlib.util.spec_from_file_location(folder.replace("-", "_"), R / folder / "analysis.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def test_gini_is_zero_for_a_constant_score_order_and_positive_for_a_good_one():
    a = load("motor-insurance-pricing-glm"); x = np.arange(1, 1001.); assert a.gini(np.ones(1000), x, np.ones(1000)) == pytest.approx(0, abs=1e-9); assert a.gini(x, x, np.ones(1000)) > .3


def test_renewables_price_gives_target_return_and_value_rises_with_power_price():
    a = load("renewables-infrastructure-valuation"); p = a.brentq(lambda z: a.equity_irr(z) - .10, 520, 1500); assert a.equity_irr(p) == pytest.approx(.10, abs=1e-6)
    f = lambda k: sum(sum(a.ev(n, {**a.A, "power": a.A["power"] * k})) for n in a.ASSETS); assert f(1.1) > f(1) > f(.9)


def test_payments_bridge_adds_up_and_reconciliation_finds_every_cause():
    a = load("payments-management-accounts"); d, o, p = a.simulate(); m = a.MONTHS[-11:]; q = d[d.month.isin(m)]; assert a.bridge(d, m).sum() == pytest.approx(q.rev.sum() - q.b_rev.sum()); x = a.reconcile(p); assert (x.found == x.cause).all()


def test_care_quality_rules_match_planted_errors_and_fair_measure_is_lower():
    a = load("continuing-care-performance"); d = a.simulate(); assert (a.quality(d) == d.issue.values).all(); s = a.performance(d[d.issue == ""]); assert s.fair <= s.completed_only


def test_procurement_names_and_no_double_counting():
    a = load("procurement-spend-analysis"); s = a.clean(["ALDER GROUP", "Alder Group Ltd", "Alder  Group.", "alder group"] * 3); assert s.nunique() == 1; t = a.tender(); assert t.unit_cost.idxmin() != t.total.idxmin()


def test_regeneration_net_is_below_gross_and_more_displacement_means_fewer_jobs():
    a = load("regeneration-economic-impact"); b = a.model(); assert b["net_local"] < b["net_total"] < b["gross"]; assert a.model({"displacement": 1.2})["net_total"] < b["net_total"]


def test_project_accounts_errors_found_and_loss_fully_recognised():
    a = load("project-accounting-eac"); d = a.simulate(); assert (a.reconcile(d) == d.cause.values).all(); x = a.accounts(d.groupby("project").project_system.sum()); r = x[x.eac > x.value].iloc[0]; assert r.profit == pytest.approx(r.value - r.eac, abs=1e-6)
