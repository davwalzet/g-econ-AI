"""Fast tests of the mechanism analysis (outputs.md, section 2): the toolkit, the behavioral
DAG against the solver (under learning by superposition over news dates), the add-up of
the headline decompositions, the closed forms of learning, well-posedness."""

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
from common import respond, variant  # noqa: E402

T = bm.T_DEFAULT


def test_toolkit_selftest():
    assert tk.selftest(verbose=False)


@pytest.mark.parametrize("info", bm.INFOS)
@pytest.mark.parametrize("shock", bm.SHOCKS)
def test_behavioral_dag_reproduces_the_solver(shock, info):
    from consistency import compare

    res = respond(shock, info)
    per_var, worst = compare(res, bm.solver_solution(info=info).irf(shock, horizon=T))
    assert worst < 1e-6, {k: v["rel_diff"] for k, v in per_var.items() if v["rel_diff"] > 1e-6}


def test_steady_state_targets_are_zero():
    model, ss, _ = variant()
    assert all(abs(ss[t]) < 1e-14 for t in model.targets)


@pytest.mark.parametrize("info", bm.INFOS)
@pytest.mark.parametrize("shock", bm.COST_PUSH)
def test_headline_decompositions_add_up(shock, info):
    from shock_analysis import _rule_jac, household_split, policy_split, pricing_split

    res = respond(shock, info)
    for v in ("Pi", "Y", "w"):
        d = tk.decompose(res, v)
        assert d["error"] < 1e-10 * np.abs(d["total"]).max()
    _, e = pricing_split(res, _rule_jac())
    assert e < 1e-10 * np.abs(res.paths["Pi"]).max()
    _, _, e = household_split(res)
    assert e < 1e-10 * np.abs(res.paths["C"]).max()
    _, e = policy_split(res)
    assert e < 1e-10 * np.abs(res.paths["R"]).max()


def test_news_sequence_is_geometric_at_the_ma_root():
    p = bm.dag_params()
    a = bm.news_sequence("eps_P", p, 50)
    mu = p["rho_P"] * (1 - p["k"])
    assert np.allclose(a, p["sigma_P_frac"] * mu ** np.arange(50), rtol=1e-13)
    assert abs(mu - 0.69) < 1e-12                # the Smets-Wouters MA root it was matched to


def test_realized_cost_push_is_the_true_one():
    for shock in bm.COST_PUSH:
        res = respond(shock, "learning")
        imp = res.impulse
        assert np.allclose(res.shocks["u"], imp.true["uP"] + imp.true["uT"], atol=1e-16)


def test_learning_effects_are_proportional():
    from propagation import proportionality

    prop, _ = proportionality()
    assert prop["max_rel_diff"] < 1e-8


def test_baseline_is_well_posed():
    model, ss, _ = variant()
    hc = tk.horizon_check(model, ss, bm.impulse("eps_P", "learning", T).path, T)
    assert hc["ok"], hc["message"]


def test_parent_flexible_wage_closed_form():
    from building_blocks import flexible_wage_closed_form

    out = flexible_wage_closed_form(bm.dag_params())
    assert out["max_rel_diff"] < 1e-8 and out["horizon_check_ok"]


def test_certainty_equivalence_in_the_solver():
    P_l = bm.solver_solution().fo.P
    P_f = bm.solver_solution(info="full").fo.P
    assert np.abs(P_l - P_f).max() < 1e-12
