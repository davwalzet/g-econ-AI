"""The behavioral DAG against the solver (behavioral-dag.md, section 7): steady state and
first-order responses to every shock, in the solver's output units."""

from __future__ import annotations

import numpy as np

from common import T, baseline, bm, require, tk, write_json

TOL = 1e-6


def main():
    import tank_habits as solver

    model, ss, jac = baseline()
    s = solver.steady_state()
    steady = {"targets": {t: ss[t] for t in model.targets},
              "shared_max_abs_diff": max(abs(ss[v] - s[bm.SHARED[v]]) for v in bm.SHARED)}
    sol = solver.solve()
    out = {"T": T, "tolerance": TOL, "steady_state": steady, "shocks": {},
           "measure": "max over t of |DAG - solver| relative to max over t of |solver|, per "
                      "variable, in the solver's output units; a variable that does not "
                      "respond to a shock (max |solver| < 1e-12) is compared in absolute terms"}
    worst = 0.0
    for shock in bm.SHOCKS:
        res = tk.ge_solve(model, ss, bm.exogenous_path(shock, T), T, jac=jac)
        irf = sol.irf(shock, horizon=T)
        per_var = {}
        for v, name in bm.SOLVER_NAME.items():
            a, b = bm.UNITS(v, res.paths[v], ss), irf[name].to_numpy()
            scale = np.abs(b).max()
            d = float(np.abs(a - b).max() / scale) if scale > 1e-12 else float(np.abs(a - b).max())
            per_var[v] = {"rel_diff": d, "impact_dag": float(a[0]), "impact_solver": float(b[0])}
            worst = max(worst, d)
        out["shocks"][shock] = {"max_rel_diff": max(x["rel_diff"] for x in per_var.values()),
                                "condition_number_H_U": res.cond, "variables": per_var}
    hc = tk.horizon_check(model, ss, bm.exogenous_path("eps_m", T), T)
    hc_a = tk.horizon_check(model, ss, bm.exogenous_path("eps_a", T), T)
    out["horizon_check"] = {"eps_m": hc, "eps_a": hc_a}
    out["max_rel_diff"] = worst
    write_json("consistency", out)
    require(max(abs(v) for v in steady["targets"].values()) < 1e-10,
            "steady state: a target is not zero at the solver's steady state")
    require(steady["shared_max_abs_diff"] < 1e-10, "steady state: DAG and solver differ")
    require(worst < TOL, f"responses: DAG and solver differ by {worst:.1e} (relative)")
    require(hc["ok"] and hc_a["ok"], "baseline horizon check failed: " + hc["message"])
    return [("consistency: steady-state targets", max(abs(v) for v in steady["targets"].values())),
            ("consistency: max relative difference to the solver", worst),
            ("horizon check, baseline (smin ratio)", hc["smin_ratio"])]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value:.2e}")
