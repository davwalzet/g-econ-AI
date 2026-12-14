"""Closed forms of every block (first order, levels) against the toolkit's Jacobians, the
sufficient statistics, and small general-equilibrium closed forms (building-blocks.md)."""

from __future__ import annotations

import numpy as np

from common import T, bm, require, solve, tk, variant, write_json

TOL = 1e-6


def sufficient_statistics(p, s):
    """The numbers that govern each block's response, from parameters p and steady state s."""
    lam, h, phi, MC = p["lam"], p["h"], p["phi"], s["MC"]
    s_H = lam * s["CH"] / s["C"]
    s_R = (1 - lam) * s["CR"] / s["C"]
    chi0 = 1 + phi + 1 / (1 - h)
    X = s["CR"] - h * s["C"]
    return {
        "kappa": (p["epsilon"] - 1) / p["psi"],
        "eis_ricardian": X / s["CR"],              # elasticity of C^R to the real-rate path
        "habit_passthrough": h * s["Y"] / s["CR"],  # elasticity of C^R to last period's Y
        "chi0_htm_income_elasticity_impact": chi0,  # c^H on y_t (demand shocks)
        "chi1_htm_income_lag": h / (1 - h),         # minus c^H on y_t-1
        "htm_income_elasticity_long_run": 2 + phi,
        "s_H": s_H, "s_R": s_R,
        "keynesian_cross_multiplier_impact": 1 / (1 - s_H * chi0),
        "keynesian_cross_multiplier_h0": 1 / (1 - s_H * (2 + phi)),
        "mc_elasticity_to_output_impact": phi + 1 / (1 - h),
        "ricardian_income_elasticity_impact": (1 - lam * MC * chi0) / (1 - lam * MC),
        "mpc_ricardian_quarterly": 1 - p["beta"],
        "phi_pi": p["phi_pi"], "phi_y": p["phi_y"], "lam": lam, "h": h,
    }


def closed_form_jacobians(p, s, T):
    """{(block, output, input): T x T} of every block at the steady state s, in levels."""
    I, L, U = np.eye(T), np.eye(T, k=-1), np.eye(T, k=1)
    lam, h, phi, beta = p["lam"], p["h"], p["phi"], p["beta"]
    X = s["CR"] - h * s["Y"]
    up = np.triu(np.ones((T, T)))
    ahead = np.where(np.subtract.outer(np.arange(T), np.arange(T)) <= 0,
                     beta ** np.maximum(np.subtract.outer(np.arange(T), np.arange(T)) * -1, 0), 0.0)
    W, N, Y, R = s["W"], s["N"], s["Y"], s["R"]
    k = np.arange(T)
    return {
        ("labor_demand", "N", "Y"): I / s["A"],
        ("labor_demand", "N", "A"): -Y / s["A"] ** 2 * I,
        ("union", "W", "N"): phi * W / N * I,
        ("union", "W", "Y"): W / ((1 - h) * Y) * (I - h * L),
        ("marginal_cost", "MC", "W"): I / s["A"],
        ("marginal_cost", "MC", "A"): -W / s["A"] ** 2 * I,
        ("pricing", "Pi_f", "MC"): p["epsilon"] / p["psi"] * ahead,
        ("policy", "R", "Pi"): p["phi_pi"] * R / s["Pi"] * I,
        ("policy", "R", "Y"): p["phi_y"] * R / Y * I,
        ("policy", "R", "m"): R * I,
        ("fisher", "rr", "R"): I / s["Pi"],
        ("fisher", "rr", "Pi"): -R / s["Pi"] ** 2 * U,
        ("ricardian", "CR", "rr"): -X / s["rr"] * up,
        ("ricardian", "CR", "Y"): h * L,
        ("hand_to_mouth", "CH", "W"): N * I,
        ("hand_to_mouth", "CH", "N"): W * I,
        ("aggregation", "C", "CR"): (1 - lam) * I,
        ("aggregation", "C", "CH"): lam * I,
        ("ricardian_income", "IR", "W"): -lam / (1 - lam) * N * I,
        ("ricardian_income", "IR", "N"): -lam / (1 - lam) * W * I,
        ("ricardian_income", "IR", "Y"): I / (1 - lam),
        ("goods_market", "goods", "C"): I,
        ("goods_market", "goods", "Y"): -I,
        ("phillips", "nkpc", "Pi_f"): I,
        ("phillips", "nkpc", "Pi"): -I,
        # the decision rule (accounting only): MPC (1 - beta) beta^s at every t; real rate:
        # permanent shift after k minus the present-value effect; habit stock
        ("ricardian_rule", "CR", "IR"): np.tile((1 - beta) * beta ** k, (T, 1)),
        ("ricardian_rule", "CR", "rr"): X / s["rr"] * ((k[None, :] < k[:, None]) - beta ** (k[None, :] + 1)),
        ("ricardian_rule", "CR", "Y"): h * L - np.tile((1 - beta) * h * beta ** (k + 1), (T, 1)),
    }


def rank_closed_form(p, rho, dm, kappa_y, sigma=1.0):
    """Three-equation NK response to an AR(1) rate shock (Gali 2015, ch. 3), quarterly logs."""
    lam_ = 1 / ((1 - p["beta"] * rho) * (sigma * (1 - rho) + p["phi_y"])
                + kappa_y * (p["phi_pi"] - rho))
    return -(1 - p["beta"] * rho) * lam_ * dm, -kappa_y * lam_ * dm


def main():
    model, ss, jac = variant()
    p = model.params
    stats = sufficient_statistics(p, ss)
    cf = closed_form_jacobians(p, ss, T)
    rule_jac = tk.block_jacobian(bm.ricardian_rule, bm.RULE_INPUTS, ["CR"], ss, T, p)
    checks = {}
    for (b, o, i), J_cf in cf.items():
        J_num = rule_jac[o].get(i) if b == "ricardian_rule" else jac[b][o].get(i)
        J_num = np.zeros((T, T)) if J_num is None else J_num
        checks[f"{b}: d{o}/d{i}"] = float(np.abs(J_num - J_cf).max() / np.abs(J_cf).max())
    # every numerical Jacobian has a closed form (none forgotten), and pricing's Y is zero
    listed = {(b, o, i) for b, o, i in cf}
    missing = [(b, o, i) for b in jac for o in jac[b] for i in jac[b][o]
               if (b, o, i) not in listed and np.abs(jac[b][o][i]).max() > 0]
    worst = max(checks.values())

    # GE closed forms -----------------------------------------------------------------
    t = np.arange(T)
    ge = {}
    # (1) the parent (lam = 0, h = 0): Gali's three-equation closed form
    m_p, ss_p, _ = variant(("hand_to_mouth", "habits"))
    q = m_p.params
    dm = bm.exogenous_path("eps_m", T)["m"]
    kappa_y = (q["epsilon"] - 1) * (1 + q["phi"]) / q["psi"]
    y_cf, pi_cf = rank_closed_form(q, q["rho_m"], dm, kappa_y)
    r = solve("eps_m", ("hand_to_mouth", "habits"))
    ge["parent_vs_gali_closed_form"] = max(
        tk.max_rel_diff(r.paths["Y"][:100] / ss_p["Y"], y_cf[:100]),
        tk.max_rel_diff(r.paths["Pi"][:100], pi_cf[:100]))
    # (2) TANK without habits (h = 0): the same closed form with the Bilbiie (2008)
    # elasticity sigma_eff = (1 - lam MC (2 + phi)) / (1 - lam MC)
    m_h, ss_h, _ = variant(("habits",))
    q = m_h.params
    sH = q["lam"] * ss_h["CH"] / ss_h["C"]
    sigma_eff = (1 - sH * (2 + q["phi"])) / (1 - sH)
    y_cf, pi_cf = rank_closed_form(q, q["rho_m"], dm, kappa_y, sigma_eff)
    r = solve("eps_m", ("habits",))
    ge["tank_h0_vs_bilbiie_closed_form"] = max(
        tk.max_rel_diff(r.paths["Y"][:100] / ss_h["Y"], y_cf[:100]),
        tk.max_rel_diff(r.paths["Pi"][:100], pi_cf[:100]))
    ge["sigma_eff_h0"] = sigma_eff
    # (3) TANK-H: y_t (1 - s_H chi0) = s_R e_X X_t + (s_R e_h - s_H chi1) y_t-1 - s_H (1+phi) a_t
    for shock in bm.SHOCKS:
        r = solve(shock)
        y = r.paths["Y"] / ss["Y"]
        y_lag = np.concatenate([[0.0], y[:-1]])
        X_ss = ss["CR"] - p["h"] * ss["Y"]
        x_hat = (r.paths["CR"] - p["h"] * np.concatenate([[0.0], r.paths["Y"][:-1]])) / X_ss
        a_hat = r.paths["A"] / ss["A"]
        sR, sH = stats["s_R"], stats["s_H"]
        rhs = (sR * X_ss / ss["CR"] * x_hat
               + (sR * p["h"] * ss["Y"] / ss["CR"] - sH * stats["chi1_htm_income_lag"]) * y_lag
               - sH * (1 + p["phi"]) * a_hat) / (1 - sH * stats["chi0_htm_income_elasticity_impact"])
        ge[f"tankh_impact_identity_{shock}"] = tk.max_rel_diff(rhs[:100], y[:100])
    out = {"T": T, "tolerance": TOL, "sufficient_statistics": stats,
           "jacobian_checks": checks, "max_jacobian_rel_diff": worst,
           "numerical_jacobians_without_closed_form": [list(x) for x in missing],
           "ge_closed_forms": ge}
    write_json("building_blocks", out)
    require(worst < TOL, f"a block's closed form differs from its Jacobian by {worst:.1e}")
    require(not missing, f"numerical Jacobians without a closed form: {missing}")
    ge_err = max(v for k, v in ge.items() if k != "sigma_eff_h0")
    require(ge_err < 1e-6, f"a GE closed form fails: {ge}")
    return [("building blocks: closed forms vs Jacobians (max rel. diff.)", worst),
            ("building blocks: GE closed forms (max rel. diff.)", ge_err)]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value:.2e}")
