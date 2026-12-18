"""Shared helpers of the analysis modules: variants, responses, summaries, JSON output."""

from __future__ import annotations

import functools
import json
import sys
from pathlib import Path

import numpy as np

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))

import behavioral_model as bm  # noqa: E402
import mechanisms_toolkit as tk  # noqa: E402

MECH = CODE.parent
RESULTS = MECH / "results"
FIGURES = MECH / "report" / "figures"
T = bm.T_DEFAULT
WINDOW = 20                 # quarters: figures, peaks and the cumulative output response
PI_WINDOW = 8               # quarters: the cumulative inflation (price-level) response
OUTCOMES = ["Pi", "Y", "w", "R", "rr"]
CUM = {"Pi": (PI_WINDOW, 0.25), "Pi_f": (PI_WINDOW, 0.25), "Epi4": (PI_WINDOW, 0.25)}
CUM_TEXT = {"Pi": "price level after 8 quarters, % (sum of annualized inflation / 4)",
            "default": "sum over 20 quarters (rates: / 4)"}


class CheckFailed(Exception):
    """An analysis check failed: run_all.py reports it and exits non-zero."""


def require(ok, message):
    if not ok:
        raise CheckFailed(message)


@functools.lru_cache(maxsize=None)
def variant(switches=(), params=None, T=T):
    """(model, steady state, Jacobians) of a variant; params is a tuple of (name, value)."""
    model = bm.build(dict(params or ()), switches)
    ss = bm.steady_state(model)
    return model, ss, model.jacobians(ss, T)


def respond(shock, info="learning", switches=(), params=None, T=T, modify=None, model=None,
            size=1.0):
    """The realized response (superposed over news dates) of a variant, or of `model`."""
    if model is None:
        model, ss, jac = variant(tuple(switches), params, T)
    else:
        ss, jac = bm.steady_state(model), None
    imp = bm.impulse(shock, info, T, size, dict(params or ()))
    return bm.respond(model, ss, imp, T, jac=jac, modify=modify)


def units(var, path):
    return bm.UNITS("Pi" if var in ("Epi1", "Epi4") else var, path)


def cumulative(var, x):
    n, scale = CUM.get(var, (WINDOW, 0.25 if var in bm.RATES else 1.0))
    return float(np.asarray(x)[:n].sum() * scale)


def summary(var, x, window=WINDOW):
    """Impact, peak (largest absolute value within the window) with its quarter, and the
    cumulative response, of a path in output units."""
    x = np.asarray(x, dtype=float)
    w = x[:window]
    k = int(np.argmax(np.abs(w)))
    return {"impact": float(w[0]), "peak": float(w[k]), "peak_quarter": k,
            "cumulative": cumulative(var, x)}


def at(var, x, k):
    """A component's impact, value at the total's peak quarter k, and cumulative response."""
    x = np.asarray(x, dtype=float)
    return {"impact": float(x[0]), "peak": float(x[k]), "cumulative": cumulative(var, x)}


def expected(res, var, j):
    """E_t var_{t+j} along a realized response (agents' expectation after the news to t)."""
    return bm.expectation(res.news_response.paths[var], res.impulse.news, j)


def epi4(res):
    """Agents' expected inflation over the next four quarters, 100 sum_j E_t pi_{t+j}, in
    the solver's units (Epi4)."""
    return 100.0 * sum(expected(res, "Pi", j) for j in range(1, 5))


def _clean(obj):
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return _clean(obj.tolist()) if obj.ndim else _clean(float(obj))
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if np.isfinite(v) else str(v)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def write_json(name, obj):
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f"{name}.json"
    path.write_text(json.dumps(_clean(obj), indent=2) + "\n")
    return path


def read_json(name):
    return json.loads((RESULTS / f"{name}.json").read_text())


def write_csv(name, columns):
    RESULTS.mkdir(parents=True, exist_ok=True)
    tk.write_csv(RESULTS / f"{name}.csv", columns)
