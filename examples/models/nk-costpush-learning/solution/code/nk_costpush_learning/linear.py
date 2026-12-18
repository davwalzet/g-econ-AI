"""Hand-derived log-linear system (L1)-(L9) of model.tex 5.3, coded directly as matrices.

Independent of equations.py: used only to verify the sympy linearization of the
nonlinear conditions (tests and accuracy.py). Variables (fractions, deviations):
"""

from __future__ import annotations

import numpy as np

from .equations import PERCEIVED_SHOCKS, loadings

LINEAR_VARIABLES = ["c", "y", "n", "w", "mc", "lam", "pi", "piw", "r",
                    "uP_hat", "uT_hat", "u", "z", "m"]
# Matching code variables of the nonlinear model (log deviations; levels for the shocks).
MATCH = {"c": "C", "y": "Y", "n": "N", "w": "w", "mc": "MC", "lam": "Lam", "pi": "Pi",
         "piw": "Piw", "r": "R", "uP_hat": "uP_hat", "uT_hat": "uT_hat", "u": "u",
         "z": "z", "m": "m"}


def linear_matrices(p: dict):
    """(A, B, C, D) of A x_{t-1} + B x_t + C E_t x_{t+1} + D eps_t = 0 for (L1)-(L9),
    the exogenous block and the beliefs. Needs xi_w > 0 (finite kappa_w)."""
    V = {v: i for i, v in enumerate(LINEAR_VARIABLES)}
    n = len(V)
    A, B, C = (np.zeros((n, n)) for _ in range(3))
    D = np.zeros((n, len(PERCEIVED_SHOCKS)))
    b, h, kp, kw = p["beta"], p["h"], p["kappa_p"], p["kappa_w"]
    ip, iw = p["iota_p"], p["iota_w"]
    row = iter(range(n))

    # (L1) lam = z - (c - h c_{-1})/(1-h)
    i = next(row); B[i, V["lam"]] = 1; B[i, V["z"]] = -1
    B[i, V["c"]] += 1 / (1 - h); A[i, V["c"]] = -h / (1 - h)
    # (L2) lam = E lam' + r - E pi'
    i = next(row); B[i, V["lam"]] = 1; C[i, V["lam"]] = -1; B[i, V["r"]] = -1; C[i, V["pi"]] = 1
    # (L3) pi - ip pi_{-1} = b E(pi' - ip pi) + kp mc
    i = next(row); B[i, V["pi"]] = 1 + b * ip; A[i, V["pi"]] = -ip; C[i, V["pi"]] = -b
    B[i, V["mc"]] = -kp
    # (L4) mc = w + u/kp
    i = next(row); B[i, V["mc"]] = 1; B[i, V["w"]] = -1; B[i, V["u"]] = -1 / kp
    # (L5) piw - iw pi_{-1} = b E(piw' - iw pi) - kw (w - phi n - (c - h c_{-1})/(1-h))
    i = next(row); B[i, V["piw"]] = 1; A[i, V["pi"]] = -iw; C[i, V["piw"]] = -b
    B[i, V["pi"]] = b * iw
    B[i, V["w"]] = kw; B[i, V["n"]] = -kw * p["phi"]
    B[i, V["c"]] = -kw / (1 - h); A[i, V["c"]] = kw * h / (1 - h)
    # (L6) piw = w - w_{-1} + pi
    i = next(row); B[i, V["piw"]] = 1; B[i, V["w"]] = -1; A[i, V["w"]] = 1; B[i, V["pi"]] = -1
    # (L7) y = n
    i = next(row); B[i, V["y"]] = 1; B[i, V["n"]] = -1
    # (L8) y = c
    i = next(row); B[i, V["y"]] = 1; B[i, V["c"]] = -1
    # (L9) r = rho_R r_{-1} + (1-rho_R)(phi_pi pi + phi_y y) + m
    i = next(row); B[i, V["r"]] = 1; A[i, V["r"]] = -p["rho_R"]
    B[i, V["pi"]] = -(1 - p["rho_R"]) * p["phi_pi"]; B[i, V["y"]] = -(1 - p["rho_R"]) * p["phi_y"]
    B[i, V["m"]] = -1
    # Beliefs (K1), (K2) / components (X1), (X2), via the same loadings as equations.py
    L11, L12, L21, L22 = loadings(p)
    i = next(row); B[i, V["uP_hat"]] = 1; A[i, V["uP_hat"]] = -p["rho_P"]
    D[i, 0], D[i, 1] = -L11, -L12
    i = next(row); B[i, V["uT_hat"]] = 1; D[i, 0], D[i, 1] = -L21, -L22
    # (X5) u = uP_hat + uT_hat
    i = next(row); B[i, V["u"]] = 1; B[i, V["uP_hat"]] = -1; B[i, V["uT_hat"]] = -1
    # (X3), (X4)
    i = next(row); B[i, V["z"]] = 1; A[i, V["z"]] = -p["rho_b"]; D[i, 2] = -p["sigma_b_frac"]
    i = next(row); B[i, V["m"]] = 1; A[i, V["m"]] = -p["rho_m"]; D[i, 3] = -p["sigma_m_frac"]
    return A, B, C, D
