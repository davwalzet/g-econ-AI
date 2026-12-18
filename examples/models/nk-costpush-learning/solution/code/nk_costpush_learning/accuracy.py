"""Verification ladder of the NK-CPL solver (technical report, section 8).

Every function returns a dict of numbers; tests/test_solver.py asserts on them and
scripts/run_benchmarks.py writes them to solution/results/accuracy.json.
"""

from __future__ import annotations

import numpy as np
import scipy.linalg as sla

from . import dsge_toolkit as tk
from .calibration import SW_PRICE_MARKUP, kalman_gain, resolve
from .equations import PERCEIVED_SHOCKS, jacobians, residual_function, to_code
from .linear import LINEAR_VARIABLES, MATCH, linear_matrices
from .steady_state import VARIABLES, steady_state_levels

# Plausible ranges for random-draw checks (not the validated ranges, which are the defaults).
DRAW_RANGES = {"beta": (0.98, 0.998), "h": (0.0, 0.9), "phi": (0.2, 4.0),
               "eps_p": (3.0, 21.0), "eps_w": (3.0, 21.0), "xi_p": (0.3, 0.9),
               "xi_w": (0.3, 0.9), "iota_p": (0.0, 1.0), "iota_w": (0.0, 1.0),
               "rho_R": (0.0, 0.95), "phi_pi": (1.2, 3.0), "phi_y": (0.0, 0.5),
               "rho_P": (0.3, 0.98), "sigma_P": (0.01, 0.3), "sigma_T": (0.01, 0.3),
               "rho_b": (0.0, 0.95), "rho_m": (0.0, 0.9)}


def random_params(n: int, seed: int = 0) -> list:
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        d = {k: float(rng.uniform(*v)) for k, v in DRAW_RANGES.items()}
        d["full_info"] = float(rng.integers(0, 2))
        out.append(d)
    return out


def steady_state_residuals(n_draws: int = 20, seed: int = 0) -> dict:
    worst = 0.0
    for d in [{}] + random_params(n_draws, seed):
        p = resolve(d)
        ss = steady_state_levels(p)
        y = to_code(ss)
        worst = max(worst, float(np.max(np.abs(residual_function(p, ss)(y, y, y, np.zeros(4))))))
    return {"max_abs_residual": worst, "draws": n_draws + 1}


def jacobian_check(params: dict | None = None) -> dict:
    """Analytical (sympy) vs central finite-difference Jacobians, max relative error."""
    p = resolve(params)
    ss = steady_state_levels(p)
    an = jacobians(p, ss)
    fd = tk.jacobians_fd(residual_function(p, ss), to_code(ss), len(PERCEIVED_SHOCKS))
    err = max(float(np.max(np.abs(a - f)) / max(1.0, np.max(np.abs(a)))) for a, f in zip(an, fd))
    return {"max_rel_error": err}


def qz_vs_sequence_space(params: dict | None = None, T: int = 300, horizon: int = 40) -> dict:
    """Perceived model: QZ impulse responses vs the stacked sequence-space solution."""
    from .first_order import solve
    sol = solve(params)
    A, B, C, D = sol.matrices
    worst = 0.0
    for j in range(len(PERCEIVED_SHOCKS)):
        e = np.zeros((T, len(PERCEIVED_SHOCKS))); e[0, j] = 1.0
        Xs = tk.irf_sequence_space(A, B, C, D, e)[:horizon]
        Xq = tk.irf(sol.fo, j, horizon)
        worst = max(worst, float(np.max(np.abs(Xs - Xq))))
    return {"max_abs_diff": worst, "T": T, "horizon": horizon}


def linear_vs_handderived(n_draws: int = 20, seed: int = 1, horizon: int = 30) -> dict:
    """Sympy linearization of (N1)-(N16) vs the hand-derived (L1)-(L9): perceived-model
    impulse responses of the matched variables, at the defaults and random draws."""
    from .first_order import solve
    idx_nl = [VARIABLES.index(MATCH[v]) for v in LINEAR_VARIABLES]
    worst = 0.0
    for d in [{}, {"full_info": 1}] + random_params(n_draws, seed):
        sol = solve(d)
        lin = tk.solve_first_order(*linear_matrices(sol.params))
        for j in range(len(PERCEIVED_SHOCKS)):
            a = tk.irf(sol.fo, j, horizon)[:, idx_nl]
            b = tk.irf(lin, j, horizon)
            worst = max(worst, float(np.max(np.abs(a - b))))
    return {"max_abs_diff": worst, "draws": n_draws + 2}


def kalman_checks() -> dict:
    """Closed-form gain vs iterating the matrix Riccati equation; ARMA identities."""
    p = resolve()
    F = np.diag([p["rho_P"], 0.0]); Q = np.diag([p["sigma_P"] ** 2, p["sigma_T"] ** 2])
    H = np.array([[1.0, 1.0]])
    S = Q.copy()
    for _ in range(5000):
        K = S @ H.T / (H @ S @ H.T)
        S = F @ (S - K @ H @ S) @ F.T + Q
    K = (S @ H.T / (H @ S @ H.T)).ravel()
    k_cf, _ = kalman_gain(p["rho_P"], p["sigma_P"], p["sigma_T"])
    rho, mu, sig = (SW_PRICE_MARKUP[k] for k in ("rho", "mu", "sigma"))
    return {"k_closed_form": k_cf, "k_riccati": float(K[0]), "gain_T_riccati": float(K[1]),
            "k_vs_riccati": abs(k_cf - K[0]), "gains_sum_to_one": abs(K.sum() - 1.0),
            "k_vs_1_minus_mu_over_rho": abs(k_cf - (1 - mu / rho)),
            "sigma_a_vs_arma_sigma": abs(100 * p["sigma_a_frac"] - sig)}


def augmentation_check(params: dict | None = None, horizon: int = 40) -> dict:
    """True-economy responses vs superposing perceived responses to the filter's
    innovations a_t, computed by a separate scalar filter recursion."""
    from .first_order import solve
    sol = solve(params)
    p = sol.params
    n = len(VARIABLES)
    G = np.array([tk.irf(sol.fo, 0, horizon)[t] for t in range(horizon)])  # per unit std e1
    worst = 0.0
    for j, (sP, sT) in enumerate([(p["sigma_P_frac"], 0.0), (0.0, p["sigma_T_frac"])]):
        uP = np.array([p["rho_P"] ** t * sP for t in range(horizon)])
        uT = np.zeros(horizon); uT[0] = sT
        u = uP + uT
        if p["full_info"]:
            Gj = np.array([tk.irf(sol.fo, j, horizon)[t] for t in range(horizon)])
            X = Gj
        else:
            uh, a = 0.0, np.zeros(horizon)
            for t in range(horizon):
                a[t] = u[t] - p["rho_P"] * uh
                uh = p["rho_P"] * uh + p["k"] * a[t]
            e1 = a / p["sigma_a_frac"]
            X = np.array([sum(G[t - s] * e1[s] for s in range(t + 1)) for t in range(horizon)])
        # true path from the state space
        Xs = np.zeros((horizon, n + 2)); x = np.zeros(n + 2)
        e = np.zeros(4); e[j] = 1.0
        for t in range(horizon):
            x = sol.PP @ x + (sol.QQ @ e if t == 0 else 0.0)
            Xs[t] = x
        worst = max(worst, float(np.max(np.abs(Xs[:, :n] - X))))
    return {"max_abs_diff": worst}


def three_equation_closed_form(horizon: int = 20) -> dict:
    """Special case h = 0, xi_w = 0 (flexible wages), rho_R = 0, iota = 0: the
    three-equation NK model with kappa = kappa_p (1 + phi). Undetermined coefficients
    (technical report 3.6) vs the solver, under learning and full information."""
    from .first_order import solve
    base = {"h": 0.0, "xi_w": 0.0, "rho_R": 0.0, "iota_p": 0.0, "iota_w": 0.0}
    out = {}
    for fi in (0.0, 1.0):
        sol = solve(dict(base, full_info=fi))
        p = sol.params
        b, rho, kap = p["beta"], p["rho_P"], p["kappa_p"] * (1 + p["phi"])
        fpi, fy = p["phi_pi"], p["phi_y"]
        Au = 1.0 / (1.0 + kap * fpi / (1.0 + fy)); Bu = -fpi * Au / (1.0 + fy)
        if fi:
            M = np.array([[1 - b * rho, -kap], [fpi - rho, 1 - rho + fy]])
            PsiP, GamP = np.linalg.solve(M, [1.0, 0.0])
        else:
            M = np.array([[1 - b * rho, -kap], [fpi - rho, 1 - rho + fy]])
            AP, BP = np.linalg.solve(M, [b * rho * Au, rho * (Au + Bu)])
        worst = 0.0
        for shock in ("eps_P", "eps_T"):
            irf = sol.irf(shock, horizon)
            if fi:
                pi = 400 * (PsiP * irf["uP"] / 400 + Au * irf["uT"] / 400)
                y = 100 * (GamP * irf["uP"] / 400 + Bu * irf["uT"] / 400)
            else:
                pi = 400 * (Au * irf["u"] / 400 + AP * irf["uP_hat"] / 400)
                y = 100 * (Bu * irf["u"] / 400 + BP * irf["uP_hat"] / 400)
            worst = max(worst, float(np.max(np.abs(pi - irf["Pi"]))),
                        float(np.max(np.abs(y - irf["Y"]))))
        out["full" if fi else "learning"] = worst
    return {"max_abs_diff_learning": out["learning"], "max_abs_diff_full": out["full"]}


def full_info_limit() -> dict:
    """sigma_T -> 0: learning converges to full information (k -> 1)."""
    from .first_order import solve
    out = {}
    for sT in (1e-2, 1e-4, 1e-6):
        a = solve({"sigma_T": sT}).irf("eps_P", 20)
        b = solve({"sigma_T": sT, "full_info": 1}).irf("eps_P", 20)
        out[f"sigma_T={sT:g}"] = float(np.max(np.abs(a[["Y", "Pi", "R"]].values
                                                     - b[["Y", "Pi", "R"]].values)))
    return out


def rational_forecast_errors(params: dict | None = None) -> dict:
    """Under learning, agents' forecast errors are innovations to their information:
    fe_pi_t is uncorrelated with fe_pi_{t-1}, u_{t-1}, Pi_{t-1} and uP_hat_{t-1}
    (theoretical moments). Returns the largest absolute correlation."""
    from .first_order import solve
    from .solution import OUTPUTS
    sol = solve(params)
    F, G, H = sol._augmented()
    S = sla.solve_discrete_lyapunov(F, G @ G.T)
    cov0, cov1 = H @ S @ H.T, H @ F @ S @ H.T        # cov1[i, j] = E[out_i,t out_j,t-1]
    i = OUTPUTS.index("fe_pi")
    sd = np.sqrt(np.diag(cov0))
    corr = {v: float(cov1[i, OUTPUTS.index(v)] / (sd[i] * sd[OUTPUTS.index(v)]))
            for v in ("fe_pi", "u", "Pi", "uP_hat", "Y", "R")}
    return {"max_abs_corr_with_lagged_info": max(abs(c) for c in corr.values()), **{
        f"corr_fe_pi_lag_{k}": v for k, v in corr.items()}}


def determinacy_phi_pi(grid=None) -> dict:
    """Smallest phi_pi on a grid with a determinate equilibrium, others at defaults."""
    from .first_order import solve
    grid = np.round(np.arange(0.90, 1.10001, 0.0025), 4) if grid is None else grid
    first = None
    for g in grid:
        try:
            solve({"phi_pi": float(g)})
            first = float(g) if first is None else first
        except tk.IndeterminacyError:
            first = None
    return {"phi_pi_min_determinate": first}


def all_fast_checks() -> dict:
    from .first_order import solve
    sol = solve()
    return {
        "blanchard_kahn": sol.info["accuracy"]["stable_roots"],
        "matrix_quadratic_residual": sol.fo.residual,
        "steady_state": steady_state_residuals(),
        "jacobians": jacobian_check(),
        "qz_vs_sequence_space": qz_vs_sequence_space(),
        "qz_vs_sequence_space_full_info": qz_vs_sequence_space({"full_info": 1}),
        "linear_vs_handderived": linear_vs_handderived(),
        "kalman": kalman_checks(),
        "augmentation": augmentation_check(),
        "three_equation_closed_form": three_equation_closed_form(),
        "full_info_limit": full_info_limit(),
        "rational_forecast_errors": rational_forecast_errors(),
    }
