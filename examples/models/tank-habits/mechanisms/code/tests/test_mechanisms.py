"""Fast tests of the mechanism analysis (outputs.md, section 2): the toolkit, the behavioral
DAG against the solver, the add-up of the headline decompositions, well-posedness."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))
sys.path.insert(0, str(CODE / "analyses"))

import behavioral_model as bm  # noqa: E402
import mechanisms_toolkit as tk  # noqa: E402
from common import solve, variant  # noqa: E402

T = bm.T_DEFAULT


def test_toolkit_selftest():
    assert tk.selftest(verbose=False)


@pytest.mark.parametrize("shock", list(bm.SHOCKS))
def test_behavioral_dag_reproduces_the_solver(shock):
    import tank_habits as solver

    model, ss, jac = variant()
    res = tk.ge_solve(model, ss, bm.exogenous_path(shock, T), T, jac=jac)
    irf = solver.solve().irf(shock, horizon=T)
    for v, name in bm.SOLVER_NAME.items():
        a, b = bm.UNITS(v, res.paths[v], ss), irf[name].to_numpy()
        scale = max(np.abs(b).max(), 1e-12)
        assert np.abs(a - b).max() / scale < 1e-6 or np.abs(a - b).max() < 1e-12, v


def test_steady_state_targets_are_zero():
    model, ss, _ = variant()
    assert abs(ss["goods"]) < 1e-12 and abs(ss["nkpc"]) < 1e-12


@pytest.mark.parametrize("shock", list(bm.SHOCKS))
def test_headline_decompositions_add_up(shock):
    from shock_analysis import channel_map

    model, ss, jac = variant()
    res = solve(shock)
    for v in ("Y", "CR", "CH", "Pi"):
        d = tk.decompose(res, v)
        assert d["error"] < 1e-10 * max(np.abs(d["total"]).max(), 1e-12)
    _, err = channel_map(res, ss, model.params, bm.exogenous_path(shock, T).get("m"))
    assert max(err.values()) < 1e-8
    rule = tk.block_jacobian(bm.ricardian_rule, bm.RULE_INPUTS, ["CR"], ss, T, model.params)
    kmv = tk.input_accounting(res, "rule", jac=rule, total=res.paths["CR"])
    assert kmv["error"] < 1e-8 * np.abs(res.paths["CR"]).max()


def test_baseline_is_well_posed():
    model, ss, _ = variant()
    hc = tk.horizon_check(model, ss, bm.exogenous_path("eps_m", T), T)
    assert hc["ok"], hc["message"]


def test_parent_matches_gali_closed_form():
    from building_blocks import rank_closed_form

    model, ss, _ = variant(("hand_to_mouth", "habits"))
    p = model.params
    dm = bm.exogenous_path("eps_m", T)["m"]
    kappa_y = (p["epsilon"] - 1) * (1 + p["phi"]) / p["psi"]
    y, pi = rank_closed_form(p, p["rho_m"], dm, kappa_y)
    res = solve("eps_m", ("hand_to_mouth", "habits"))
    assert tk.max_rel_diff(res.paths["Y"][:100] / ss["Y"], y[:100]) < 1e-7
    assert tk.max_rel_diff(res.paths["Pi"][:100], pi[:100]) < 1e-7


def test_percent_responses_do_not_depend_on_the_calibration_policy():
    a = solve("eps_m", ("habits",), "fixed")
    b = solve("eps_m", ("habits",), "recalibrated")
    ya = a.paths["Y"] / variant(("habits",), "fixed")[1]["Y"]
    yb = b.paths["Y"] / variant(("habits",), "recalibrated")[1]["Y"]
    assert tk.max_rel_diff(ya, yb) < 1e-7
