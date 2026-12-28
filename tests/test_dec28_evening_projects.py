import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

R = Path(__file__).resolve().parents[1]


def load(folder, name="analysis"):
    s = importlib.util.spec_from_file_location(folder.replace("-", "_") + name, R / folder / f"{name}.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def test_universal_credit_examples():
    a = load("universal-credit-income-gap")
    assert a.award(False, False, 0, False, 0, False, 0) == pytest.approx(424.90)
    assert a.award(True, False, 3, False, 500, False, 0) == pytest.approx(666.97 + 3 * 303.94 + 500)
    assert a.award(False, False, 1, False, 600, False, 1427) == pytest.approx(424.90 + 303.94 + 600 - 550)
    assert a.take_home(1000) == pytest.approx(1000) and a.take_home(2000) == pytest.approx(2000 - .28 * (2000 - 12570 / 12))


def test_growth_model_uses_clean_data():
    a = load("pupil-progress-multilevel"); d = pd.DataFrame({"childid": [1, 1, 2, 2], "schoolid": [1, 1, 1, 2], "year": [0, 1, 0, 0], "math": [0., 1., 2., 3.]}); q = a.check(d); assert q["repeated_pupil_years"] == 1 and q["pupils_in_two_schools"] == 1


def test_contract_terms():
    a = load("contract-register-automation"); r = a.read("Effective date: O1/02/2025. Expiry date: 31/01/2027. Notice period: three months. Governing law: England and Wales. It does not renew automatically.")
    assert r["start"] == pd.Timestamp("2025-02-01") and r["end"] == pd.Timestamp("2027-01-31") and r["notice_days"] == 90 and r["law"] == "England and Wales" and r["auto_renew"] is False
    assert a.read("No terms here.")["end"] is None


def test_service_refuses_and_checks_citations():
    s = load("document-question-answering", "service"); i = s.Index([{"folder": "a", "title": "Tea", "section": "Results", "text": "Tea sales rose by 12% in May because of a promotion."}, {"folder": "b", "title": "Rail", "section": "Results", "text": "Late trains fell by a third after the timetable changed."}])
    assert s.answer("zebra quantum violin", i, .1)["sources"] == []; ok = s.answer("Why did tea sales rise?", i, .1); assert ok["sources"][0].startswith("a/")
    assert s.answer("Why did tea sales rise?", i, .1, lambda p: "A promotion [1].")["answer"] == "A promotion [1]."; assert "promotion" in s.answer("Why did tea sales rise?", i, .1, lambda p: "Made up [9].")["answer"]
