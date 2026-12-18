"""report/numbers.tex (every number the LaTeX report cites, as \\setval{key}{value}) and
report/tables/*.tex (complete tabulars), from results/ only."""

from __future__ import annotations

import json
import math
from pathlib import Path

MECH = Path(__file__).resolve().parents[1]
RES, REP = MECH / "results", MECH / "report"
VALS: dict[str, str] = {}


def js(name):
    return json.loads((RES / f"{name}.json").read_text())


def num(x, sig=3):
    """Significant digits, not fixed decimals; numerical noise prints as 0."""
    if x is None:
        return "n/a"
    x = float(x)
    if abs(x) < 1e-11:
        return "0"
    e = int(math.floor(math.log10(abs(x))))
    d = max(0, sig - 1 - e)
    if abs(round(x, d)) >= 10 ** (e + 1):      # 0.99998 -> 1.00, not 1.000
        d = max(0, d - 1)
    return f"{x:.{d}f}"


def sci(x):
    """A small check number in scientific notation, 2.4 \\times 10^{-13}."""
    if x == 0:
        return "0"
    e = int(math.floor(math.log10(abs(x))))
    return f"{x / 10 ** e:.1f} \\times 10^{{{e}}}"


def m(s):
    return f"\\ensuremath{{{s}}}"


def setv(key, x, sig=3, kind="num"):
    if kind == "sci":
        VALS[key] = m(sci(x))
    elif kind == "int":
        VALS[key] = m(str(int(x)))
    elif kind == "pct":
        VALS[key] = m(num(100 * x, sig)) + "\\%"
    else:
        VALS[key] = m(num(x, sig))
    if kind == "num" and x is not None:
        VALS[key + ".abs"] = m(num(abs(x), sig))


def tabular(name, cols, header, rows, note_rows=()):
    lines = [f"\\begin{{tabular}}{{{cols}}}", "\\toprule", header + " \\\\", "\\midrule"]
    for r in rows:
        lines.append(r if r in ("\\addlinespace", "\\midrule") else r + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    (REP / "tables").mkdir(parents=True, exist_ok=True)
    (REP / "tables" / f"{name}.tex").write_text("\n".join(lines) + "\n")


def cell(x, sig=3):
    return m(num(x, sig))


# --------------------------------------------------------------------------------------

def params():
    import sys
    sys.path.insert(0, str(MECH / "code"))
    import behavioral_model as bm
    p = bm.dag_params()
    for k in ("beta", "h", "phi", "xi_p", "xi_w", "rho_R", "phi_pi", "phi_y", "rho_P",
              "sigma_P", "sigma_T", "kappa_p", "kappa_w", "k", "eps_p", "eps_w"):
        setv(f"param.{k}", p[k], 4 if k in ("sigma_P", "sigma_T", "kappa_w", "k") else 3)
    setv("param.sigma_a", 100 * p["sigma_a_frac"], 3)
    setv("param.sigma_P.ann", 400 * p["sigma_P_frac"], 3)
    setv("param.sigma_T.ann", 400 * p["sigma_T_frac"], 3)


def consistency():
    c = js("consistency")
    setv("check.consistency", c["max_rel_diff"], kind="sci")
    setv("check.news", c["perceived_news_response"]["max_rel_diff"], kind="sci")
    setv("check.ladder", c["ladder_variants"]["max_rel_diff"], kind="sci")
    setv("check.ce", c["certainty_equivalence"]["max_abs_diff_P"], kind="sci")
    setv("check.smin", c["horizon_check"]["eps_P"]["smin_ratio"], 3)


def building_blocks():
    b = js("building_blocks")
    s = b["sufficient_statistics"]
    for k in ("mu", "pv_persistent", "pv_anticipated_persistent", "direct_multiplier_learning"):
        setv(f"bb.{k}", s[k], 3)
    f = b["flexible_wage_closed_form"]
    for k in ("A_u", "A_P", "Psi_P"):
        setv(f"bb.{k}", f[k], 3)
    setv("check.blocks", b["block_max_rel_diff"], kind="sci")
    setv("check.filter", b["learning"]["max_rel_diff"], kind="sci")
    setv("check.mixture", b["news_mixture_max_rel_diff"], kind="sci")
    setv("check.flex", f["max_rel_diff"], kind="sci")
    p = js("consistency")  # noqa: F841
    rows = [
        r"Household & $C_t = hY_{t-1} + (1-h)(z_t - \sum_{k\ge0} rr_{t+k})$ & "
        r"$h$, EIS $=1$ & " + m(sci(max(b["block_jacobians"][k] for k in b["block_jacobians"] if k.startswith("household")))),
        r"Union & $\Pi^w_t = -\kappa_w\sum_k\beta^k(w-mrs)_{t+k}$ & "
        r"$\kappa_w = $ " + cell(s["kappa_w"], 3) + " & "
        + m(sci(max(b["block_jacobians"][k] for k in b["block_jacobians"] if k.startswith("union")))),
        r"Price setting & $\Pi_t = \sum_k\beta^k(\kappa_p w_{t+k} + u_{t+k})$ & "
        r"$\kappa_p = $ " + cell(s["kappa_p"], 3) + " & "
        + m(sci(b["block_jacobians"]["pricing: dPi_f/dmc"])),
        r"Taylor rule & $R_t = \sum_j\rho_R^j[(1-\rho_R)(\phi_\pi\Pi+\phi_y Y)+m]_{t-j}$ & "
        r"$\rho_R, \phi_\pi, \phi_y$ & " + m(sci(b["block_jacobians"]["policy: dR/dPi"])),
        r"Filter & $a_t = \sigma_P\mu^t$ ($\varepsilon^P$), $\mu = \rho(1-k)$ & "
        r"$k = $ " + cell(s["k"], 3) + r", $\mu = $ " + cell(s["mu"], 3) + " & "
        + m(sci(b["learning"]["max_rel_diff"])),
    ]
    tabular("building-blocks", r">{\raggedright\arraybackslash}p{2.1cm}>{\raggedright\arraybackslash}p{6.1cm}"
            r">{\raggedright\arraybackslash}p{3.0cm}l",
            r"Block & Decision rule (first order) & Sufficient statistic & Check", rows)


def question(q, name):
    d = js(name)
    L, F, E = d["learning"], d["full"], d["learning_effect"]
    for info, D in (("learning", L), ("full", F)):
        for v, s in D["totals"].items():
            for st in ("impact", "peak", "cumulative"):
                setv(f"{q}.{info}.{v}.{st}", s[st])
            setv(f"{q}.{info}.{v}.peakq", s["peak_quarter"], kind="int")
        for c, s in D["pricing"].items():
            for st in ("impact", "cumulative"):
                setv(f"{q}.{info}.pricing.{c}.{st}", s[st])
        for c, s in D["household"].items():
            for st in ("impact", "peak", "cumulative"):
                setv(f"{q}.{info}.household.{c}.{st}", s[st])
        for c, s in D["policy"].items():
            setv(f"{q}.{info}.policy.{c}.peak", s["peak"])
        for c, x in D["Epi4_by_pricing_input"].items():
            setv(f"{q}.{info}.Epi4.{c}", x)
        for v in ("Pi", "w", "Y"):
            for c, s in D["by_origin"][v].items():
                for st in ("impact", "cumulative"):
                    setv(f"{q}.{info}.origin.{v}.{c}.{st}", s[st])
    for v, s in E["totals"].items():
        for st in ("impact", "peak", "cumulative"):
            setv(f"{q}.effect.{v}.{st}", s[st])
    for c, s in E["pricing"].items():
        for st in ("impact", "cumulative"):
            setv(f"{q}.effect.pricing.{c}.{st}", s[st])
    for c, s in E["household"].items():
        setv(f"{q}.effect.household.{c}.cumulative", s["cumulative"])
    for st, h in d["hypothesis_expected_marginal_cost"].items():
        for k, x in h.items():
            setv(f"{q}.hyp.{st}.{k}", x)
        setv(f"{q}.hyp.{st}.share.pct", h["share_expected_marginal_cost"], 3, kind="pct")
        setv(f"{q}.hyp.{st}.offset.pct", h["wage_offset_of_expected_cost_push"], 2, kind="pct")
        setv(f"{q}.hyp.{st}.gap_ratio", h["expected_cost_push"] / h["learning_effect"], 2)
    for v in ("Pi", "Y"):
        fi = L["first_impression"][v]
        for part in ("first_impression", "revisions"):
            for st in ("impact", "peak", "cumulative"):
                setv(f"{q}.fi.{v}.{part}.{st}", fi[part][st])
        tot = L["totals"][v]["cumulative"]
        setv(f"{q}.fi.{v}.first.share", fi["first_impression"]["cumulative"] / tot, 2, kind="pct")
        setv(f"{q}.fi.{v}.rev.share", fi["revisions"]["cumulative"] / tot, 2, kind="pct")
    setv(f"{q}.news.a0", L["news"]["a_0"])
    setv(f"{q}.news.a1", L["news"]["a_1"])
    setv(f"{q}.ratio.Pi.impact", L["totals"]["Pi"]["impact"] / F["totals"]["Pi"]["impact"], 2)
    setv(f"{q}.ratio.Y.cumulative", L["totals"]["Y"]["cumulative"] / F["totals"]["Y"]["cumulative"], 2)
    setv(f"check.{q}.addup", d["checks"]["max_add_up_error_relative"], kind="sci")

    rows = []
    def row(label, a, b, sig=3):
        return (f"{label} & {cell(a['impact'], sig)} & {cell(b['impact'], sig)} & "
                f"{cell(a['impact'] - b['impact'], sig)} & {cell(a['cumulative'], sig)} & "
                f"{cell(b['cumulative'], sig)} & {cell(a['cumulative'] - b['cumulative'], sig)}")
    rows.append(row(r"\textbf{Inflation}", L["totals"]["Pi"], F["totals"]["Pi"]))
    labels = {"u_surprise": "\\quad current cost-push", "u_anticipation": "\\quad expected cost-push",
              "w_surprise": "\\quad current real wage", "w_anticipation": "\\quad expected real wages"}
    for c, lab in labels.items():
        rows.append(row(lab, L["pricing"][c], F["pricing"][c]))
    rows.append("\\addlinespace")
    rows.append(row(r"\textbf{Output}", L["totals"]["Y"], F["totals"]["Y"]))
    hl = {"R": "\\quad nominal rate", "Epi": "\\quad expected inflation (Fisher)",
          "habit": "\\quad habit stock"}
    for c, lab in hl.items():
        rows.append(row(lab, L["household"][c], F["household"][c]))
    rows.append("\\addlinespace")
    for v, lab in (("R", "Nominal rate"), ("rr", "Perceived real rate"), ("Epi4", "Expected inflation, 4 q")):
        rows.append(row(lab, L["totals"][v], F["totals"][v]))
    tabular(f"{q}-decomposition", r">{\raggedright\arraybackslash}p{4.4cm}rrrrrr",
            r" & \multicolumn{3}{c}{Impact} & \multicolumn{3}{c}{Cumulative} \\"
            r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}"
            r" & learning & full & effect & learning & full & effect", rows)


def counterfactuals():
    d = js("counterfactuals")
    rows = []
    b = d["baseline"]["eps_P"]
    def r(label, L, F, kept):
        return (f"{label} & {cell(L['Pi']['impact'])} & {cell(F['Pi']['impact'])} & "
                f"{cell(L['Pi']['impact'] - F['Pi']['impact'])} & {cell(kept['Pi'], 2)} & "
                f"{cell(L['Y']['cumulative'])} & {cell(F['Y']['cumulative'])} & "
                f"{cell(L['Y']['cumulative'] - F['Y']['cumulative'])}")
    rows.append(r("Baseline (Taylor rule)", b["learning"], b["full"], {"Pi": 1.0}))
    short = {"myopic_cost_push": "Firms myopic about the cost-push",
             "myopic_wages": "Firms myopic about real wages",
             "real_rate_rule": "Real-rate rule",
             "no_output_response": "No policy response to output",
             "no_fisher": "No expected inflation in the real rate"}
    for name, e in d["counterfactuals"].items():
        c = e["eps_P"]
        kept = c["learning_effect_relative_to_baseline"]
        rows.append(r(short[name], c["learning"], c["full"], {"Pi": kept["Pi"]["impact"]}))
        for sh in ("eps_P", "eps_T"):
            ce = e[sh]
            for v in ("Pi", "Y"):
                for st in ("impact", "cumulative"):
                    setv(f"cf.{name}.{sh}.learning.{v}.{st}", ce["learning"][v][st])
                    setv(f"cf.{name}.{sh}.full.{v}.{st}", ce["full"][v][st])
                    setv(f"cf.{name}.{sh}.effect.{v}.{st}", ce["learning_effect"][v][st])
                    k = ce["learning_effect_relative_to_baseline"][v][st]
                    if k is not None:
                        setv(f"cf.{name}.{sh}.kept.{v}.{st}", k, 3)
                        setv(f"cf.{name}.{sh}.kept.{v}.{st}.pct", k, 2, kind="pct")
    for name in d["ill_posed"]:
        setv(f"cf.illposed.{name}.smin", d["ill_posed"][name]["horizon_check"]["smin_ratio"], 2)
    tabular("counterfactuals", r">{\raggedright\arraybackslash}p{4.6cm}rrrrrrr",
            r" & \multicolumn{4}{c}{Inflation, impact} & \multicolumn{3}{c}{Output, 20 q cumulative} \\"
            r"\cmidrule(lr){2-5}\cmidrule(lr){6-8}"
            r" & learning & full & effect & rel. & learning & full & effect", rows)


def ladder():
    d = js("ladder")
    rows = []
    stats = [("Pi.impact", "Inflation, impact"), ("Pi.cumulative", "Price level, 8 q"),
             ("Y.peak", "Output, peak"), ("Y.cumulative", "Output, 20 q cum.")]
    for shock, sname in (("eps_P", "persistent"), ("eps_T", "transitory")):
        e = d["shocks"][shock]
        rows.append(f"\\multicolumn{{9}}{{l}}{{\\textit{{{sname} cost-push shock}}}}")
        for key, lab in stats:
            L = e["ladder"][key]
            sh = e["shapley"][key]
            rows.append(f"\\quad {lab} & {cell(L['parent'])} & "
                        + " & ".join(cell(s["value"]) for s in L["steps"]) + " & "
                        + " & ".join(cell(sh["phi"][p]) for p in d["players"]) + " & "
                        + cell(max(e["interactions"][key].values(), key=abs)))
            setv(f"q3.{shock}.{key}.parent", L["parent"])
            setv(f"q3.{shock}.{key}.model", sh["full"])
            for s in L["steps"]:
                setv(f"q3.{shock}.{key}.step.{s['add']}", s["step"])
                setv(f"q3.{shock}.{key}.value.{s['add']}", s["value"])
            for p in d["players"]:
                setv(f"q3.{shock}.{key}.phi.{p}", sh["phi"][p])
                setv(f"q3.{shock}.{key}.share.{p}", sh["phi"][p] / (sh["full"] - sh["empty"]),
                     2, kind="pct")
            for k, x in e["interactions"][key].items():
                setv(f"q3.{shock}.{key}.int.{k}", x)
    tabular("ladder", r">{\raggedright\arraybackslash}p{3.6cm}rrrrrrrr",
            r" & \multicolumn{4}{c}{Sequential ladder} & \multicolumn{3}{c}{Shapley value} & \\"
            r"\cmidrule(lr){2-5}\cmidrule(lr){6-8}"
            r" & parent & +habits & +learning & +smoothing & habits & learning & smoothing & "
            r"max. int.", rows)


def propagation():
    d = js("propagation")
    setv("prop.mu", d["mu"])
    setv("prop.factor", d["learning_effect_proportionality"]["factor_closed_form"])
    setv("check.prop", d["learning_effect_proportionality"]["max_rel_diff"], kind="sci")
    setv("check.flexeffect", d["flexible_wage_learning_effect"]["max_rel_diff"], kind="sci")
    setv("prop.contraction", d["feedback_rounds_news_response"]["contraction"], 2)
    for m_ in d["modes_learning"]:
        if isinstance(m_["eigenvalue"], list):
            setv("prop.complex.re", m_["eigenvalue"][0]); setv("prop.complex.im", abs(m_["eigenvalue"][1]))
            setv("prop.complex.hl", m_["half_life"], 2)
        elif "w" in m_["owned_by"] and len(m_["owned_by"]) <= 2 and m_["modulus"] < 0.66:
            setv("prop.wage.ev", m_["eigenvalue"]); setv("prop.wage.hl", m_["half_life"], 2)
    setv("prop.mu.hl", math.log(0.5) / math.log(d["mu"]), 2)


def robustness():
    p = RES / "robustness.json"
    if not p.exists():
        return
    d = js("robustness")
    rows = []
    for f, text in d["findings"].items():
        text = text.replace(">=", "$\\geq$").replace(">", "$>$")   # plain text -> LaTeX
        s = d["summary"][f]
        rows.append(f"{f} & {text} & {m(str(s['holds']))}/{m(str(s['of']))} & "
                    f"{m(str(len(s['fails'])))} & {m(str(len(s['not_applicable'])))}")
        setv(f"rob.{f}.holds", s["holds"], kind="int")
    setv("rob.points", d["summary"]["F1"]["of"], kind="int")
    setv("rob.share.min", d["ranges"]["share_expected_marginal_cost"][0], 3)
    setv("rob.share.max", d["ranges"]["share_expected_marginal_cost"][1], 3)
    setv("rob.offset.min", d["ranges"]["wage_offset"][0], 2)
    setv("rob.offset.max", d["ranges"]["wage_offset"][1], 2)
    ks = [r["k"] for r in d["points"]["sigma_T"]]
    setv("rob.k.min", min(ks), 2)
    setv("rob.k.max", max(ks), 2)
    setv("check.rob", d["max_consistency_rel_diff"], kind="sci")
    tabular("robustness", r"l>{\raggedright\arraybackslash}p{8.4cm}rrr",
            r"Finding & Statement & Holds & Fails & n/a", rows)


def validation():
    c, b, pr = js("consistency"), js("building_blocks"), js("propagation")
    q1, q2 = js("q1_persistent"), js("q2_transitory")
    rows = [
        f"DAG vs solver, 4 shocks $\\times$ 2 information regimes & {m(sci(c['max_rel_diff']))}",
        f"Perceived news response vs solver & {m(sci(c['perceived_news_response']['max_rel_diff']))}",
        f"Ladder variants vs solver (16) & {m(sci(c['ladder_variants']['max_rel_diff']))}",
        f"Certainty equivalence: $\\max|P^{{learn}} - P^{{full}}|$ & {m(sci(c['certainty_equivalence']['max_abs_diff_P']))}",
        f"Block closed forms vs toolkit Jacobians & {m(sci(b['block_max_rel_diff']))}",
        f"Filter closed forms vs solver & {m(sci(b['learning']['max_rel_diff']))}",
        f"News = $(1-k)$ transitory + $k$ persistent & {m(sci(b['news_mixture_max_rel_diff']))}",
        f"Flexible-wage closed form vs DAG & {m(sci(b['flexible_wage_closed_form']['max_rel_diff']))}",
        f"Learning effects proportional ($\\varepsilon^T$ vs $\\varepsilon^P$) & {m(sci(pr['learning_effect_proportionality']['max_rel_diff']))}",
        f"Decompositions add up (Q1, Q2) & {m(sci(max(q1['checks']['max_add_up_error_relative'], q2['checks']['max_add_up_error_relative'])))}",
    ]
    if (RES / "robustness.json").exists():
        rows.append(f"DAG vs solver on the robustness grid & {m(sci(js('robustness')['max_consistency_rel_diff']))}")
    tabular("validation", r">{\raggedright\arraybackslash}p{8.6cm}r", r"Check & Max. relative error", rows)


def main():
    VALS.clear()
    params(); consistency(); building_blocks()
    question("q1", "q1_persistent"); question("q2", "q2_transitory")
    counterfactuals(); ladder(); propagation(); robustness(); validation()
    lines = ["% generated by code/make_tables.py from results/; do not edit"]
    lines += [f"\\setval{{{k}}}{{{v}}}" for k, v in sorted(VALS.items())]
    (REP / "numbers.tex").write_text("\n".join(lines) + "\n")
    return len(VALS)


if __name__ == "__main__":
    print(f"{main()} numbers")
