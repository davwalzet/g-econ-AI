"""Accuracy and verification measures of the first-order solution (technical report §8)."""

from __future__ import annotations

import numpy as np

from . import dsge_toolkit as tk
from .calibration import resolve
from .equations import SHOCKS, jacobians, residual_function, to_code
from .steady_state import steady_state_levels


def steady_state_residual(params=None) -> float:
    p = resolve(params)
    ss = steady_state_levels(p)
    y = to_code(ss)
    return float(np.abs(residual_function(p, ss)(y, y, y, np.zeros(len(SHOCKS)))).max())


def jacobian_check(params=None) -> float:
    """Largest difference between the analytical and finite-difference Jacobians."""
    p = resolve(params)
    ss = steady_state_levels(p)
    exact = jacobians(p, ss)
    fd = tk.jacobians_fd(residual_function(p, ss), to_code(ss), len(SHOCKS))
    return float(max(np.abs(a - b).max() for a, b in zip(exact, fd)))


def qz_vs_sequence_space(sol, T: int = 300) -> float:
    """Largest difference between the QZ and sequence-space impulse responses (code units)."""
    A, B, C, D = sol.matrices
    worst = 0.0
    for k in range(len(SHOCKS)):
        eps = np.zeros((T, len(SHOCKS)))
        eps[0, k] = 1.0
        xs = tk.irf_sequence_space(A, B, C, D, eps)
        xq = tk.irf(sol.fo, k, T, 1.0)
        worst = max(worst, float(np.abs(xs[:T // 2] - xq[:T // 2]).max()))
    return worst


def summary(sol) -> dict:
    return {
        "steady_state_residual": steady_state_residual(sol.info["params"]),
        "jacobian_analytical_vs_fd": jacobian_check(sol.info["params"]),
        "qz_vs_sequence_space": qz_vs_sequence_space(sol),
        "stable_roots": sol.info["accuracy"]["stable_roots"],
        "matrix_quadratic_residual": sol.fo.residual,
        "largest_stable_root": float(np.abs(sol.fo.eigenvalues[:sol.fo.P.shape[0]]).max()),
    }
