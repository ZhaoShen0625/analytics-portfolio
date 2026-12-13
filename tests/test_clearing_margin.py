"""Unit tests for the margin library and its HTTP API (clearing-margin-whatif)."""
import asyncio
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "clearing-margin-whatif"))
import margin_engine as me  # noqa: E402

rng = np.random.default_rng(0)
Z0, Z1 = rng.standard_normal((500, 4)), rng.standard_normal((500, 4))
S0, S1 = np.full(4, 0.01), np.array([0.02, 0.015, 0.03, 0.006])
POS0, POS1 = np.array([20e6, -12e6, 6e6, -8e6]), np.array([14e6, -8e6, 3e6, -8e6])


def test_margin_scales_with_position_size():
    scen = me.scenarios(Z0, S0)
    assert np.isclose(me.margin(2 * POS0, scen), 2 * me.margin(POS0, scen))


def test_components_add_up_to_margin():
    scen = me.scenarios(Z0, S1)
    assert np.isclose(me.component_margin(POS0, scen).sum(), me.margin(POS0, scen))


def test_change_attribution_is_exact():
    a = me.change_attribution(POS0, POS1, Z0, Z1, S0, S1)
    assert np.isclose(a["position"] + a["volatility"] + a["window"], a["total"])


def test_what_if_is_consistent():
    scen = me.scenarios(Z0, S0)
    w = me.what_if(POS0, np.array([0, 0, -3e6, 0]), scen)
    assert np.isclose(w["margin_after"] - w["margin_before"], w["incremental_margin"])


def test_ewma_vol_uses_prior_data_only():
    r = rng.standard_normal((100, 2)) * 0.01
    a = me.ewma_vol(r); r2 = r.copy(); r2[70] *= 50
    assert np.allclose(a[:71], me.ewma_vol(r2)[:71])          # a shock on day 70 cannot change vol up to day 70


def test_published_results():
    d = json.loads((ROOT / "clearing-margin-whatif" / "outputs" / "summary.json").read_text())
    att = d["covid_attribution_usd"]
    assert abs(att["position"] + att["volatility"] + att["window"] - att["total"]) <= 2
    assert d["models"]["im_fhs"]["max_20d_increase_pct"] > d["models"]["im_fhs_apc"]["max_20d_increase_pct"]
    assert d["metrics"]["netting_benefit_pct"] > 0.5


def _call(app, method, path, body=None):
    """Call an ASGI app directly (no HTTP client needed)."""
    msgs, sent = [], {"done": False}
    raw = json.dumps(body).encode() if body is not None else b""

    async def receive():
        if sent["done"]:
            return {"type": "http.disconnect"}
        sent["done"] = True
        return {"type": "http.request", "body": raw, "more_body": False}

    async def send(m):
        msgs.append(m)

    scope = {"type": "http", "method": method, "path": path, "headers": [(b"content-type", b"application/json")],
             "query_string": b"", "http_version": "1.1", "scheme": "http", "server": ("t", 80), "root_path": ""}
    asyncio.run(app(scope, receive, send))
    status = next(m["status"] for m in msgs if m["type"] == "http.response.start")
    data = b"".join(m.get("body", b"") for m in msgs if m["type"] == "http.response.body")
    return status, json.loads(data)


def test_api_what_if_and_validation():
    from api import app
    s, r = _call(app, "POST", "/what-if", {"positions": [20e6, -12e6, 6e6, -8e6], "trade": [0, 0, -3e6, 0]})
    assert s == 200 and r["incremental_margin"] < 0 and len(r["margin_by_instrument_after"]) == 4
    s, r = _call(app, "POST", "/what-if", {"positions": [1, 2], "trade": [0, 0, 0, 0]})
    assert s == 422 and "positions" in r["error"]
