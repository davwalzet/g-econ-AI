"""Robustness of the findings (counterfactuals.md, section 9): one parameter at a time
over the ranges the solver validated, and jointly over the hand-to-mouth share and the
habit, where the solver found indeterminacy. Indeterminate points are dropped and
counted (the solver's QZ check; the DAG's horizon_check at the extremes)."""

from __future__ import annotations

import math

import numpy as np

from building_blocks import sufficient_statistics
from common import WINDOW, bm, require, tk, units, variant, write_json
from counterfactuals import real_rate_rule
from shock_analysis import channel_map

PARAMS = ["lam", "h", "phi", "psi", "epsilon", "phi_pi", "phi_y", "rho_m", "rho_a", "beta"]
N_GRID = 5


def horizon_for(p):
    """A horizon at which the slowest exogenous process has died out (to 1e-7)."""
    rho = max(p["rho_a"], p["rho_m"])
    return 300 if rho ** 300 < 1e-7 else int(math.log(1e-7) / math.log(rho)) + 50


def point(over):
    """The findings' statistics at solver overrides `over` (a dict), or None if
    indeterminate."""
    import tank_habits as solver

    try:
        solver.solve(bm.solver_overrides(over))
    except solver.IndeterminacyError:
        return None
    T = horizon_for(solver.calibrated_params(bm.solver_overrides(over)))
    key = tuple(sorted(over.items()))
    model, ss, jac = variant((), "fixed", key, T)
    p = model.params
    st = sufficient_statistics(p, ss)
    s_H, chi0 = st["s_H"], st["chi0_htm_income_elasticity_impact"]
    out = {"T": T, "s_H_chi0": s_H * chi0}
    r = tk.ge_solve(model, ss, bm.exogenous_path("eps_m", T, params=over), T, jac=jac)
    y = units("Y", r.paths["Y"], ss)
    levels, _ = channel_map(r, ss, p, bm.exogenous_path("eps_m", T, params=over)["m"])
    ch = {k: float(units("C", v, ss)[0]) for k, v in levels.items()}
    rule = tk.block_jacobian(bm.ricardian_rule, bm.RULE_INPUTS, ["CR"], ss, T, p)
    kmv = tk.input_accounting(r, "rule", jac=rule, total=r.paths["CR"])
    out["q1"] = {"Y_impact": float(y[0]), "Y_cumulative": float(y[:WINDOW].sum()),
                 "CR_impact": float(units("CR", r.paths["CR"], ss)[0]),
                 "channels_impact": ch,
                 "kmv_impact": {i: float(units("CR", x["total"], ss)[0])
                                for i, x in kmv["inputs"].items()}}
    ra = tk.ge_solve(model, ss, bm.exogenous_path("eps_a", T, params=over), T, jac=jac)
    ya = units("Y", ra.paths["Y"], ss)
    out["q2"] = {"Y_impact": float(ya[0]), "Y_peak_quarter": int(np.argmax(np.abs(ya[:WINDOW])))}
    # the counterfactual is a new model: check it at this point, not only at the defaults.
    # H_U does not depend on the shock processes, so check at T = 300 with eps_m.
    m300, ss300, _ = variant((), "fixed", key, 300)
    cf300 = m300.replace("policy", real_rate_rule, inputs=["Pi(+1)", "m"])
    hc = tk.horizon_check(cf300, ss300, bm.exogenous_path("eps_m", 300, params=over), 300)
    out["q2"]["real_rate_rule_well_posed"] = bool(hc["ok"])
    out["q2"]["real_rate_rule_smin_ratio"] = hc["smin_ratio"]
    # closed form under a fixed real rate (technical report, section 9): c^R_t = X + h Y_t-1,
    # so (1 - s_H chi0) y_t = h [(1 - lam) - s_H / (1 - h)] y_t-1 - s_H (1 + phi) a_t
    lam, h, phi = p["lam"], p["h"], p["phi"]
    a0 = float(units("A", bm.exogenous_path("eps_a", T, params=over)["A"], ss)[0])
    denom = 1 - s_H * chi0
    root = h * ((1 - lam) - s_H / (1 - h)) / denom if abs(denom) > 1e-9 else math.inf
    out["q2"]["real_rate_rule_backward_root"] = root
    out["q2"]["real_rate_rule_well_posed_closed_form"] = bool(abs(denom) > 1e-9 and abs(root) < 1)
    if hc["ok"]:
        cf = model.replace("policy", real_rate_rule, inputs=["Pi(+1)", "m"])
        cf_r = tk.ge_solve(cf, ss, bm.exogenous_path("eps_a", T, params=over), T)
        out["q2"]["Y_impact_real_rate_rule"] = float(units("Y", cf_r.paths["Y"], ss)[0])
        out["q2"]["Y_impact_real_rate_rule_closed_form"] = -s_H * (1 + phi) * a0 / denom
    # Shapley values of the two modifications for the output response to eps_m
    vals = {}
    for on in (frozenset(), frozenset(["hand_to_mouth"]), frozenset(["habits"]),
               frozenset(["hand_to_mouth", "habits"])):
        sw = tuple(s for s in bm.SWITCH_ORDER if s not in on)
        try:
            solver.solve(bm.solver_overrides(over, sw))
        except solver.IndeterminacyError:
            vals = None
            break
        m_, s_, j_ = variant(sw, "fixed", key, T)
        rr = tk.ge_solve(m_, s_, bm.exogenous_path("eps_m", T, params=over), T, jac=j_)
        yy = units("Y", rr.paths["Y"], s_)
        vals[on] = np.array([yy[0], yy[:WINDOW].sum()])
    if vals is not None:
        sh = tk.shapley(bm.SWITCH_ORDER, lambda S: vals[frozenset(S)])
        out["q3"] = {pl: {"Y_impact": float(v[0]), "Y_cumulative": float(v[1])}
                     for pl, v in sh["phi"].items()}
    return out


# Each finding: (statement, where it applies, test). A finding about a modification does
# not apply where that modification is switched off (its contribution is zero there).
FINDINGS = {
    "F1_htm_amplifies_monetary": (
        "the hand-to-mouth Keynesian cross amplifies the output response to a monetary shock "
        "on impact (its channel has the sign of the total)",
        lambda s, o: o.get("lam", 0.2) > 0,
        lambda s: s["q1"]["channels_impact"]["htm_income"] * s["q1"]["Y_impact"] > 0),
    "F2_policy_inflation_dampens": (
        "policy's response to inflation dampens the output response to a monetary shock on "
        "impact (its channel has the opposite sign of the total)",
        lambda s, o: True,
        lambda s: s["q1"]["channels_impact"]["policy_inflation"] * s["q1"]["Y_impact"] < 0),
    "F3_kmv_real_rate_largest": (
        "the real rate is the largest input of the Ricardian decision rule on impact after a "
        "monetary shock (larger in absolute value than income and the habit stock); it does "
        "not apply where the impact response of C^R is mostly cancellation (|total| below a "
        "quarter of the sum of the inputs' absolute values), which happens at s_H chi0 = 1, "
        "where the goods market forces c^R_0 = 0",
        lambda s, o: abs(s["q1"]["CR_impact"]) >= 0.25 * sum(abs(v) for v in s["q1"]["kmv_impact"].values()),
        lambda s: abs(s["q1"]["kmv_impact"]["rr"]) > max(abs(s["q1"]["kmv_impact"]["IR"]),
                                                          abs(s["q1"]["kmv_impact"]["Y"]))),
    "F4_technology_sign_under_fixed_real_rate": (
        "under a fixed real rate, a positive technology shock moves output on impact by "
        "-s_H (1 + phi) a_0 / (1 - s_H chi0): down when s_H chi0 < 1, up when s_H chi0 > 1 "
        "(the inverted aggregate-demand logic); the counterfactual is ill-posed where "
        "s_H chi0 = 1 or the backward root h[(1 - lam) - s_H/(1 - h)]/(1 - s_H chi0) is "
        "explosive, and horizon_check finds exactly those points",
        lambda s, o: o.get("lam", 0.2) > 0,
        lambda s: (s["q2"]["real_rate_rule_well_posed"] == s["q2"]["real_rate_rule_well_posed_closed_form"])
        and (not s["q2"]["real_rate_rule_well_posed"]
             or (abs(s["q2"]["Y_impact_real_rate_rule"] - s["q2"]["Y_impact_real_rate_rule_closed_form"])
                 < 1e-6 * max(1.0, abs(s["q2"]["Y_impact_real_rate_rule_closed_form"]))
                 and s["q2"]["Y_impact_real_rate_rule"] * (1 - s["s_H_chi0"]) < 0))),
    "F5_habits_dampen_impact": (
        "habits dampen the impact response of output to a monetary shock (Shapley value of "
        "the opposite sign of the response)",
        lambda s, o: o.get("h", 0.5) > 0 and "q3" in s,
        lambda s: s["q3"]["habits"]["Y_impact"] * s["q1"]["Y_impact"] < 0),
    "F6_htm_amplifies_cumulative": (
        "hand-to-mouth households amplify the 20-quarter cumulative output response to a "
        "monetary shock (Shapley value of the sign of the response)",
        lambda s, o: o.get("lam", 0.2) > 0 and "q3" in s,
        lambda s: s["q3"]["hand_to_mouth"]["Y_cumulative"] * s["q1"]["Y_cumulative"] > 0),
}


def main():
    import tank_habits as solver

    meta = solver.metadata()["parameters"]
    defaults = solver.default_params()
    one = {}
    dropped, total = 0, 0
    for name in PARAMS:
        lo, hi = meta[name]["validated"]
        grid = sorted(set(np.round(np.linspace(lo, hi, N_GRID), 6)) | {defaults[name]})
        rows = []
        for v in grid:
            total += 1
            s = point({name: float(v)})
            if s is None:
                dropped += 1
                rows.append({"value": float(v), "determinate": False})
                continue
            over = {name: float(v)}
            rows.append({"value": float(v), "determinate": True, **s,
                         "findings": {f: (bool(test(s)) if applies(s, over) else None)
                                      for f, (_, applies, test) in FINDINGS.items()}})
        one[name] = rows
    # joint grid over lam and h, with the solver alone (determinacy and the output response)
    joint = []
    for lam in np.round(np.arange(0.0, 0.401, 0.05), 3):
        for h in np.round(np.arange(0.0, 0.801, 0.1), 3):
            over = {"lam": float(lam), "h": float(h)}
            try:
                sol = solver.solve(bm.solver_overrides(over))
                irf = sol.irf("eps_m", horizon=2)
                y0, cr0, det = float(irf["Y"].iloc[0]), float(irf["CR"].iloc[0]), True
            except solver.IndeterminacyError:
                y0, cr0, det = None, None, False
            mc = (defaults["epsilon"] - 1) / defaults["epsilon"]
            stat = lam * mc * (1 + defaults["phi"] + 1 / (1 - h))
            joint.append({"lam": float(lam), "h": float(h), "determinate": det,
                          "Y_impact_eps_m": y0, "CR_impact_eps_m": cr0,
                          "s_H_chi0": stat})
    summary = {}
    for f, (text, _, _) in FINDINGS.items():
        fails = [(n, r["value"]) for n, rows in one.items() for r in rows
                 if r["determinate"] and r["findings"][f] is False]
        na = [(n, r["value"]) for n, rows in one.items() for r in rows
              if r["determinate"] and r["findings"][f] is None]
        summary[f] = {"finding": text, "holds_one_at_a_time": not fails, "fails_at": fails,
                      "not_applicable_at": na}
    cf_bad = [(n, r["value"]) for n, rows in one.items() for r in rows
              if r["determinate"] and not r["q2"]["real_rate_rule_well_posed"]]
    sign_flip = [(n, r["value"]) for n, rows in one.items() for r in rows
                 if r["determinate"] and r["q2"].get("Y_impact_real_rate_rule", -1) > 1e-6]  # not noise
    # the joint grid: the sign of the output response, and of C^R's, against s_H chi0
    tol = 1e-6
    det = [j for j in joint if j["determinate"]]
    mc = (defaults["epsilon"] - 1) / defaults["epsilon"]
    identity = max(abs((1 - j["s_H_chi0"]) * j["Y_impact_eps_m"]
                       - (1 - j["lam"] * mc) * j["CR_impact_eps_m"]) for j in det)
    joint_finding = {
        "finding": "wherever the baseline is determinate on the joint grid, a monetary tightening "
                   "lowers output on impact; where s_H chi0 > 1, Ricardian consumption rises on "
                   "impact instead, as the impact identity (1 - s_H chi0) y_0 = (1 - s_H) c^R_0 "
                   "requires",
        "output_falls_everywhere": all(j["Y_impact_eps_m"] < 0 for j in det),
        "CR_sign_follows_s_H_chi0": all(
            (j["CR_impact_eps_m"] > 0) == (j["s_H_chi0"] > 1) for j in det
            if abs(j["s_H_chi0"] - 1) > tol),
        "max_impact_identity_error": identity,
        "determinate_points": len(det), "of": len(joint),
        "determinate_with_s_H_chi0_above_1": [(j["lam"], j["h"]) for j in det
                                              if j["s_H_chi0"] > 1 + tol],
        "indeterminate": [(j["lam"], j["h"]) for j in joint if not j["determinate"]],
    }
    joint_finding["holds"] = joint_finding["output_falls_everywhere"] and joint_finding["CR_sign_follows_s_H_chi0"]
    out = {"design": {"one_at_a_time": f"{N_GRID} points over each validated range, plus the "
                      "default; the other parameters at their defaults; chi held fixed",
                      "joint": "lam in 0..0.4, h in 0..0.8 (beyond the validated ranges), "
                               "solver only: determinacy and the impact response of Y to eps_m"},
           "dropped_indeterminate": {"one_at_a_time": dropped, "of": total},
           "real_rate_rule_ill_posed_at": cf_bad,
           "real_rate_rule_output_rises_at": sign_flip,
           "findings": summary, "joint_finding": joint_finding,
           "one_at_a_time": one, "joint_lam_h": joint}
    write_json("robustness", out)
    require(dropped < total, "every robustness point is indeterminate")
    require(identity < 1e-6, f"the impact identity fails on the joint grid ({identity:.1e})")
    held = sum(s["holds_one_at_a_time"] for s in summary.values())
    return [("robustness: findings that hold over every validated range", f"{held} / {len(summary)}"),
            ("robustness: joint-grid finding holds", joint_finding["holds"]),
            ("robustness: impact identity on the joint grid", f"{identity:.1e}")]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value}")
