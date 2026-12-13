"""Checks for business-energy-quote-builder."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
D = json.loads((ROOT / "business-energy-quote-builder" / "outputs" / "summary.json").read_text())


def test_checks_find_injected_faults():
    m = D["metrics"]
    assert m["check_recall"] == 1.0 and m["check_precision"] > 0.98
    assert m["max_rate_error_after_cleaning_pct"] < 0.5


def test_root_cause_and_pricing_story():
    m = D["metrics"]
    assert m["agent_b_share_of_bad_half_hours"] > 2 * m["agent_b_share_of_sites"]
    assert m["hh_rate_min"] < m["flat_unit_rate_p_kwh"] < m["hh_rate_max"]
    assert m["eac_off_by_20pct_sites"] >= 5


def test_quote_recovers_cost_stack_for_a_flat_load():
    import importlib.util
    spec = importlib.util.spec_from_file_location("energy_quotes", ROOT / "business-energy-quote-builder" / "analysis.py")
    a = importlib.util.module_from_spec(spec); spec.loader.exec_module(a)
    flat = pd.Series(np.full(len(a.IDX), 10.0), index=a.IDX)
    q = a.quote(flat)
    peak = a.PEAK.mean()
    whole = (peak * a.A["wholesale_peak_gbp_mwh"] + (1 - peak) * a.A["wholesale_offpeak_gbp_mwh"]) / 10
    assert abs(q["wholesale_p_kwh"] - whole * (1 + a.A["losses"]) * (1 + a.A["shape_risk_premium"])) < 1e-9
