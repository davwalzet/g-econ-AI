"""Parameters of NK-CPL: defaults, metadata, derived parameters and the Kalman filter.

model.tex, sections 4.5 (filter) and 7 (parameters). Units follow model.tex: standard
deviations are in percent (log points x 100); sigma_P, sigma_T and sigma_m are percentage
points of the *quarterly* inflation / interest rate. The code works internally in log
points (fractions), so resolve() divides every sigma by 100.

Derived parameters (never set by the user):
  psi      labor weight, so that steady-state hours are N = 1: 1/[M_p M_w (1-h)]
  kappa_p  slope of the price Phillips curve, (1-xi_p)(1-beta xi_p)/xi_p
  kappa_w  slope of the wage Phillips curve, (1-xi_w)(1-beta xi_w)/[xi_w (1+eps_w phi)]
  k        steady-state Kalman gain on the persistent component (closed form, model.tex 4.5)
  x        prior variance of u^P relative to sigma_T^2
  sigma_a  std. dev. of agents' one-step forecast error of u, a_t (fraction)
"""

from __future__ import annotations

import math

# Smets and Wouters (2007, Table 1B, posterior means): price-markup ARMA(1,1).
SW_PRICE_MARKUP = {"rho": 0.89, "mu": 0.69, "sigma": 0.14}


def components_from_arma(rho: float, mu: float, sigma: float) -> dict:
    """AR(1) + white noise with the same autocovariances as the ARMA(1,1)
    u_t = rho u_{t-1} + e_t - mu e_{t-1}, std(e) = sigma (model.tex section 7).

    Returns sigma_P, sigma_T (same units as sigma) and q = sigma_P^2/sigma_T^2.
    Needs 0 < mu < rho < 1 (otherwise q <= 0: no such decomposition)."""
    if not (0.0 < mu < rho < 1.0):
        raise ValueError(f"Need 0 < mu < rho < 1 for an AR(1)+noise decomposition, "
                         f"got rho={rho}, mu={mu}")
    q = rho * (1.0 + mu ** 2) / mu - (1.0 + rho ** 2)
    var_T = sigma ** 2 * (1.0 + mu ** 2) / (q + 1.0 + rho ** 2)
    return {"sigma_P": math.sqrt(q * var_T), "sigma_T": math.sqrt(var_T), "q": q}


_SW = components_from_arma(**SW_PRICE_MARKUP)

DEFAULTS = {
    "beta": 0.995,     # discount factor
    "h": 0.7,          # external habit
    "phi": 1.0,        # inverse Frisch elasticity
    "eps_p": 11.0,     # elasticity of substitution, goods (10% net markup)
    "eps_w": 11.0,     # elasticity of substitution, labor (10% net markup)
    "xi_p": 2.0 / 3.0, # Calvo: prob. of not resetting a price
    "xi_w": 0.75,      # Calvo: prob. of not resetting a wage
    "iota_p": 0.0,     # price indexation to last quarter's inflation (switch)
    "iota_w": 0.0,     # wage indexation to last quarter's price inflation (switch)
    "rho_R": 0.85,     # Taylor rule: smoothing
    "phi_pi": 1.5,     # Taylor rule: inflation (quarterly)
    "phi_y": 0.125,    # Taylor rule: output (0.5 annualized)
    "rho_P": SW_PRICE_MARKUP["rho"],  # persistence of the persistent cost-push component
    "sigma_P": _SW["sigma_P"],        # 0.04123: std of u^P innovation, pp of quarterly inflation
    "sigma_T": _SW["sigma_T"],        # 0.12327: std of u^T, pp of quarterly inflation
    "rho_b": 0.9,      # persistence of the discount-factor (demand) shock
    "sigma_b": 0.24,   # std of the demand innovation, percent
    "rho_m": 0.0,      # persistence of the monetary shock
    "sigma_m": 0.24,   # std of the monetary innovation, pp of the quarterly rate
    "full_info": 0.0,  # 0: learning (default); 1: agents observe u^P and u^T
}

_UNIT = (0.0, 1.0)
PARAMETERS = {
    "beta": dict(description="discount factor", range=(0.0, 1.0)),
    "h": dict(description="external habit", range=(0.0, 1.0)),
    "phi": dict(description="inverse Frisch elasticity", range=(0.0, None)),
    "eps_p": dict(description="elasticity of substitution between goods", range=(1.0, None),
                  open_low=True),
    "eps_w": dict(description="elasticity of substitution between labor types",
                  range=(1.0, None), open_low=True),
    "xi_p": dict(description="Calvo probability of not resetting a price", range=(0.0, 1.0),
                 open_low=True),
    "xi_w": dict(description="Calvo probability of not resetting a wage", range=(0.0, 1.0)),
    "iota_p": dict(description="price indexation to lagged inflation", range=(0.0, 1.0),
                   closed_high=True),
    "iota_w": dict(description="wage indexation to lagged price inflation", range=(0.0, 1.0),
                   closed_high=True),
    "rho_R": dict(description="interest-rate smoothing", range=(0.0, 1.0)),
    "phi_pi": dict(description="Taylor-rule response to quarterly inflation",
                   range=(None, None)),
    "phi_y": dict(description="Taylor-rule response to output (quarterly rate)",
                  range=(None, None)),
    "rho_P": dict(description="persistence of the persistent cost-push component u^P",
                  range=(0.0, 1.0)),
    "sigma_P": dict(description="std. dev. of the u^P innovation (pp of quarterly inflation)",
                    range=(0.0, None)),
    "sigma_T": dict(description="std. dev. of the transitory component u^T "
                                "(pp of quarterly inflation)", range=(0.0, None)),
    "rho_b": dict(description="persistence of the discount-factor (demand) shock",
                  range=(0.0, 1.0)),
    "sigma_b": dict(description="std. dev. of the demand innovation (percent)",
                    range=(0.0, None)),
    "rho_m": dict(description="persistence of the monetary policy shock", range=(0.0, 1.0)),
    "sigma_m": dict(description="std. dev. of the monetary innovation "
                                "(pp of the quarterly rate)", range=(0.0, None)),
    "full_info": dict(description="information switch: 0 = learning, 1 = full information",
                      range=(0.0, 1.0), closed_high=True),
}
# Validated: accuracy and determinacy were checked at the defaults only (solution brief).
for _n, _m in PARAMETERS.items():
    _m["validated"] = (DEFAULTS[_n], DEFAULTS[_n])

SIGMAS = ("sigma_P", "sigma_T", "sigma_b", "sigma_m")


def kalman_gain(rho_P: float, sigma_P: float, sigma_T: float) -> tuple[float, float]:
    """Closed-form steady-state filter (model.tex 4.5): returns (k, x) where
    x = Var(u^P_t | I_{t-1}) / sigma_T^2 solves x^2 + (1 - rho^2 - q) x - q = 0,
    q = sigma_P^2/sigma_T^2, and k = x/(1+x). Limits: sigma_T = 0 -> k = 1 (u^P is
    observed); sigma_P = 0 -> k = 0 (u is pure noise)."""
    if sigma_T == 0.0:
        return 1.0, math.inf
    q = (sigma_P / sigma_T) ** 2
    b = 1.0 - rho_P ** 2 - q
    x = 0.5 * (-b + math.sqrt(b * b + 4.0 * q))
    return x / (1.0 + x), x


def resolve(params: dict | None = None) -> dict:
    """Defaults updated with params, checked, with derived parameters added.
    Unknown names raise ValueError. sigmas are converted to fractions (key sigma_*_frac)."""
    params = dict(params or {})
    bad = sorted(set(params) - set(DEFAULTS))
    if bad:
        raise ValueError(f"Unknown parameter(s) {bad}. Valid names: {sorted(DEFAULTS)}")
    p = dict(DEFAULTS)
    p.update(params)
    for name, meta in PARAMETERS.items():
        v = float(p[name])
        lo, hi = meta["range"]
        low_bad = lo is not None and (v <= lo if meta.get("open_low") else v < lo)
        high_bad = hi is not None and (v > hi if meta.get("closed_high") else v >= hi)
        if low_bad or high_bad or not math.isfinite(v):
            raise ValueError(f"{name} = {v} is outside its admissible range {meta['range']}")
        p[name] = v
    if p["full_info"] not in (0.0, 1.0):
        raise ValueError("full_info must be 0 (learning) or 1 (full information)")
    Mp = p["eps_p"] / (p["eps_p"] - 1.0)
    Mw = p["eps_w"] / (p["eps_w"] - 1.0)
    p["Mp"], p["Mw"] = Mp, Mw
    p["psi"] = 1.0 / (Mp * Mw * (1.0 - p["h"]))
    p["kappa_p"] = (1 - p["xi_p"]) * (1 - p["beta"] * p["xi_p"]) / p["xi_p"]
    p["kappa_w"] = ((1 - p["xi_w"]) * (1 - p["beta"] * p["xi_w"])
                    / (p["xi_w"] * (1 + p["eps_w"] * p["phi"]))) if p["xi_w"] > 0 else math.inf
    for s in SIGMAS:
        p[s + "_frac"] = p[s] / 100.0
    k, x = kalman_gain(p["rho_P"], p["sigma_P"], p["sigma_T"])
    p["k"], p["x"] = k, x
    # Std of the forecast error a_t: Var = sigma_T^2 (1 + x) = sigma_T^2/(1 - k).
    p["sigma_a_frac"] = (p["sigma_T_frac"] / math.sqrt(1.0 - k)) if k < 1.0 else p["sigma_P_frac"]
    return p


DERIVED = ("Mp", "Mw", "psi", "kappa_p", "kappa_w", "k", "x", "sigma_a_frac") + tuple(
    s + "_frac" for s in SIGMAS)


def metadata_parameters() -> dict:
    return {n: {"description": m["description"], "default": DEFAULTS[n], "range": m["range"],
                "validated": m["validated"]} for n, m in PARAMETERS.items()}
