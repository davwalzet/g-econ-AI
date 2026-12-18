"""Robustness of the findings, one parameter at a time (counterfactuals.md, section 9).

The user validated the solver at the defaults only. The grid spans the ranges the
solver's accuracy checks drew from (nk_costpush_learning.accuracy.DRAW_RANGES), where its
50 random draws pass every check; it is therefore exploratory. At every point the DAG is
checked against the solver again, and the real-rate rule with horizon_check; a finding
that relies on a counterfactual is evaluated only where it is well posed. The horizon T
grows with rho_P so that the persistent component dies out within it (horizon())."""

from __future__ import annotations

import numpy as np

from common import T, bm, require, respond, summary, tk, units, variant, write_json
from counterfactuals import real_rate_rule
from shock_analysis import hypothesis, pricing_split

GRID = {"rho_P": np.linspace(0.5, 0.98, 7), "sigma_T": np.linspace(0.02, 0.3, 7),
        "xi_p": np.linspace(0.4, 0.85, 7), "xi_w": np.linspace(0.4, 0.85, 7),
        "h": np.linspace(0.0, 0.9, 7), "phi_pi": np.linspace(1.2, 3.0, 7),
        "rho_R": np.linspace(0.0, 0.95, 7), "phi": np.linspace(0.25, 4.0, 7)}

FINDINGS = {
    "F1": "learning lowers inflation on impact after a persistent cost-push shock",
    "F2": "learning raises inflation on impact after a transitory cost-push shock",
    "F3": "the learning effect on impact inflation runs through firms' expected marginal "
          "cost: at least all of it (share >= 1)",
    "F4": "expected real wages offset more than half of the expected cost-push gap",
    "F5": "learning lowers the 20-quarter output loss after a persistent shock and raises it "
          "after a transitory one",
    "F6": "the Taylor rule dampens the learning effect on impact inflation (larger under the "
          "real-rate rule)",
}


T_HC = 150                  # horizon of the well-posedness checks on the grid


def horizon(params):
    """T long enough that the persistent component has died out (rho_P^T < 1e-6)."""
    rho = params.get("rho_P", bm.dag_params()["rho_P"])
    return max(T, int(np.ceil(np.log(1e-6) / np.log(rho))))


def point(params):
    key = tuple(sorted(params.items()))
    TT = horizon(params)
    model, ss, jac = variant(params=key, T=TT)
    jac_rule = tk.block_jacobian(bm.pricing_rule, bm.PRICING_RULE_INPUTS, ["Pi_f"], ss, TT,
                                 model.params)
    res, summ, pr = {}, {}, {}
    for shock in bm.COST_PUSH:
        for info in bm.INFOS:
            r = respond(shock, info, params=key, T=TT)
            res[(shock, info)] = r
            summ[(shock, info)] = {v: summary(v, units(v, r.paths[v])) for v in ("Pi", "Y")}
            ps, _ = pricing_split(r, jac_rule)
            pr[(shock, info)] = {c: {"impact": float(units("Pi", x)[0]),
                                     "cumulative": float(units("Pi", x)[:8].sum() / 4)}
                                 for c, x in ps.items()}
    # the DAG against the solver at this point
    irf = bm.solver_solution(params).irf("eps_P", horizon=TT)["Pi"].to_numpy()
    dag = units("Pi", res[("eps_P", "learning")].paths["Pi"])
    consistency = float(np.abs(dag - irf).max() / np.abs(irf).max())
    L = {"pricing": pr[("eps_P", "learning")], "totals": summ[("eps_P", "learning")]}
    F = {"pricing": pr[("eps_P", "full")], "totals": summ[("eps_P", "full")]}
    h = hypothesis(L, F)["impact"]
    rr_model = model.replace("policy", real_rate_rule, inputs=["Pi(+1)", "m"], outputs=["R"])
    hc = tk.horizon_check(rr_model, ss, bm.impulse("eps_P", "learning", T_HC, params=params).path,
                          T_HC)
    f6 = None
    if hc["ok"]:
        lr = bm.respond(rr_model, ss, bm.impulse("eps_P", "learning", TT, params=params), TT)
        fr = bm.respond(rr_model, ss, bm.impulse("eps_P", "full", TT, params=params), TT)
        eff_rr = units("Pi", lr.paths["Pi"] - fr.paths["Pi"])[0]
        eff = summ[("eps_P", "learning")]["Pi"]["impact"] - summ[("eps_P", "full")]["Pi"]["impact"]
        f6 = bool(abs(eff_rr) > abs(eff))
    dY = {s: summ[(s, "learning")]["Y"]["cumulative"] - summ[(s, "full")]["Y"]["cumulative"]
          for s in bm.COST_PUSH}
    return {
        "k": model.params["k"], "T": TT, "consistency": consistency,
        "Pi_impact": {f"{s}/{i}": summ[(s, i)]["Pi"]["impact"] for s in bm.COST_PUSH
                      for i in bm.INFOS},
        "share_expected_marginal_cost": h["share_expected_marginal_cost"],
        "wage_offset": h["wage_offset_of_expected_cost_push"],
        "dY_cumulative": dY, "real_rate_rule_well_posed": hc["ok"],
        "findings": {
            "F1": summ[("eps_P", "learning")]["Pi"]["impact"] < summ[("eps_P", "full")]["Pi"]["impact"],
            "F2": summ[("eps_T", "learning")]["Pi"]["impact"] > summ[("eps_T", "full")]["Pi"]["impact"],
            "F3": h["share_expected_marginal_cost"] >= 1.0,
            "F4": h["wage_offset_of_expected_cost_push"] > 0.5,
            "F5": dY["eps_P"] > 0 and dY["eps_T"] < 0,
            "F6": f6,
        }}


def main():
    out = {"grid": {k: list(v) for k, v in GRID.items()}, "findings": FINDINGS,
           "note": "exploratory: the user validated the solver at the defaults only; the grid "
                   "spans the solver's accuracy-check draw ranges", "points": {}}
    worst = 0.0
    for name, values in GRID.items():
        out["points"][name] = []
        for v in values:
            r = point({name: float(v)})
            r["value"] = float(v)
            out["points"][name].append(r)
            worst = max(worst, r["consistency"])
    summary_ = {}
    for f in FINDINGS:
        res = [(n, r["value"], r["findings"][f]) for n, pts in out["points"].items() for r in pts]
        held = [x for x in res if x[2] is True]
        failed = [(n, v) for n, v, ok in res if ok is False]
        na = [(n, v) for n, v, ok in res if ok is None]
        summary_[f] = {"holds": len(held), "fails": failed, "not_applicable": na,
                       "of": len(res)}
    out["summary"] = summary_
    shares = [r["share_expected_marginal_cost"] for pts in out["points"].values() for r in pts]
    offs = [r["wage_offset"] for pts in out["points"].values() for r in pts]
    out["ranges"] = {"share_expected_marginal_cost": [min(shares), max(shares)],
                     "wage_offset": [min(offs), max(offs)]}
    out["max_consistency_rel_diff"] = worst
    write_json("robustness", out)
    require(worst < 1e-6, f"robustness: DAG and solver differ at some point ({worst:.1e})")
    return [("robustness: DAG vs solver at every grid point", worst)] + [
        (f"robustness: {f} holds", f"{s['holds']}/{s['of']} (fails: {len(s['fails'])}, n/a: "
                                   f"{len(s['not_applicable'])})")
        for f, s in summary_.items()]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value}")
