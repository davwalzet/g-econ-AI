"""NK-CPL solver: the solver contract of the dsge plugin (see handoff.md).

    import nk_costpush_learning as m
    sol = m.solve()                        # first order, learning (default)
    sol.irf("eps_P", horizon=40)           # DataFrame in output units, 1 std. dev.
    m.solve({"full_info": 1}).irf("eps_P") # full-information benchmark
"""

from __future__ import annotations

from . import first_order
from .calibration import DEFAULTS, DERIVED, metadata_parameters, resolve
from .dsge_toolkit import (ConvergenceError, IndeterminacyError, NoStableSolutionError,
                           RankConditionError, SolverError, SteadyStateError)
from .solution import (DESCRIPTIONS, OUTPUTS, SHOCK_DESCRIPTIONS, SHOCK_STD, TRUE_SHOCKS,
                       UNITS, Solution)
from .steady_state import steady_state

__all__ = ["default_params", "metadata", "steady_state", "available_methods", "solve",
           "derived_params", "Solution", "SolverError", "SteadyStateError",
           "IndeterminacyError", "NoStableSolutionError", "RankConditionError",
           "ConvergenceError"]

_METHODS = {"first_order": first_order.solve}


def default_params() -> dict:
    """Default parameters (model.tex units: sigmas in percent / pp of quarterly rates)."""
    return dict(DEFAULTS)


def derived_params(params: dict | None = None) -> dict:
    """Derived parameters at these overrides: psi, kappa_p, kappa_w, the Kalman gain k,
    x (prior variance of u^P / sigma_T^2), sigma_a (forecast-error std, percent)."""
    p = resolve(params)
    out = {k: p[k] for k in ("Mp", "Mw", "psi", "kappa_p", "kappa_w", "k", "x")}
    out["sigma_a"] = 100.0 * p["sigma_a_frac"]
    return out


def metadata() -> dict:
    p = resolve()
    return {
        "variables": {v: {"description": DESCRIPTIONS[v], "units": UNITS[v]} for v in OUTPUTS},
        "shocks": {s: {"description": SHOCK_DESCRIPTIONS[s], "std": p[SHOCK_STD[s]],
                       "std_units": "percent / pp of quarterly rate (model.tex)"}
                   for s in TRUE_SHOCKS},
        "parameters": metadata_parameters(),
    }


def available_methods() -> list:
    return list(_METHODS)


def solve(params: dict | None = None, method: str | None = None) -> Solution:
    method = method or "first_order"
    if method not in _METHODS:
        raise ValueError(f"Unknown method '{method}'. Valid names: {list(_METHODS)}")
    return _METHODS[method](params)
