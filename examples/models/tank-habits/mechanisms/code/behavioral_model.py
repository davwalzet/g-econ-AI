"""TANK-H as a behavioral DAG: one function per block of dag/behavioral.json.

Blocks work in levels (gross rates, gross inflation); analyses work with first-order
deviations from the steady state in these units and convert them to the solver's output
units with UNITS. Parameters and the steady state come from the solver (tank_habits).

    import behavioral_model as bm
    model = bm.build()                         # baseline calibration
    ss = bm.steady_state(model)                # solver steady state on the DAG's names
    shocks = bm.exogenous_path("eps_m", T=300) # {"m": path}, one standard deviation
    parent = bm.build(switches=("hand_to_mouth", "habits"))   # RANK (lam = 0, h = 0)
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import tank_habits as solver  # noqa: E402
from mechanisms_toolkit import Model, SteadyStateError, sequence, simple  # noqa: E402

SPEC = HERE.parent / "dag" / "behavioral.json"
T_DEFAULT = 300

# --------------------------------------------------------------------------------------
# Blocks (equation numbers of model.tex)
# --------------------------------------------------------------------------------------


@simple
def labor_demand(x, p):            # eq. (5): hours needed to produce the output demanded
    return {"N": x["Y"] / x["A"]}


@simple
def union(x, p):                   # eq. (4): W = chi N^phi (C - h C(-1)), with C = Y
    return {"W": p["chi"] * x["N"] ** p["phi"] * (x["Y"] - p["h"] * x["Y(-1)"])}


@simple
def marginal_cost(x, p):           # eq. (6)
    return {"MC": x["W"] / x["A"]}


@sequence
def pricing(paths, p):             # eq. (7) solved forward: g = (Pi - 1) Pi,
    mc, Y = paths["MC"], paths["Y"]  # g_t = (eps/psi)(MC_t - mc*) + beta (Y_t+1/Y_t) g_t+1
    T = len(mc)
    mc_star = (p["epsilon"] - 1.0) / p["epsilon"]
    g, nxt = np.zeros(T), 0.0
    for t in range(T - 1, -1, -1):  # g_T = 0: inflation at its steady state beyond T
        weight = p["beta"] * Y[t + 1] / Y[t] if t < T - 1 else 0.0
        nxt = p["epsilon"] / p["psi"] * (mc[t] - mc_star) + weight * nxt
        g[t] = nxt
    return {"Pi_f": 0.5 * (1.0 + np.sqrt(1.0 + 4.0 * g))}


@simple
def policy(x, p):                  # eq. (9): Taylor rule
    return {"R": x["Pi"] ** p["phi_pi"] * (x["Y"] / p["Ybar"]) ** p["phi_y"]
            * np.exp(x["m"]) / p["beta"]}


@simple
def fisher(x, p):                  # gross ex-ante real rate, the price in eq. (1)
    return {"rr": x["R"] / x["Pi(+1)"]}


@sequence
def ricardian(paths, p):           # eq. (1) solved forward given the real rate:
    rr, Y = paths["rr"], paths["Y"]  # X_t = C^R_t - h C_t-1, X_t+1 = beta rr_t X_t, X_T = X_ss
    log_x = np.log(p["X_ss"]) - np.cumsum(np.log(p["beta"] * rr)[::-1])[::-1]
    y_lag = np.concatenate([[p["Ybar"]], Y[:-1]])
    return {"CR": np.exp(log_x) + p["h"] * y_lag}


@simple
def hand_to_mouth(x, p):           # eq. (2)
    return {"CH": x["W"] * x["N"]}


@simple
def aggregation(x, p):             # eq. (3)
    return {"C": (1.0 - p["lam"]) * x["CR"] + p["lam"] * x["CH"]}


@simple
def ricardian_income(x, p):        # Ricardian budget with B = 0: labor income plus profits
    wn = x["W"] * x["N"]
    return {"IR": wn + (x["Y"] - wn) / (1.0 - p["lam"])}


@simple
def goods_market(x, p):            # eq. (8): determines Y
    return {"goods": x["C"] - x["Y"]}


@simple
def phillips(x, p):                # consistency of inflation: determines Pi
    return {"nkpc": x["Pi_f"] - x["Pi"]}


BLOCKS = {"labor_demand": labor_demand, "union": union, "marginal_cost": marginal_cost,
          "pricing": pricing, "policy": policy, "fisher": fisher, "ricardian": ricardian,
          "hand_to_mouth": hand_to_mouth, "aggregation": aggregation,
          "ricardian_income": ricardian_income, "goods_market": goods_market,
          "phillips": phillips}


# Accounting only (behavioral-dag.md, section 4): the Ricardian decision rule, Euler
# equation (1) plus the budget constraint, solved for C^R given the paths of the real
# rate, income and the habit stock. Beyond T every input is at its steady state, so the
# marginal propensity to consume out of income at t is (1 - beta) beta^t exactly.
@sequence
def ricardian_rule(paths, p):
    rr, inc, Y = paths["rr"], paths["IR"], paths["Y"]
    T, b = len(rr), p["beta"]
    q = np.concatenate([[1.0], np.cumprod(1.0 / rr)])     # q_t = prod_{k<t} 1/rr_k, t = 0..T
    g = np.concatenate([[1.0], np.cumprod(b * rr)])[:T]   # X_t = X_0 g_t
    y_lag = np.concatenate([[p["Ybar"]], Y[:-1]])
    pv = q[:T] @ (inc - p["h"] * y_lag)
    tail = q[T] * ((p["IR_ss"] - p["h"] * Y[-1])
                   + b / (1.0 - b) * (p["IR_ss"] - p["h"] * p["Ybar"]))
    x0 = (1.0 - b) * (pv + tail)
    return {"CR": x0 * g + p["h"] * y_lag}


RULE_INPUTS = ["rr", "IR", "Y"]

# --------------------------------------------------------------------------------------
# Parameters, switches, steady state
# --------------------------------------------------------------------------------------

# The ancestry ladder (counterfactuals.md, section 5): each switch turns one modification
# of model.tex's Ancestry section off. All switches off give the parent, Gali (2015,
# ch. 3) in Rotemberg form.
SWITCHES = {"hand_to_mouth": {"lam": 0.0}, "habits": {"h": 0.0}}
SWITCH_ORDER = ["hand_to_mouth", "habits"]          # model.tex's order
SWITCH_LABELS = {"hand_to_mouth": "hand-to-mouth households", "habits": "external habits"}

BASELINE_CHI = solver.calibrated_params()["chi"]


def solver_overrides(params=None, switches=(), calibration="fixed"):
    """Solver parameter overrides for a variant. calibration='fixed' holds chi at its
    baseline value; 'recalibrated' lets the solver recalibrate it so that N = 1."""
    over = dict(params or {})
    for s in switches:
        if s not in SWITCHES:
            raise ValueError(f"unknown switch '{s}'; valid: {list(SWITCHES)}")
        over.update(SWITCHES[s])
    if calibration == "fixed":
        over.setdefault("chi", BASELINE_CHI)
    elif calibration == "recalibrated":
        over["chi"] = None
    else:
        raise ValueError("calibration must be 'fixed' or 'recalibrated'")
    return over


def dag_params(overrides=None):
    """The solver's parameters plus the steady-state values the blocks need."""
    p = solver.calibrated_params(overrides)
    ss = solver.steady_state(overrides)
    p.update(Ybar=ss["Y"], X_ss=ss["CR"] - p["h"] * ss["C"], IR_ss=ss["CR"])
    return p


def build(params=None, switches=(), calibration="fixed"):
    """The behavioral model for solver overrides `params` with ladder switches applied."""
    over = solver_overrides(params, switches, calibration)
    model = Model(SPEC, BLOCKS, dag_params(over))
    model.solver_overrides = over
    model.switches = tuple(switches)
    return model


def steady_state(model, tol=1e-10):
    """The solver's steady state on the DAG's names; checks the targets and the shared
    variables. Returns the DAG steady state (every variable)."""
    s = solver.steady_state(model.solver_overrides)
    ss = model.evaluate({"Y": s["Y"], "Pi": s["Pi"], "A": s["A"], "m": s["m"]})
    scale = {"goods": s["Y"], "nkpc": 1.0}
    for t in model.targets:
        if abs(ss[t]) > tol * scale[t]:
            raise SteadyStateError(f"target '{t}' = {ss[t]:.2e} at the solver's steady state")
    for v in SHARED:
        if abs(ss[v] - s[SHARED[v]]) > tol * max(1.0, abs(s[SHARED[v]])):
            raise SteadyStateError(f"'{v}' = {ss[v]} in the DAG but {s[SHARED[v]]} in the solver")
    return ss


# --------------------------------------------------------------------------------------
# Shocks and units
# --------------------------------------------------------------------------------------

SHOCKS = {"eps_a": "A", "eps_m": "m"}
SHOCK_LABELS = {"eps_a": "technology shock", "eps_m": "monetary policy shock"}


def exogenous_path(shock, T=T_DEFAULT, size=1.0, params=None):
    """The exogenous path (DAG units, deviation from the steady state) of a `size`
    standard-deviation innovation to `shock` at t = 0, from the processes (10)-(11)."""
    p = solver.calibrated_params(params)
    t = np.arange(T)
    if shock == "eps_a":            # log A: dA = A_ss d log A, A_ss = 1
        return {"A": size * p["sigma_a"] * p["rho_a"] ** t}
    if shock == "eps_m":
        return {"m": size * p["sigma_m"] * p["rho_m"] ** t}
    raise ValueError(f"unknown shock '{shock}'; valid: {list(SHOCKS)}")


# DAG variable -> solver output name, for the variables both have
SHARED = {"Y": "Y", "Pi": "Pi", "A": "A", "m": "m", "N": "N", "W": "W", "MC": "MC",
          "R": "R", "CR": "CR", "CH": "CH", "C": "C"}
SOLVER_NAME = dict(SHARED, rr="r")

RATES = {"Pi", "R", "rr", "Pi_f"}
UNITS_TEXT = {v: ("annualized percentage points" if v in RATES | {"m"}
                  else "% deviation from steady state")
              for v in ["Y", "Pi", "A", "m", "N", "W", "MC", "Pi_f", "R", "rr", "CR", "CH",
                        "C", "IR"]}


def UNITS(var, path, ss):
    """A DAG deviation path in the solver's output units: 100 dx/x_ss for quantities,
    400 dx/x_ss for gross rates (annualized percentage points), 400 dm for m."""
    path = np.asarray(path, dtype=float)
    if var == "m":
        return 400.0 * path
    return (400.0 if var in RATES else 100.0) * path / ss[var]


LABELS = {"Y": "output", "Pi": "inflation", "N": "hours", "W": "real wage",
          "MC": "marginal cost", "R": "nominal rate", "rr": "real rate",
          "CR": "Ricardian consumption", "CH": "hand-to-mouth consumption",
          "C": "consumption", "IR": "Ricardian income", "A": "technology",
          "m": "policy shock", "Pi_f": "inflation set by firms"}
