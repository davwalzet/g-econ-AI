"""First-order perturbation of TANK-H (technical report, section 5.2): analytical
Jacobians from equations.py, QZ solution from the vendored dsge_toolkit."""

from __future__ import annotations

import time

from . import dsge_toolkit as tk
from .calibration import resolve
from .equations import jacobians
from .solution import Solution
from .steady_state import steady_state_levels


def solve(params: dict | None = None) -> Solution:
    t0 = time.perf_counter()
    p = resolve(params)
    ss = steady_state_levels(p)
    A, B, C, D = jacobians(p, ss)
    fo = tk.solve_first_order(A, B, C, D)
    info = {
        "method": "first_order",
        "settings": {"jacobians": "analytical (sympy)", "qz_criterium": 1.0 + 1e-6},
        "solve_seconds": time.perf_counter() - t0,
        "accuracy": {"stable_roots": f"{fo.n_stable} of {A.shape[0]}",
                     "matrix_quadratic_residual": fo.residual},
        "warnings": list(fo.warnings),
        "chi_calibrated": p["chi_calibrated"],
        "params": {k: v for k, v in p.items() if k != "chi_calibrated"},
    }
    return Solution(p, ss, fo, (A, B, C, D), info)
