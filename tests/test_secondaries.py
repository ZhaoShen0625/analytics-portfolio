"""Checks for lp-secondaries-pricing."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = json.loads((ROOT / "lp-secondaries-pricing" / "outputs" / "summary.json").read_text())
spec = importlib.util.spec_from_file_location("lp_sec", ROOT / "lp-secondaries-pricing" / "analysis.py")
A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)


def test_irr_matches_known_values():
    assert abs(A.irr([-100, 110]) - 0.10) < 1e-9
    assert abs(A.irr([-100, 0, 121]) - 0.10) < 1e-9


def test_takahashi_alexander_conserves_cash():
    f = A.FUNDS.iloc[4]; sc = A.SCENARIOS["Base"]
    p = A.project_fund(f, sc)
    assert p.nav.iloc[-1] < 1e-9                         # wound up by age 15
    assert abs(p.call.sum() - f.unfunded * (1 - (1 - A.RC) ** len(p[p.call > 0]))) < 1e-9


def test_pricing_story():
    m = D["metrics"]
    assert m["irr_base"] >= 0.15 > m["irr_downside"]
    assert m["irr_with_half_deferred"] > m["irr_base"]
    import pandas as pd
    pf = pd.read_csv(ROOT / "lp-secondaries-pricing" / "outputs" / "evidence.csv")
    assert pf.sort_values("unfunded_to_nav").price_for_15pct.is_monotonic_decreasing
