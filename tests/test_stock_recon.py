import importlib.util
from pathlib import Path

_p = Path(__file__).resolve().parents[1] / "merch-stock-reconciliation" / "analysis.py"
_s = importlib.util.spec_from_file_location("stock_recon", _p)
a = importlib.util.module_from_spec(_s); _s.loader.exec_module(a)
pm, erp, tpl, recv, rets, po, sales, mp = a.simulate()
rec, fail = a.reconcile(pm, erp, tpl, recv, rets)


def test_every_planted_cause_is_found():
    c = rec.cause.value_counts()
    assert c["Timing: receipt not booked"] == len(recv)
    assert c["Returns not processed"] == len(rets)
    assert c["EAN lookup failed at 3PL"] == len(fail) == 6


def test_explained_lines_fully_explained():
    ok = rec[rec.cause.isin(["Timing: receipt not booked", "Returns not processed"])]
    assert (ok.unexplained == 0).all()


def test_escalation_rule():
    esc = rec[rec.action.str.startswith("Escalate")]
    assert ((esc.unexplained.abs() >= a.ESCALATE_UNITS) | (esc.unexplained_value.abs() >= a.ESCALATE_VALUE)).all()


def test_mapping_checks():
    s = a.mapping_checks(mp, pm)[0]
    assert (s["unmapped"], s["legacy_mapped_twice"], s["new_codes_shared"]) == (5, 3, 2)
