"""Q3, the ancestry ladder (counterfactuals.md, sections 5-6): what learning, habits and
interest-rate smoothing each add to the cost-push responses, relative to the parent
(Erceg-Henderson-Levin 2000 / Gali 2015 ch. 6 under full information: h = 0,
rho_R = 0). Sequential ladder in model.tex's order, exact Shapley values with pairwise
interactions. Calibration policy: other parameters held fixed (the user's choice); psi,
the only recalibrated parameter, does not enter the first-order dynamics, so recalibrating
gives the same numbers. The other modifications do not change the cost-push responses
at first order: the demand and monetary shocks are other impulses, and indexation is at
the parent's value (zero)."""

from __future__ import annotations

import itertools

import numpy as np

from common import (PI_WINDOW, WINDOW, T, bm, require, respond, summary, tk, units, variant,
                    write_csv, write_json)

PLAYERS = bm.PLAYERS                       # habits, learning, smoothing (model.tex's order)
STATS = [("Pi", "impact"), ("Pi", "cumulative"), ("Y", "peak"), ("Y", "cumulative")]


def setting(S):
    switches = tuple(s for s in ("habits", "smoothing") if s not in S)
    info = "learning" if "learning" in S else "full"
    return switches, info


def paths(shock, S):
    switches, info = setting(S)
    res = respond(shock, info, switches)
    return {v: units(v, res.paths[v]) for v in ("Pi", "Y")}


def main():
    cache = {}
    for n in range(len(PLAYERS) + 1):
        for S in itertools.combinations(PLAYERS, n):
            for shock in bm.COST_PUSH:
                cache[(shock, frozenset(S))] = paths(shock, S)
    hcs = {}
    for sw in [(), ("habits",), ("smoothing",), ("habits", "smoothing")]:
        model, ss, _ = variant(sw)
        hcs["+".join(sw) or "none"] = tk.horizon_check(
            model, ss, bm.impulse("eps_P", "learning", T).path, T)["ok"]
    out = {"players": {p: bm.PLAYER_LABELS[p] for p in PLAYERS},
           "parent": "full information, h = 0, rho_R = 0 (EHL 2000 / Gali 2015 ch. 6)",
           "calibration_policy": "held fixed (psi does not enter the first-order dynamics)",
           "kind": "counterfactual: each variant re-solved",
           "horizon_check_switched_off": hcs, "shocks": {}}
    cols = {}
    for shock in bm.COST_PUSH:
        def val(S, v, s):
            return summary(v, cache[(shock, frozenset(S))][v])[s]
        entry = {"values": {}, "ladder": {}, "shapley": {}, "interactions": {}}
        for v, s in STATS:
            key = f"{v}.{s}"
            entry["values"][key] = {"+".join(sorted(S)) or "parent": val(S, v, s)
                                    for S in map(lambda k: k[1], filter(lambda k: k[0] == shock,
                                                                        cache))}
            steps, on = [], []
            prev = val((), v, s)
            for pl in PLAYERS:
                on.append(pl)
                cur = val(tuple(on), v, s)
                steps.append({"add": pl, "value": cur, "step": cur - prev})
                prev = cur
            entry["ladder"][key] = {"parent": val((), v, s), "steps": steps}
            sh = tk.shapley(PLAYERS, lambda S: val(tuple(S), v, s))
            entry["shapley"][key] = {"phi": sh["phi"], "full": sh["full"], "empty": sh["empty"]}
            inter = {}
            for a, b in itertools.combinations(PLAYERS, 2):
                inter[f"{a}x{b}"] = (val((a, b), v, s) - val((a,), v, s) - val((b,), v, s)
                                     + val((), v, s))
            entry["interactions"][key] = inter
            require(abs(sum(sh["phi"].values()) - (sh["full"] - sh["empty"])) < 1e-10,
                    f"Shapley values do not add up ({shock}, {key})")
        # Shapley values of whole paths, for the figure
        for v in ("Pi", "Y"):
            sh = tk.shapley(PLAYERS, lambda S: cache[(shock, frozenset(S))][v][:WINDOW])
            cols[f"{shock}_{v}_parent"] = sh["empty"]
            cols[f"{shock}_{v}_full"] = sh["full"]
            for pl in PLAYERS:
                cols[f"{shock}_{v}_phi_{pl}"] = sh["phi"][pl]
        out["shocks"][shock] = entry
    write_json("ladder", out)
    write_csv("ladder_paths", cols)
    require(all(hcs.values()), "a switched-off variant is ill-posed")
    phi = out["shocks"]["eps_P"]["shapley"]["Pi.impact"]["phi"]
    return [("Q3: eps_P Pi impact, parent / full model",
             f"{out['shocks']['eps_P']['ladder']['Pi.impact']['parent']:.3f} / "
             f"{out['shocks']['eps_P']['shapley']['Pi.impact']['full']:.3f}"),
            ("Q3: Shapley eps_P Pi impact (habits, learning, smoothing)",
             ", ".join(f"{phi[p]:+.3f}" for p in PLAYERS)),
            ("Q3: switched-off variants well posed", str(all(hcs.values())))]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value}")
