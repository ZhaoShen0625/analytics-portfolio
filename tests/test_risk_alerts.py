"""Checks for risk-alert-triage."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = json.loads((ROOT / "risk-alert-triage" / "outputs" / "summary.json").read_text())
spec = importlib.util.spec_from_file_location("risk_alerts", ROOT / "risk-alert-triage" / "analysis.py")
A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)


def test_haversine_known_distance():
    d = A.haversine(51.507, -0.128, 48.857, 2.352)          # London to Paris, about 344 km
    assert 335 < d < 350


def test_pair_scores_perfect_and_merged():
    assert A.pair_scores([1, 1, 2, 2], [7, 7, 9, 9]) == (1.0, 1.0)
    p, r = A.pair_scores([1, 1, 2, 2], [5, 5, 5, 5])
    assert r == 1.0 and p < 1.0


def test_triage_story():
    m = D["metrics"]
    assert m["pair_precision"] > 0.85 and m["pair_recall"] > 0.85
    assert m["serious_caught"] == 1.0 and m["triage_alerts"] < 0.3 * m["naive_alerts"]
