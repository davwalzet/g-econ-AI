"""Equilibrium conditions (1)-(11) of model.tex, written once, symbolically.

Code variables are the logs of the positive variables and the level of m, in this order:
y = [log CR, log CH, log C, log Y, log N, log W, log MC, log Pi, log R, log A, m].
Residuals are f(y_lag, y, y_lead, eps), zero in equilibrium (dsge_toolkit's form), with
eps = (eps_a, eps_m) standard normal innovations. Analytical Jacobians come from sympy and
are compiled once per process (compiled()).
"""

from __future__ import annotations

import functools

import numpy as np
import sympy as sp

from .steady_state import VARIABLES

SHOCKS = ["eps_a", "eps_m"]
PARAM_NAMES = ["beta", "phi", "chi", "epsilon", "psi", "lam", "h", "phi_pi", "phi_y",
               "rho_a", "sigma_a", "rho_m", "sigma_m", "Ybar"]   # Ybar: steady-state output
EQUATION_LABELS = ["eq01_euler", "eq02_hand_to_mouth", "eq03_aggregate_consumption",
                   "eq04_union_wage", "eq05_production", "eq06_marginal_cost",
                   "eq07_phillips_curve", "eq08_goods_market", "eq09_taylor_rule",
                   "eq10_technology", "eq11_policy_shock"]


def residuals_symbolic():
    """The eleven residuals as sympy expressions, and their argument symbols."""
    lag = sp.symbols([f"{v}_lag" for v in VARIABLES])
    cur = sp.symbols([f"{v}_cur" for v in VARIABLES])
    lead = sp.symbols([f"{v}_lead" for v in VARIABLES])
    eps = sp.symbols(SHOCKS)
    par = sp.symbols(PARAM_NAMES)
    P = dict(zip(PARAM_NAMES, par))

    def levels(vec):
        return {v: (s if v == "m" else sp.exp(s)) for v, s in zip(VARIABLES, vec)}

    L, X, F = levels(lag), levels(cur), levels(lead)
    x, xl = dict(zip(VARIABLES, cur)), dict(zip(VARIABLES, lag))
    b, h, lam, ep = P["beta"], P["h"], P["lam"], P["epsilon"]
    eqs = [
        # (1) Euler equation of Ricardian households, as beta R Lambda_{t+1}/(Pi Lambda_t) - 1
        b * X["R"] * (X["CR"] - h * L["C"]) / ((F["CR"] - h * X["C"]) * F["Pi"]) - 1,
        # (2) hand-to-mouth households consume their labor income
        x["CH"] - x["W"] - x["N"],
        # (3) aggregate consumption
        X["C"] - (1 - lam) * X["CR"] - lam * X["CH"],
        # (4) union: real wage = average marginal rate of substitution
        x["W"] - sp.log(P["chi"]) - P["phi"] * x["N"] - sp.log(X["C"] - h * L["C"]),
        # (5) production
        x["Y"] - x["A"] - x["N"],
        # (6) real marginal cost
        x["MC"] - x["W"] + x["A"],
        # (7) Rotemberg Phillips curve
        (X["Pi"] - 1) * X["Pi"] - ep / P["psi"] * (X["MC"] - (ep - 1) / ep)
        - b * (F["Y"] / X["Y"]) * (F["Pi"] - 1) * F["Pi"],
        # (8) goods market clearing
        x["Y"] - x["C"],
        # (9) Taylor rule
        x["R"] + sp.log(b) - P["phi_pi"] * x["Pi"] - P["phi_y"] * (x["Y"] - sp.log(P["Ybar"]))
        - x["m"],
        # (10) technology
        x["A"] - P["rho_a"] * xl["A"] - P["sigma_a"] * eps[0],
        # (11) policy shock
        x["m"] - P["rho_m"] * xl["m"] - P["sigma_m"] * eps[1],
    ]
    return eqs, (list(lag), list(cur), list(lead), list(eps), list(par))


@functools.lru_cache(maxsize=1)
def compiled():
    """Residual vector and its Jacobians w.r.t. y_lag, y, y_lead, eps, as numpy functions."""
    eqs, args = residuals_symbolic()
    F = sp.Matrix(eqs)
    f = sp.lambdify(args, F, "numpy")
    jacs = tuple(sp.lambdify(args, F.jacobian(sp.Matrix(v)), "numpy") for v in args[:4])
    return f, jacs


def to_code(levels: dict) -> np.ndarray:
    """Code vector y from a dict of levels."""
    return np.array([levels[v] if v == "m" else np.log(levels[v]) for v in VARIABLES])


def param_vector(p: dict, ss: dict) -> list:
    return [ss["Y"] if k == "Ybar" else p[k] for k in PARAM_NAMES]


def residual_function(p: dict, ss: dict):
    """f(y_lag, y, y_lead, eps) at resolved parameters p and steady state ss."""
    f, _ = compiled()
    par = param_vector(p, ss)

    def fun(y_lag, y, y_lead, eps):
        return np.asarray(f(list(y_lag), list(y), list(y_lead), list(eps), par),
                          dtype=float).ravel()
    return fun


def jacobians(p: dict, ss: dict):
    """Analytical (A, B, C, D) = df/d(y_lag, y, y_lead, eps) at the steady state."""
    _, jacs = compiled()
    y = list(to_code(ss))
    args = (y, y, y, [0.0] * len(SHOCKS), param_vector(p, ss))
    return tuple(np.asarray(J(*args), dtype=float) for J in jacs)
