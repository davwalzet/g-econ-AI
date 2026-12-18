"""Closed-form steady state of NK-CPL (model.tex section 5.2; technical report 3.3)."""

from __future__ import annotations

from .calibration import resolve
from .dsge_toolkit import SteadyStateError

# Endogenous variables of the nonlinear model (N1)-(N16), all positive (coded in logs),
# then the exogenous block in levels (fractions): beliefs, observed cost-push, demand, policy.
ENDOGENOUS = ["C", "Y", "N", "w", "MC", "Lam", "Pi", "Piw", "R", "pstar", "wstar",
              "Kp", "Fp", "Kw", "Fw", "Dp"]
EXOGENOUS = ["uP_hat", "uT_hat", "u", "z", "m"]
VARIABLES = ENDOGENOUS + EXOGENOUS


def steady_state_levels(p: dict) -> dict:
    """Levels at resolved parameters p. N = 1 by the calibration of psi."""
    if not (0.0 <= p["h"] < 1.0):
        raise SteadyStateError(f"h = {p['h']}: need 0 <= h < 1 for C - h C > 0")
    lam = 1.0 / (1.0 - p["h"])            # (N1) with C = 1, Z = 1
    mc = 1.0 / p["Mp"]                    # (N3)-(N5) with Pi = 1, p* = 1
    w = mc                                # (N12) with Phi = 1
    # (N7)-(N9) with w* = 1: w = M_w psi N^phi (1-h) C; holds with N = 1 by psi's definition.
    gap = w - p["Mw"] * p["psi"] * (1.0 - p["h"])
    if abs(gap) > 1e-12:
        raise SteadyStateError(f"Wage condition fails in steady state by {gap:.3e}")
    ss = {"C": 1.0, "Y": 1.0, "N": 1.0, "w": w, "MC": mc, "Lam": lam, "Pi": 1.0, "Piw": 1.0,
          "R": 1.0 / p["beta"], "pstar": 1.0, "wstar": 1.0,
          "Kp": lam / (1.0 - p["beta"] * p["xi_p"]), "Fp": lam / (1.0 - p["beta"] * p["xi_p"]),
          "Kw": lam * w / (1.0 - p["beta"] * p["xi_w"]),
          "Fw": lam * w / (1.0 - p["beta"] * p["xi_w"]), "Dp": 1.0}
    ss.update({v: 0.0 for v in EXOGENOUS})
    return ss


def steady_state(params: dict | None = None) -> dict:
    """Solver contract: steady-state levels for parameter overrides `params`."""
    return steady_state_levels(resolve(params))
