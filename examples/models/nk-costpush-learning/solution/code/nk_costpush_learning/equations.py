"""Equilibrium conditions of NK-CPL, written once, symbolically (model.tex section 5.2).

The code solves the model *as the agents see it* (the perceived model, model.tex 5.1):
the exogenous cost-push states are the beliefs (uP_hat, uT_hat), driven by innovations
(e1, e2) through a loadings matrix L:

    uP_hat_t = rho_P uP_hat_{t-1} + L11 e1_t + L12 e2_t
    uT_hat_t =                      L21 e1_t + L22 e2_t
    u_t      = uP_hat_t + uT_hat_t                                  (X5), (K2)

Learning:          L = [[k sigma_a, 0], [(1-k) sigma_a, 0]], e1 = a_t / sigma_a  (K1)
Full information:  L = [[sigma_P, 0], [0, sigma_T]], e1 = eps_P, e2 = eps_T     (X1), (X2)

Under full information the beliefs equal the true components. Under learning the true
components enter only through a_t; first_order.py appends them and the filter.

Code variables: logs of the 16 positive endogenous variables, then uP_hat, uT_hat, u,
z = log Z and m in levels (fractions). Residuals f(y_lag, y, y_lead, eps), zero in
equilibrium, with eps = (e1, e2, eps_b, eps_m) standard normal.
"""

from __future__ import annotations

import functools

import numpy as np
import sympy as sp

from .steady_state import ENDOGENOUS, VARIABLES

PERCEIVED_SHOCKS = ["e1", "e2", "eps_b", "eps_m"]
PARAM_NAMES = ["beta", "h", "phi", "eps_p", "eps_w", "xi_p", "xi_w", "iota_p", "iota_w",
               "rho_R", "phi_pi", "phi_y", "rho_P", "rho_b", "rho_m", "sigma_b_frac",
               "sigma_m_frac", "psi", "kappa_p", "Mp", "Mw", "L11", "L12", "L21", "L22",
               "Rbar", "Ybar"]

# (label, DAG block) for each residual, in order; labels carry model.tex's numbers.
EQUATIONS = [
    ("N01_marginal_utility", "households"), ("N02_euler", "euler"),
    ("N03_price_K", "pricing"), ("N04_price_F", "pricing"), ("N05_reset_price", "pricing"),
    ("N06_price_index", "pricing"), ("N07_wage_K", "wage_setting"),
    ("N08_wage_F", "wage_setting"), ("N09_reset_wage", "wage_setting"),
    ("N10_wage_index", "wage_setting"), ("N11_wage_inflation", "wage_inflation"),
    ("N12_marginal_cost", "marginal_cost"), ("N13_production", "production"),
    ("N14_price_dispersion", "production"), ("N15_goods_market", "goods_market"),
    ("N16_taylor_rule", "policy"), ("K1_belief_persistent", "learning"),
    ("K2_belief_transitory", "learning"), ("X5_observed_cost_push", "learning"),
    ("X3_demand_shock", "exogenous"), ("X4_monetary_shock", "exogenous"),
]
EQUATION_LABELS = [e for e, _ in EQUATIONS]


def residuals_symbolic():
    """The 21 residuals as sympy expressions, and their argument symbols."""
    lag = sp.symbols([f"{v}_lag" for v in VARIABLES])
    cur = sp.symbols([f"{v}_cur" for v in VARIABLES])
    lead = sp.symbols([f"{v}_lead" for v in VARIABLES])
    eps = sp.symbols(PERCEIVED_SHOCKS)
    par = sp.symbols(PARAM_NAMES)
    P = dict(zip(PARAM_NAMES, par))

    def lv(vec):   # levels of the positive variables
        return {v: sp.exp(s) for v, s in zip(VARIABLES, vec) if v in ENDOGENOUS}

    L, X, F = lv(lag), lv(cur), lv(lead)
    x, xl = dict(zip(VARIABLES, cur)), dict(zip(VARIABLES, lag))
    b, h, phi = P["beta"], P["h"], P["phi"]
    ep, ew, xp, xw = P["eps_p"], P["eps_w"], P["xi_p"], P["xi_w"]
    ip, iw = P["iota_p"], P["iota_w"]
    e1, e2, eb, em = eps

    eqs = [
        # (N1) Lambda_t = Z_t / (C_t - h C_{t-1})
        x["Lam"] - x["z"] + sp.log(X["C"] - h * L["C"]),
        # (N2) Euler: Lambda_t = beta R_t E_t[Lambda_{t+1}/Pi_{t+1}]
        X["Lam"] - b * X["R"] * F["Lam"] / F["Pi"],
        # (N3) K^p
        X["Kp"] - P["Mp"] * X["Lam"] * X["Y"] * X["MC"]
        - b * xp * (F["Pi"] / X["Pi"] ** ip) ** ep * F["Kp"],
        # (N4) F^p
        X["Fp"] - X["Lam"] * X["Y"] - b * xp * (F["Pi"] / X["Pi"] ** ip) ** (ep - 1) * F["Fp"],
        # (N5) p* = K^p/F^p
        x["pstar"] - x["Kp"] + x["Fp"],
        # (N6) price index
        1 - (1 - xp) * X["pstar"] ** (1 - ep) - xp * (L["Pi"] ** ip / X["Pi"]) ** (1 - ep),
        # (N7) K^w
        X["Kw"] - P["Mw"] * P["psi"] * sp.exp(x["z"]) * X["N"] ** (1 + phi)
        - b * xw * (F["Piw"] / X["Pi"] ** iw) ** (ew * (1 + phi)) * F["Kw"],
        # (N8) F^w
        X["Fw"] - X["Lam"] * X["w"] * X["N"]
        - b * xw * (F["Piw"] / X["Pi"] ** iw) ** (ew - 1) * F["Fw"],
        # (N9) (w*)^(1 + eps_w phi) = K^w/F^w
        (1 + ew * phi) * x["wstar"] - x["Kw"] + x["Fw"],
        # (N10) wage index
        1 - (1 - xw) * X["wstar"] ** (1 - ew) - xw * (L["Pi"] ** iw / X["Piw"]) ** (1 - ew),
        # (N11) Pi^w_t = (w_t/w_{t-1}) Pi_t
        x["Piw"] - x["w"] + xl["w"] - x["Pi"],
        # (N12) MC_t = Phi_t w_t, log Phi_t = u_t / kappa_p
        x["MC"] - x["u"] / P["kappa_p"] - x["w"],
        # (N13) Y_t Delta^p_t = N_t
        x["Y"] + x["Dp"] - x["N"],
        # (N14) price dispersion
        X["Dp"] - (1 - xp) * X["pstar"] ** (-ep) - xp * (L["Pi"] ** ip / X["Pi"]) ** (-ep) * L["Dp"],
        # (N15) Y_t = C_t
        x["Y"] - x["C"],
        # (N16) Taylor rule, in logs
        x["R"] - sp.log(P["Rbar"]) - P["rho_R"] * (xl["R"] - sp.log(P["Rbar"]))
        - (1 - P["rho_R"]) * (P["phi_pi"] * x["Pi"] + P["phi_y"] * (x["Y"] - sp.log(P["Ybar"])))
        - x["m"],
        # (K1) / (X1) belief about (or, under full information, value of) u^P
        x["uP_hat"] - P["rho_P"] * xl["uP_hat"] - P["L11"] * e1 - P["L12"] * e2,
        # (K2) / (X2) belief about (or value of) u^T
        x["uT_hat"] - P["L21"] * e1 - P["L22"] * e2,
        # (X5) observed cost-push shock = sum of the components (beliefs add up to it)
        x["u"] - x["uP_hat"] - x["uT_hat"],
        # (X3) demand shock
        x["z"] - P["rho_b"] * xl["z"] - P["sigma_b_frac"] * eb,
        # (X4) monetary policy shock
        x["m"] - P["rho_m"] * xl["m"] - P["sigma_m_frac"] * em,
    ]
    assert len(eqs) == len(VARIABLES) == len(EQUATIONS)
    return eqs, (list(lag), list(cur), list(lead), list(eps), list(par))


@functools.lru_cache(maxsize=1)
def compiled():
    """Residual vector and its Jacobians w.r.t. y_lag, y, y_lead, eps, as numpy functions
    (built once per process: about 2 s)."""
    eqs, args = residuals_symbolic()
    Fm = sp.Matrix(eqs)
    f = sp.lambdify(args, Fm, "numpy")
    jacs = tuple(sp.lambdify(args, Fm.jacobian(sp.Matrix(v)), "numpy") for v in args[:4])
    return f, jacs


def loadings(p: dict) -> list:
    """[L11, L12, L21, L22] for learning or full information (module docstring)."""
    if p["full_info"]:
        return [p["sigma_P_frac"], 0.0, 0.0, p["sigma_T_frac"]]
    sa = p["sigma_a_frac"]
    return [p["k"] * sa, 0.0, (1.0 - p["k"]) * sa, 0.0]


def to_code(levels: dict) -> np.ndarray:
    return np.array([np.log(levels[v]) if v in ENDOGENOUS else levels[v] for v in VARIABLES])


def param_vector(p: dict, ss: dict) -> list:
    extra = dict(zip(["L11", "L12", "L21", "L22"], loadings(p)))
    extra.update(Rbar=ss["R"], Ybar=ss["Y"])
    return [extra[k] if k in extra else p[k] for k in PARAM_NAMES]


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
    args = (y, y, y, [0.0] * len(PERCEIVED_SHOCKS), param_vector(p, ss))
    return tuple(np.asarray(J(*args), dtype=float) for J in jacs)
