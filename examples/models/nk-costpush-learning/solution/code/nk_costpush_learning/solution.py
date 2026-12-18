"""The Solution object of the NK-CPL solver (solver contract; technical report 5.4).

State X_t = (x_t, uP_t, uT_t): x are the code variables of the perceived model
(steady_state.VARIABLES: logs of positive variables, shocks in fractions), uP and uT the
true cost-push components. X_t = PP X_{t-1} + QQ eps_t with true innovations
eps = (eps_P, eps_T, eps_b, eps_m) in standard deviations.

Outputs are linear in (X_t, X_{t-1}): out_t = L0 X_t + L1 X_{t-1}. Agents' expectations
use the perceived law of motion: E^a_t x_{t+j} = P^j x_t.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import scipy.linalg as sla

from . import dsge_toolkit as tk
from .steady_state import VARIABLES

TRUE_SHOCKS = ["eps_P", "eps_T", "eps_b", "eps_m"]
SHOCK_DESCRIPTIONS = {
    "eps_P": "innovation to the persistent cost-push component u^P (unobserved)",
    "eps_T": "transitory cost-push component u^T (unobserved)",
    "eps_b": "discount-factor (demand) innovation (observed)",
    "eps_m": "monetary policy innovation (observed)",
}
SHOCK_STD = {"eps_P": "sigma_P", "eps_T": "sigma_T", "eps_b": "sigma_b", "eps_m": "sigma_m"}

PCT, ANN = "% deviation from steady state", "annualized percentage points"
OUTPUT_SPECS = {
    # name: (description, units)
    "Y": ("output", PCT), "C": ("consumption", PCT), "N": ("hours", PCT),
    "w": ("real wage", PCT), "MC": ("real marginal cost, incl. the cost-push wedge", PCT),
    "Lam": ("marginal utility of consumption", PCT),
    "Pi": ("price inflation", ANN), "Piw": ("nominal wage inflation", ANN),
    "R": ("nominal interest rate", ANN),
    "r": ("ex-ante real rate as agents perceive it, R_t - E^a_t Pi_{t+1}", ANN),
    "u": ("observed cost-push shock u_t (inflation units)", ANN),
    "uP_hat": ("agents' belief about the persistent component", ANN),
    "uT_hat": ("agents' belief about the transitory component", ANN),
    "uP": ("true persistent component", ANN), "uT": ("true transitory component", ANN),
    "belief_error": ("uP - uP_hat: misperception of the persistent component", ANN),
    "Epi1": ("agents' forecast of next quarter's inflation, E^a_t Pi_{t+1}", ANN),
    "Epi4": ("agents' forecast of inflation over the next four quarters", ANN),
    "fe_pi": ("inflation forecast error, Pi_t - E^a_{t-1} Pi_t", ANN),
    "z": ("discount-factor (demand) shock", PCT),
    "m": ("monetary policy shock in the Taylor rule", ANN),
}
OUTPUTS = list(OUTPUT_SPECS)
DESCRIPTIONS = {k: v[0] for k, v in OUTPUT_SPECS.items()}
UNITS = {k: v[1] for k, v in OUTPUT_SPECS.items()}


class Solution:
    """First-order solution (perceived model + true economy). Public outputs are in
    output units (UNITS); shock sizes in standard deviations."""

    def __init__(self, params, steady_state, fo, matrices, PP, QQ, info):
        self.params = params
        self.steady = steady_state
        self.fo = fo                  # perceived model: x_t = P x_{t-1} + Q e_t
        self.matrices = matrices      # (A, B, C, D) of the perceived model at the steady state
        self.PP, self.QQ = PP, QQ     # true economy
        self.info = info
        self._L0, self._L1 = self._output_maps()

    # -- output maps -------------------------------------------------------------------
    def _output_maps(self):
        n = len(VARIABLES)
        N = n + 2
        P = self.fo.P
        L0, L1 = np.zeros((len(OUTPUTS), N)), np.zeros((len(OUTPUTS), N))
        iv = {v: i for i, v in enumerate(VARIABLES)}
        ipi = iv["Pi"]
        P_pi = np.zeros(N); P_pi[:n] = P[ipi]                       # E^a_t pi_{t+1}
        Pj, P4 = np.eye(n), np.zeros(n)
        for _ in range(4):
            Pj = P @ Pj
            P4 += Pj[ipi]
        for r, name in enumerate(OUTPUTS):
            if name in ("Y", "C", "N", "w", "MC", "Lam", "z"):
                L0[r, iv[name]] = 100.0
            elif name in ("Pi", "Piw", "R", "m", "u", "uP_hat", "uT_hat"):
                L0[r, iv[name]] = 400.0
            elif name == "uP":
                L0[r, n] = 400.0
            elif name == "uT":
                L0[r, n + 1] = 400.0
            elif name == "belief_error":
                L0[r, n] = 400.0; L0[r, iv["uP_hat"]] = -400.0
            elif name == "r":
                L0[r, iv["R"]] = 400.0; L0[r] -= 400.0 * P_pi
            elif name == "Epi1":
                L0[r] = 400.0 * P_pi
            elif name == "Epi4":
                L0[r, :n] = 100.0 * P4
            elif name == "fe_pi":
                L0[r, ipi] = 400.0; L1[r] = -400.0 * P_pi
        return L0, L1

    def _frame(self, X: np.ndarray, X_prev: np.ndarray) -> pd.DataFrame:
        out = X @ self._L0.T + X_prev @ self._L1.T
        df = pd.DataFrame(out, columns=OUTPUTS)
        df.index.name = "t"
        return df

    def _shock_index(self, shock: str) -> int:
        if shock not in TRUE_SHOCKS:
            raise ValueError(f"Unknown shock '{shock}'. Valid names: {TRUE_SHOCKS}")
        return TRUE_SHOCKS.index(shock)

    def _path(self, eps: np.ndarray, X0: np.ndarray | None = None) -> pd.DataFrame:
        T = eps.shape[0]
        X = np.zeros((T, self.PP.shape[0]))
        x = np.zeros(self.PP.shape[0]) if X0 is None else X0
        prev = []
        for t in range(T):
            prev.append(x)
            x = self.PP @ x + self.QQ @ eps[t]
            X[t] = x
        return self._frame(X, np.array(prev))

    # -- contract ----------------------------------------------------------------------
    def irf(self, shock: str, horizon: int = 40, size: float = 1.0) -> pd.DataFrame:
        """Response to `size` standard deviations of the true innovation `shock` at t = 0
        (a surprise to the agents), in output units."""
        eps = np.zeros((horizon, len(TRUE_SHOCKS)))
        eps[0, self._shock_index(shock)] = size
        return self._path(eps)

    def transition(self, paths: dict, horizon: int | None = None) -> pd.DataFrame:
        """Response to given paths of true innovations {shock: array}, in standard
        deviations. Each innovation is a surprise at its date: under learning, agents
        cannot anticipate shocks they do not even observe separately."""
        T = horizon or max(len(v) for v in paths.values())
        eps = np.zeros((T, len(TRUE_SHOCKS)))
        for k, v in paths.items():
            v = np.asarray(v, dtype=float)[:T]
            eps[:len(v), self._shock_index(k)] = v
        return self._path(eps)

    def simulate(self, periods: int, seed: int = 0, burn_in: int = 1000) -> pd.DataFrame:
        rng = np.random.default_rng(seed)
        eps = rng.standard_normal((burn_in + periods, len(TRUE_SHOCKS)))
        df = self._path(eps).iloc[burn_in:].reset_index(drop=True)
        df.index.name = "t"
        return df

    def _augmented(self):
        """Z_t = (X_t, X_{t-1}): Z_t = F Z_{t-1} + G eps_t; out_t = H Z_t."""
        N = self.PP.shape[0]
        F = np.zeros((2 * N, 2 * N)); F[:N, :N] = self.PP; F[N:, :N] = np.eye(N)
        G = np.zeros((2 * N, self.QQ.shape[1])); G[:N] = self.QQ
        H = np.hstack([self._L0, self._L1])
        return F, G, H

    def covariance(self) -> np.ndarray:
        """Unconditional covariance of the outputs (order: OUTPUTS)."""
        F, G, H = self._augmented()
        S = sla.solve_discrete_lyapunov(F, G @ G.T)
        return H @ S @ H.T

    def moments(self) -> pd.DataFrame:
        """Theoretical moments of the outputs: mean (0: deviations), std, first
        autocorrelation, correlation with output."""
        F, G, H = self._augmented()
        S = sla.solve_discrete_lyapunov(F, G @ G.T)
        cov, cov1 = H @ S @ H.T, H @ F @ S @ H.T
        std = np.sqrt(np.clip(np.diag(cov), 0, None))
        iy = OUTPUTS.index("Y")
        with np.errstate(divide="ignore", invalid="ignore"):
            ac1 = np.diag(cov1) / np.diag(cov)
            corr_y = cov[:, iy] / (std * std[iy])
        zero = std < 1e-10 * max(1.0, std.max())          # e.g. belief_error under full info
        ac1[zero], corr_y[zero], std[zero] = np.nan, np.nan, 0.0
        return pd.DataFrame({"mean": 0.0, "std": std, "autocorr1": ac1, "corr_Y": corr_y},
                            index=OUTPUTS)

    def variance_decomposition(self) -> pd.DataFrame:
        """Share of each true shock in the unconditional variance of each output."""
        F, G, H = self._augmented()
        shares = {}
        tot = None
        for j, s in enumerate(TRUE_SHOCKS):
            Gj = G[:, [j]]
            vj = np.diag(H @ sla.solve_discrete_lyapunov(F, Gj @ Gj.T) @ H.T)
            shares[s] = vj
            tot = vj if tot is None else tot + vj
        with np.errstate(divide="ignore", invalid="ignore"):
            return pd.DataFrame({s: v / tot for s, v in shares.items()}, index=OUTPUTS)

    def state_space(self) -> dict:
        """True economy X_t = P X_{t-1} + Q eps_t, outputs out_t = L X_t + L_lag X_{t-1}.
        X in code units (log deviations of positive variables, shocks in fractions);
        eps in standard deviations. For a Kalman filter, pick observables' rows of L
        (all observables except fe_pi have L_lag = 0)."""
        return {"P": self.PP.copy(), "Q": self.QQ.copy(),
                "names": VARIABLES + ["uP", "uT"], "shock_names": list(TRUE_SHOCKS),
                "L": self._L0.copy(), "L_lag": self._L1.copy(), "output_names": list(OUTPUTS),
                "output_units": dict(UNITS), "steady_state": dict(self.steady),
                "perceived": {"P": self.fo.P.copy(), "Q": self.fo.Q.copy(),
                              "shock_names": ["e1", "e2", "eps_b", "eps_m"]}}

    def perceived_irf(self, shock: str = "a", horizon: int = 40, size: float = 1.0):
        """Responses as agents expect them at t = 0: to one std of their forecast error
        a_t of u ('a'; under full information use 'eps_P' or 'eps_T'), or of eps_b/eps_m.
        Equals the true response only if no further surprises follow."""
        names = (["eps_P", "eps_T"] if self.params["full_info"] else ["a", "unused"]) + \
            ["eps_b", "eps_m"]
        if shock not in names or shock == "unused":
            raise ValueError(f"Unknown perceived shock '{shock}'. Valid: "
                             f"{[s for s in names if s != 'unused']}")
        X = tk.irf(self.fo, names.index(shock), horizon, size)
        Xf = np.hstack([X, np.zeros((horizon, 2))])
        prev = np.vstack([np.zeros((1, Xf.shape[1])), Xf[:-1]])
        df = self._frame(Xf, prev)
        return df.drop(columns=["uP", "uT", "belief_error"])
