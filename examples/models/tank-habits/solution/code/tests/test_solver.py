"""Fast verification ladder of the TANK-H solver (technical report §7). Runs in seconds."""

import numpy as np
import pytest

import tank_habits as m
from tank_habits import accuracy, dsge_toolkit as tk


def test_toolkit_selftest():
    assert tk.selftest(verbose=False)


@pytest.mark.parametrize("over", [{}, {"lam": 0.0, "h": 0.0}, {"lam": 0.3, "h": 0.2},
                                  {"beta": 0.98, "phi": 3.0, "epsilon": 11.0},
                                  {"chi": 2.0}])
def test_steady_state_residual(over):
    assert accuracy.steady_state_residual(over) < 1e-12


def test_jacobians_analytical_vs_finite_differences():
    assert accuracy.jacobian_check() < 1e-7
    assert accuracy.jacobian_check({"lam": 0.1, "h": 0.7, "phi": 2.0}) < 1e-7


def test_blanchard_kahn_and_sequence_space_cross_check():
    sol = m.solve()
    assert sol.fo.n_stable == sol.fo.P.shape[0]
    assert sol.info["warnings"] == []
    assert accuracy.qz_vs_sequence_space(sol) < 1e-10


def test_rank_special_case_matches_gali_closed_form():
    """lam = 0, h = 0: the three-equation NK model; Gali (2015, ch. 3) closed form for an
    AR(1) policy shock: y = -(1 - beta rho) Lam m, pi = -kappa_y Lam m."""
    sol = m.solve({"lam": 0.0, "h": 0.0})
    p = sol.params
    rho, b = p["rho_m"], p["beta"]
    kappa_y = (p["epsilon"] - 1) / p["psi"] * (1 + p["phi"])
    lam_ = 1 / ((1 - b * rho) * ((1 - rho) + p["phi_y"]) + kappa_y * (p["phi_pi"] - rho))
    mt = p["sigma_m"] * rho ** np.arange(30)
    irf = sol.irf("eps_m", 30)
    assert np.allclose(irf["Y"] / 100, -(1 - b * rho) * lam_ * mt, atol=1e-12)
    assert np.allclose(irf["Pi"] / 400, -kappa_y * lam_ * mt, atol=1e-12)


def test_units_and_shock_sizes():
    sol = m.solve()
    assert abs(sol.irf("eps_m")["m"][0] - 1.0) < 1e-12        # 25 bp quarterly = 1 pp annualized
    assert abs(sol.irf("eps_a")["A"][0] - 0.7) < 1e-12        # 0.7 % technology
    irf = sol.irf("eps_m")
    assert np.allclose(irf["r"][:-1], irf["R"][:-1] - irf["Pi"].shift(-1)[:-1], atol=1e-10)


def test_percent_responses_do_not_depend_on_chi():
    base = m.calibrated_params()
    held = m.solve({"h": 0.0, "chi": base["chi"]})       # chi held fixed: N changes
    recal = m.solve({"h": 0.0})                           # chi recalibrated: N = 1
    assert abs(held.steady["N"] - 1.0) > 0.1
    for s in ("eps_a", "eps_m"):
        assert np.abs(held.irf(s).values - recal.irf(s).values).max() < 1e-10


def test_transition_equals_irf_for_a_surprise():
    sol = m.solve()
    a = sol.transition({"eps_m": [1.0]}, horizon=200).iloc[:40]
    b = sol.irf("eps_m", 40)
    assert np.abs(a.values - b.values).max() < 1e-10


def test_moments_and_simulation():
    sol = m.solve()
    mom = sol.moments()
    assert np.isfinite(mom["std"]).all() and mom.loc["Y", "std"] > 0
    sim = sol.simulate(2000, seed=1)
    assert abs(sim["Y"].std() / mom.loc["Y", "std"] - 1) < 0.25


def test_errors():
    with pytest.raises(ValueError):
        m.solve({"betaa": 0.9})
    with pytest.raises(ValueError):
        m.solve().irf("eps_z")
    with pytest.raises(m.IndeterminacyError):
        m.solve({"phi_pi": 0.5})
    with pytest.raises(m.IndeterminacyError):
        m.solve({"lam": 0.45, "h": 0.0})        # inverted aggregate demand logic
