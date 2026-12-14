#!/usr/bin/env python3
"""First-order mechanism analysis of a DSGE model on its behavioral DAG.

Vendored into models/<model-name>/mechanisms/code/ by the mechanisms-dsge skill. Needs
numpy; uses scipy for the steady state if Newton's method fails and scipy is installed.
Run `python3 mechanisms_toolkit.py` to self-test.

A behavioral model is a DAG spec (the JSON format of dag.py, with "equilibrium" pairing
each target with the unknown it determines) plus a Python object for each block:

    @simple                         # output at t from inputs at t + shift; works on scalars
    def household(x, p):            # x is keyed as in the spec: "r", "x(+1)", "K(-1)"
        return {"xd": x["x(+1)"] - x["r"] / p["sigma"]}

    @sequence                       # whole paths in, whole paths out (arrays of length T,
    def pricing(paths, p):          # keyed by base name): decision rules that solve a
        ...                         # forward- or backward-looking problem given the paths
        return {"pi": pi_path}      # the agent takes as given

    household = Given(steady={"C": 1.0},                 # Jacobians computed elsewhere
                      jacobians={("C", "r"): J_Cr, ("C", "Y"): J_CY})

All analysis is first order around a steady state: paths are deviations from it, in the
units of the block functions.

    model = Model("dag/behavioral.json", {"policy": policy, ...}, params)
    ss = model.evaluate({"x": 0.0, "pi": 0.0, "m": 0.0})   # or model.solve_steady_state(...)
    res = ge_solve(model, ss, {"m": lambda t: 0.25 * 0.5 ** t}, T=300)
    decompose(res, "xd")                   # direct effect + one GE channel per unknown
    input_accounting(res, "household")     # by input, split into surprise and anticipation
    input_accounting(res, "pih", jac=block_jacobian(pih, ["r", "x"], ["c"], ss, T, params),
                     total=res.paths["x"]) # a decision rule on the equilibrium paths
    feedback_rounds(res, variables=["xd"]) # dU = sum_k G_U^k G_Z dZ, round by round
    ge_solve(model, ss, shocks, T, modify={("policy", "x"): "cut"})   # re-equilibrated cut
    horizon_check(model, ss, shocks, T, modify=...)   # well posed? (determinacy, horizon)
    shapley(players, value)                # attribution with interactions
    modal_analysis(P, names)               # modes of a state-space transition matrix
"""

from __future__ import annotations

import copy
import json
import math
import re
import sys
import warnings
from pathlib import Path

import numpy as np

__all__ = [
    "MechanismError", "SpecError", "SteadyStateError", "SingularError",
    "simple", "sequence", "Given", "Model", "Result", "parse_var", "block_jacobian",
    "ge_solve", "decompose", "input_accounting", "no_anticipation", "feedback_rounds",
    "horizon_check", "shapley", "modal_analysis", "describe", "percent_deviation",
    "max_rel_diff", "write_csv", "selftest",
]


class MechanismError(Exception):
    """Base class for errors raised by this toolkit."""


class SpecError(MechanismError):
    """The behavioral DAG and the block functions do not fit together."""


class SteadyStateError(MechanismError):
    """The steady state could not be evaluated or solved."""


class SingularError(MechanismError):
    """The equilibrium system has no unique first-order solution at this horizon."""


_VAR = re.compile(r"^\s*([^()\s]+)\s*(?:\(\s*([+-]?\d+)\s*\))?\s*$")


def parse_var(s):
    m = _VAR.match(str(s))
    if not m:
        raise SpecError(f"cannot parse variable '{s}' (expected e.g. K, K(-1), r(+1))")
    return m.group(1), (int(m.group(2)) if m.group(2) else 0)


def _key(base, shift):
    return base if shift == 0 else f"{base}({shift:+d})"


# ---------------------------------------------------------------------------
# Blocks
# ---------------------------------------------------------------------------

def simple(fn):
    """Mark fn(x, p) -> {output: value} as a simple block (the default for functions)."""
    fn._mech_kind = "simple"
    return fn


def sequence(fn=None, *, steady_state=None):
    """Mark fn(paths, p) -> {output: path} as a sequence block. Its steady state is read
    from constant input paths unless steady_state(x, p) -> {output: value} is given
    (needed when a finite horizon makes the output path non-constant)."""
    def mark(f):
        f._mech_kind = "sequence"
        f._mech_steady_state = steady_state
        return f
    return mark(fn) if fn is not None else mark


class Given:
    """A block given by its steady-state outputs and Jacobians: {(output, input): matrix},
    each a T x T array or a function of T returning one. Missing pairs are zero."""
    _mech_kind = "given"

    def __init__(self, steady, jacobians):
        self.steady = dict(steady)
        self.jacobians = dict(jacobians)

    def jacobian(self, output, inp, T):
        J = self.jacobians.get((output, inp))
        if J is None:
            return None
        J = np.asarray(J(T) if callable(J) else J, dtype=float)
        if J.shape != (T, T):
            raise SpecError(f"Jacobian ({output}, {inp}) has shape {J.shape}, not ({T}, {T})")
        return J


def _kind(obj):
    return getattr(obj, "_mech_kind", "simple")


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------

class Model:
    """A behavioral DAG with block functions and parameters."""

    def __init__(self, spec, blocks, params=None):
        if isinstance(spec, (str, Path)):
            spec = json.loads(Path(spec).read_text())
        self.spec = spec
        self.fns = dict(blocks)
        self.params = dict(params or {})
        self.title = spec.get("title", "")
        try:
            self.exogenous = list(spec.get("exogenous", []))
            self.unknowns = list(spec["unknowns"])
            self.targets = list(spec["targets"])
            spec_blocks = spec["blocks"]
        except KeyError as exc:
            raise SpecError(f"spec has no '{exc.args[0]}'") from None
        self.parameters = set(spec.get("parameters", []))
        self.pairing = dict(spec.get("equilibrium") or {})
        self.blocks, self.producer = {}, {}
        for b in spec_blocks:
            name = b["name"]
            ins = [(_key(*parse_var(s)), *parse_var(s)) for s in b.get("inputs", [])]
            outs = [parse_var(o)[0] for o in b["outputs"]]
            self.blocks[name] = {"inputs": ins, "outputs": outs, "note": b.get("note", "")}
            for o in outs:
                if o in self.producer:
                    raise SpecError(f"'{o}' is an output of both '{self.producer[o]}' and '{name}'")
                self.producer[o] = name
        self._check()
        self.order = self._toposort()
        self.variables = (self.exogenous + self.unknowns
                          + [o for b in self.order for o in self.blocks[b]["outputs"]])

    def _check(self):
        errors = []
        missing = [b for b in self.blocks if b not in self.fns]
        extra = [b for b in self.fns if b not in self.blocks]
        if missing:
            errors.append("no function for block(s) " + ", ".join(missing))
        if extra:
            errors.append("function(s) for block(s) not in the spec: " + ", ".join(extra))
        sources = set(self.exogenous) | set(self.unknowns) | self.parameters
        for name, blk in self.blocks.items():
            for key, base, _ in blk["inputs"]:
                if base in blk["outputs"]:
                    errors.append(f"block '{name}' uses its own output '{base}' ('{key}')")
                elif base not in sources and base not in self.producer:
                    errors.append(f"input '{key}' of block '{name}' is not an unknown, an "
                                  "exogenous input, a parameter or an output of another block")
        for t in self.targets:
            if t not in self.producer:
                errors.append(f"target '{t}' is not an output of any block")
        if len(self.unknowns) != len(self.targets):
            errors.append(f"{len(self.unknowns)} unknowns but {len(self.targets)} targets")
        if self.pairing:
            if set(self.pairing) != set(self.targets) or \
                    sorted(self.pairing.values()) != sorted(self.unknowns):
                errors.append("'equilibrium' must pair every target with a different unknown")
        if errors:
            raise SpecError("; ".join(errors))

    def _toposort(self):
        preds = {n: {self.producer[base] for _, base, _ in blk["inputs"]
                     if base in self.producer and self.producer[base] != n}
                 for n, blk in self.blocks.items()}
        order, done = [], set()
        while len(order) < len(preds):
            ready = [n for n in preds if n not in done and preds[n] <= done]
            if not ready:
                raise SpecError("cycle among blocks: " + ", ".join(n for n in preds if n not in done))
            for n in ready:
                order.append(n)
                done.add(n)
        return order

    # -- variants ------------------------------------------------------------

    def with_params(self, **updates):
        """The same model with some parameters changed."""
        return Model(self.spec, self.fns, {**self.params, **updates})

    def replace(self, name, fn, inputs=None, outputs=None, note=None):
        """The model with block `name` replaced by fn (and, if given, new inputs/outputs)."""
        spec = copy.deepcopy(self.spec)
        for b in spec["blocks"]:
            if b["name"] == name:
                if inputs is not None:
                    b["inputs"] = list(inputs)
                if outputs is not None:
                    b["outputs"] = list(outputs)
                if note is not None:
                    b["note"] = note
                break
        else:
            raise SpecError(f"no block '{name}'")
        return Model(spec, {**self.fns, name: fn}, self.params)

    # -- steady state --------------------------------------------------------

    def evaluate(self, values=None, horizon=10):
        """All variables at the steady state, given the unknowns and exogenous inputs.
        values=None sets them all to zero (models written in deviations)."""
        if values is None:
            values = {v: 0.0 for v in self.exogenous + self.unknowns}
        val = {}
        for v in self.exogenous + self.unknowns:
            if v not in values:
                raise SteadyStateError(f"no steady-state value for '{v}'")
            val[v] = float(values[v])
        for b in self.order:
            val.update(self._steady_block(b, val, horizon))
        return val

    def _steady_block(self, b, val, horizon):
        return _steady_of(b, self.blocks[b], self.fns[b], val, self.params, self.parameters,
                          horizon)

    def residuals(self, ss):
        """Target values at a steady state (zero in equilibrium)."""
        return {t: ss[t] for t in self.targets}

    def solve_steady_state(self, guess, exogenous=None, tol=1e-10, maxit=100):
        """Solve the targets for the unknowns, given exogenous steady-state values."""
        exo = {z: 0.0 for z in self.exogenous}
        exo.update(exogenous or {})
        names = self.unknowns

        def resid(u):
            val = self.evaluate({**exo, **dict(zip(names, u))})
            return np.array([val[t] for t in self.targets])

        u = np.array([float(guess[k]) for k in names])
        f = resid(u)
        for _ in range(maxit):
            if np.abs(f).max() < tol:
                return self.evaluate({**exo, **dict(zip(names, u))})
            J = np.empty((len(f), len(u)))
            for j in range(len(u)):
                step = 1e-7 * max(1.0, abs(u[j]))
                up, um = u.copy(), u.copy()
                up[j] += step
                um[j] -= step
                J[:, j] = (resid(up) - resid(um)) / (2 * step)
            try:
                du = np.linalg.solve(J, -f)
            except np.linalg.LinAlgError:
                break
            lam = 1.0
            while lam > 1e-6:
                try:
                    f_new = resid(u + lam * du)
                    if np.all(np.isfinite(f_new)) and np.abs(f_new).max() < np.abs(f).max():
                        break
                except (ValueError, ZeroDivisionError, FloatingPointError):
                    pass
                lam /= 2
            else:
                break
            u, f = u + lam * du, f_new
        try:
            from scipy.optimize import root
            sol = root(resid, u, tol=tol)
            if sol.success and np.abs(resid(sol.x)).max() < 10 * tol:
                return self.evaluate({**exo, **dict(zip(names, sol.x))})
        except ImportError:
            pass
        raise SteadyStateError(f"no steady state found from the guess; largest target "
                               f"residual {np.abs(f).max():.2e}")

    # -- Jacobians -----------------------------------------------------------

    def jacobians(self, ss, T, h=1e-6):
        """{block: {output: {input: T x T}}}: d output_t / d input_s at the steady state.
        Inputs with several shifts (x, x(+1)) are summed into one matrix per input. Every
        input of a block has a matrix, zero where the output does not respond (as for
        phi_y = 0), so code can index any edge of the DAG at any parameter values."""
        return {b: self._jacobian(b, ss, T, h) for b in self.order}

    def _jacobian(self, b, ss, T, h):
        return _jacobian_of(self.blocks[b], self.fns[b], ss, T, h, self.params, self.parameters)


def _arg(base, val, params, parameters):
    if base in parameters:
        if base not in params:
            raise SpecError(f"parameter '{base}' has no value")
        return params[base]
    return val[base]


def _steady_of(name, blk, fn, val, params, parameters, horizon=10):
    """Steady-state outputs of one block, given steady-state values of its inputs."""
    kind = _kind(fn)
    if kind == "given":
        out = fn.steady
    elif kind == "sequence":
        x = {base: val[base] for _, base, _ in blk["inputs"] if base not in parameters}
        if fn._mech_steady_state is not None:
            out = fn._mech_steady_state(x, params)
        else:
            res = fn({k: np.full(horizon, v) for k, v in x.items()}, params)
            out = {}
            for o in blk["outputs"]:
                path = np.asarray(res[o], dtype=float)
                if np.ptp(path) > 1e-9 * (1.0 + np.abs(path).max()):
                    raise SteadyStateError(
                        f"sequence block '{name}' returns a non-constant '{o}' for constant "
                        "steady-state inputs; give it steady_state=... in @sequence")
                out[o] = path[0]
    else:
        out = fn({key: _arg(base, val, params, parameters) for key, base, _ in blk["inputs"]},
                 params)
    missing = [o for o in blk["outputs"] if o not in out]
    if missing:
        raise SpecError(f"block '{name}' did not return {', '.join(missing)}")
    return {o: float(out[o]) for o in blk["outputs"]}


def _jacobian_of(blk, fn, ss, T, h, params, parameters):
    """{output: {input: T x T}} for one block at the steady state ss."""
    outs = blk["outputs"]
    J = {o: {} for o in outs}
    bases = list(dict.fromkeys(base for _, base, _ in blk["inputs"] if base not in parameters))
    kind = _kind(fn)
    if kind == "given":
        for o in outs:
            for i in bases:
                M = fn.jacobian(o, i, T)
                J[o][i] = np.zeros((T, T)) if M is None else M
    elif kind == "simple":
        x0 = {key: _arg(base, ss, params, parameters) for key, base, _ in blk["inputs"]}
        for key, base, shift in blk["inputs"]:
            if base in parameters:
                continue
            step = h * max(1.0, abs(ss[base]))
            fp = fn({**x0, key: x0[key] + step}, params)
            fm = fn({**x0, key: x0[key] - step}, params)
            for o in outs:
                d = (fp[o] - fm[o]) / (2 * step)
                J[o][base] = J[o].get(base, 0.0) + d * np.eye(T, k=shift)
    else:
        base_paths = {i: np.full(T, ss[i]) for i in bases}
        for i in bases:
            step = h * max(1.0, abs(ss[i]))
            cols = {o: np.zeros((T, T)) for o in outs}
            for s in range(T):
                up, dn = base_paths[i].copy(), base_paths[i].copy()
                up[s] += step
                dn[s] -= step
                fp = fn({**base_paths, i: up}, params)
                fm = fn({**base_paths, i: dn}, params)
                for o in outs:
                    cols[o][:, s] = (np.asarray(fp[o], float) - np.asarray(fm[o], float)) / (2 * step)
            for o in outs:
                J[o][i] = cols[o]
    return J


def block_jacobian(fn, inputs, outputs, ss, T, params=None, parameters=(), h=1e-6):
    """Jacobians {output: {input: T x T}} of a block that need not belong to a model: fn is
    a simple, sequence or Given block, inputs and outputs are written as in a spec, ss
    holds steady-state values of the inputs. Use it to account for general-equilibrium
    paths with a decision rule the solved DAG does not contain (input_accounting(jac=...))."""
    blk = {"inputs": [(_key(*parse_var(i)), *parse_var(i)) for i in inputs],
           "outputs": [parse_var(o)[0] for o in outputs]}
    return _jacobian_of(blk, fn, ss, T, h, dict(params or {}), set(parameters))


# ---------------------------------------------------------------------------
# General equilibrium and decompositions
# ---------------------------------------------------------------------------

class Result:
    """A first-order equilibrium response. paths[v] is the total response of every
    variable; direct[v] its response to the shocks with all unknowns held at the steady
    state; via[u][v] its response to the equilibrium path of unknown u alone; dU[u] that
    path. direct[v] + sum_u via[u][v] = paths[v]."""

    def __init__(self, **kw):
        self.__dict__.update(kw)


def _path(x, T):
    """A shock path of length T: a function gets t = 0..T-1 and may return a constant (a
    permanent change); an array shorter than T is padded with zeros."""
    if callable(x):
        p = np.asarray(x(np.arange(T)), dtype=float)
        if p.size != 1 and p.shape != (T,):
            raise SpecError(f"a shock function must return a constant or an array of length "
                            f"T = {T}, not shape {p.shape}")
        return np.broadcast_to(p.ravel(), (T,)).copy()
    p = np.asarray(x, dtype=float).ravel()
    return np.concatenate([p, np.zeros(T - p.size)]) if p.size < T else p[:T]


def _forward(model, jac, seeds):
    """Propagate seeds {variable: T x k} through the blocks in order."""
    vals = dict(seeds)
    for b in model.order:
        for o in model.blocks[b]["outputs"]:
            acc = None
            for i, J in jac[b][o].items():
                if i in vals:
                    term = J @ vals[i]
                    acc = term if acc is None else acc + term
            if acc is not None:
                vals[o] = acc
    return vals


def _modify(model, jac, modify):
    """Apply {(block, input[, output]): 'cut' | 'no_anticipation' | 'anticipation_only' |
    function J -> J} to a copy of the Jacobians."""
    if not modify:
        return jac
    new = {b: {o: dict(d) for o, d in outs.items()} for b, outs in jac.items()}
    for key, how in modify.items():
        b, i = key[0], key[1]
        if b not in new:
            raise SpecError(f"modify: no block '{b}'")
        outs = [key[2]] if len(key) > 2 else list(new[b])
        hit = False
        for o in outs:
            if o not in new[b]:
                raise SpecError(f"modify: block '{b}' has no output '{o}'")
            if i not in new[b][o]:
                continue
            hit = True
            J = new[b][o][i]
            if how == "cut":
                new[b][o][i] = np.zeros_like(J)
            elif how == "no_anticipation":
                new[b][o][i] = no_anticipation(J)
            elif how == "anticipation_only":
                new[b][o][i] = J - no_anticipation(J)
            elif callable(how):
                new[b][o][i] = np.asarray(how(J), dtype=float)
            else:
                raise SpecError(f"modify: unknown modification '{how}'")
        if not hit:
            raise SpecError(f"modify: block '{b}' has no input '{i}'")
    return new


def ge_solve(model, ss, shocks, T, jac=None, modify=None, h=1e-6):
    """First-order general-equilibrium response to exogenous paths.

    shocks: {exogenous: path, or function of the array t = 0..T-1}; a path shorter than T
    is padded with zeros, a function that returns a constant is a permanent change. jac:
    Jacobians from model.jacobians (computed if None). modify: Jacobian changes for counterfactuals, re-equilibrated (see _modify).
    Solves H_U dU = -H_Z dZ and decomposes every variable's response."""
    if jac is None:
        jac = model.jacobians(ss, T, h)
    jac = _modify(model, jac, modify)
    U, tg = model.unknowns, model.targets
    n = len(U)
    dZ = {}
    for z, x in shocks.items():
        if z not in model.exogenous:
            raise SpecError(f"'{z}' is not an exogenous input")
        dZ[z] = _path(x, T)
    direct = _forward(model, jac, {z: p.reshape(T, 1) for z, p in dZ.items()})
    HZ = np.concatenate([direct.get(t, np.zeros((T, 1))) for t in tg])[:, 0]
    HU = np.zeros((n * T, n * T))
    for j, u in enumerate(U):
        v = _forward(model, jac, {u: np.eye(T)})
        for i, t in enumerate(tg):
            if t in v:
                HU[i * T:(i + 1) * T, j * T:(j + 1) * T] = v[t]
    singular = SingularError("H_U is singular: the equilibrium conditions do not pin down the "
                             "unknowns. Did a cut or replacement remove what determines one of "
                             "them (such as the unknown's own entry in its condition)?")
    try:
        x = np.linalg.solve(HU, -HZ)
    except np.linalg.LinAlgError:
        raise singular from None
    if not np.all(np.isfinite(x)) or \
            np.linalg.norm(HU @ x + HZ) > 1e-6 * max(np.linalg.norm(HZ), 1e-300):
        raise singular
    cond = None
    if n * T <= 1000:                    # cheap enough to check on every solve
        smin, smax = _smin(HU)
        cond = smax / max(smin, 1e-300)
        if cond > 1e12:
            warnings.warn(f"H_U is ill-conditioned (condition number {cond:.1e}): the "
                          "equilibrium may be indeterminate, or a block has a unit root; "
                          "run horizon_check")
    dU = {u: x[j * T:(j + 1) * T] for j, u in enumerate(U)}
    via = {}
    for u in U:
        v = _forward(model, jac, {u: dU[u].reshape(T, 1)})
        via[u] = {k: a[:, 0] for k, a in v.items()}
    direct = {k: a[:, 0] for k, a in direct.items()}
    paths = {}
    for var in model.variables:
        tot = direct.get(var, np.zeros(T)).copy()
        for u in U:
            if var in via[u]:
                tot = tot + via[u][var]
        paths[var] = tot
    return Result(model=model, ss=ss, T=T, shocks=dZ, jac=jac, modify=modify, H_U=HU, H_Z=HZ,
                  dU=dU, direct=direct, via=via, paths=paths, cond=cond)


def decompose(res, var):
    """Split a response into the direct effect (unknowns held at the steady state) and one
    channel per unknown (its equilibrium path, the shocks held fixed). The pieces add up
    exactly. An unknown u is decomposed through its paired condition written as u = F:
    the channel of u itself is then its effect through F, e.g. expected future values."""
    m, T = res.model, res.T
    zero = np.zeros(T)
    if var in m.unknowns:
        if not m.pairing:
            raise MechanismError(f"'{var}' is an unknown: decomposing it needs the pairing")
        t = {u: tt for tt, u in m.pairing.items()}[var]
        direct = res.direct.get(t, zero)
        via = {u: res.via[u].get(t, zero).copy() for u in m.unknowns}
        via[var] = via[var] + res.dU[var]
    else:
        direct = res.direct.get(var, zero)
        via = {u: res.via[u].get(var, zero) for u in m.unknowns}
    total = res.paths[var]
    err = float(np.abs(direct + sum(via.values()) - total).max())
    return {"total": total, "direct": direct, "via": via, "error": err}


def no_anticipation(J):
    """The Jacobian agents would have if every change in the input were a surprise when it
    happens: lower-triangular Toeplitz from the first column, J_na[t, s] = J[t - s, 0]."""
    J = np.asarray(J, dtype=float)
    T = J.shape[0]
    lag = np.subtract.outer(np.arange(T), np.arange(J.shape[1]))
    return np.where(lag >= 0, J[np.clip(lag, 0, T - 1), 0], 0.0)


def input_accounting(res, block, output=None, jac=None, total=None):
    """A block output's response by input, at the equilibrium paths: J[o][i] @ path_i,
    each split into the part agents would show if every change were a surprise and the
    anticipation part. By default the block is one of the solved model's; with
    jac=block_jacobian(...) it is any block whose inputs are variables of the model, e.g.
    a household decision rule evaluated on the paths of a model solved with its Euler
    equation. error compares the sum with `total` (default: the output's path)."""
    if jac is None:
        outs = res.model.blocks[block]["outputs"]
        jac = res.jac[block]
    else:
        outs = list(jac)
    if output is None:
        if len(outs) != 1:
            raise MechanismError(f"block '{block}' has outputs {outs}: name one")
        output = outs[0]
    parts, acc = {}, np.zeros(res.T)
    for i, J in jac[output].items():
        if i not in res.paths:
            raise MechanismError(f"input '{i}' of block '{block}' is not a variable of the model")
        c = J @ res.paths[i]
        s = no_anticipation(J) @ res.paths[i]
        parts[i] = {"total": c, "surprise": s, "anticipation": c - s}
        acc = acc + c
    if total is None:
        total = res.paths.get(output)
    err = None if total is None else float(np.abs(acc - total).max())
    return {"output": output, "inputs": parts, "sum": acc, "total": total, "error": err}


def feedback_rounds(res, K=12, variables=()):
    """Rounds of general-equilibrium feedback. With each target written as F - u = 0 for
    its paired unknown u, U = G(U, Z) and dU = sum_k G_U^k G_Z dZ: round 0 moves each
    unknown by the direct impulse to its condition, round k feeds round k-1 back.
    Returns the rounds of the unknowns (and of `variables`, whose own direct effect is
    kept apart), the remainder after K rounds and its share of the total, the norm of
    each round and the contraction (norm of the last round over the one before). Judge
    convergence by these, not by the spectral radius of G_U: for forward-looking blocks
    the eigenvalues of the truncated matrix say little about how the rounds shrink."""
    m, T = res.model, res.T
    if not m.pairing:
        raise MechanismError("feedback rounds need the equilibrium pairing")
    U, n = m.unknowns, len(m.unknowns)
    cond_of = {u: t for t, u in m.pairing.items()}
    rows = [m.targets.index(cond_of[u]) for u in U]
    GU = np.vstack([res.H_U[r * T:(r + 1) * T] for r in rows]) + np.eye(n * T)
    GZ = np.concatenate([res.H_Z[r * T:(r + 1) * T] for r in rows])
    total = np.concatenate([res.dU[u] for u in U])
    rounds = [GZ]
    for _ in range(1, K):
        rounds.append(GU @ rounds[-1])
    rem = total - sum(rounds)
    split = lambda x: {u: x[j * T:(j + 1) * T] for j, u in enumerate(U)}
    norms = [float(np.linalg.norm(r)) for r in rounds]
    out = {"rounds": [split(r) for r in rounds], "remainder": split(rem),
           "remaining_share": float(np.linalg.norm(rem) / max(np.linalg.norm(total), 1e-300)),
           "round_norms": norms,
           "contraction": norms[-1] / norms[-2] if K > 1 and norms[-2] > 0 else None,
           "variables": {}}
    for v in variables:
        rr = []
        for r in rounds:
            f = _forward(m, res.jac, {u: x.reshape(T, 1) for u, x in split(r).items()})
            rr.append(f[v][:, 0] if v in f else np.zeros(T))
        direct = res.direct.get(v, np.zeros(T))
        out["variables"][v] = {"direct": direct, "rounds": rr,
                               "remainder": res.paths[v] - direct - sum(rr)}
    return out


def _smin(H):
    s = np.linalg.svd(H, compute_uv=False)
    return float(s[-1]), float(s[0])


def horizon_check(model, ss, shocks, T, T2=None, modify=None, h=1e-6, max_size=4000):
    """Is a (counterfactual) equilibrium well posed at this horizon? Solves at T and T2
    (default 1.5 T) and reports two things.

    response_change: the largest change in the first T/2 periods of any response or of
    any of its components (the direct effect, the channels), relative to the largest of
    them. Above 1e-4, T is too short. Components matter for permanent changes: the total
    of a determinate model is right long before T, but a forward-looking block's direct
    response misses what lies beyond T, and a channel absorbs the difference.
    smin_ratio: how much the smallest singular value of H_U falls from T to T2. It
    settles when the equilibrium is determinate; it keeps falling when the inverse is
    unbounded (indeterminacy, or a block with a unit root), even if the truncated solve
    returns a clean-looking, horizon-independent answer. A fall like a low power of the
    horizon, up to (T2/T)^2, comes from unit roots that still converge (a forward-summed
    Euler equation) and is fine; beyond it the fall is exponential, the system is
    ill-posed, and its solution must not be interpreted. Computed with horizons scaled
    down if the system exceeds max_size."""
    T2 = T2 or (3 * T) // 2
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            a = ge_solve(model, ss, shocks, T, modify=modify, h=h)
            b = ge_solve(model, ss, shocks, T2, modify=modify, h=h)
        except SingularError:
            return {"ok": False, "response_change": math.nan, "smin": (0.0, 0.0),
                    "smin_ratio": math.inf, "smin_ratio_limit": max(2.0, (T2 / T) ** 2),
                    "message": "ill-posed: H_U is singular, so the equilibrium conditions do "
                               "not pin down the unknowns (an indeterminate model, or a cut or "
                               "replacement that removed what determines an unknown). Do not "
                               "interpret this solution"}
        k = T // 2

        def pieces(r):               # every response and every component of it
            out = [r.paths[v] for v in model.variables]
            out += [r.direct[v] for v in sorted(r.direct)]
            out += [r.via[u][v] for u in model.unknowns for v in sorted(r.via[u])]
            return out

        pa, pb = pieces(a), pieces(b)
        scale = max(max(float(np.abs(y[:k]).max()) for y in pb), 1e-300)
        change = max(float(np.abs(x[:k] - y[:k]).max()) for x, y in zip(pa, pb)) / scale
        n = len(model.unknowns)
        if n * T2 <= max_size:
            Hs, growth = (a.H_U, b.H_U), T2 / T
        else:
            t1 = max(20, int(max_size / (1.5 * n)))
            Hs = tuple(ge_solve(model, ss, shocks, tt, modify=modify, h=h).H_U
                       for tt in (t1, (3 * t1) // 2))
            growth = ((3 * t1) // 2) / t1
    (s1, _), (s2, top) = _smin(Hs[0]), _smin(Hs[1])
    ratio = s1 / max(s2, 1e-300)
    limit = max(2.0, growth ** 2)
    ok = change < 1e-4 and ratio < limit and s2 > 1e-13 * top
    if ok:
        msg = "well posed: the responses and the smallest singular value of H_U settle"
    elif ratio >= limit or s2 <= 1e-13 * top:
        msg = (f"ill-posed: the smallest singular value of H_U falls by {ratio:.1e} as the horizon "
               "grows (unbounded inverse). Either the equilibrium is indeterminate, or a block "
               "has a unit root (a representative household's decision rule with beta(1+r) = 1: "
               "solve with its Euler equation and use the decision rule for accounting). Do not "
               "interpret this solution")
    else:
        msg = (f"horizon too short: responses or their components change by {change:.1e} "
               "as the horizon grows; raise T (a permanent change needs a T long enough "
               "that forward-looking blocks discount what lies beyond it to nothing)")
    return {"ok": ok, "response_change": change, "smin": (s1, s2), "smin_ratio": ratio,
            "smin_ratio_limit": limit, "message": msg}


# ---------------------------------------------------------------------------
# Attribution, modes, summaries
# ---------------------------------------------------------------------------

def shapley(players, value):
    """Exact Shapley values. value(frozenset of players) -> number or array (e.g. an IRF);
    evaluated once per subset (2^n times). Returns phi per player, the value of the empty
    and of the full set; sum(phi) = full - empty."""
    players = list(players)
    n = len(players)
    if n > 16:
        raise MechanismError(f"{n} players need 2^{n} evaluations: group them")
    cache = {}

    def v(mask):
        if mask not in cache:
            cache[mask] = np.asarray(value(frozenset(players[i] for i in range(n) if mask >> i & 1)),
                                     dtype=float)
        return cache[mask]

    w = [math.factorial(k) * math.factorial(n - k - 1) / math.factorial(n) for k in range(n)]
    phi = {p: 0.0 for p in players}
    for mask in range(1 << n):
        k = bin(mask).count("1")
        for i in range(n):
            if not mask >> i & 1:
                phi[players[i]] = phi[players[i]] + w[k] * (v(mask | 1 << i) - v(mask))
    return {"phi": phi, "empty": v(0), "full": v((1 << n) - 1)}


def modal_analysis(P, names=None, tol=1e-9):
    """Modes of x_t = P x_{t-1} + ...: eigenvalues, half-lives, periods, and participation
    factors |v_ik w_ki| (normalized to sum to one) saying which variables own each mode.
    Complex pairs are merged; modes with |eigenvalue| < tol are skipped."""
    P = np.asarray(P, dtype=float)
    n = P.shape[0]
    names = list(names) if names is not None else [f"x{i}" for i in range(n)]
    lam, V = np.linalg.eig(P)
    try:
        W = np.linalg.inv(V)
    except np.linalg.LinAlgError:
        raise MechanismError("the transition matrix is not diagonalizable") from None
    if np.linalg.cond(V) > 1e10:
        warnings.warn("nearly dependent eigenvectors: participation factors are unreliable")
    modes, used = [], set()
    for k in np.argsort(-np.abs(lam)):
        if k in used or abs(lam[k]) < tol:
            continue
        ks = [k]
        if abs(lam[k].imag) > tol:
            rest = [j for j in range(n) if j not in used and j != k]
            ks.append(min(rest, key=lambda j: abs(lam[j] - np.conj(lam[k]))))
        used.update(ks)
        part = sum(np.abs(V[:, j] * W[j, :]) for j in ks)
        part = part / part.sum()
        mod = float(abs(lam[k]))
        angle = float(abs(np.angle(lam[k])))
        modes.append({
            "eigenvalue": complex(lam[k]) if len(ks) == 2 else float(lam[k].real),
            "modulus": mod,
            "half_life": math.log(0.5) / math.log(mod) if 0 < mod < 1 else math.inf,
            "period": 2 * math.pi / angle if angle > tol else None,
            "participation": dict(sorted(zip(names, map(float, part)), key=lambda kv: -kv[1])),
        })
    return modes


def describe(x):
    """Impact, peak, peak period, cumulative sum and half-life (periods from the peak until
    the response first falls to half of it; None if it does not within the path)."""
    x = np.asarray(x, dtype=float)
    k = int(np.argmax(np.abs(x)))
    half = None
    if x[k] != 0:
        below = np.nonzero(np.abs(x[k:]) <= abs(x[k]) / 2)[0]
        half = int(below[0]) if below.size else None
    return {"impact": float(x[0]), "peak": float(x[k]), "peak_period": k,
            "cumulative": float(x.sum()), "half_life": half}


def percent_deviation(path, steady_value):
    return 100.0 * np.asarray(path, dtype=float) / steady_value


def max_rel_diff(a, b):
    """max |a - b| relative to max |b|."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    return float(np.abs(a - b).max() / max(np.abs(b).max(), 1e-300))


def write_csv(path, columns):
    """Write {name: path} as CSV with a leading period column t."""
    names = list(columns)
    data = np.column_stack([np.asarray(columns[c], dtype=float) for c in names])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = ["t," + ",".join(names)]
    rows += [f"{t}," + ",".join(f"{v:.10g}" for v in row) for t, row in enumerate(data)]
    path.write_text("\n".join(rows) + "\n")


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------

def _nk_spec(solved=False):
    if solved:
        return {"title": "NK, solved blocks", "exogenous": ["m"], "unknowns": ["x"],
                "targets": ["goods"], "equilibrium": {"goods": "x"},
                "blocks": [
                    {"name": "pricing", "inputs": ["x"], "outputs": ["pi"]},
                    {"name": "policy", "inputs": ["pi", "x", "m"], "outputs": ["i"]},
                    {"name": "fisher", "inputs": ["i", "pi(+1)"], "outputs": ["r"]},
                    {"name": "household", "inputs": ["r"], "outputs": ["xd"]},
                    {"name": "goods_market", "inputs": ["xd", "x"], "outputs": ["goods"]}]}
    return {"title": "NK, behavioral", "exogenous": ["m"], "unknowns": ["x", "pi"],
            "targets": ["goods", "nkpc"], "equilibrium": {"goods": "x", "nkpc": "pi"},
            "blocks": [
                {"name": "policy", "inputs": ["pi", "x", "m"], "outputs": ["i"]},
                {"name": "fisher", "inputs": ["i", "pi(+1)"], "outputs": ["r"]},
                {"name": "household", "inputs": ["x(+1)", "r"], "outputs": ["xd"]},
                {"name": "pricing", "inputs": ["pi(+1)", "x"], "outputs": ["pis"]},
                {"name": "goods_market", "inputs": ["xd", "x"], "outputs": ["goods"]},
                {"name": "phillips", "inputs": ["pis", "pi"], "outputs": ["nkpc"]}]}


def _nk_blocks(solved=False):
    policy = simple(lambda x, p: {"i": p["phi_pi"] * x["pi"] + p["phi_x"] * x["x"] + x["m"]})
    fisher = simple(lambda x, p: {"r": x["i"] - x["pi(+1)"]})
    goods = simple(lambda x, p: {"goods": x["xd"] - x["x"]})
    if not solved:
        return {"policy": policy, "fisher": fisher, "goods_market": goods,
                "household": simple(lambda x, p: {"xd": x["x(+1)"] - x["r"] / p["sigma"]}),
                "pricing": simple(lambda x, p: {"pis": p["beta"] * x["pi(+1)"] + p["kappa"] * x["x"]}),
                "phillips": simple(lambda x, p: {"nkpc": x["pis"] - x["pi"]})}

    @sequence
    def household(paths, p):        # Euler equation solved forward: x_t = -sum_k r_{t+k} / sigma
        return {"xd": -np.cumsum(paths["r"][::-1])[::-1] / p["sigma"]}

    @sequence
    def pricing(paths, p):          # Calvo pricing solved forward: pi_t = kappa sum_k beta^k x_{t+k}
        x, out, acc = paths["x"], np.zeros(len(paths["x"])), 0.0
        for t in range(len(x) - 1, -1, -1):
            acc = p["kappa"] * x[t] + p["beta"] * acc
            out[t] = acc
        return {"pi": out}

    return {"policy": policy, "fisher": fisher, "goods_market": goods,
            "household": household, "pricing": pricing}


def selftest(verbose=True):
    """Check the toolkit on models with known answers. Returns True if all checks pass."""
    results = []

    def check(name, ok, detail=""):
        results.append(bool(ok))
        if verbose:
            print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))

    # 1. Keynesian cross: Y = mpc Y + G, multiplier 1 / (1 - mpc), rounds mpc^k
    spec = {"title": "Keynesian cross", "exogenous": ["G"], "unknowns": ["Y"],
            "targets": ["goods"], "equilibrium": {"goods": "Y"},
            "blocks": [{"name": "household", "inputs": ["Y"], "outputs": ["C"]},
                       {"name": "goods_market", "inputs": ["C", "G", "Y"], "outputs": ["goods"]}]}
    kc = Model(spec, {"household": lambda x, p: {"C": p["mpc"] * x["Y"]},
                      "goods_market": lambda x, p: {"goods": x["C"] + x["G"] - x["Y"]}},
               {"mpc": 0.6})
    T = 60
    dG = 0.8 ** np.arange(T)
    res = ge_solve(kc, kc.evaluate(), {"G": dG}, T)
    check("Keynesian cross: multiplier 2.5", max_rel_diff(res.paths["Y"], 2.5 * dG) < 1e-8,
          f"error {max_rel_diff(res.paths['Y'], 2.5 * dG):.1e}")
    rd = feedback_rounds(res, K=60)
    ok = abs(rd["contraction"] - 0.6) < 1e-8 and rd["remaining_share"] < 1e-12 and all(
        max_rel_diff(rd["rounds"][k]["Y"], 0.6 ** k * dG) < 1e-8 for k in range(5))
    check("Keynesian cross: round k = 0.6^k dG", ok,
          f"contraction {rd['contraction']:.6f}, remaining share {rd['remaining_share']:.1e}")
    dY = decompose(res, "Y")
    check("Keynesian cross: Y = impulse dG + induced consumption 1.5 dG",
          max_rel_diff(dY["direct"], dG) < 1e-8 and max_rel_diff(dY["via"]["Y"], 1.5 * dG) < 1e-8)

    # 2. Three-equation NK, behavioral DAG with simple blocks, against the closed form
    p = {"sigma": 1.0, "beta": 0.99, "kappa": 0.1, "phi_pi": 1.5, "phi_x": 0.125}
    rho, T = 0.5, 300
    t = np.arange(T)
    dm = 0.25 * rho ** t

    def closed(q):
        lam = 1 / ((1 - q["beta"] * rho) * (q["sigma"] * (1 - rho) + q["phi_x"])
                   + q["kappa"] * (q["phi_pi"] - rho))
        return -(1 - q["beta"] * rho) * lam * dm, -q["kappa"] * lam * dm

    nk = Model(_nk_spec(), _nk_blocks(), p)
    ss = nk.evaluate()
    res = ge_solve(nk, ss, {"m": dm}, T)
    x_cf, pi_cf = closed(p)
    err = max(max_rel_diff(res.paths["x"][:100], x_cf[:100]),
              max_rel_diff(res.paths["pi"][:100], pi_cf[:100]))
    check("NK: GE response = closed form", err < 1e-7, f"error {err:.1e}")
    errs = [decompose(res, v)["error"] for v in nk.variables]
    check("NK: decompositions add up for every variable", max(errs) < 1e-10,
          f"largest error {max(errs):.1e}")
    dx = decompose(res, "x")
    ok = max_rel_diff(dx["direct"], -dm / p["sigma"]) < 1e-8
    check("NK: direct effect on x of the rate shock = -dm / sigma", ok)
    acc = input_accounting(res, "household")
    ok = (np.abs(acc["inputs"]["x"]["surprise"]).max() < 1e-12
          and np.abs(acc["inputs"]["r"]["anticipation"]).max() < 1e-12 and acc["error"] < 1e-10)
    check("NK: x(+1) in the Euler block is all anticipation, r none", ok)
    cut = ge_solve(nk, ss, {"m": dm}, T, modify={("policy", "x"): "cut"})
    x0, pi0 = closed({**p, "phi_x": 0.0})
    err = max(max_rel_diff(cut.paths["x"][:100], x0[:100]),
              max_rel_diff(cut.paths["pi"][:100], pi0[:100]))
    check("NK: cutting x -> policy re-equilibrates to phi_x = 0", err < 1e-7, f"error {err:.1e}")
    @sequence
    def pih(paths, q):     # household decision rule: Euler equation plus budget constraint
        r, y = paths["r"], paths["x"]
        Tn, b = len(r), q["beta"]
        disc = b ** np.arange(Tn)
        slope = np.concatenate([[0.0], np.cumsum(r[:-1])]) / q["sigma"]
        # The infinite-horizon budget with every input at its steady state beyond T, so
        # consumption stays at c_0 + slope_T after T. Closing it with b_T = 0 instead
        # (dividing by disc.sum()) would scale the income component by 1/(1 - beta^T)
        # and still add up on the equilibrium paths, so no other check would notice.
        tail = b ** Tn * np.sum(r) / q["sigma"] / (1 - b)
        return {"c": (1 - b) * (disc @ (y - slope) - tail) + slope}

    J_pih = block_jacobian(pih, ["r", "x"], ["c"], ss, T, p)
    ok = max_rel_diff(J_pih["c"]["x"][0], (1 - p["beta"]) * p["beta"] ** np.arange(T)) < 1e-6
    check("NK: the decision rule spends (1 - beta) beta^s of income at s on impact "
          "(budget closed with the steady state beyond T, not b_T = 0)", ok)
    kmv = input_accounting(res, "pih", jac=J_pih, total=res.paths["x"])
    share = kmv["inputs"]["r"]["total"][0] / res.paths["x"][0]
    check("NK: the decision rule (with budget constraint) on the equilibrium paths adds up",
          kmv["error"] < 1e-10, f"error {kmv['error']:.1e}; direct (via r) share on impact "
          f"{share:.2f}, via income {1 - share:.2f}")
    hc = horizon_check(nk, ss, {"m": dm}, T)
    check("NK: horizon check passes for active policy", hc["ok"],
          f"response change {hc['response_change']:.1e}, smin ratio {hc['smin_ratio']:.2f}")
    bad = horizon_check(nk.with_params(phi_pi=0.5, phi_x=0.0), ss, {"m": dm}, T)
    check("NK: passive policy (phi_pi = 0.5) flagged as not determinate",
          not bad["ok"] and bad["smin_ratio"] > 1e3,
          f"responses change by only {bad['response_change']:.0e}, but smin falls by "
          f"{bad['smin_ratio']:.0e}")
    real_rate = horizon_check(nk.replace("policy", simple(lambda x, q: {"i": x["pi(+1)"] + x["m"]}),
                                         inputs=["pi(+1)", "m"]), ss, {"m": dm}, T)
    peg = horizon_check(nk.replace("policy", simple(lambda x, q: {"i": x["m"]}), inputs=["m"]),
                        ss, {"m": dm}, T)
    check("NK: a real-rate rule is well posed, an interest-rate peg is not",
          real_rate["ok"] and not peg["ok"],
          f"smin ratios {real_rate['smin_ratio']:.2f} (limit {real_rate['smin_ratio_limit']:.2f}) "
          f"and {peg['smin_ratio']:.0e}")
    flat = nk.with_params(phi_x=0.0).jacobians(ss, 50)["policy"]["i"]
    check("A declared input without effect has a zero Jacobian, not a missing one",
          "x" in flat and not np.any(flat["x"]))
    cut_own = horizon_check(nk, ss, {"m": dm}, T, modify={("goods_market", "x"): "cut"})
    check("NK: a singular H_U is reported as ill-posed, not raised",
          not cut_own["ok"] and cut_own["message"].startswith("ill-posed: H_U is singular"))

    # 3. NK with solved blocks (sequence blocks): same equilibrium
    nks = Model(_nk_spec(solved=True), _nk_blocks(solved=True), p)
    jac = nks.jacobians(nks.evaluate(), T)
    J = jac["pricing"]["pi"]["x"]
    lag = np.subtract.outer(t, t)
    J_true = np.where(lag <= 0, p["kappa"] * p["beta"] ** np.maximum(-lag, 0), 0.0)
    check("Sequence block: finite-difference Jacobian = analytical", np.abs(J - J_true).max() < 1e-8,
          f"error {np.abs(J - J_true).max():.1e}")
    check("no_anticipation: forward pricing Jacobian -> kappa I",
          np.abs(no_anticipation(J) - p["kappa"] * np.eye(T)).max() < 1e-8)
    res_s = ge_solve(nks, nks.evaluate(), {"m": dm}, T, jac=jac)
    err = max(max_rel_diff(res_s.paths["x"][:100], x_cf[:100]),
              max_rel_diff(res_s.paths["pi"][:100], pi_cf[:100]))
    check("NK with solved blocks = closed form", err < 1e-7, f"error {err:.1e}")
    d = decompose(res_s, "x")
    check("NK with solved blocks: decomposition adds up", d["error"] < 1e-10)
    d = decompose(res_s, "xd")
    rate_path = -np.cumsum(dm[::-1])[::-1] / p["sigma"]
    check("NK with solved blocks: direct effect = -(1/sigma) sum_k dm_(t+k), the whole rate path",
          max_rel_diff(d["direct"], rate_path) < 1e-8)
    given = Given(steady={"xd": 0.0}, jacobians={("xd", "r"): jac["household"]["xd"]["r"]})
    res_g = ge_solve(nks.replace("household", given), nks.evaluate(), {"m": dm}, T)
    check("Given block with the same Jacobian = sequence block",
          max_rel_diff(res_g.paths["x"], res_s.paths["x"]) < 1e-12)
    hc = horizon_check(nks, nks.evaluate(), {"m": dm}, 200)
    check("NK with solved blocks: well posed, though the household sums future rates "
          "without discounting", hc["ok"], f"smin ratio {hc['smin_ratio']:.2f}")

    # Permanent change: the total settles long before T, but a forward-looking block's
    # direct response misses beta^T of it, so the components need a longer T
    spec_u = _nk_spec(solved=True)
    spec_u["exogenous"] = ["m", "u"]
    spec_u["blocks"][0]["inputs"] = ["x", "u"]

    @sequence
    def pricing_u(paths, q):        # Calvo pricing with a cost-push term u, solved forward
        x, u, out, acc = paths["x"], paths["u"], np.zeros(len(paths["x"])), 0.0
        for s in range(len(x) - 1, -1, -1):
            acc = q["kappa"] * x[s] + u[s] + q["beta"] * acc
            out[s] = acc
        return {"pi": out}

    nku = Model(spec_u, dict(_nk_blocks(solved=True), pricing=pricing_u), dict(p, phi_pi=3.0))
    ss_u, perm = nku.evaluate(), {"u": lambda s: 0.01}      # a constant: permanent
    d1 = decompose(ge_solve(nku, ss_u, perm, 120), "pi")
    d2 = decompose(ge_solve(nku, ss_u, perm, 180), "pi")
    hc_u = horizon_check(nku, ss_u, perm, 120)
    full = 0.01 / (1 - p["beta"])                           # direct effect with T = infinity
    check("Permanent change: the total settles, the direct effect misses beta^T of itself, "
          "and the horizon check flags it",
          abs(d1["total"][0] - d2["total"][0]) < 1e-6 * abs(d2["total"][0])
          and abs(d1["direct"][0] / (full * (1 - p["beta"] ** 120)) - 1) < 1e-8
          and hc_u["message"].startswith("horizon too short"),
          f"total on impact {d1['total'][0]:.5f} at T = 120 and 180; direct effect "
          f"{d1['direct'][0]:.3f} and {d2['direct'][0]:.3f} instead of {full:.3f}")

    # 4. Brock-Mirman in levels: dK_t / K = sum_j alpha^(t-j) dZ_j / Z
    bm_spec = {"title": "Brock-Mirman", "exogenous": ["Z"], "unknowns": ["K"],
               "targets": ["kres"], "equilibrium": {"kres": "K"},
               "blocks": [{"name": "production", "inputs": ["Z", "K(-1)"], "outputs": ["Y"]},
                          {"name": "saving", "inputs": ["Y"], "outputs": ["Ks"]},
                          {"name": "capital_market", "inputs": ["Ks", "K"], "outputs": ["kres"]}]}
    a, b = 0.36, 0.96
    bm = Model(bm_spec, {"production": lambda x, q: {"Y": x["Z"] * x["K(-1)"] ** q["alpha"]},
                         "saving": lambda x, q: {"Ks": q["alpha"] * q["beta"] * x["Y"]},
                         "capital_market": lambda x, q: {"kres": x["Ks"] - x["K"]}},
               {"alpha": a, "beta": b})
    ss_bm = bm.solve_steady_state({"K": 0.1}, {"Z": 1.0})
    K_ss = (a * b) ** (1 / (1 - a))
    check("Brock-Mirman: steady state", abs(ss_bm["K"] - K_ss) < 1e-9,
          f"K = {ss_bm['K']:.10f} vs {K_ss:.10f}")
    T = 200
    dZ = 0.01 * 0.9 ** np.arange(T)
    res = ge_solve(bm, ss_bm, {"Z": dZ}, T)
    k_true = np.zeros(T)
    for s in range(T):
        k_true[s] = dZ[s] + (a * k_true[s - 1] if s else 0.0)
    err = max_rel_diff(res.paths["K"] / K_ss, k_true)
    check("Brock-Mirman: dK/K = sum alpha^(t-j) dZ_j", err < 1e-6, f"error {err:.1e}")

    # 5. Shapley values with an interaction
    vals = {frozenset(): 0.0, frozenset("a"): 1.0, frozenset("b"): 2.0, frozenset("ab"): 5.0}
    sh = shapley(["a", "b"], lambda S: vals[frozenset(S)])
    check("Shapley: phi = (2, 3) for v(a)=1, v(b)=2, v(ab)=5",
          abs(sh["phi"]["a"] - 2) < 1e-12 and abs(sh["phi"]["b"] - 3) < 1e-12)

    # 6. Modal analysis
    modes = modal_analysis([[0.9, 0.0], [0.5, 0.2]], ["a", "b"])
    m0 = modes[0]
    ok = (abs(m0["modulus"] - 0.9) < 1e-12 and abs(m0["participation"]["a"] - 1) < 1e-12
          and abs(m0["half_life"] - math.log(0.5) / math.log(0.9)) < 1e-12
          and abs(modes[1]["participation"]["b"] - 1) < 1e-12)
    check("Modal analysis: mode 0.9 owned by a (half-life 6.58), 0.2 by b", ok)
    osc = modal_analysis([[0.0, -0.81], [1.0, 1.0]])
    check("Modal analysis: complex pair merged into one mode with a period",
          len(osc) == 1 and osc[0]["period"] is not None and abs(osc[0]["modulus"] - 0.9) < 1e-12,
          f"period {osc[0]['period']:.2f}")

    # 7. no_anticipation leaves backward-looking blocks alone
    acc_J = np.tril(0.9 ** np.maximum(np.subtract.outer(np.arange(50), np.arange(50)), 0))
    check("no_anticipation: accumulation Jacobian unchanged",
          np.abs(no_anticipation(acc_J) - acc_J).max() < 1e-15)

    n_fail = results.count(False)
    if verbose:
        print(f"{len(results) - n_fail}/{len(results)} checks passed")
    return n_fail == 0


if __name__ == "__main__":
    sys.exit(0 if selftest() else 1)
