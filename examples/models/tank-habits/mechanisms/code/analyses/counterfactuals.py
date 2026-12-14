"""Counterfactuals (counterfactuals.md, sections 2-4): channels cut and blocks replaced,
each re-solved in general equilibrium and checked with horizon_check first."""

from __future__ import annotations

import numpy as np

from common import T, WINDOW, bm, require, tk, units, variant, write_csv, write_json

OUTCOMES = ["Y", "CR", "CH", "Pi", "rr"]


@tk.simple
def real_rate_rule(x, p):          # R_t = Pi_t+1 e^m_t / beta: the real rate follows the shock
    return {"R": x["Pi(+1)"] * np.exp(x["m"]) / p["beta"]}


@tk.simple
def peg(x, p):                     # R_t = e^m_t / beta: ill-posed (indeterminate); not reported
    return {"R": np.exp(x["m"]) / p["beta"]}


def contemporaneous(J):
    """Keep only the effect of current output on the union's wage (drop the habit stock)."""
    return np.diag(np.diag(J))


# name: (label, model change, modify, reading). Model change: None or (block, fn, inputs).
COUNTERFACTUALS = {
    "no_htm_income": ("hand-to-mouth consumption does not respond to income",
                      None, {("hand_to_mouth", "W"): "cut", ("hand_to_mouth", "N"): "cut"}),
    "no_habit_feedback": ("the habit stock does not respond (Ricardian consumption and the "
                          "union's MRS)", None,
                          {("ricardian", "Y"): "cut", ("union", "Y"): contemporaneous}),
    "no_policy_output": ("policy does not respond to output (phi_y = 0)", None,
                         {("policy", "Y"): "cut"}),
    "no_fisher": ("households ignore expected inflation (they respond to the nominal rate)",
                  None, {("fisher", "Pi"): "cut"}),
    "real_rate_rule": ("no endogenous policy response: the real rate follows the shock",
                       ("policy", real_rate_rule, ["Pi(+1)", "m"]), None),
    "myopic_ricardian": ("Ricardian households respond only to the current real rate",
                         None, {("ricardian", "rr"): "no_anticipation"}),
    "myopic_pricing": ("firms price on current marginal cost only", None,
                       {("pricing", "MC"): "no_anticipation"}),
}
ILL_POSED_CHECK = {"peg": ("an interest-rate peg (expected to be ill-posed)",
                           ("policy", peg, ["m"]), None)}


def build_cf(change):
    model, ss, jac = variant()
    if change is None:
        return model, ss, jac
    block, fn, inputs = change
    cf = model.replace(block, fn, inputs=inputs)
    return cf, ss, cf.jacobians(ss, T)


def main():
    out = {"T": T, "window": WINDOW, "definitions": {
        "kind": "counterfactual: the equilibrium is solved again without the channel",
        "difference": "counterfactual minus baseline, in output units"}, "counterfactuals": {},
           "ill_posed_check": {}}
    base = {}
    model, ss, jac = variant()
    for shock in bm.SHOCKS:
        base[shock] = tk.ge_solve(model, ss, bm.exogenous_path(shock, T), T, jac=jac)
    out["baseline"] = {shock: {v: {"impact": float(units(v, r.paths[v], ss)[0]),
                                   "cumulative": float(units(v, r.paths[v], ss)[:WINDOW].sum())}
                               for v in OUTCOMES} for shock, r in base.items()}
    reported = 0
    for name, (label, change, modify) in {**COUNTERFACTUALS, **ILL_POSED_CHECK}.items():
        cf, ss_cf, jac_cf = build_cf(change)
        rec = {"label": label, "modify": {f"{k[0]} <- {k[1]}": (v if isinstance(v, str) else v.__name__)
                                          for k, v in (modify or {}).items()},
               "replace": None if change is None else f"{change[0]} -> {change[1].__name__}",
               "shocks": {}}
        for shock in bm.SHOCKS:
            path = bm.exogenous_path(shock, T)
            hc = tk.horizon_check(cf, ss_cf, path, T, modify=modify)
            entry = {"well_posed": hc["ok"], "smin_ratio": hc["smin_ratio"],
                     "response_change": hc["response_change"], "message": hc["message"]}
            if hc["ok"]:
                r = tk.ge_solve(cf, ss_cf, path, T, jac=jac_cf, modify=modify)
                for v in OUTCOMES:
                    x, b = units(v, r.paths[v], ss), units(v, base[shock].paths[v], ss)
                    entry[v] = {"impact": float(x[0]), "cumulative": float(x[:WINDOW].sum()),
                                "difference_impact": float(x[0] - b[0]),
                                "difference_cumulative": float(x[:WINDOW].sum() - b[:WINDOW].sum())}
                write_csv(f"cf_{name}_{shock}", {v: units(v, r.paths[v], ss)[:40] for v in OUTCOMES})
            rec["shocks"][shock] = entry
        rec["well_posed"] = all(e["well_posed"] for e in rec["shocks"].values())
        out["counterfactuals" if name in COUNTERFACTUALS else "ill_posed_check"][name] = rec
        reported += name in COUNTERFACTUALS and rec["well_posed"]
    write_json("counterfactuals", out)
    require(not out["ill_posed_check"]["peg"]["well_posed"],
            "the interest-rate peg passed the horizon check: the check is not working")
    bad = [n for n, r in out["counterfactuals"].items() if not r["well_posed"]]
    return [("counterfactuals: well posed / total", f"{reported} / {len(COUNTERFACTUALS)}"
             + (f" (ill-posed: {', '.join(bad)})" if bad else ""))]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value}")
