"""Shared helpers of the analysis modules: paths, the baseline, summaries, JSON output."""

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
WINDOW = 20                       # quarters: the cumulative summary and the figures


class CheckFailed(Exception):
    """An analysis check failed: run_all.py reports it and exits non-zero."""


def require(ok, message):
    if not ok:
        raise CheckFailed(message)


@functools.lru_cache(maxsize=None)
def variant(switches=(), calibration="fixed", params=None, T=T):
    """(model, steady state, Jacobians) of a variant; params is a tuple of (name, value)."""
    model = bm.build(dict(params or ()), switches, calibration)
    ss = bm.steady_state(model)
    return model, ss, model.jacobians(ss, T)


def baseline(T=T):
    return variant(T=T)


def solve(shock, switches=(), calibration="fixed", params=None, T=T, modify=None, size=1.0):
    model, ss, jac = variant(tuple(switches), calibration, params, T)
    return tk.ge_solve(model, ss, bm.exogenous_path(shock, T, size, dict(params or ())), T,
                       jac=jac, modify=modify)


def units(var, path, ss):
    return bm.UNITS(var, path, ss)


def summary(x, window=WINDOW):
    """Impact, peak (largest absolute value within the window) with its quarter, and the
    cumulative sum over the first `window` quarters, of a path in output units."""
    x = np.asarray(x, dtype=float)
    w = x[:window]
    k = int(np.argmax(np.abs(w)))
    return {"impact": float(w[0]), "peak": float(w[k]), "peak_quarter": k,
            "cumulative": float(w.sum())}


def at(x, k):
    """Summary statistics of a component path at the total's peak quarter k."""
    x = np.asarray(x, dtype=float)
    return {"impact": float(x[0]), "peak": float(x[k]), "cumulative": float(x[:WINDOW].sum())}


def _clean(obj):
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [_clean(v) for v in obj.tolist()]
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
    tk.write_csv(RESULTS / f"{name}.csv", columns)
