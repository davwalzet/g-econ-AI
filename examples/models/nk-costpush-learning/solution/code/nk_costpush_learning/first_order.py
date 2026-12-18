"""First-order perturbation of NK-CPL (technical report, sections 5.2-5.3).

Two steps:
1. Perceived model (agents' information): analytical Jacobians of equations.py, QZ via
   the vendored dsge_toolkit -> x_t = P x_{t-1} + Q e_t, e = (e1, e2, eps_b, eps_m).
   Agents' expectations are E_t x_{t+1} = P x_t.
2. True economy: append the true components s_t = (uP_t, uT_t) and drive the perceived
   system with the innovations the true shocks imply. Under learning,
       e1_t = a_t / sigma_a,   a_t = rho_P (uP_{t-1} - uP_hat_{t-1}) + sigma_P eps_P_t
                                     + sigma_T eps_T_t,
   under full information e1 = eps_P, e2 = eps_T. The result is the true state space
       X_t = PP X_{t-1} + QQ eps_t,  X = (x, uP, uT),  eps = (eps_P, eps_T, eps_b, eps_m).
"""

from __future__ import annotations

import time

import numpy as np

from . import dsge_toolkit as tk
from .calibration import resolve
from .equations import jacobians
from .solution import Solution
from .steady_state import VARIABLES, steady_state_levels

TRUE_SHOCKS = ["eps_P", "eps_T", "eps_b", "eps_m"]
STATE_NAMES = VARIABLES + ["uP", "uT"]


def true_state_space(fo: tk.FirstOrderSolution, p: dict):
    """(PP, QQ) of the true economy from the perceived solution (module docstring)."""
    n = fo.P.shape[0]
    iP = VARIABLES.index("uP_hat")
    PP = np.zeros((n + 2, n + 2))
    QQ = np.zeros((n + 2, 4))
    PP[:n, :n] = fo.P
    sP, sT, rho = p["sigma_P_frac"], p["sigma_T_frac"], p["rho_P"]
    if p["full_info"]:
        QQ[:n, :] = fo.Q                              # e = (eps_P, eps_T, eps_b, eps_m)
    else:
        q1 = fo.Q[:, 0] / p["sigma_a_frac"]           # response to one unit of a_t
        PP[:n, n] += rho * q1                         # + rho uP_{t-1}
        PP[:n, iP] -= rho * q1                        # - rho uP_hat_{t-1}
        QQ[:n, 0] = sP * q1
        QQ[:n, 1] = sT * q1
        QQ[:n, 2:] = fo.Q[:, 2:]
    PP[n, n] = rho                                    # (X1)
    QQ[n, 0] = sP
    QQ[n + 1, 1] = sT                                 # (X2)
    return PP, QQ


def solve(params: dict | None = None) -> Solution:
    t0 = time.perf_counter()
    p = resolve(params)
    ss = steady_state_levels(p)
    A, B, C, D = jacobians(p, ss)
    fo = tk.solve_first_order(A, B, C, D)
    PP, QQ = true_state_space(fo, p)
    warnings = list(fo.warnings)
    info = {
        "method": "first_order",
        "information": "full" if p["full_info"] else "learning",
        "settings": {"jacobians": "analytical (sympy)", "qz_criterium": 1.0 + 1e-6},
        "solve_seconds": time.perf_counter() - t0,
        "accuracy": {"stable_roots": f"{fo.n_stable} of {A.shape[0]}",
                     "matrix_quadratic_residual": fo.residual},
        "kalman_gain": p["k"],
        "warnings": warnings,
        "params": {k: p[k] for k in p},
    }
    return Solution(p, ss, fo, (A, B, C, D), PP, QQ, info)
