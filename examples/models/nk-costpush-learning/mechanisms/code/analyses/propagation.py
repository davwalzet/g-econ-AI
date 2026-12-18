"""Impulse against propagation (decompositions.md, sections 5-6):
- the modes of the solver's transition matrix under learning and full information: the
  learning economy adds one mode, the belief error, at mu = rho (1 - k);
- the learning effect (learning minus full information) is the response to the belief
  error e_t = uP_t - uP_hat_t, which decays at mu for both cost-push shocks, so the
  learning effects of eps_P and eps_T are proportional, with factor
  -k sigma_T / ((1 - k) sigma_P); in the flexible-wage reduction it is -A_P e_t exactly;
- rounds of feedback on the perceived news response: do they converge?"""

from __future__ import annotations

import numpy as np

from common import T, WINDOW, bm, require, respond, tk, units, variant, write_csv, write_json

VARS = ["Pi", "Y", "w", "R", "rr"]


def modes(info):
    ss = bm.solver_solution(info=info).state_space()
    out = []
    for m in tk.modal_analysis(ss["P"], ss["names"]):
        if m["modulus"] < 1e-8:
            continue
        top = {k: v for k, v in list(m["participation"].items())[:4] if v > 0.05}
        ev = m["eigenvalue"]
        out.append({"eigenvalue": ev if isinstance(ev, float) else [ev.real, ev.imag],
                    "modulus": m["modulus"], "half_life": m["half_life"],
                    "period": m["period"], "owned_by": top})
    return out


def proportionality():
    p = variant()[0].params
    factor = -p["k"] * p["sigma_T_frac"] / ((1 - p["k"]) * p["sigma_P_frac"])
    eff = {}
    for shock in bm.COST_PUSH:
        L, F = respond(shock, "learning"), respond(shock, "full")
        eff[shock] = {v: units(v, L.paths[v] - F.paths[v]) for v in VARS}
    worst = max(float(np.abs(eff["eps_T"][v][:100] - factor * eff["eps_P"][v][:100]).max()
                      / np.abs(eff["eps_T"][v][:100]).max()) for v in VARS)
    return {"factor_closed_form": factor, "max_rel_diff": worst}, eff


def flexible_wage_learning_effect():
    """In the flexible-wage reduction, pi^learning - pi^full = -A_P e_t."""
    from building_blocks import flexible_wage_closed_form  # noqa: F401  (same model)

    @bm.simple
    def flexible_wage(x, p):
        return {"wage": p["phi"] * x["N"] + x["C"] - x["w"]}

    model = bm.build(switches=("habits", "smoothing")).replace(
        "wage_index", flexible_wage, inputs=["N", "C", "w"], outputs=["wage"])
    ss = bm.steady_state(model)
    p = model.params
    b, rho, kap = p["beta"], p["rho_P"], p["kappa_p"] * (1 + p["phi"])
    fpi, fy = p["phi_pi"], p["phi_y"]
    Au = 1.0 / (1.0 + kap * fpi / (1.0 + fy)); Bu = -fpi * Au / (1.0 + fy)
    M = np.array([[1 - b * rho, -kap], [fpi - rho, 1 - rho + fy]])
    AP, _ = np.linalg.solve(M, [b * rho * Au, rho * (Au + Bu)])
    imp_l, imp_f = bm.impulse("eps_P", "learning", T), bm.impulse("eps_P", "full", T)
    L, F = bm.respond(model, ss, imp_l, T), bm.respond(model, ss, imp_f, T)
    e = imp_f.true["uP"] - L.beliefs["uP_hat"]
    d = L.paths["Pi"] - F.paths["Pi"]
    return {"A_P": AP, "max_rel_diff": float(np.abs(d[:100] + AP * e[:100]).max()
                                             / np.abs(d[:100]).max())}


def rounds():
    model, ss, jac = variant()
    r = tk.ge_solve(model, ss, bm.impulse("eps_P", "learning", T).path, T, jac=jac)
    fr = tk.feedback_rounds(r, K=30)
    return {"contraction": fr["contraction"], "remaining_share_after_30": fr["remaining_share"],
            "round_norms_first_6": fr["round_norms"][:6],
            "converges": bool(fr["contraction"] is not None and fr["contraction"] < 1
                              and fr["remaining_share"] < 1e-3)}


def main():
    m_l, m_f = modes("learning"), modes("full")
    p = variant()[0].params
    mu = p["rho_P"] * (1 - p["k"])
    has_mu_l = any(isinstance(m["eigenvalue"], float) and abs(m["eigenvalue"] - mu) < 1e-8
                   for m in m_l)
    has_mu_f = any(isinstance(m["eigenvalue"], float) and abs(m["eigenvalue"] - mu) < 1e-8
                   for m in m_f)
    prop, eff = proportionality()
    flex = flexible_wage_learning_effect()
    fr = rounds()
    out = {"modes_learning": m_l, "modes_full": m_f, "mu": mu,
           "belief_error_mode_learning": has_mu_l, "belief_error_mode_full": has_mu_f,
           "learning_effect_proportionality": prop,
           "flexible_wage_learning_effect": flex,
           "feedback_rounds_news_response": fr,
           "note_rounds": "the rounds of feedback (each unknown moved by its paired condition, "
                          "dU = sum_k G_U^k G_Z dZ) diverge here: the price-wage loop's gain "
                          "exceeds one round by round, so the equilibrium is not the limit of "
                          "the rounds and the reports do not use them"}
    write_json("propagation", out)
    cols = {}
    for shock in bm.COST_PUSH:
        for v in VARS:
            cols[f"{shock}_{v}_learning_effect"] = eff[shock][v][:WINDOW]
    write_csv("propagation_learning_effect", cols)
    require(has_mu_l and not has_mu_f, "the belief-error mode mu is not where it should be")
    require(prop["max_rel_diff"] < 1e-8, f"learning effects not proportional ({prop['max_rel_diff']:.1e})")
    require(flex["max_rel_diff"] < 1e-8, f"flexible-wage learning effect ({flex['max_rel_diff']:.1e})")
    return [("propagation: belief-error mode mu under learning only", f"{mu:.3f}"),
            ("propagation: learning effects of eps_T / eps_P proportional (max rel diff)",
             prop["max_rel_diff"]),
            ("propagation: flexible-wage learning effect = -A_P e (max rel diff)",
             flex["max_rel_diff"]),
            ("propagation: feedback rounds converge", str(fr["converges"]))]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value}")
