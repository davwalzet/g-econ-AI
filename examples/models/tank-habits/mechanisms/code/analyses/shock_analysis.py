"""Decompositions of the response to one shock (decompositions.md): by origin for every
outcome, an exact channel map of consumption, the Ricardian decision rule by input (KMV),
surprise and anticipation, and the feedback rounds. Used by q1_monetary and q2_technology."""

from __future__ import annotations

import numpy as np

from common import (T, WINDOW, at, bm, require, solve, summary, tk, units, variant,
                    write_csv, write_json)

ADD_UP_TOL = 1e-8

# Channels of consumption, in the order of the reports: (key, label)
CHANNELS = [
    ("shock_rate", "the shock's own effect on the real rate"),
    ("policy_inflation", "policy's response to inflation"),
    ("fisher", "expected inflation in the real rate"),
    ("policy_output", "policy's response to output"),
    ("habit", "habit stock"),
    ("htm_direct", "the shock's direct effect on hand-to-mouth income"),
    ("htm_income", "hand-to-mouth income from output (Keynesian cross)"),
]


def _rel_err(err, total):
    return err / max(float(np.abs(total).max()), 1e-300)


def channel_map(res, ss, p, shock_path_m):
    T = res.T
    """Exact split of C (levels) into the channels above: path-specific effects, products
    of block Jacobians along each path, evaluated at the equilibrium paths of Y and Pi."""
    zero = np.zeros((T, T))

    def jac(block, output, inp):      # the toolkit omits Jacobians that are zero (h = 0, ...)
        return res.jac[block][output].get(inp, zero)

    dY, dPi = res.dU["Y"], res.dU["Pi"]
    J_CR_rr = jac("ricardian", "CR", "rr")
    J_rr_R, J_rr_Pi = jac("fisher", "rr", "R"), jac("fisher", "rr", "Pi")
    J_R = {i: jac("policy", "R", i) for i in ("m", "Pi", "Y")}
    wR, wH = 1 - p["lam"], p["lam"]                       # aggregation weights (levels)
    via = res.via
    cr = {
        "shock_rate": (J_CR_rr @ (J_rr_R @ (J_R["m"] @ shock_path_m)) if shock_path_m is not None
                       else np.zeros(T)),
        "policy_inflation": J_CR_rr @ (J_rr_R @ (J_R["Pi"] @ dPi)),
        "fisher": J_CR_rr @ (J_rr_Pi @ dPi),
        "policy_output": J_CR_rr @ (J_rr_R @ (J_R["Y"] @ dY)),
        "habit": jac("ricardian", "CR", "Y") @ dY,
    }
    ch = {"htm_direct": res.direct.get("CH", np.zeros(T)),
          "htm_income": via["Y"].get("CH", np.zeros(T)) + via["Pi"].get("CH", np.zeros(T))}
    levels = {k: wR * v for k, v in cr.items()}
    levels.update({k: wH * v for k, v in ch.items()})
    err_cr = float(np.abs(sum(cr.values()) - res.paths["CR"]).max())
    err_c = float(np.abs(sum(levels.values()) - res.paths["C"]).max())
    return levels, {"CR": _rel_err(err_cr, res.paths["CR"]), "C": _rel_err(err_c, res.paths["C"])}


def analyze(shock, qid, outcomes, name):
    model, ss, jac = variant()
    p = model.params
    res = solve(shock)
    shock_path = bm.exogenous_path(shock, T)
    out = {"question": qid, "impulse": f"{shock}, one standard deviation ({bm.SHOCK_LABELS[shock]})",
           "T": T, "window": WINDOW,
           "units": {v: bm.UNITS_TEXT[v] for v in outcomes + ["C", "IR", "W", "N", "MC", "R"]
                     if v in bm.UNITS_TEXT},
           "summary_definitions": {"impact": "t = 0", "peak": "largest absolute value of the "
                                   "total within the window, and its quarter; components at "
                                   "that quarter", "cumulative": f"sum over quarters 0-{WINDOW - 1}"},
           "exogenous": tk.describe(units(bm.SHOCKS[shock], shock_path[bm.SHOCKS[shock]], ss)),
           "by_origin": {}, "checks": {}}
    errs = []
    variables = list(dict.fromkeys(outcomes + ["C", "N", "W", "MC", "R", "IR", "CR", "CH"]))
    csv = {}
    for v in variables:
        d = tk.decompose(res, v)
        tot = units(v, d["total"], ss)
        s = summary(tot)
        k = s["peak_quarter"]
        comp = {"direct": at(units(v, d["direct"], ss), k)}
        comp.update({f"via_{u}": at(units(v, d["via"][u], ss), k) for u in model.unknowns})
        out["by_origin"][v] = {"total": s, **comp, "add_up_error": _rel_err(d["error"], d["total"])}
        errs.append(_rel_err(d["error"], d["total"]))
        csv[f"{v}_total"] = tot[:40]
        csv[f"{v}_direct"] = units(v, d["direct"], ss)[:40]
        for u in model.unknowns:
            csv[f"{v}_via_{u}"] = units(v, d["via"][u], ss)[:40]
    write_csv(f"{name}_by_origin", csv)

    # Exact channel map of consumption (= output) -------------------------------------
    shock_m = shock_path.get("m")
    levels, cm_err = channel_map(res, ss, p, shock_m)
    c_tot = units("C", res.paths["C"], ss)
    sC = summary(c_tot)
    k = sC["peak_quarter"]
    out["channels_C"] = {
        "definition": "C (= Y) in % split exactly into path-specific effects: products of block "
                      "Jacobians along each path from the shock or from the equilibrium paths of "
                      "Y and Pi to consumption; the Ricardian channels are weighted by "
                      "(1 - lam) CR/C, the hand-to-mouth ones by lam CH/C",
        "total": sC,
        "channels": {key: {"label": lab, **at(units("C", levels[key], ss), k)}
                     for key, lab in CHANNELS},
        "add_up_error": cm_err}
    errs += list(cm_err.values())
    write_csv(f"{name}_channels_C", {"total": c_tot[:40],
                                     **{key: units("C", levels[key], ss)[:40] for key, _ in CHANNELS}})

    # Ricardian consumption by input: Euler form (solves) and decision rule (KMV) --------
    euler = tk.input_accounting(res, "ricardian")
    rule_jac = tk.block_jacobian(bm.ricardian_rule, bm.RULE_INPUTS, ["CR"], ss, T, p)
    kmv = tk.input_accounting(res, "ricardian_rule", jac=rule_jac, total=res.paths["CR"])
    cr_tot = units("CR", res.paths["CR"], ss)
    kcr = summary(cr_tot)["peak_quarter"]
    names = {"rr": "real rate", "IR": "income (labor income and profits)", "Y": "habit stock"}

    def by_input(acc):
        return {i: {"label": names[i], **at(units("CR", x["total"], ss), kcr),
                    "surprise": at(units("CR", x["surprise"], ss), kcr),
                    "anticipation": at(units("CR", x["anticipation"], ss), kcr)}
                for i, x in acc["inputs"].items()}

    # Ricardian income: labor income and profits (levels, per Ricardian household)
    dWN = ss["W"] * res.paths["N"] + ss["N"] * res.paths["W"]
    profits = (res.paths["Y"] - dWN) / (1 - p["lam"])
    out["ricardian"] = {
        "total": summary(cr_tot),
        "euler_form_by_input": by_input(euler),
        "decision_rule_by_input": by_input(kmv),
        "decision_rule_error": _rel_err(kmv["error"], res.paths["CR"]),
        "euler_form_error": _rel_err(euler["error"], res.paths["CR"]),
        "income": {"total": summary(units("IR", res.paths["IR"], ss)),
                   "labor_income": at(100 * dWN / ss["IR"], 0),
                   "profits": at(100 * profits / ss["IR"], 0)},
    }
    errs += [out["ricardian"]["decision_rule_error"], out["ricardian"]["euler_form_error"]]
    write_csv(f"{name}_ricardian_rule", {"total": cr_tot[:40],
              **{f"{i}": units("CR", x["total"], ss)[:40] for i, x in kmv["inputs"].items()}})

    # Hand-to-mouth consumption by input; pricing: surprise and anticipation ------------
    htm = tk.input_accounting(res, "hand_to_mouth")
    kch = summary(units("CH", res.paths["CH"], ss))["peak_quarter"]
    out["hand_to_mouth_by_input"] = {i: at(units("CH", x["total"], ss), kch)
                                     for i, x in htm["inputs"].items()}
    pr = tk.input_accounting(res, "pricing")
    kpi = summary(units("Pi", res.paths["Pi"], ss))["peak_quarter"]
    out["pricing_by_input"] = {i: {"total": at(units("Pi", x["total"], ss), kpi),
                                   "surprise": at(units("Pi", x["surprise"], ss), kpi),
                                   "anticipation": at(units("Pi", x["anticipation"], ss), kpi)}
                               for i, x in pr["inputs"].items()}

    # Feedback rounds (pairing goods -> Y, nkpc -> Pi; targets written F - u) -----------
    fr = tk.feedback_rounds(res, K=40, variables=["C"])
    out["rounds"] = {
        "pairing": model.pairing, "K": 40,
        "Y_impact_by_round": [float(units("Y", r["Y"], ss)[0]) for r in fr["rounds"][:8]],
        "Pi_impact_by_round": [float(units("Pi", r["Pi"], ss)[0]) for r in fr["rounds"][:8]],
        "remaining_share": fr["remaining_share"], "contraction": fr["contraction"],
        "round_norms": fr["round_norms"][:8],
    }
    out["checks"] = {"max_add_up_error": max(errs), "tolerance": ADD_UP_TOL}
    write_json(name, out)
    require(max(errs) < ADD_UP_TOL, f"{name}: a decomposition does not add up ({max(errs):.1e})")
    return out
