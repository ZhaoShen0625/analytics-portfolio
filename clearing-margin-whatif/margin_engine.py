"""Small initial-margin library: filtered historical simulation (FHS) margin for a futures book,
with what-if, component attribution and day-over-day change attribution.

All functions are pure and take plain numpy arrays / dicts so they can be reused from a notebook,
the backtest in analysis.py, or the HTTP API in api.py.
"""
from __future__ import annotations

import numpy as np

CONF = 0.99          # margin confidence level (EMIR minimum for exchange-traded futures)
MPOR = 2             # margin period of risk in days (scaled with sqrt-time)
LAMBDA = 0.94        # EWMA decay for volatility filtering


def ewma_vol(returns: np.ndarray, lam: float = LAMBDA, seed_days: int = 60) -> np.ndarray:
    """Per-asset EWMA volatility known at the START of each day (uses data up to the prior day only)."""
    r = np.asarray(returns, float)
    v = r[:seed_days].var(axis=0)
    out = np.empty_like(r)
    for t in range(len(r)):
        out[t] = np.sqrt(v)
        v = lam * v + (1 - lam) * r[t] ** 2
    return out


def scenarios(z_window: np.ndarray, sigma_now: np.ndarray, mpor: int = MPOR) -> np.ndarray:
    """Rescale standardised historical shocks (rows = days) to today's volatility over the MPOR."""
    return np.expm1(z_window * sigma_now * np.sqrt(mpor))


def margin(positions: np.ndarray, scen: np.ndarray, conf: float = CONF) -> float:
    """Initial margin = loss quantile of the position P&L across scenarios (positions in USD notional)."""
    pnl = scen @ np.asarray(positions, float)
    return float(-np.quantile(pnl, 1 - conf))


def component_margin(positions: np.ndarray, scen: np.ndarray, conf: float = CONF, k: int = 5) -> np.ndarray:
    """Euler-style allocation: average each position's P&L in the k scenarios closest to the margin quantile.
    Components add up (approximately) to the total margin, so a change in margin can be explained by position."""
    pos = np.asarray(positions, float)
    pnl = scen @ pos
    q = np.quantile(pnl, 1 - conf)
    idx = np.argsort(np.abs(pnl - q))[:k]
    comp = -(scen[idx] * pos).mean(axis=0)
    return comp * (-q) / comp.sum()          # rescale so components sum exactly to the margin


def what_if(positions: np.ndarray, trade: np.ndarray, scen: np.ndarray, conf: float = CONF) -> dict:
    """Margin before/after a proposed trade, its incremental margin and its stand-alone margin."""
    before = margin(positions, scen, conf)
    after = margin(np.asarray(positions) + np.asarray(trade), scen, conf)
    alone = margin(trade, scen, conf)
    return {"margin_before": before, "margin_after": after, "incremental_margin": after - before,
            "standalone_margin": alone, "offset_benefit": alone - (after - before)}


def change_attribution(pos0, pos1, z0, z1, sig0, sig1, conf: float = CONF) -> dict:
    """Split a day-over-day margin change into position, volatility and scenario-window effects
    (applied in that order, so the three effects add up exactly to the total change)."""
    m00 = margin(pos0, scenarios(z0, sig0), conf)
    m_pos = margin(pos1, scenarios(z0, sig0), conf)
    m_vol = margin(pos1, scenarios(z0, sig1), conf)
    m11 = margin(pos1, scenarios(z1, sig1), conf)
    return {"position": m_pos - m00, "volatility": m_vol - m_pos, "window": m11 - m_vol, "total": m11 - m00}
