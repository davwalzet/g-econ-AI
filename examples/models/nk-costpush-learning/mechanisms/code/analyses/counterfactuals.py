"""Counterfactuals (counterfactuals.md, sections 2-4), each re-solved under learning and
full information for both cost-push shocks, each model checked with horizon_check:

- the hypothesis: price setters who do not look ahead at the cost-push shock (their
  response to u reduced to its surprise part), and price setters who do not look ahead
  at real wages;
- Q4, the policy channel: a real-rate rule that holds the perceived real rate at its
  steady state (no endogenous policy response; the determinate version of "policy does
  not react"), no response to output, and households that ignore expected inflation in
  the real rate. A rule without a response to inflation is checked and, being ill-posed,
  not reported.

Agents' information is the same in every counterfactual: the news a_t depend only on the
shock and the filter, so the superposition stays exact."""

from __future__ import annotations

import numpy as np

from common import (WINDOW, T, bm, cumulative, require, respond, summary, tk, units, variant,
                    write_csv, write_json)

OUTS = ["Pi", "Y", "R", "rr", "w"]


def pricing_by_input():
    """The baseline with price setting written on its primitive inputs (w, u), so that a
    modification can act on the cost-push shock alone."""
    return variant()[0].replace("pricing", bm.pricing_rule, inputs=bm.PRICING_RULE_INPUTS,
                                outputs=["Pi_f"], note="(L3)-(L4) composed")


@bm.simple
def real_rate_rule(x, p):
    return {"R": x["Pi(+1)"] + x["m"]}


def counterfactuals():
    base = variant()[0]
    split = pricing_by_input()
    return {
        "myopic_cost_push": {
            "label": "price setters do not look ahead at the cost-push shock",
            "model": split, "modify": {("pricing", "u"): "no_anticipation"}},
        "myopic_wages": {
            "label": "price setters do not look ahead at real wages",
            "model": split, "modify": {("pricing", "w"): "no_anticipation"}},
        "real_rate_rule": {
            "label": "real-rate rule: the perceived real rate stays at its steady state",
            "model": base.replace("policy", real_rate_rule, inputs=["Pi(+1)", "m"],
                                  outputs=["R"], note="R = E Pi(+1) + m"),
            "modify": None},
        "no_output_response": {
            "label": "policy does not respond to output",
            "model": base, "modify": {("policy", "Y"): "cut"}},
        "no_fisher": {
            "label": "households ignore expected inflation in the real rate",
            "model": base, "modify": {("fisher", "Pi"): "cut"}},
        "no_inflation_response": {
            "label": "policy does not respond to inflation",
            "model": base, "modify": {("policy", "Pi"): "cut"}},
    }


def summarize(res):
    out, paths = {}, {}
    for v in OUTS:
        x = units(v, res.paths[v])
        out[v] = summary(v, x)
        paths[v] = x
    return out, paths


def main():
    cfs = counterfactuals()
    base = {}
    for shock in bm.COST_PUSH:
        for info in bm.INFOS:
            base[(shock, info)] = summarize(respond(shock, info))
    out = {"T": T, "baseline": {}, "counterfactuals": {}, "ill_posed": {},
           "kind": "counterfactual: each model re-solved, the shocks and agents' information "
                   "unchanged"}
    for shock in bm.COST_PUSH:
        L, F = base[(shock, "learning")][0], base[(shock, "full")][0]
        out["baseline"][shock] = {"learning": L, "full": F,
                                  "learning_effect": {v: {s: L[v][s] - F[v][s] for s in
                                                          ("impact", "peak", "cumulative")}
                                                      for v in OUTS}}
    cols = {}
    for name, cf in cfs.items():
        model, mod = cf["model"], cf["modify"]
        ss = bm.steady_state(model)
        hc = tk.horizon_check(model, ss, bm.impulse("eps_P", "learning", T).path, T, modify=mod)
        if not hc["ok"]:
            out["ill_posed"][name] = {"label": cf["label"], "horizon_check": hc}
            continue
        entry = {"label": cf["label"], "horizon_check": {"ok": hc["ok"],
                                                         "smin_ratio": hc["smin_ratio"]}}
        jac = model.jacobians(ss, T)
        for shock in bm.COST_PUSH:
            res = {info: bm.respond(model, ss, bm.impulse(shock, info, T), T, jac=jac,
                                    modify=mod) for info in bm.INFOS}
            (L, pl), (F, pf) = summarize(res["learning"]), summarize(res["full"])
            eff = {v: {s: L[v][s] - F[v][s] for s in ("impact", "peak", "cumulative")}
                   for v in OUTS}
            b = out["baseline"][shock]["learning_effect"]
            kept = {v: {s: (eff[v][s] / b[v][s] if abs(b[v][s]) > 1e-12 else None)
                        for s in ("impact", "cumulative")} for v in ("Pi", "Y")}
            entry[shock] = {"learning": L, "full": F, "learning_effect": eff,
                            "learning_effect_relative_to_baseline": kept}
            for v in ("Pi", "Y"):
                cols[f"{name}_{shock}_{v}_learning"] = pl[v][:WINDOW]
                cols[f"{name}_{shock}_{v}_full"] = pf[v][:WINDOW]
        out["counterfactuals"][name] = entry
    write_json("counterfactuals", out)
    write_csv("counterfactuals_paths", cols)
    require("real_rate_rule" in out["counterfactuals"], "the real-rate rule is ill-posed")
    require("myopic_cost_push" in out["counterfactuals"], "myopic cost-push is ill-posed")
    m = out["counterfactuals"]["myopic_cost_push"]["eps_P"]
    rr = out["counterfactuals"]["real_rate_rule"]["eps_P"]
    return [("counterfactuals: well posed / ill-posed",
             f"{len(out['counterfactuals'])} / {len(out['ill_posed'])} "
             f"({', '.join(out['ill_posed']) or 'none'})"),
            ("hypothesis: learning effect on Pi impact kept with myopic cost-push pricing",
             f"{m['learning_effect_relative_to_baseline']['Pi']['impact']:.3f}"),
            ("Q4: learning effect on Pi impact under the real-rate rule / baseline",
             f"{rr['learning_effect_relative_to_baseline']['Pi']['impact']:.3f}")]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value}")
