"""The ancestry ladder (counterfactuals.md, sections 5-6): what hand-to-mouth households
and habits add relative to the parent, sequentially and as Shapley values, under both
calibration policies, with every variant checked for well-posedness."""

from __future__ import annotations

import itertools

import numpy as np

from common import T, WINDOW, bm, require, tk, units, variant, write_csv, write_json

OUTCOMES = ["Y", "CR", "Pi"]
STATS = [(v, s) for v in OUTCOMES for s in ("impact", "cumulative")]


def switches_off(on):
    """Switches (modifications turned off) for the set `on` of modifications kept on."""
    return tuple(s for s in bm.SWITCH_ORDER if s not in on)


def response(on, shock, calibration="fixed"):
    model, ss, jac = variant(switches_off(on), calibration)
    r = tk.ge_solve(model, ss, bm.exogenous_path(shock, T), T, jac=jac)
    return {v: units(v, r.paths[v], ss) for v in OUTCOMES}, ss


def stats(paths):
    return np.array([paths[v][0] if s == "impact" else paths[v][:WINDOW].sum() for v, s in STATS])


def main():
    players = bm.SWITCH_ORDER
    subsets = [frozenset(c) for k in range(len(players) + 1)
               for c in itertools.combinations(players, k)]
    out = {"T": T, "window": WINDOW, "players": players,
           "labels": bm.SWITCH_LABELS, "switches": bm.SWITCHES,
           "stats": [f"{v}.{s}" for v, s in STATS], "variants": {}, "shocks": {}}

    # every variant well posed, and the steady state under both calibration policies
    for on in subsets:
        key = "+".join(sorted(on)) or "parent"
        model, ss, _ = variant(switches_off(on))
        _, ss_r, _ = variant(switches_off(on), "recalibrated")
        hc = {s: tk.horizon_check(model, ss, bm.exogenous_path(s, T), T) for s in bm.SHOCKS}
        out["variants"][key] = {
            "switches_off": list(switches_off(on)),
            "well_posed": all(h["ok"] for h in hc.values()),
            "smin_ratio": {s: h["smin_ratio"] for s, h in hc.items()},
            "steady_state_held_fixed": {v: ss[v] for v in ("Y", "N", "W", "CR", "CH")},
            "steady_state_recalibrated": {v: ss_r[v] for v in ("Y", "N", "W", "CR", "CH")},
            "chi": {"held_fixed": model.params["chi"],
                    "recalibrated": variant(switches_off(on), "recalibrated")[0].params["chi"]}}
    require(all(v["well_posed"] for v in out["variants"].values()),
            "a variant of the ladder is ill-posed: Shapley values undefined")

    for shock in bm.SHOCKS:
        vals = {on: stats(response(on, shock)[0]) for on in subsets}
        vals_r = {on: stats(response(on, shock, "recalibrated")[0]) for on in subsets}
        policy_gap = max(float(np.abs(vals[on] - vals_r[on]).max()) for on in subsets)
        sh = tk.shapley(players, lambda S: vals[frozenset(S)])
        full, empty = vals[frozenset(players)], vals[frozenset()]
        a, b = players
        inter = full - vals[frozenset([a])] - vals[frozenset([b])] + empty
        seq, prev, steps = [], empty, []
        for i, p in enumerate(players):
            cur = vals[frozenset(players[:i + 1])]
            steps.append({"add": p, "contribution": dict(zip(out["stats"], cur - prev))})
            prev = cur
        rec = {"parent": dict(zip(out["stats"], empty)), "full": dict(zip(out["stats"], full)),
               "variants": {"+".join(sorted(on)) or "parent": dict(zip(out["stats"], vals[on]))
                            for on in subsets},
               "sequential": steps,
               "shapley": {p: dict(zip(out["stats"], sh["phi"][p])) for p in players},
               "interaction": dict(zip(out["stats"], inter)),
               "shapley_add_up_error": float(np.abs(sum(sh["phi"].values()) - (full - empty)).max()),
               "calibration_policy_max_difference": policy_gap}
        out["shocks"][shock] = rec
        paths = {("+".join(sorted(on)) or "parent"): response(on, shock)[0]["Y"][:40]
                 for on in subsets}
        write_csv(f"ladder_{shock}_Y", paths)
        require(rec["shapley_add_up_error"] < 1e-10, "Shapley values do not add up")
        require(policy_gap < 1e-8, f"% responses depend on the calibration policy ({policy_gap:.1e})")

    # the parent is recovered: steady state of Gali (2015, ch. 3) with N = (MC/chi)^(1/(1+phi))
    m0, ss0, _ = variant(switches_off(frozenset()))
    p0 = m0.params
    n_parent = (ss0["MC"] / p0["chi"]) ** (1 / (1 + p0["phi"]))
    out["parent_checks"] = {
        "steady_state_N_vs_formula": abs(ss0["N"] - n_parent),
        "C_equals_CR": abs(ss0["C"] - ss0["CR"]),
        "gali_closed_form": "results/building_blocks.json: ge_closed_forms.parent_vs_gali_closed_form"}
    require(out["parent_checks"]["steady_state_N_vs_formula"] < 1e-12, "parent steady state wrong")
    write_json("ladder", out)
    return [("ladder: every variant well posed", 1.0),
            ("ladder: calibration policies give the same % responses (max diff.)",
             max(r["calibration_policy_max_difference"] for r in out["shocks"].values()))]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value:.2e}")
