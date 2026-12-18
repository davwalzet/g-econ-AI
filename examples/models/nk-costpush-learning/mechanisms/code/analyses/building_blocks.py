"""Closed forms of the building blocks (building-blocks.md), checked against the toolkit's
Jacobians; the learning block (the filter's news sequence, the expected cost-push path)
checked against the solver; and a small general-equilibrium closed form, the
three-equation reduction under flexible wages, checked against the DAG."""

from __future__ import annotations

import numpy as np

from common import T, bm, require, respond, tk, variant, write_json

TOL = 1e-6


def upper(b, T, shift=0):
    """M[t, s] = b^(s - t + shift) for s - t + shift >= 0."""
    d = np.subtract.outer(np.arange(T), np.arange(T))       # t - s
    e = -d + shift
    return np.where(e >= 0, b ** np.maximum(e, 0).astype(float), 0.0)


def rel(a, b):
    return float(np.abs(a - b).max() / max(np.abs(b).max(), 1e-300))


def block_checks(model, jac, p):
    b, h, kp, kw = p["beta"], p["h"], p["kappa_p"], p["kappa_w"]
    I = np.eye(T)
    lower = upper(p["rho_R"], T).T                           # rho_R^(t - s), t >= s
    closed = {
        ("pricing", "Pi_f", "mc"): kp * upper(b, T),
        ("marginal_cost", "mc", "u"): I / kp,
        ("marginal_cost", "mc", "w"): I,
        ("household", "C", "rr"): -(1 - h) * upper(1.0, T),
        ("household", "C", "z"): (1 - h) * I,
        ("household", "C", "Y"): h * np.eye(T, k=-1),
        ("union", "Piw_f", "w"): -kw * upper(b, T),
        ("union", "Piw_f", "N"): kw * p["phi"] * upper(b, T),
        ("union", "Piw_f", "C"): kw / (1 - h) * upper(b, T),
        ("policy", "R", "Pi"): (1 - p["rho_R"]) * p["phi_pi"] * lower,
        ("policy", "R", "Y"): (1 - p["rho_R"]) * p["phi_y"] * lower,
        ("policy", "R", "m"): lower,
    }
    # union's response to the habit stock Y(-1): -kw h/(1-h) sum_k b^k Y_{t+k-1}
    closed[("union", "Piw_f", "Y")] = -kw * h / (1 - h) * upper(b, T) @ np.eye(T, k=-1)
    out = {}
    for (blk, o, i), M in closed.items():
        out[f"{blk}: d{o}/d{i}"] = rel(jac[blk][o][i], M)
    return out


def learning_checks(p):
    """The filter in closed form against the solver: news a_t, belief error, the expected
    cost-push path, and firms' anticipation of the cost-push in inflation."""
    sol = bm.solver_solution()
    rho, k, b = p["rho_P"], p["k"], p["beta"]
    mu = rho * (1 - k)
    out = {"mu": mu, "k_closed_form_1_minus_mu_over_rho": 1 - mu / rho, "k": k}
    worst = 0.0
    for shock in bm.COST_PUSH:
        irf = sol.irf(shock, horizon=T)
        u, uh, be = (irf[c].to_numpy() / 400 for c in ("u", "uP_hat", "belief_error"))
        a_solver = u - rho * np.concatenate([[0.0], uh[:-1]])
        a_closed = bm.news_sequence(shock, p, T)
        e_closed = ((1 - k) * p["sigma_P_frac"] * mu ** np.arange(T) if shock == "eps_P"
                    else -k * p["sigma_T_frac"] * mu ** np.arange(T))
        out[shock] = {"news_vs_solver": rel(a_closed, a_solver),
                      "belief_error_vs_solver": rel(e_closed, be)}
        worst = max(worst, out[shock]["news_vs_solver"], out[shock]["belief_error_vs_solver"])
        # firms' anticipation of the cost-push: kappa_p sum_{j>=1} b^j E_t u_{t+j} / kappa_p
        res = respond(shock, "learning")
        model, ss, _ = variant()
        rule = tk.block_jacobian(bm.pricing_rule, bm.PRICING_RULE_INPUTS, ["Pi_f"], ss, T,
                                 model.params)
        acc = bm.news_accounting(res, tk.input_accounting(res.news_response, "pricing_rule",
                                                          jac=rule))
        antic = acc["inputs"]["u"]["anticipation"]
        closed = b * rho / (1 - b * rho) * uh
        out[shock]["u_anticipation_vs_closed_form"] = rel(antic[:100], closed[:100])
        worst = max(worst, out[shock]["u_anticipation_vs_closed_form"])
    out["max_rel_diff"] = worst
    return out


def mixture_check():
    """The perceived response to one unit of news is (1 - k) times the full-information
    response to a unit transitory shock plus k times the response to a unit persistent
    shock (linearity in the expected path)."""
    model, ss, jac = variant()
    p = model.params
    t = np.arange(T)
    news = tk.ge_solve(model, ss, bm.impulse("eps_P", "learning", T).path, T, jac=jac)
    one = np.where(t == 0, 1.0, 0.0)
    trans = tk.ge_solve(model, ss, {"u": one}, T, jac=jac)
    pers = tk.ge_solve(model, ss, {"u": p["rho_P"] ** t}, T, jac=jac)
    k = p["k"]
    return max(rel((1 - k) * trans.paths[v] + k * pers.paths[v], news.paths[v])
               for v in ("Pi", "Y", "w"))


def flexible_wage_closed_form(p0):
    """Three-equation reduction (h = 0, rho_R = 0, flexible wages: w = (1 + phi) y): under
    learning pi_t = A_u u_t + A_P uP_hat_t, y_t = B_u u_t + B_P uP_hat_t; under full
    information pi_t = A_u uT_t + Psi uP_t (solver technical report 3.6)."""
    @bm.simple
    def flexible_wage(x, p):
        return {"wage": p["phi"] * x["N"] + x["C"] - x["w"]}

    model = bm.build(switches=("habits", "smoothing")).replace(
        "wage_index", flexible_wage, inputs=["N", "C", "w"], outputs=["wage"],
        note="flexible wages: w = mrs")
    ss = bm.steady_state(model)
    p = model.params
    b, rho, kap = p["beta"], p["rho_P"], p["kappa_p"] * (1 + p["phi"])
    fpi, fy = p["phi_pi"], p["phi_y"]
    Au = 1.0 / (1.0 + kap * fpi / (1.0 + fy)); Bu = -fpi * Au / (1.0 + fy)
    M = np.array([[1 - b * rho, -kap], [fpi - rho, 1 - rho + fy]])
    Psi, Gam = np.linalg.solve(M, [1.0, 0.0])
    AP, BP = np.linalg.solve(M, [b * rho * Au, rho * (Au + Bu)])
    out, worst = {"A_u": Au, "B_u": Bu, "A_P": AP, "B_P": BP, "Psi_P": Psi, "Gamma_P": Gam}, 0.0
    for info in bm.INFOS:
        for shock in bm.COST_PUSH:
            imp = bm.impulse(shock, info, T)
            res = bm.respond(model, ss, imp, T)
            u = res.shocks["u"]
            if info == "learning":
                uh = res.beliefs["uP_hat"]
                pi, y = Au * u + AP * uh, Bu * u + BP * uh
            else:
                uP, uT = imp.true["uP"], imp.true["uT"]
                pi, y = Au * uT + Psi * uP, Bu * uT + Gam * uP
            d = max(rel(res.paths["Pi"][:100], pi[:100]), rel(res.paths["Y"][:100], y[:100]))
            out[f"{shock}/{info}"] = d
            worst = max(worst, d)
    hc = tk.horizon_check(model, ss, bm.impulse("eps_P", "learning", T).path, T)
    out["max_rel_diff"], out["horizon_check_ok"] = worst, hc["ok"]
    return out


def main():
    model, ss, jac = variant()
    p = model.params
    blocks = block_checks(model, jac, p)
    learn = learning_checks(p)
    mix = mixture_check()
    flex = flexible_wage_closed_form(p)
    b, rho, k = p["beta"], p["rho_P"], p["k"]
    stats = {
        "kappa_p": p["kappa_p"], "kappa_w": p["kappa_w"], "k": k, "mu": rho * (1 - k),
        "pv_persistent": 1 / (1 - b * rho),
        "pv_anticipated_persistent": b * rho / (1 - b * rho),
        "direct_multiplier_full_persistent": 1 / (1 - b * rho),
        "direct_multiplier_full_transitory": 1.0,
        "direct_multiplier_learning": 1 + k * b * rho / (1 - b * rho),
        "habit_h": p["h"], "rho_R": p["rho_R"], "phi_pi": p["phi_pi"], "phi_y": p["phi_y"],
        "note": "direct_multiplier: firms' inflation response on impact per unit of u, at "
                "constant wages, kappa_p sum_j b^j E_0 mc_j / u_0 = sum_j b^j E_0 u_j / u_0",
    }
    out = {"T": T, "tolerance": TOL, "block_jacobians": blocks,
           "block_max_rel_diff": max(blocks.values()), "learning": learn,
           "news_mixture_max_rel_diff": mix, "flexible_wage_closed_form": flex,
           "sufficient_statistics": stats}
    write_json("building_blocks", out)
    require(out["block_max_rel_diff"] < TOL, f"block closed forms: {out['block_max_rel_diff']:.1e}")
    require(learn["max_rel_diff"] < TOL, f"learning closed forms: {learn['max_rel_diff']:.1e}")
    require(mix < TOL, f"news mixture identity: {mix:.1e}")
    require(flex["max_rel_diff"] < TOL and flex["horizon_check_ok"],
            f"flexible-wage closed form: {flex['max_rel_diff']:.1e}")
    return [("building blocks: closed-form Jacobians vs toolkit", out["block_max_rel_diff"]),
            ("building blocks: filter closed forms vs solver", learn["max_rel_diff"]),
            ("building blocks: news = (1-k) transitory + k persistent", mix),
            ("building blocks: flexible-wage closed form vs DAG", flex["max_rel_diff"])]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value:.2e}")
