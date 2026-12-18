"""Fast verification ladder of the NK-CPL solver (technical report section 8). Seconds."""

import numpy as np
import pytest

import nk_costpush_learning as m
from nk_costpush_learning import accuracy, dsge_toolkit as tk


def test_toolkit_selftest():
    assert tk.selftest(verbose=False)


def test_steady_state_residuals_at_random_draws():
    assert accuracy.steady_state_residuals(20)["max_abs_residual"] < 1e-12


def test_jacobians_analytical_vs_finite_differences():
    assert accuracy.jacobian_check()["max_rel_error"] < 1e-7
    assert accuracy.jacobian_check({"iota_p": 0.5, "iota_w": 0.5, "h": 0.3,
                                    "full_info": 1})["max_rel_error"] < 1e-7


@pytest.mark.parametrize("fi", [0, 1])
def test_blanchard_kahn_and_sequence_space(fi):
    sol = m.solve({"full_info": fi})
    assert sol.fo.n_stable == sol.fo.P.shape[0]
    assert sol.info["warnings"] == []
    assert accuracy.qz_vs_sequence_space({"full_info": fi})["max_abs_diff"] < 1e-10


def test_sympy_linearization_matches_hand_derived_system():
    assert accuracy.linear_vs_handderived(10)["max_abs_diff"] < 1e-10


def test_kalman_gain_closed_form_and_arma_link():
    k = accuracy.kalman_checks()
    assert k["k_vs_riccati"] < 1e-12 and k["gains_sum_to_one"] < 1e-12
    assert k["k_vs_1_minus_mu_over_rho"] < 1e-12       # k = 1 - mu/rho
    assert k["sigma_a_vs_arma_sigma"] < 1e-12          # forecast error = ARMA innovation
    assert abs(m.derived_params()["k"] - 0.22471910112359555) < 1e-12


@pytest.mark.parametrize("fi", [0, 1])
def test_true_economy_equals_superposition_of_filter_innovations(fi):
    assert accuracy.augmentation_check({"full_info": fi})["max_abs_diff"] < 1e-12


def test_three_equation_special_case_closed_form():
    r = accuracy.three_equation_closed_form()
    assert r["max_abs_diff_learning"] < 1e-10 and r["max_abs_diff_full"] < 1e-10


def test_learning_converges_to_full_information_as_noise_vanishes():
    r = accuracy.full_info_limit()
    assert r["sigma_T=1e-06"] < 1e-8


def test_agents_forecast_errors_are_unpredictable_from_their_information():
    assert accuracy.rational_forecast_errors()["max_abs_corr_with_lagged_info"] < 1e-10


def test_beliefs_on_impact():
    p = m.derived_params()
    d = m.default_params()
    irf = m.solve().irf("eps_T", 5)
    assert irf["uP_hat"][0] == pytest.approx(p["k"] * 400 * d["sigma_T"] / 100, rel=1e-12)
    assert irf["u"][1] == pytest.approx(0.0, abs=1e-14)
    full = m.solve({"full_info": 1}).irf("eps_T", 5)
    assert np.allclose(full["belief_error"], 0.0, atol=1e-14)


def test_expected_results_at_defaults():
    """Anchors in handoff.md, 'Expected results'."""
    L = m.solve().irf("eps_P", 40)
    F = m.solve({"full_info": 1}).irf("eps_P", 40)
    assert L["Pi"][0] == pytest.approx(0.1516, abs=5e-4)
    assert F["Pi"][0] == pytest.approx(0.2906, abs=5e-4)
    T = m.solve().irf("eps_T", 40)
    assert T["Pi"][0] == pytest.approx(0.4534, abs=5e-4)
    for d in (L, F, T):
        assert np.all(np.isfinite(d.values))
        assert np.max(np.abs(d[["Y", "Pi", "R"]].iloc[-1])) < 0.05 * np.max(np.abs(d[["Y", "Pi", "R"]]).values)


def test_contract_names_raise():
    with pytest.raises(ValueError):
        m.solve({"sigma_x": 1.0})
    with pytest.raises(ValueError):
        m.solve().irf("eps_a")
    with pytest.raises(ValueError):
        m.solve(method="global")
    with pytest.raises(ValueError):
        m.solve({"full_info": 0.5})
    with pytest.raises(ValueError):
        m.solve({"eps_p": 1.0})


def test_indeterminacy_is_raised_for_passive_policy():
    with pytest.raises(m.IndeterminacyError):
        m.solve({"phi_pi": 0.9})


def test_simulation_reproducible_and_moments_match():
    sol = m.solve()
    a, b = sol.simulate(200, seed=3), sol.simulate(200, seed=3)
    assert a.equals(b)
    sim = sol.simulate(200_000, seed=1)
    mo = sol.moments()
    for v in ("Y", "Pi", "R", "fe_pi"):
        assert sim[v].std() == pytest.approx(mo.loc[v, "std"], rel=0.03)


def test_variance_decomposition_sums_to_one():
    vd = m.solve().variance_decomposition().loc[["Y", "Pi", "R", "w"]]
    assert np.allclose(vd.sum(axis=1), 1.0)
