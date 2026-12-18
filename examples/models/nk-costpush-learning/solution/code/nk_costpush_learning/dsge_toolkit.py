"""dsge_toolkit: first-order and perfect-foresight solvers for DSGE models.

Vendored by the dev-solve-dsge skill: copy this file into the model's package. The
copy is self-contained (numpy and scipy only). Run `python dsge_toolkit.py` to run
its self-test.

Model form
----------
Write the n equilibrium conditions of a model with n endogenous variables y and
m exogenous innovations eps as residuals

    f(y_lag, y, y_lead, eps) -> array of shape (n,)      zero in equilibrium

with y_lag = y_{t-1}, y = y_t, y_lead = E_t y_{t+1}. Each variable may appear with at
most one lag and one lead; add auxiliary variables for longer lags or leads. Variables
may be in logs (deviations are then log deviations) or in levels: the toolkit does not
care. The deterministic steady state y_ss satisfies f(y_ss, y_ss, y_ss, 0) = 0.

First order
-----------
With A = df/dy_lag, B = df/dy, C = df/dy_lead and D = df/deps at the steady state,
the linearized model in deviations x = y - y_ss is

    A x_{t-1} + B x_t + C E_t x_{t+1} + D eps_t = 0,

and when the Blanchard-Kahn conditions hold its unique stable solution is

    x_t = P x_{t-1} + Q eps_t.

solve_first_order() computes (P, Q) from a QZ decomposition of the companion pencil
and counts stable roots (determinacy). irf_sequence_space() computes impulse
responses directly in the sequence space, by solving the stacked linear system over
T periods: an independent cross-check of the QZ solution that also handles
anticipated (news) shocks. perfect_foresight() solves the nonlinear deterministic
transition with Newton's method on the same stacked system.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import scipy.linalg as sla
import scipy.sparse as sp
import scipy.sparse.linalg as spla

__all__ = [
    "SolverError",
    "SteadyStateError",
    "NoStableSolutionError",
    "IndeterminacyError",
    "RankConditionError",
    "ConvergenceError",
    "FirstOrderSolution",
    "steady_state_residual",
    "jacobians_fd",
    "solve_first_order",
    "irf",
    "simulate",
    "moments",
    "stacked_jacobian",
    "irf_sequence_space",
    "perfect_foresight",
    "selftest",
]


class SolverError(Exception):
    """Base class: the solver could not produce a valid solution."""


class SteadyStateError(SolverError):
    """No steady state found (or none exists) at these parameters."""


class NoStableSolutionError(SolverError):
    """Too few stable roots: no stable solution exists (explosive model)."""


class IndeterminacyError(SolverError):
    """Too many stable roots: multiple stable solutions (indeterminacy)."""


class RankConditionError(SolverError):
    """Root count is right but the stable subspace cannot be mapped to a solution."""


class ConvergenceError(SolverError):
    """An iterative solver did not converge."""


# ---------------------------------------------------------------------------
# Steady state and derivatives
# ---------------------------------------------------------------------------

def steady_state_residual(f, y_ss, n_eps: int) -> float:
    """Max absolute residual of f at the steady state (should be ~1e-12 or less)."""
    y_ss = np.asarray(y_ss, dtype=float)
    r = np.asarray(f(y_ss, y_ss, y_ss, np.zeros(n_eps)), dtype=float)
    return float(np.max(np.abs(r)))


def jacobians_fd(f, y_ss, n_eps: int, eps_ss=None, rel_step: float | None = None):
    """Central finite-difference Jacobians (A, B, C, D) of f at the steady state.

    Accuracy is roughly 1e-8 to 1e-10. Use it to cross-check analytical (sympy) or
    automatic-differentiation Jacobians, or as the primary method only when those are
    unavailable; say so in the reports if you do.
    """
    y_ss = np.asarray(y_ss, dtype=float)
    e0 = np.zeros(n_eps) if eps_ss is None else np.asarray(eps_ss, dtype=float)
    h0 = np.cbrt(np.finfo(float).eps) if rel_step is None else rel_step

    def call(which, x):
        args = [y_ss, y_ss, y_ss, e0]
        args[which] = x
        return np.asarray(f(*args), dtype=float)

    def jac(which, x0):
        out = np.empty((y_ss.size, x0.size))
        for j in range(x0.size):
            h = h0 * max(1.0, abs(x0[j]))
            xp, xm = x0.copy(), x0.copy()
            xp[j] += h
            xm[j] -= h
            out[:, j] = (call(which, xp) - call(which, xm)) / (2.0 * h)
        return out

    return jac(0, y_ss), jac(1, y_ss), jac(2, y_ss), jac(3, e0)


# ---------------------------------------------------------------------------
# First-order solution (state space, QZ)
# ---------------------------------------------------------------------------

@dataclass
class FirstOrderSolution:
    """x_t = P x_{t-1} + Q eps_t, with x = y - y_ss in the units of f's variables."""

    P: np.ndarray
    Q: np.ndarray
    eigenvalues: np.ndarray          # generalized eigenvalues, sorted by modulus (inf = infinite)
    n_stable: int                    # roots with modulus < qz_criterium (must equal n)
    residual: float                  # max |C P^2 + B P + A|
    warnings: list = field(default_factory=list)


def solve_first_order(A, B, C, D, qz_criterium: float = 1.0 + 1e-6,
                      cond_max: float = 1e10) -> FirstOrderSolution:
    """Solve A x_{t-1} + B x_t + C E_t x_{t+1} + D eps_t = 0 for x_t = P x_{t-1} + Q eps_t.

    Uses the companion pencil of x~_t = [x_{t-1}; x_t] (Klein 2000; Sims 2002; the
    "solvent" form of Uhlig 1999):  [I 0; 0 C] x~_{t+1} = [0 I; -A -B] x~_t.
    A unique stable solution requires exactly n of its 2n generalized eigenvalues
    to be stable (modulus < qz_criterium; infinite ones count as unstable) and the
    stable subspace to project onto x_{t-1} (rank condition).
    """
    A, B, C, D = (np.atleast_2d(np.asarray(M, dtype=float)) for M in (A, B, C, D))
    n = A.shape[0]
    for name, M in (("A", A), ("B", B), ("C", C)):
        if M.shape != (n, n):
            raise ValueError(f"{name} must be {n}x{n}, got {M.shape}")
    if D.shape[0] != n:
        raise ValueError(f"D must have {n} rows, got {D.shape}")

    I, Z = np.eye(n), np.zeros((n, n))
    F = np.block([[I, Z], [Z, C]])
    G = np.block([[Z, I], [-A, -B]])

    def is_stable(alpha, beta):
        return np.abs(alpha) < qz_criterium * np.abs(beta)

    _, _, alpha, beta, _, Zs = sla.ordqz(G, F, sort=is_stable, output="complex")
    scale = max(np.max(np.abs(F)), np.max(np.abs(G)), 1.0)
    if np.any((np.abs(alpha) < 1e-12 * scale) & (np.abs(beta) < 1e-12 * scale)):
        raise SolverError(
            "Singular pencil (an eigenvalue is 0/0): the linearized system is not "
            "well posed. Look for redundant equations, or a variable that appears in "
            "no equation.")
    with np.errstate(divide="ignore", invalid="ignore"):
        eig = np.where(np.abs(beta) > 0, alpha / np.where(beta == 0, 1, beta), np.inf)
    order = np.argsort(np.abs(eig))
    eig = eig[order]
    n_stable = int(np.sum(is_stable(alpha, beta)))
    moduli = ", ".join(f"{abs(v):.4g}" for v in eig[max(0, n - 3): n + 3])
    if n_stable > n:
        raise IndeterminacyError(
            f"{n_stable} stable roots for {n} variables: multiple stable solutions "
            f"(indeterminacy). Moduli around the cut: {moduli}.")
    if n_stable < n:
        raise NoStableSolutionError(
            f"{n_stable} stable roots for {n} variables: no stable solution. "
            f"Moduli around the cut: {moduli}.")

    Z11, Z21 = Zs[:n, :n], Zs[n:, :n]
    if np.linalg.cond(Z11) > cond_max:
        raise RankConditionError(
            f"Rank condition fails (cond(Z11) = {np.linalg.cond(Z11):.3g}): the stable "
            "subspace does not determine the solution from the lagged variables.")
    P = np.linalg.solve(Z11.T, Z21.T).T          # P = Z21 Z11^{-1}
    warnings = []
    if np.max(np.abs(P.imag)) > 1e-8 * max(1.0, np.max(np.abs(P.real))):
        warnings.append(f"P has imaginary parts up to {np.max(np.abs(P.imag)):.2e}")
    P = P.real
    M = B + C @ P
    if np.linalg.cond(M) > cond_max:
        raise RankConditionError("B + C P is singular: impact matrix Q is not defined.")
    Q = -np.linalg.solve(M, D)
    residual = float(np.max(np.abs(C @ P @ P + B @ P + A)))
    if residual > 1e-8 * max(1.0, np.max(np.abs(np.hstack([A, B, C])))):
        warnings.append(f"Matrix-quadratic residual is large: {residual:.2e}")
    stable_mod = np.abs(eig[:n])
    if np.any(stable_mod > 1 - 1e-6):
        warnings.append("Unit root (stable root with modulus ~1): the solution is not "
                        "stationary and unconditional moments are not defined.")
    return FirstOrderSolution(P, Q, eig, n_stable, residual, warnings)


def irf(sol: FirstOrderSolution, shock: int, horizon: int = 40, size: float = 1.0,
        shock_std=None) -> np.ndarray:
    """Impulse response (horizon x n) to `size` units of innovation `shock` at t=0.

    With shock_std (vector of innovation standard deviations), `size` is in standard
    deviations; otherwise in the units of eps.
    """
    m = sol.Q.shape[1]
    e = np.zeros(m)
    e[shock] = size * (1.0 if shock_std is None else float(np.asarray(shock_std)[shock]))
    out = np.empty((horizon, sol.P.shape[0]))
    x = sol.Q @ e
    for t in range(horizon):
        out[t] = x
        x = sol.P @ x
    return out


def _matrix_sqrt_psd(cov):
    cov = np.atleast_2d(np.asarray(cov, dtype=float))
    try:
        return np.linalg.cholesky(cov)
    except np.linalg.LinAlgError:
        w, V = np.linalg.eigh(cov)
        if np.min(w) < -1e-12 * max(1.0, np.max(np.abs(w))):
            raise ValueError("Shock covariance is not positive semi-definite.")
        return V * np.sqrt(np.clip(w, 0.0, None))


def simulate(sol: FirstOrderSolution, periods: int, shock_cov, rng=None, x0=None,
             burn_in: int = 0) -> np.ndarray:
    """Simulate x_t (periods x n) with Gaussian innovations of covariance shock_cov."""
    rng = np.random.default_rng(rng)
    n, m = sol.Q.shape
    L = _matrix_sqrt_psd(shock_cov)
    eps = rng.standard_normal((periods + burn_in, m)) @ L.T
    x = np.zeros(n) if x0 is None else np.asarray(x0, dtype=float)
    out = np.empty((periods + burn_in, n))
    for t in range(periods + burn_in):
        x = sol.P @ x + sol.Q @ eps[t]
        out[t] = x
    return out[burn_in:]


def moments(sol: FirstOrderSolution, shock_cov, max_lag: int = 1) -> dict:
    """Theoretical moments of x: covariance, std, correlations, autocorrelations."""
    rho = np.max(np.abs(np.linalg.eigvals(sol.P))) if sol.P.size else 0.0
    if rho >= 1 - 1e-10:
        raise SolverError(f"Spectral radius of P is {rho:.6f}: moments are not defined.")
    QSQ = sol.Q @ np.atleast_2d(shock_cov) @ sol.Q.T
    cov = sla.solve_discrete_lyapunov(sol.P, QSQ)
    cov = 0.5 * (cov + cov.T)
    var = np.clip(np.diag(cov), 0.0, None)
    std = np.sqrt(var)
    with np.errstate(divide="ignore", invalid="ignore"):
        corr = cov / np.outer(std, std)
        autocorr = {}
        Pk = np.eye(sol.P.shape[0])
        for k in range(1, max_lag + 1):
            Pk = sol.P @ Pk
            autocorr[k] = np.diag(Pk @ cov) / var
    return {"cov": cov, "std": std, "corr": corr, "autocorr": autocorr}


# ---------------------------------------------------------------------------
# Sequence space
# ---------------------------------------------------------------------------

def stacked_jacobian(A, B, C, T: int) -> sp.csc_matrix:
    """Sparse (nT x nT) Jacobian of the stacked residuals over t = 0..T-1 with respect to
    the stacked deviations x_0..x_{T-1}, given x_{-1} and x_T = 0 (back at steady state)."""
    A, B, C = (sp.csr_matrix(np.atleast_2d(M)) for M in (A, B, C))
    return (sp.kron(sp.eye(T), B) + sp.kron(sp.eye(T, k=-1), A)
            + sp.kron(sp.eye(T, k=1), C)).tocsc()


def irf_sequence_space(A, B, C, D, eps_path, x_init=None) -> np.ndarray:
    """Linear perfect-foresight response (T x n) to a path of innovations (T x m).

    eps_path[s] != 0 for s > 0 is an anticipated (news) shock announced at t = 0.
    By certainty equivalence, the response to eps_path with a single nonzero entry
    at t = 0 equals the state-space IRF: use this to cross-check solve_first_order().
    Truncation: the system imposes x_T = 0, so choose T well beyond the horizon of
    interest and check that results do not move when T grows. The truncated system
    can be invertible even when the model is indeterminate: determinacy comes from
    solve_first_order() (root count), not from here.
    """
    eps_path = np.atleast_2d(np.asarray(eps_path, dtype=float))
    D = np.atleast_2d(np.asarray(D, dtype=float))
    T = eps_path.shape[0]
    n = D.shape[0]
    rhs = -(eps_path @ D.T)
    if x_init is not None:
        rhs[0] -= np.asarray(A, dtype=float) @ np.asarray(x_init, dtype=float)
    x = spla.spsolve(stacked_jacobian(A, B, C, T), rhs.ravel())
    return np.asarray(x).reshape(T, n)


def _period_jacobians(f, ylag, y, ylead, eps, h0):
    def jac(which, x0):
        out = np.empty((y.size, x0.size))
        for j in range(x0.size):
            h = h0 * max(1.0, abs(x0[j]))
            args_p = [ylag, y, ylead, eps]
            args_m = [ylag, y, ylead, eps]
            xp, xm = x0.copy(), x0.copy()
            xp[j] += h
            xm[j] -= h
            args_p[which], args_m[which] = xp, xm
            out[:, j] = (np.asarray(f(*args_p)) - np.asarray(f(*args_m))) / (2.0 * h)
        return out

    return jac(0, ylag), jac(1, y), jac(2, ylead)


def perfect_foresight(f, y_ss, eps_path, y_init=None, y_terminal=None,
                      initial_guess=None, newton: str = "full", jacobians=None,
                      tol: float = 1e-10, max_iter: int = 50,
                      homotopy_steps: int = 1) -> tuple[np.ndarray, dict]:
    """Nonlinear deterministic transition: solve f(y_{t-1}, y_t, y_{t+1}, eps_t) = 0 for
    t = 0..T-1, given y_{-1} = y_init (default y_ss) and y_T = y_terminal (default y_ss),
    by Newton's method on the stacked system (Juillard 1996; Auclert et al. 2021).

    newton="full" re-evaluates the Jacobian at each iterate (finite differences per
    period); newton="quasi" reuses the steady-state Jacobian (pass `jacobians`=(A,B,C,D)
    or they are computed by finite differences), which is fast for moderate shocks.
    homotopy_steps > 1 scales the shocks up gradually, reusing each solution as the
    next guess: use it for large shocks. Returns (Y levels T x n, info dict).
    """
    y_ss = np.asarray(y_ss, dtype=float)
    eps_path = np.atleast_2d(np.asarray(eps_path, dtype=float))
    T, m = eps_path.shape
    n = y_ss.size
    y_init = y_ss if y_init is None else np.asarray(y_init, dtype=float)
    y_term = y_ss if y_terminal is None else np.asarray(y_terminal, dtype=float)
    Y = np.tile(y_ss, (T, 1)) if initial_guess is None else np.array(initial_guess, dtype=float)
    h0 = np.cbrt(np.finfo(float).eps)

    lu = None
    if newton == "quasi":
        A, B, C, _ = jacobians if jacobians is not None else jacobians_fd(f, y_ss, m)
        lu = spla.splu(stacked_jacobian(A, B, C, T))
    elif newton != "full":
        raise ValueError("newton must be 'full' or 'quasi'")

    def residuals(Yc, eps):
        Ylag = np.vstack([y_init, Yc[:-1]])
        Ylead = np.vstack([Yc[1:], y_term])
        return np.array([f(Ylag[t], Yc[t], Ylead[t], eps[t]) for t in range(T)], dtype=float)

    def full_jacobian(Yc, eps):
        Ylag = np.vstack([y_init, Yc[:-1]])
        Ylead = np.vstack([Yc[1:], y_term])
        rows, cols, vals = [], [], []
        for t in range(T):
            Jl, J0, Jf = _period_jacobians(f, Ylag[t], Yc[t], Ylead[t], eps[t], h0)
            for blk, s in ((Jl, t - 1), (J0, t), (Jf, t + 1)):
                if 0 <= s < T:
                    r, c = np.nonzero(blk)
                    rows.append(t * n + r)
                    cols.append(s * n + c)
                    vals.append(blk[r, c])
        return sp.csc_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                             shape=(n * T, n * T))

    history = []
    iterations = 0
    for step in range(1, homotopy_steps + 1):
        eps = eps_path * (step / homotopy_steps)
        R = residuals(Y, eps)
        err = float(np.max(np.abs(R)))
        for _ in range(max_iter):
            if err < tol:
                break
            iterations += 1
            if lu is not None:
                dY = lu.solve(-R.ravel()).reshape(T, n)
            else:
                dY = spla.spsolve(full_jacobian(Y, eps), -R.ravel()).reshape(T, n)
            lam = 1.0
            while lam > 1e-4:
                Y_new = Y + lam * dY
                R_new = residuals(Y_new, eps)
                err_new = float(np.max(np.abs(R_new)))
                if np.all(np.isfinite(R_new)) and err_new < (1 - 1e-4 * lam) * err:
                    break
                lam *= 0.5
            else:
                raise ConvergenceError(
                    f"Line search failed at homotopy step {step}/{homotopy_steps} "
                    f"(max residual {err:.2e}). Try more homotopy_steps, newton='full', "
                    "a longer T, or a better initial_guess.")
            Y, R, err = Y_new, R_new, err_new
            history.append(err)
        if err >= tol:
            raise ConvergenceError(
                f"No convergence in {max_iter} iterations at homotopy step {step}/"
                f"{homotopy_steps} (max residual {err:.2e}).")
    return Y, {"iterations": iterations, "max_residual": err, "residual_history": history}


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------

def _brock_mirman(alpha=0.36, beta=0.96, rho=0.9):
    """Stochastic growth model with log utility and full depreciation, in logs.

    y = (k, c, z), k_t chosen at t. Exact policy: k_t = log(alpha beta) + z_t + alpha k_{t-1},
    c_t = log(1 - alpha beta) + z_t + alpha k_{t-1}; it holds with and without
    uncertainty, so first-order and perfect-foresight solutions are exact.
    """
    def f(yl, y, yf, e):
        k, c, z = y
        return np.array([
            np.exp(-c) - alpha * beta * np.exp(yf[2] + (alpha - 1) * k - yf[1]),
            np.exp(c) + np.exp(k) - np.exp(z + alpha * yl[0]),
            z - rho * yl[2] - e[0],
        ])

    k_ss = np.log(alpha * beta) / (1 - alpha)
    c_ss = np.log(1 - alpha * beta) + alpha * k_ss
    return f, np.array([k_ss, c_ss, 0.0])


def _brock_mirman_levels(alpha=0.36, beta=0.96, rho=0.9):
    """The same model in levels, y = (K, C, Z): the solution is nonlinear in y, so
    Newton needs several iterations and first order is only an approximation."""
    def f(yl, y, yf, e):
        K, C, Z = y
        return np.array([
            1.0 / C - alpha * beta * yf[2] * K ** (alpha - 1) / yf[1],
            C + K - Z * yl[0] ** alpha,
            np.log(Z) - rho * np.log(yl[2]) - e[0],
        ])

    K_ss = (alpha * beta) ** (1 / (1 - alpha))
    return f, np.array([K_ss, K_ss ** alpha - K_ss, 1.0])


def _nk3(phi_pi=1.5, phi_x=0.125, beta=0.99, sigma=1.0, kappa=0.1, rho=0.5):
    """Three-equation NK model, y = (x, pi, i, v); linear, so A..D are exact."""
    A = np.zeros((4, 4)); B = np.zeros((4, 4)); C = np.zeros((4, 4)); D = np.zeros((4, 1))
    # (1) x_t = E x_{t+1} - (1/sigma)(i_t - E pi_{t+1})
    B[0, 0], C[0, 0], B[0, 2], C[0, 1] = 1.0, -1.0, 1.0 / sigma, -1.0 / sigma
    # (2) pi_t = beta E pi_{t+1} + kappa x_t
    B[1, 1], C[1, 1], B[1, 0] = 1.0, -beta, -kappa
    # (3) i_t = phi_pi pi_t + phi_x x_t + v_t
    B[2, 2], B[2, 1], B[2, 0], B[2, 3] = 1.0, -phi_pi, -phi_x, -1.0
    # (4) v_t = rho v_{t-1} + eps_t
    B[3, 3], A[3, 3], D[3, 0] = 1.0, -rho, -1.0
    lam = 1.0 / ((1 - beta * rho) * (sigma * (1 - rho) + phi_x) + kappa * (phi_pi - rho))
    psi = {"x": -(1 - beta * rho) * lam, "pi": -kappa * lam}
    return A, B, C, D, psi


def selftest(verbose: bool = True) -> bool:
    """Run the toolkit's checks on models with known solutions. Returns True if all pass."""
    results = []

    def check(name, ok, detail=""):
        results.append(bool(ok))
        if verbose:
            print(f"{'PASS' if ok else 'FAIL'}  {name}{('  ' + detail) if detail else ''}")

    # 1. AR(1)
    s = solve_first_order([[-0.7]], [[1.0]], [[0.0]], [[-1.0]])
    check("AR(1): P = rho, Q = 1", abs(s.P[0, 0] - 0.7) < 1e-12 and abs(s.Q[0, 0] - 1) < 1e-12)

    # 2. Explosive backward-looking model has no stable solution
    try:
        solve_first_order([[-1.5]], [[1.0]], [[0.0]], [[-1.0]])
        check("explosive model raises NoStableSolutionError", False)
    except NoStableSolutionError:
        check("explosive model raises NoStableSolutionError", True)

    # 3. Brock-Mirman: first order is exact in logs
    alpha, rho = 0.36, 0.9
    f, y_ss = _brock_mirman(alpha=alpha, rho=rho)
    check("Brock-Mirman: steady-state residual < 1e-12",
          steady_state_residual(f, y_ss, 1) < 1e-12)
    A, B, C, D = jacobians_fd(f, y_ss, 1)
    s = solve_first_order(A, B, C, D)
    P_exact = np.array([[alpha, 0, rho], [alpha, 0, rho], [0, 0, rho]])
    Q_exact = np.array([[1.0], [1.0], [1.0]])
    err = max(np.max(np.abs(s.P - P_exact)), np.max(np.abs(s.Q - Q_exact)))
    check("Brock-Mirman: P and Q match the closed form", err < 1e-7, f"max error {err:.1e}")

    # 4. State-space IRF equals sequence-space IRF
    T = 300
    x_ss_irf = irf(s, 0, horizon=T)
    eps_path = np.zeros((T, 1)); eps_path[0, 0] = 1.0
    x_seq = irf_sequence_space(A, B, C, D, eps_path)
    err = np.max(np.abs(x_ss_irf[:100] - x_seq[:100]))
    check("state-space IRF = sequence-space IRF", err < 1e-10, f"max diff {err:.1e}")

    # 5. Theoretical moments vs. long simulation
    mom = moments(s, [[0.01 ** 2]])
    sim = simulate(s, 200_000, [[0.01 ** 2]], rng=0, burn_in=1000)
    rel = abs(sim[:, 0].std() / mom["std"][0] - 1)
    check("theoretical std matches simulated std (k)", rel < 0.02, f"rel. diff {rel:.3f}")

    # 6. Perfect foresight is exact for Brock-Mirman. In levels the solution is
    #    nonlinear, so this exercises the Newton iterations (in logs one step suffices).
    fL, yL_ss = _brock_mirman_levels(alpha=alpha, rho=rho)
    T = 200
    eps_path = np.zeros((T, 1)); eps_path[0, 0] = 0.3
    z = np.zeros(T); logK_exact = np.zeros(T)
    logK_prev = np.log(yL_ss[0])
    for t in range(T):
        z[t] = (rho * z[t - 1] if t > 0 else 0.0) + eps_path[t, 0]
        logK_exact[t] = np.log(alpha * 0.96) + z[t] + alpha * logK_prev
        logK_prev = logK_exact[t]
    Y, info = perfect_foresight(fL, yL_ss, eps_path, newton="full")
    err = np.max(np.abs(np.log(Y[:, 0]) - logK_exact))
    check("perfect foresight (full Newton, levels) matches exact path",
          err < 1e-8 and info["iterations"] > 1,
          f"max error {err:.1e}, {info['iterations']} iterations")
    AL, BL, CL, DL = jacobians_fd(fL, yL_ss, 1)
    Yq, infoq = perfect_foresight(fL, yL_ss, eps_path, newton="quasi", jacobians=(AL, BL, CL, DL))
    err = np.max(np.abs(np.log(Yq[:, 0]) - logK_exact))
    check("perfect foresight (quasi-Newton, levels) matches exact path", err < 1e-8,
          f"max error {err:.1e}, {infoq['iterations']} iterations")

    # 7. Small-shock limit: nonlinear transition / size -> linear IRF, error O(size)
    sL = solve_first_order(AL, BL, CL, DL)
    lin = irf(sL, 0, horizon=T)
    errs = []
    for size in (1e-2, 1e-3):
        eps_path = np.zeros((T, 1)); eps_path[0, 0] = size
        Ys, _ = perfect_foresight(fL, yL_ss, eps_path, newton="quasi", jacobians=(AL, BL, CL, DL))
        errs.append(np.max(np.abs((Ys - yL_ss) / size - lin)))
    check("small-shock limit: nonlinear/size -> linear IRF, error shrinks ~10x",
          errs[1] < 0.2 * errs[0] and errs[1] < 1e-2,
          f"errors {errs[0]:.1e} -> {errs[1]:.1e}")

    # 8. NK model: determinacy, closed form, indeterminacy
    A, B, C, D, psi = _nk3(phi_pi=1.5)
    s = solve_first_order(A, B, C, D)
    err = max(abs(s.Q[0, 0] - psi["x"]), abs(s.Q[1, 0] - psi["pi"]))
    check("NK: impact responses match undetermined coefficients", err < 1e-10, f"max error {err:.1e}")
    try:
        A, B, C, D, _ = _nk3(phi_pi=0.8, phi_x=0.0)
        solve_first_order(A, B, C, D)
        check("NK with phi_pi < 1 raises IndeterminacyError", False)
    except IndeterminacyError:
        check("NK with phi_pi < 1 raises IndeterminacyError", True)

    ok = all(results)
    if verbose:
        print(f"\n{sum(results)}/{len(results)} checks passed")
    return ok


if __name__ == "__main__":
    import sys

    sys.exit(0 if selftest() else 1)
