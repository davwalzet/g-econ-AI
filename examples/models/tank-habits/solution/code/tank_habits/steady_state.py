"""Closed-form steady state of TANK-H (technical report, section 3.3)."""

from __future__ import annotations

from .calibration import resolve, steady_marginal_cost
from .dsge_toolkit import SteadyStateError

VARIABLES = ["CR", "CH", "C", "Y", "N", "W", "MC", "Pi", "R", "A", "m"]


def steady_state_levels(p: dict) -> dict:
    """Levels at resolved parameters p (see calibration.resolve)."""
    mc = steady_marginal_cost(p)                       # (7) at Pi = 1
    w = mc                                             # (6) with A = 1
    base = mc / (p["chi"] * (1.0 - p["h"]))            # (4) with C = Y = N: W = chi (1-h) N^(1+phi)
    if base <= 0:
        raise SteadyStateError(f"No steady state: chi (1 - h) = {p['chi'] * (1 - p['h'])} "
                               "must be positive")
    n = base ** (1.0 / (1.0 + p["phi"]))
    y = c = n                                          # (5), (8)
    ch = w * n                                         # (2)
    cr = (c - p["lam"] * ch) / (1.0 - p["lam"])        # (3)
    if cr - p["h"] * c <= 0:
        raise SteadyStateError("No steady state: habit-adjusted consumption C^R - h C <= 0")
    return {"CR": cr, "CH": ch, "C": c, "Y": y, "N": n, "W": w, "MC": mc,
            "Pi": 1.0, "R": 1.0 / p["beta"], "A": 1.0, "m": 0.0}


def steady_state(params: dict | None = None) -> dict:
    """Solver contract: steady-state levels for parameter overrides `params`."""
    return steady_state_levels(resolve(params))
