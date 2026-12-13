"""Minimal HTTP API for margin what-if checks (Starlette).

Run:  uvicorn api:app --app-dir clearing-margin-whatif
POST /what-if  {"positions": [20e6, -12e6, 6e6, -8e6], "trade": [0, 0, -3e6, 0]}
-> margin before/after, incremental and stand-alone margin, offset benefit, and margin by instrument.
Scenarios are built once at start-up from the latest 500 days of FRED data.
"""
import sys
from pathlib import Path

import numpy as np
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "common"))
sys.path.insert(0, str(HERE))
import margin_engine as me                  # noqa: E402
from portfolio_common import fred_returns   # noqa: E402

ASSETS = ["S&P 500", "Nasdaq Composite", "WTI Oil", "USD/GBP"]


def latest_scenarios(win: int = 500) -> np.ndarray:
    lr = fred_returns()[0][ASSETS].values
    sig = me.ewma_vol(lr)
    v_next = me.LAMBDA * sig[-1] ** 2 + (1 - me.LAMBDA) * lr[-1] ** 2
    z = lr / sig
    return me.scenarios(z[-win:], np.sqrt(v_next))


SCEN = latest_scenarios()


def parse(body, key):
    v = np.asarray(body.get(key, []), float)
    if v.shape != (len(ASSETS),):
        raise ValueError(f"'{key}' must be a list of {len(ASSETS)} USD notionals in this order: {ASSETS}")
    return v


async def what_if(request: Request):
    try:
        body = await request.json()
        pos, trade = parse(body, "positions"), parse(body, "trade")
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=422)
    res = {k: round(v) for k, v in me.what_if(pos, trade, SCEN).items()}
    comp = me.component_margin(pos + trade, SCEN)
    res["margin_by_instrument_after"] = {a: round(float(c)) for a, c in zip(ASSETS, comp)}
    return JSONResponse(res)


async def health(request: Request):
    return JSONResponse({"status": "ok", "instruments": ASSETS, "scenarios": int(SCEN.shape[0])})


app = Starlette(routes=[Route("/what-if", what_if, methods=["POST"]), Route("/health", health)])
