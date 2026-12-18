"""NK-CPL as a behavioral DAG: one function per block of dag/behavioral.json.

Blocks are first-order decision rules in log deviations (model.tex 5.3, (L1)-(L9)), in
fractions: quantities are log deviations, rates quarterly deviations. The steady state
is zero. UNITS converts to the solver's output units (100 x for quantities, 400 x for
rates: annualized percentage points). Parameters come from the solver
(nk_costpush_learning).

Learning. The DAG is the agents' perceived model: given the path of the cost-push shock
u that agents expect, every block solves its problem under perfect foresight of the
paths it takes as given. Each quarter agents receive news, the forecast innovation
a_t = u_t - rho_P uP_hat_{t-1}, and revise the whole expected path of u by a_t times
NEWS_PATH = (1, k rho, k rho^2, ...). At first order the realized response is therefore
the sum over dates s of the perceived response to one unit of news, shifted by s and
scaled by a_s (impulse()/respond()). The innovations a_s depend only on the true
components and the filter, not on the economy, so this is exact for the baseline and for
every counterfactual of the DAG. Under full information there is one piece of news, at
t = 0, and the expected path is the true one.

    import behavioral_model as bm
    model = bm.build()                              # baseline calibration
    ss = bm.steady_state(model)
    imp = bm.impulse("eps_P", info="learning")      # news a_t and the path per unit of news
    out = bm.respond(model, ss, imp)                # superposed paths, direct, via, dU
    parent = bm.build(switches=("habits", "smoothing"))   # with info="full": the parent
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy.signal import lfilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import nk_costpush_learning as solver  # noqa: E402
from nk_costpush_learning.calibration import resolve  # noqa: E402
from mechanisms_toolkit import (Model, Result, SteadyStateError, ge_solve,  # noqa: E402
                                sequence, simple)

SPEC = HERE.parent / "dag" / "behavioral.json"
T_DEFAULT = 300


def _lag(x):
    return np.concatenate([[0.0], np.asarray(x, dtype=float)[:-1]])


def _forward_sum(x, b):
    """y_t = sum_{k >= 0} b^k x_{t+k}, with x = 0 beyond the horizon."""
    return lfilter([1.0], [1.0, -b], np.asarray(x, dtype=float)[::-1])[::-1]


def _backward_sum(x, b):
    """y_t = sum_{k >= 0} b^k x_{t-k}, with x = 0 before t = 0."""
    return lfilter([1.0], [1.0, -b], np.asarray(x, dtype=float))


# --------------------------------------------------------------------------------------
# Blocks (equation numbers of model.tex)
# --------------------------------------------------------------------------------------


@sequence
def household(paths, p):           # (L1)-(L2): Euler equation solved forward given the
    rr, z, Y = paths["rr"], paths["z"], paths["Y"]   # real rate; external habit h Y(-1)
    lam = _forward_sum(rr, 1.0)    # lam_t = sum_k rr_{t+k}; lam = 0 beyond T
    C = p["h"] * _lag(Y) + (1.0 - p["h"]) * (z - lam)
    return {"C": C, "Lam": lam}


@simple
def labor_demand(x, p):            # (L7): hours needed to produce the output demanded
    return {"N": x["Y"]}


@sequence
def union(paths, p):               # (L5) solved forward: wage setting given the paths of
    w, N, C, Y = paths["w"], paths["N"], paths["C"], paths["Y"]   # the real wage, hours,
    mrs = p["phi"] * N + (C - p["h"] * _lag(Y)) / (1.0 - p["h"])  # consumption, habit
    g = -p["kappa_w"] * _forward_sum(w - mrs, p["beta"])
    return {"Piw_f": g + p["iota_w"] * _lag(paths["Pi"])}


@simple
def marginal_cost(x, p):           # (L4): MC = Phi w, log Phi = u / kappa_p
    return {"mc": x["w"] + x["u"] / p["kappa_p"]}


@sequence
def pricing(paths, p):             # (L3) solved forward: Calvo price setting given the
    g = p["kappa_p"] * _forward_sum(paths["mc"], p["beta"])   # path of marginal cost
    return {"Pi_f": g + p["iota_p"] * _lag(paths["Pi"])}


@sequence
def policy(paths, p):              # (L9): Taylor rule with smoothing, r_{-1} = 0
    target = (1.0 - p["rho_R"]) * (p["phi_pi"] * paths["Pi"] + p["phi_y"] * paths["Y"])
    return {"R": _backward_sum(target + paths["m"], p["rho_R"])}


@simple
def fisher(x, p):                  # ex-ante real rate, the price in (L2)
    return {"rr": x["R"] - x["Pi(+1)"]}


@simple
def wage_inflation(x, p):          # (L6): wage inflation implied by the real-wage path
    return {"Piw": x["w"] - x["w(-1)"] + x["Pi"]}


@simple
def goods_market(x, p):            # (L8): determines Y
    return {"goods": x["C"] - x["Y"]}


@simple
def phillips(x, p):                # consistency of inflation: determines Pi
    return {"nkpc": x["Pi_f"] - x["Pi"]}


@simple
def wage_index(x, p):              # (L6) with unions' wage inflation: determines w
    return {"wage": x["w(-1)"] + x["Piw_f"] - x["Pi"] - x["w"]}


BLOCKS = {"household": household, "labor_demand": labor_demand, "union": union,
          "marginal_cost": marginal_cost, "pricing": pricing, "policy": policy,
          "fisher": fisher, "wage_inflation": wage_inflation, "goods_market": goods_market,
          "phillips": phillips, "wage_index": wage_index}


# Accounting only: price setting as a function of its primitive inputs, the real wage
# and the cost-push shock (marginal_cost and pricing composed), to split inflation into
# firms' response to current and expected wages and to the current and expected shock.
@sequence
def pricing_rule(paths, p):
    mc = paths["w"] + paths["u"] / p["kappa_p"]
    return {"Pi_f": p["kappa_p"] * _forward_sum(mc, p["beta"]) + p["iota_p"] * _lag(paths["Pi"])}


PRICING_RULE_INPUTS = ["w", "u", "Pi(-1)"]

# --------------------------------------------------------------------------------------
# Parameters, switches, steady state
# --------------------------------------------------------------------------------------

# The ancestry ladder (counterfactuals.md, section 5). Learning is switched off by the
# information regime (impulse(info="full")), habits and smoothing by parameters. With all
# three off, the model is the parent: Erceg-Henderson-Levin (2000) / Gali (2015, ch. 6)
# under full information, with indexation at its default of zero (the parent's).
SWITCHES = {"habits": {"h": 0.0}, "smoothing": {"rho_R": 0.0}}
PLAYERS = ["habits", "learning", "smoothing"]          # model.tex's order
PLAYER_LABELS = {"habits": "external habits", "learning": "learning (Kalman filter)",
                 "smoothing": "interest-rate smoothing"}


def solver_overrides(params=None, switches=()):
    over = dict(params or {})
    for s in switches:
        if s not in SWITCHES:
            raise ValueError(f"unknown switch '{s}'; valid: {list(SWITCHES)}")
        over.update(SWITCHES[s])
    return over


def dag_params(overrides=None):
    """The solver's parameters, with the derived ones (kappa_p, kappa_w, k, sigmas in
    fractions). psi, the only recalibrated parameter, does not enter the first-order
    dynamics, so the calibration policy (held fixed or recalibrated) does not matter."""
    return resolve(overrides)


def build(params=None, switches=()):
    """The behavioral model for solver overrides `params` with ladder switches applied."""
    over = solver_overrides(params, switches)
    model = Model(SPEC, BLOCKS, dag_params(over))
    model.solver_overrides = over
    model.switches = tuple(switches)
    return model


def steady_state(model, tol=1e-12):
    """The DAG's steady state: every deviation is zero. Checks the targets."""
    ss = model.evaluate({"Y": 0.0, "Pi": 0.0, "w": 0.0, "u": 0.0, "z": 0.0, "m": 0.0})
    for t in model.targets:
        if abs(ss[t]) > tol:
            raise SteadyStateError(f"target '{t}' = {ss[t]:.2e} at the steady state")
    return ss


# --------------------------------------------------------------------------------------
# Impulses: news and the expected path per unit of news
# --------------------------------------------------------------------------------------

SHOCKS = ["eps_P", "eps_T", "eps_b", "eps_m"]
COST_PUSH = ["eps_P", "eps_T"]
SHOCK_LABELS = {"eps_P": "persistent cost-push shock", "eps_T": "transitory cost-push shock",
                "eps_b": "demand (discount-factor) shock", "eps_m": "monetary policy shock"}
INFOS = ["learning", "full"]


class Impulse:
    """news[s]: the news agents receive at s (a_s for the cost-push shock under learning,
    in fractions; 1 at s = 0 otherwise). path: the exogenous paths agents expect after one
    unit of news at t = 0. beliefs: {name: path per unit of news} of the beliefs uP_hat,
    uT_hat; true: the true components' realized paths."""

    def __init__(self, shock, info, news, path, beliefs, true):
        self.shock, self.info = shock, info
        self.news, self.path, self.beliefs, self.true = news, path, beliefs, true


def news_sequence(shock, p, T):
    """Forecast innovations a_t after one standard deviation of eps_P or eps_T at t = 0,
    under learning: a_t = sigma_P mu^t and a_0 = sigma_T, a_t = -rho k sigma_T mu^(t-1),
    with mu = rho (1 - k) (technical report, section 4.1)."""
    rho, k = p["rho_P"], p["k"]
    mu, t = rho * (1.0 - k), np.arange(T)
    if shock == "eps_P":
        return p["sigma_P_frac"] * mu ** t
    if shock == "eps_T":
        a = -rho * k * p["sigma_T_frac"] * mu ** np.maximum(t - 1, 0)
        a[0] = p["sigma_T_frac"]
        return a
    raise ValueError(shock)


def impulse(shock, info="learning", T=T_DEFAULT, size=1.0, params=None):
    """The news and expected paths of `size` standard deviations of `shock` at t = 0."""
    if info not in INFOS:
        raise ValueError(f"info must be one of {INFOS}")
    p = resolve(params)
    t = np.arange(T)
    rho, k = p["rho_P"], p["k"]
    one = np.zeros(T); one[0] = 1.0
    zero = np.zeros(T)
    if shock in COST_PUSH:
        sd = size * (p["sigma_P_frac"] if shock == "eps_P" else p["sigma_T_frac"])
        uP = sd * rho ** t if shock == "eps_P" else zero.copy()
        uT = sd * one if shock == "eps_T" else zero.copy()
        if info == "full":
            path = {"u": uP + uT}
            return Impulse(shock, info, one.copy(), path, {"uP_hat": uP, "uT_hat": uT},
                           {"uP": uP, "uT": uT})
        news = size * news_sequence(shock, p, T)
        per_unit = {"u": np.where(t == 0, 1.0, k * rho ** t)}
        beliefs = {"uP_hat": k * rho ** t, "uT_hat": (1.0 - k) * one}
        return Impulse(shock, info, news, per_unit, beliefs, {"uP": uP, "uT": uT})
    if shock == "eps_b":
        path = {"z": size * p["sigma_b_frac"] * p["rho_b"] ** t}
    elif shock == "eps_m":
        path = {"m": size * p["sigma_m_frac"] * p["rho_m"] ** t}
    else:
        raise ValueError(f"unknown shock '{shock}'; valid: {SHOCKS}")
    return Impulse(shock, info, one.copy(), path, {"uP_hat": zero, "uT_hat": zero},
                   {"uP": zero, "uT": zero})


# --------------------------------------------------------------------------------------
# Superposition
# --------------------------------------------------------------------------------------


def superpose(x, news):
    """sum_s news_s x_{t-s}: the realized path of anything linear in one unit of news.
    Works on arrays and on (nested) dicts and lists of arrays."""
    if isinstance(x, dict):
        return {k: superpose(v, news) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [superpose(v, news) for v in x]
    x = np.asarray(x, dtype=float)
    return np.convolve(news, x)[:len(x)]


def expectation(x, news, j):
    """E_t x_{t+j}: what agents expect at t, after the news up to t, of x j quarters ahead,
    for x the perceived response to one unit of news: sum_{s<=t} news_s x_{t+j-s}."""
    x = np.asarray(x, dtype=float)
    shifted = np.concatenate([x[j:], np.zeros(j)])
    return np.convolve(news, shifted)[:len(x)]


def respond(model, ss, imp, T=T_DEFAULT, jac=None, modify=None):
    """The realized response to an impulse: ge_solve on the perceived path of one unit of
    news (attribute .news_response), superposed over the news dates. The returned Result
    has paths, direct, via and dU superposed, so tk.decompose applies; H_U and the
    Jacobians are the perceived model's."""
    r = ge_solve(model, ss, imp.path, T, jac=jac, modify=modify)
    n = imp.news
    out = Result(model=model, ss=ss, T=T, shocks=superpose(r.shocks, n), jac=r.jac,
                 modify=modify, H_U=r.H_U, H_Z=r.H_Z, dU=superpose(r.dU, n),
                 direct=superpose(r.direct, n), via=superpose(r.via, n),
                 paths=superpose(r.paths, n), cond=r.cond)
    out.news_response, out.impulse = r, imp
    out.beliefs = superpose(imp.beliefs, n)
    return out


def news_accounting(res, acc):
    """Superpose an accounting dict computed on res.news_response (e.g. input_accounting)
    over the news dates."""
    n = res.impulse.news
    keep = {k: v for k, v in acc.items() if k not in ("output", "error")}
    out = superpose(keep, n)
    out["output"] = acc.get("output")
    return out


# --------------------------------------------------------------------------------------
# Units and names
# --------------------------------------------------------------------------------------

RATES = {"Pi", "Pi_f", "Piw", "Piw_f", "R", "rr", "u", "m", "uP_hat", "uT_hat"}
QUANTITIES = {"Y", "C", "N", "w", "mc", "Lam", "z"}

# DAG variable -> solver output (both in the same units after UNITS)
SOLVER_NAME = {"Y": "Y", "C": "C", "N": "N", "w": "w", "mc": "MC", "Lam": "Lam", "Pi": "Pi",
               "Piw": "Piw", "R": "R", "rr": "r", "u": "u", "z": "z", "m": "m"}


def UNITS(var, path):
    """A DAG deviation path in the solver's output units: 100 x for quantities and z,
    400 x for rates and u (annualized percentage points)."""
    path = np.asarray(path, dtype=float)
    if var in RATES:
        return 400.0 * path
    if var in QUANTITIES or var in ("goods", "nkpc", "wage"):
        return 100.0 * path
    raise KeyError(var)


UNITS_TEXT = {v: ("annualized percentage points" if v in RATES else
                  "% deviation from steady state") for v in RATES | QUANTITIES}

LABELS = {"Y": "output", "C": "consumption", "N": "hours", "w": "real wage",
          "mc": "real marginal cost", "Lam": "marginal utility", "Pi": "inflation",
          "Pi_f": "inflation set by firms", "Piw": "wage inflation",
          "Piw_f": "wage inflation set by unions", "R": "nominal rate", "rr": "real rate",
          "u": "cost-push shock", "z": "demand shock", "m": "policy shock"}


def solver_solution(params=None, switches=(), info="learning"):
    over = solver_overrides(params, switches)
    over["full_info"] = 1 if info == "full" else 0
    return solver.solve(over)
