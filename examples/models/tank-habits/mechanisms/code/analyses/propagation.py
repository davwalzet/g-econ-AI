"""Impulse against propagation (decompositions.md, section 6): each response next to the
shock's, the response to a one-period shock, and the modes of the solver's transition."""

from __future__ import annotations

import numpy as np

from common import T, bm, require, tk, units, variant, write_csv, write_json

OUTCOMES = ["Y", "CR", "CH", "Pi"]


def one_period(shock):
    """The shock's exogenous path with only its impact period (an iid shock)."""
    path = bm.exogenous_path(shock, T)
    return {k: np.concatenate([v[:1], np.zeros(T - 1)]) for k, v in path.items()}


def main():
    import tank_habits as solver

    out = {"T": T, "shocks": {}, "parent": {}}
    for label, switches in (("baseline", ()), ("parent", ("hand_to_mouth", "habits")),
                            ("no_habits", ("habits",)), ("no_hand_to_mouth", ("hand_to_mouth",))):
        model, ss, jac = variant(switches)
        for shock in bm.SHOCKS:
            z = bm.SHOCKS[shock]
            persistent = tk.ge_solve(model, ss, bm.exogenous_path(shock, T), T, jac=jac)
            iid = tk.ge_solve(model, ss, one_period(shock), T, jac=jac)
            rec = {"exogenous": tk.describe(units(z, persistent.paths[z], ss))}
            for v in OUTCOMES:
                x = units(v, persistent.paths[v], ss)
                y = units(v, iid.paths[v], ss)
                rec[v] = {"persistent_shock": tk.describe(x),
                          "one_period_shock": {"impact": float(y[0]), "t1": float(y[1]),
                                               "t4": float(y[4]),
                                               "persistence_t1": float(y[1] / y[0]) if y[0] else None,
                                               "cumulative_20": float(y[:20].sum())}}
                if label == "baseline":
                    write_csv(f"propagation_{shock}_{v}", {"persistent": x[:40], "one_period": y[:40]})
            out["shocks"].setdefault(shock, {})[label] = rec
    sp = solver.solve().state_space()
    modes = tk.modal_analysis(sp["P"], sp["names"])
    out["modes"] = [{"eigenvalue": str(m["eigenvalue"]), "modulus": m["modulus"],
                     "half_life": m["half_life"], "period": m["period"],
                     "owners": dict(list(m["participation"].items())[:3])} for m in modes]
    sp_p = solver.solve(bm.solver_overrides(switches=("hand_to_mouth", "habits"))).state_space()
    out["modes_parent"] = [{"eigenvalue": str(m["eigenvalue"]), "modulus": m["modulus"],
                            "half_life": m["half_life"],
                            "owners": dict(list(m["participation"].items())[:3])}
                           for m in tk.modal_analysis(sp_p["P"], sp_p["names"])]
    write_json("propagation", out)
    habit_mode = [m for m in out["modes"] if max(m["owners"], key=m["owners"].get) == "C"]
    require(habit_mode, "no mode owned by the habit stock C")
    return [("propagation: habit mode (eigenvalue)", habit_mode[0]["modulus"])]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value:.3f}")
