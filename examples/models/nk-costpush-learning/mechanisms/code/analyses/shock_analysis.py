"""The decompositions of one cost-push shock under learning and full information (Q1: eps_P,
Q2: eps_T), and the learning effect (learning minus full information) channel by channel.

Every number is accounting at first order (the equilibrium paths held fixed):
- by origin (tk.decompose): direct effect plus one channel per unknown (Y, Pi, w);
- price setting by input (pricing_rule: marginal_cost and pricing composed): inflation =
  firms' response to the current cost-push (surprise) + to the expected future cost-push
  (anticipation) + to the current real wage + to expected future real wages;
- consumption by input (household): the nominal rate, expected inflation (Fisher), the
  habit stock and the demand shock, each split into surprise and anticipation;
- the policy rate by input (policy): inflation, output, the policy shock;
- under learning: the first impression (the response to the news at t = 0 alone, what
  agents expect then) and the revisions (the news at t >= 1).
Accounting is done on the perceived response to one unit of news and superposed over
the news dates (behavioral_model.respond), so surprise and anticipation keep their
meaning: anticipation at t is the response to what agents expect at t."""

from __future__ import annotations

import numpy as np

from common import (PI_WINDOW, WINDOW, T, at, bm, epi4, require, respond, summary, tk, units,
                    variant, write_csv, write_json)

ORIGIN_VARS = ["Pi", "w", "Y"]
CHANNEL_LABELS = {"direct": "direct effect (unknowns at steady state)", "Y": "output",
                  "Pi": "inflation", "w": "real wage"}
PRICING_LABELS = {"u_surprise": "current cost-push", "u_anticipation": "expected cost-push",
                  "w_surprise": "current real wage", "w_anticipation": "expected real wages",
                  "Pi_lag": "indexation"}
HOUSEHOLD_LABELS = {"R": "nominal rate", "Epi": "expected inflation (Fisher)",
                    "habit": "habit stock", "z": "demand shock"}


def _rule_jac():
    model, ss, _ = variant()
    return tk.block_jacobian(bm.pricing_rule, bm.PRICING_RULE_INPUTS, ["Pi_f"], ss, T,
                             model.params)


def pricing_split(res, jac_rule):
    """Inflation by input of price setting, surprise and anticipation, superposed."""
    acc = bm.news_accounting(res, tk.input_accounting(res.news_response, "pricing_rule",
                                                      jac=jac_rule))
    inp = acc["inputs"]
    out = {"u_surprise": inp["u"]["surprise"], "u_anticipation": inp["u"]["anticipation"],
           "w_surprise": inp["w"]["surprise"], "w_anticipation": inp["w"]["anticipation"],
           "Pi_lag": inp["Pi"]["total"]}
    err = float(np.abs(sum(out.values()) - res.paths["Pi"]).max())
    return out, err


def household_split(res):
    """Consumption by input: rr split into the nominal rate and expected inflation."""
    r = res.news_response
    J = r.jac["household"]["C"]
    Pi_next = np.concatenate([r.paths["Pi"][1:], [0.0]])
    parts = {"R": J["rr"] @ r.paths["R"], "Epi": -(J["rr"] @ Pi_next),
             "habit": J["Y"] @ r.paths["Y"], "z": J["z"] @ r.shocks.get("z", np.zeros(T))}
    na = tk.no_anticipation(J["rr"])
    surprise = {"R": na @ r.paths["R"], "Epi": -(na @ Pi_next)}
    n = res.impulse.news
    parts, surprise = bm.superpose(parts, n), bm.superpose(surprise, n)
    err = float(np.abs(sum(parts.values()) - res.paths["C"]).max())
    return parts, surprise, err


def policy_split(res):
    r = res.news_response
    J = r.jac["policy"]["R"]
    parts = {"Pi": J["Pi"] @ r.paths["Pi"], "Y": J["Y"] @ r.paths["Y"],
             "m": J["m"] @ r.shocks.get("m", np.zeros(T))}
    parts = bm.superpose(parts, res.impulse.news)
    return parts, float(np.abs(sum(parts.values()) - res.paths["R"]).max())


def first_impression(res):
    """Under learning: the response to the news at t = 0 alone (what agents expect at 0)
    and the response to the revisions at t >= 1."""
    n = res.impulse.news
    first = np.zeros_like(n); first[0] = n[0]
    return first, n - first


def analyze(shock, info, jac_rule):
    res = respond(shock, info)
    out = {"info": info, "totals": {}, "by_origin": {}, "pricing": {}, "household": {},
           "policy": {}}
    paths = {}
    errs = []
    for v in ["Pi", "Y", "w", "R", "rr", "C", "Piw"]:
        x = units(v, res.paths[v])
        out["totals"][v] = summary(v, x)
        paths[v] = x
    paths["Epi4"] = epi4(res)
    out["totals"]["Epi4"] = summary("Epi4", paths["Epi4"])
    paths["u"] = units("u", res.shocks["u"])
    paths["uP_hat"] = 400 * res.beliefs["uP_hat"]
    for v in ORIGIN_VARS:
        d = tk.decompose(res, v)
        errs.append(d["error"] / max(np.abs(d["total"]).max(), 1e-300))
        k = out["totals"][v]["peak_quarter"]
        comp = {"direct": units(v, d["direct"])}
        comp.update({u: units(v, x) for u, x in d["via"].items()})
        out["by_origin"][v] = {c: at(v, x, k) for c, x in comp.items()}
        for c, x in comp.items():
            paths[f"{v}_origin_{c}"] = x
    ps, e = pricing_split(res, jac_rule)
    errs.append(e / np.abs(res.paths["Pi"]).max())
    k = out["totals"]["Pi"]["peak_quarter"]
    out["pricing"] = {c: at("Pi", units("Pi", x), k) for c, x in ps.items()}
    for c, x in ps.items():
        paths[f"Pi_pricing_{c}"] = units("Pi", x)
    # Expected inflation over the next four quarters, by input of price setting
    acc = tk.input_accounting(res.news_response, "pricing_rule", jac=jac_rule)
    per_unit = {"u_surprise": acc["inputs"]["u"]["surprise"],
                "u_anticipation": acc["inputs"]["u"]["anticipation"],
                "w_surprise": acc["inputs"]["w"]["surprise"],
                "w_anticipation": acc["inputs"]["w"]["anticipation"]}
    e4 = {c: 100 * sum(bm.expectation(x, res.impulse.news, j) for j in range(1, 5))
          for c, x in per_unit.items()}
    out["Epi4_by_pricing_input"] = {c: float(x[0]) for c, x in e4.items()}
    hs, hsur, e = household_split(res)
    errs.append(e / np.abs(res.paths["C"]).max())
    kY = out["totals"]["Y"]["peak_quarter"]
    out["household"] = {c: at("Y", units("Y", x), kY) for c, x in hs.items()}
    out["household_surprise"] = {c: at("Y", units("Y", x), kY) for c, x in hsur.items()}
    for c, x in hs.items():
        paths[f"Y_household_{c}"] = units("Y", x)
    pol, e = policy_split(res)
    errs.append(e / np.abs(res.paths["R"]).max())
    kR = out["totals"]["R"]["peak_quarter"]
    out["policy"] = {c: at("R", units("R", x), kR) for c, x in pol.items()}
    if info == "learning":
        first, rev = first_impression(res)
        fi = {}
        for v in ["Pi", "Y"]:
            x = units(v, res.news_response.paths[v])
            a = bm.superpose(x, first)
            b = bm.superpose(x, rev)
            fi[v] = {"first_impression": summary(v, a), "revisions": summary(v, b)}
            paths[f"{v}_first_impression"], paths[f"{v}_revisions"] = a, b
            errs.append(float(np.abs(a + b - paths[v]).max() / np.abs(paths[v]).max()))
        out["first_impression"] = fi
        out["news"] = {"a_0": float(res.impulse.news[0]) * 400,
                       "a_1": float(res.impulse.news[1]) * 400,
                       "units": "annualized pp (400 a_t)"}
    out["max_add_up_error"] = max(errs)
    return out, paths


def learning_effect(L, F):
    """Learning minus full information, for every summary of the two analyses."""
    def diff(a, b):
        if isinstance(a, dict):
            return {k: diff(a[k], b[k]) for k in a if k in b and k != "peak_quarter"}
        return a - b
    return {sec: diff(L[sec], F[sec]) for sec in ("totals", "by_origin", "pricing",
                                                  "household", "policy")}


def hypothesis(L, F):
    """Does learning work through firms' expected future marginal costs? Impact and
    8-quarter cumulative inflation: the learning effect through the anticipation parts of
    price setting (expected cost-push + expected real wages) against the total."""
    out = {}
    for s in ("impact", "cumulative"):
        dl = {c: L["pricing"][c][s] - F["pricing"][c][s] for c in L["pricing"]}
        tot = L["totals"]["Pi"][s] - F["totals"]["Pi"][s]
        exp_mc = dl["u_anticipation"] + dl["w_anticipation"]
        out[s] = {"learning_effect": tot, "expected_marginal_cost": exp_mc,
                  "expected_cost_push": dl["u_anticipation"],
                  "expected_real_wages": dl["w_anticipation"],
                  "current_marginal_cost": dl["u_surprise"] + dl["w_surprise"],
                  "share_expected_marginal_cost": exp_mc / tot,
                  "wage_offset_of_expected_cost_push": -dl["w_anticipation"] / dl["u_anticipation"]}
    return out


def main_for(shock, question):
    jac_rule = _rule_jac()
    L, pl = analyze(shock, "learning", jac_rule)
    F, pf = analyze(shock, "full", jac_rule)
    out = {"question": question, "impulse": f"{shock}, one standard deviation at t = 0 "
           f"({bm.SHOCK_LABELS[shock]})", "T": T, "window": WINDOW,
           "units": {"Pi, R, rr, Epi4, pricing components": "annualized percentage points; "
                     "cumulative Pi: % price level after 8 quarters (sum / 4)",
                     "Y, w, household components": "% deviation; cumulative: sum over 20 "
                     "quarters", "R, rr cumulative": "sum over 20 quarters / 4"},
           "decompositions": "accounting: by origin (tk.decompose), price setting and "
                             "consumption and the policy rate by input, superposed over news",
           "learning": L, "full": F, "learning_effect": learning_effect(L, F),
           "hypothesis_expected_marginal_cost": hypothesis(L, F)}
    worst = max(L["max_add_up_error"], F["max_add_up_error"])
    out["checks"] = {"max_add_up_error_relative": worst}
    name = f"{question.lower()}_{'persistent' if shock == 'eps_P' else 'transitory'}"
    write_json(name, out)
    cols = {}
    for tag, pp in (("learning", pl), ("full", pf)):
        for k, x in pp.items():
            cols[f"{k}_{tag}"] = np.asarray(x)[:40]
    write_csv(f"{name}_paths", cols)
    require(worst < 1e-8, f"{question}: a decomposition does not add up ({worst:.1e})")
    h = out["hypothesis_expected_marginal_cost"]["impact"]
    return [(f"{question} ({shock}): Pi impact, learning / full",
             f"{L['totals']['Pi']['impact']:.3f} / {F['totals']['Pi']['impact']:.3f}"),
            (f"{question}: learning effect on Pi impact through expected marginal cost (share)",
             f"{h['share_expected_marginal_cost']:.2f}"),
            (f"{question}: decompositions add up (max relative error)", worst)]
