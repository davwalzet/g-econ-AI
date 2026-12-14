"""The Solution object every method of the TANK-H solver returns (solver contract)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import dsge_toolkit as tk
from .equations import SHOCKS
from .steady_state import VARIABLES

# Output units: positive quantities in % deviations (100 x log deviation); inflation, the
# nominal rate and the policy shock in annualized percentage points (400 x log deviation).
SCALE = {v: (400.0 if v in ("Pi", "R", "m") else 100.0) for v in VARIABLES}
UNITS = {v: ("annualized percentage points" if SCALE[v] == 400.0 else
             "% deviation from steady state") for v in VARIABLES}
UNITS["r"] = "annualized percentage points"
DESCRIPTIONS = {
    "CR": "consumption of a Ricardian household", "CH": "consumption of a hand-to-mouth household",
    "C": "aggregate consumption", "Y": "output", "N": "hours", "W": "real wage",
    "MC": "real marginal cost", "Pi": "inflation", "R": "nominal interest rate",
    "A": "technology", "m": "monetary policy shock (in the Taylor rule)",
    "r": "ex-ante real interest rate, R_t - E_t Pi_{t+1} (derived)",
}
OUTPUTS = VARIABLES + ["r"]


class Solution:
    """First-order solution x_t = P x_{t-1} + Q eps_t in code units (log deviations, m in
    levels, eps in standard deviations). Every public output is in output units."""

    def __init__(self, params, steady_state, fo, matrices, info):
        self.params = params
        self.steady = steady_state
        self.fo = fo
        self.matrices = matrices          # (A, B, C, D) at the steady state
        self.info = info
        self._iR, self._iPi = VARIABLES.index("R"), VARIABLES.index("Pi")

    # -- helpers ---------------------------------------------------------------------
    def _output_map(self) -> np.ndarray:
        """Matrix L with outputs = L x: scaled variables, then r = 400 (x_R - E_t x_Pi,t+1)
        with E_t x_{t+1} = P x_t (no anticipated future shocks)."""
        n = len(VARIABLES)
        L = np.diag([SCALE[v] for v in VARIABLES])
        r = np.zeros(n)
        r[self._iR] = 400.0
        r -= 400.0 * self.fo.P[self._iPi]
        return np.vstack([L, r])

    def _frame(self, X: np.ndarray, X_next: np.ndarray | None = None) -> pd.DataFrame:
        """Outputs from code deviations X (T x n). X_next[t] = E_t x_{t+1}; default P x_t."""
        out = X @ self._output_map().T
        if X_next is not None:
            out[:, -1] = 400.0 * (X[:, self._iR] - X_next[:, self._iPi])
        df = pd.DataFrame(out, columns=OUTPUTS)
        df.index.name = "t"
        return df

    def _shock_index(self, shock: str) -> int:
        if shock not in SHOCKS:
            raise ValueError(f"Unknown shock '{shock}'. Valid names: {SHOCKS}")
        return SHOCKS.index(shock)

    # -- contract ----------------------------------------------------------------------
    def irf(self, shock: str, horizon: int = 40, size: float = 1.0) -> pd.DataFrame:
        """Impulse response to `size` standard deviations of `shock` at t = 0."""
        X = tk.irf(self.fo, self._shock_index(shock), horizon, size)
        return self._frame(X)

    def simulate(self, periods: int, seed: int = 0, burn_in: int = 1000) -> pd.DataFrame:
        X = tk.simulate(self.fo, periods, np.eye(len(SHOCKS)), rng=seed, burn_in=burn_in)
        return self._frame(X)

    def moments(self) -> pd.DataFrame:
        """Theoretical moments of the outputs (deviations from the steady state)."""
        P, Q = self.fo.P, self.fo.Q
        import scipy.linalg as sla
        S = sla.solve_discrete_lyapunov(P, Q @ Q.T)
        L = self._output_map()
        cov = L @ S @ L.T
        cov1 = L @ P @ S @ L.T                  # E[out_t out_{t-1}']
        std = np.sqrt(np.clip(np.diag(cov), 0, None))
        iy = OUTPUTS.index("Y")
        with np.errstate(divide="ignore", invalid="ignore"):
            ac1 = np.diag(cov1) / np.diag(cov)
            corr_y = cov[:, iy] / (std * std[iy])
        return pd.DataFrame({"mean": 0.0, "std": std, "autocorr1": ac1, "corr_Y": corr_y},
                            index=OUTPUTS)

    def state_space(self) -> dict:
        """x_t = P x_{t-1} + Q eps_t; x in code units (log deviations, m in levels)."""
        return {"P": self.fo.P.copy(), "Q": self.fo.Q.copy(), "names": list(VARIABLES),
                "shock_names": list(SHOCKS), "steady_state": dict(self.steady),
                "units": "log deviations of positive variables; m in levels; "
                         "eps in standard deviations",
                "output_scale": dict(SCALE)}

    def transition(self, paths: dict, horizon: int | None = None) -> pd.DataFrame:
        """Response to given (possibly anticipated) innovation paths {shock: array}, in
        standard deviations; sequence-space solution of the linearized model."""
        T = horizon or max(len(v) for v in paths.values())
        eps = np.zeros((T, len(SHOCKS)))
        for k, v in paths.items():
            v = np.asarray(v, dtype=float)[:T]
            eps[:len(v), self._shock_index(k)] = v
        A, B, C, D = self.matrices
        X = tk.irf_sequence_space(A, B, C, D, eps)
        X_next = np.vstack([X[1:], np.zeros((1, X.shape[1]))])   # perfect foresight
        return self._frame(X, X_next)
