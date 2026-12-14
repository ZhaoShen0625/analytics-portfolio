"""Checks for leveraged-credit-research."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = json.loads((ROOT / "leveraged-credit-research" / "outputs" / "summary.json").read_text())
spec = importlib.util.spec_from_file_location("lev_credit", ROOT / "leveraged-credit-research" / "analysis.py")
A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)


def test_recovery_waterfall_respects_seniority():
    r = A.recovery(100.0)
    assert 0 <= r["notes_recovery"] <= r["tlb_recovery"] <= 1
    big = A.recovery(1000.0)
    assert big["tlb_recovery"] == 1.0 and big["notes_recovery"] == 1.0


def test_projection_cash_and_debt_identities():
    b = A.project("Base")
    assert (b.net_leverage * b.ebitda + b.cash - b.gross_debt).abs().max() < 1e-9
    assert (b.liquidity - (b.cash + A.CAP["rcf_size"] - b.rcf_drawn)).abs().max() < 1e-9
    assert b.net_leverage.is_monotonic_decreasing


def test_story_holds():
    m = D["metrics"]
    assert m["down_peak_net_leverage"] > m["net_leverage_2025"] > m["base_net_leverage_2028"]
    assert m["tlb_cheap_bp"] > 0 and m["el_notes_bp"] - m["el_tlb_bp"] > m["notes_pickup_bp"]


def test_notes_ytm_round_trip():
    y = A.notes_ytm(100.0, 0.0775, 6)
    assert abs(y - 0.0775) < 1e-6
