"""TANK-H solver: the solver contract of the dsge plugin (see handoff.md).

    import tank_habits as m
    sol = m.solve()                     # first-order perturbation
    sol.irf("eps_m", horizon=40)        # DataFrame in output units, 1 std. dev.
"""

from __future__ import annotations

from . import first_order
from .calibration import DEFAULTS, metadata_parameters, resolve
from .dsge_toolkit import (ConvergenceError, IndeterminacyError, NoStableSolutionError,
                           RankConditionError, SolverError, SteadyStateError)
from .equations import SHOCKS
from .solution import DESCRIPTIONS, OUTPUTS, UNITS, Solution
from .steady_state import steady_state

__all__ = ["default_params", "metadata", "steady_state", "available_methods", "solve",
           "calibrated_params", "Solution", "SolverError", "SteadyStateError",
           "IndeterminacyError", "NoStableSolutionError", "RankConditionError",
           "ConvergenceError"]

_METHODS = {"first_order": first_order.solve}


def default_params() -> dict:
    """Default parameters. chi = None means: calibrated so that steady-state hours are 1."""
    return dict(DEFAULTS)


def calibrated_params(params: dict | None = None) -> dict:
    """All parameters with chi computed (when not given) for these overrides."""
    p = resolve(params)
    p.pop("chi_calibrated")
    return p


def metadata() -> dict:
    p = resolve()
    return {
        "variables": {v: {"description": DESCRIPTIONS[v], "units": UNITS[v]} for v in OUTPUTS},
        "shocks": {"eps_a": {"description": "technology innovation", "std": p["sigma_a"]},
                   "eps_m": {"description": "monetary policy innovation (quarterly rate)",
                             "std": p["sigma_m"]}},
        "parameters": metadata_parameters(),
    }


def available_methods() -> list:
    return list(_METHODS)


def solve(params: dict | None = None, method: str | None = None) -> Solution:
    method = method or "first_order"
    if method not in _METHODS:
        raise ValueError(f"Unknown method '{method}'. Valid names: {list(_METHODS)}")
    return _METHODS[method](params)
