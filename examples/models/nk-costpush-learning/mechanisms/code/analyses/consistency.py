"""The behavioral DAG against the solver (behavioral-dag.md, section 7): steady state, the
perceived response to one unit of news, and the realized responses to every shock under
learning and full information (superposed over news dates), in the solver's output
units; also every ladder variant, and certainty equivalence in the solver."""

from __future__ import annotations

import itertools

import numpy as np

from common import T, bm, epi4, expected, require, respond, tk, units, variant, write_json

TOL = 1e-6
EXTRA = ["Epi1", "Epi4", "fe_pi", "uP_hat", "uT_hat"]


def dag_outputs(res):
    """Every solver output the DAG reproduces, in output units."""
    out = {name: units(v, res.paths[v] if v in res.paths else res.shocks[v])
           for v, name in bm.SOLVER_NAME.items()}
    e1 = expected(res, "Pi", 1)
    out["Epi1"] = 400.0 * e1
    out["Epi4"] = epi4(res)
    out["fe_pi"] = 400.0 * (res.paths["Pi"] - np.concatenate([[0.0], e1[:-1]]))
    for b, path in res.beliefs.items():
        out[b] = 400.0 * path
    return out


def compare(res, irf):
    per_var, worst = {}, 0.0
    for name, a in dag_outputs(res).items():
        b = irf[name].to_numpy()
        scale = np.abs(b).max()
        d = float(np.abs(a - b).max() / scale) if scale > 1e-12 else float(np.abs(a - b).max())
        per_var[name] = {"rel_diff": d, "impact_dag": float(a[0]), "impact_solver": float(b[0])}
        worst = max(worst, d)
    return per_var, worst


def main():
    model, ss, jac = variant()
    out = {"T": T, "tolerance": TOL,
           "steady_state": {"targets": {t: ss[t] for t in model.targets},
                            "note": "the DAG works in deviations; the solver's steady state "
                                    "is the point of linearization (model.tex 5.2)"},
           "measure": "max over t of |DAG - solver| relative to max over t of |solver|, per "
                      "output, in the solver's output units; an output that does not move "
                      "(max |solver| < 1e-12) is compared in absolute terms",
           "shocks": {}}
    worst = 0.0
    for info in bm.INFOS:
        sol = bm.solver_solution(info=info)
        for shock in bm.SHOCKS:
            res = respond(shock, info)
            per_var, w = compare(res, sol.irf(shock, horizon=T))
            out["shocks"][f"{shock}/{info}"] = {"max_rel_diff": w, "variables": per_var,
                                                "condition_number_H_U": res.cond}
            worst = max(worst, w)
    # The perceived response to one standard deviation of news, sigma_a
    sol = bm.solver_solution()
    p = model.params
    imp = bm.impulse("eps_P", "learning", T)
    r = tk.ge_solve(model, ss, imp.path, T, jac=jac)
    pirf = sol.perceived_irf("a", horizon=T)
    sa = p["sigma_a_frac"]
    news_worst = 0.0
    for v, name in bm.SOLVER_NAME.items():
        if v in ("rr", "z", "m"):
            continue
        a = sa * units(v, r.paths[v] if v in r.paths else r.shocks[v])
        b = pirf[name].to_numpy()
        news_worst = max(news_worst, float(np.abs(a - b).max() / max(np.abs(b).max(), 1e-12)))
    out["perceived_news_response"] = {"max_rel_diff": news_worst,
                                      "note": "ge_solve on the path (1, k rho, k rho^2, ...) "
                                              "times sigma_a vs Solution.perceived_irf('a')"}
    # Every ladder variant, cost-push shocks
    ladder = {}
    for n in range(3):
        for sw in itertools.combinations(bm.SWITCHES, n):
            for info in bm.INFOS:
                sol_v = bm.solver_solution(switches=sw, info=info)
                for shock in bm.COST_PUSH:
                    _, w = compare(respond(shock, info, sw), sol_v.irf(shock, horizon=T))
                    ladder[f"{'+'.join(sw) or 'baseline'} off/{info}/{shock}"] = w
    out["ladder_variants"] = {"max_rel_diff": max(ladder.values()), "each": ladder}
    # Certainty equivalence: the perceived transition matrix does not depend on information
    P_l, P_f = bm.solver_solution().fo.P, bm.solver_solution(info="full").fo.P
    out["certainty_equivalence"] = {
        "max_abs_diff_P": float(np.abs(P_l - P_f).max()),
        "note": "the solver's perceived-model transition matrix P is the same under learning "
                "and full information: agents' decision rules are identical functions of "
                "their beliefs; only the shock loadings Q differ"}
    hc = {s: tk.horizon_check(model, ss, bm.impulse(s, "learning", T).path, T)
          for s in ("eps_P", "eps_m")}
    out["horizon_check"] = hc
    out["max_rel_diff"] = max(worst, news_worst, out["ladder_variants"]["max_rel_diff"])
    write_json("consistency", out)
    require(max(abs(v) for v in out["steady_state"]["targets"].values()) < 1e-12,
            "steady state: a target is not zero")
    require(out["max_rel_diff"] < TOL,
            f"responses: DAG and solver differ by {out['max_rel_diff']:.1e} (relative)")
    require(out["certainty_equivalence"]["max_abs_diff_P"] < 1e-12,
            "certainty equivalence fails in the solver")
    require(all(h["ok"] for h in hc.values()), "baseline horizon check failed")
    return [("consistency: max relative difference to the solver (8 shock/info pairs)", worst),
            ("consistency: perceived news response vs solver", news_worst),
            ("consistency: ladder variants (16)", out["ladder_variants"]["max_rel_diff"]),
            ("certainty equivalence: max |P_learning - P_full|",
             out["certainty_equivalence"]["max_abs_diff_P"]),
            ("horizon check, baseline (smin ratio)", hc["eps_P"]["smin_ratio"])]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value:.2e}")
