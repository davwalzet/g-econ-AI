"""Every figure of the reports, from results/ only: PDF for LaTeX, PNG for Markdown."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

MECH = Path(__file__).resolve().parents[1]
RES, FIG = MECH / "results", MECH / "report" / "figures"
QUARTERS = 20

# Okabe-Ito; each channel keeps its color in every figure
COLORS = {"shock_rate": "#0072B2", "policy_inflation": "#E69F00", "fisher": "#F0E442",
          "policy_output": "#56B4E9", "habit": "#CC79A7", "htm_direct": "#009E73",
          "htm_income": "#D55E00", "rr": "#0072B2", "IR": "#009E73", "Y": "#CC79A7"}
NAMES = {"shock_rate": "real rate: the shock itself", "policy_inflation": "real rate: policy's response to inflation",
         "fisher": "real rate: expected inflation", "policy_output": "real rate: policy's response to output",
         "habit": "habit stock", "htm_direct": "hand-to-mouth income: direct",
         "htm_income": "hand-to-mouth income: output (Keynesian cross)",
         "rr": "real rate", "IR": "income (labor income and profits)", "Y": "habit stock"}
VARIANTS = {"parent": ("parent (RANK)", "black", "--"),
            "hand_to_mouth": ("+ hand-to-mouth", "#D55E00", "-"),
            "habits": ("+ habits", "#CC79A7", "-"),
            "habits+hand_to_mouth": ("TANK-H (both)", "black", "-")}
SHOCK_TITLES = {"eps_m": "monetary policy shock", "eps_a": "technology shock"}


def csv(name):
    # deletechars="": keep column names such as "habits+hand_to_mouth" as written
    return np.genfromtxt(RES / f"{name}.csv", delimiter=",", names=True, deletechars="")


def save(fig, name):
    for ax in fig.axes:              # time axes count whole quarters
        if ax.get_xlabel() == "quarters":
            ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(FIG / f"{name}.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def stacked(ax, data, keys, total, title, ylabel):
    t = np.arange(QUARTERS)
    pos, neg = np.zeros(QUARTERS), np.zeros(QUARTERS)
    for k in keys:
        v = data[k][:QUARTERS]
        if np.abs(v).max() < 1e-12:
            continue
        p, n = np.clip(v, 0, None), np.clip(v, None, 0)
        ax.bar(t, p, bottom=pos, color=COLORS[k], edgecolor="0.3", linewidth=0.3, label=NAMES[k])
        ax.bar(t, n, bottom=neg, color=COLORS[k], edgecolor="0.3", linewidth=0.3)
        pos, neg = pos + p, neg + n
    ax.plot(t, total[:QUARTERS], color="black", marker="o", markersize=3, label="total")
    ax.axhline(0, color="0.4", linewidth=0.8)
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("quarters")
    ax.set_ylabel(ylabel)


def channels():
    for q, shock in (("q1_monetary", "eps_m"), ("q2_technology", "eps_a")):
        d = csv(f"{q}_channels_C")
        keys = ["shock_rate", "policy_inflation", "fisher", "policy_output", "habit",
                "htm_direct", "htm_income"]
        fig, ax = plt.subplots(figsize=(7.5, 4))
        stacked(ax, d, keys, d["total"], f"Output (= consumption) after a {SHOCK_TITLES[shock]}: "
                "channels", "% deviation from steady state")
        ax.legend(fontsize=7, loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False)
        save(fig, f"{q.split('_')[0]}-channels")


def ricardian():
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    for ax, (q, shock) in zip(axes, (("q1_monetary", "eps_m"), ("q2_technology", "eps_a"))):
        d = csv(f"{q}_ricardian_rule")
        stacked(ax, d, ["rr", "IR", "Y"], d["total"], f"Ricardian consumption: {SHOCK_TITLES[shock]}",
                "% deviation from steady state")
    axes[1].legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False)
    save(fig, "ricardian-rule")


def ladder():
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    for ax, shock in zip(axes, ("eps_m", "eps_a")):
        d = csv(f"ladder_{shock}_Y")
        for key, (lab, col, ls) in VARIANTS.items():
            ax.plot(np.arange(QUARTERS), d[key.replace("+", "_")][:QUARTERS] if key.replace("+", "_") in d.dtype.names
                    else d[key][:QUARTERS], color=col, linestyle=ls, label=lab,
                    linewidth=2.2 if key == "habits+hand_to_mouth" else 1.4)
        ax.axhline(0, color="0.4", linewidth=0.8)
        ax.set_title(f"Output after a {SHOCK_TITLES[shock]}", fontsize=10)
        ax.set_xlabel("quarters")
        ax.set_ylabel("% deviation from steady state")
    axes[1].legend(fontsize=8, frameon=False)
    save(fig, "ladder-paths")
    lad = json.loads((RES / "ladder.json").read_text())
    fig, axes = plt.subplots(2, 2, figsize=(9, 4.8))
    for i, shock in enumerate(("eps_m", "eps_a")):
        r = lad["shocks"][shock]
        for j, stat in enumerate(("impact", "cumulative")):
            ax = axes[i, j]
            k = f"Y.{stat}"
            labels = ["hand-to-mouth", "habits", "interaction"]
            vals = [r["shapley"]["hand_to_mouth"][k], r["shapley"]["habits"][k], r["interaction"][k]]
            ax.barh(labels, vals, color=["#D55E00", "#CC79A7", "0.6"])
            ax.axvline(0, color="0.4", linewidth=0.8)
            ax.invert_yaxis()
            ax.set_title(f"{SHOCK_TITLES[shock]}, output {stat}: parent {r['parent'][k]:.2f}, "
                         f"TANK-H {r['full'][k]:.2f}", fontsize=8.5)
            ax.set_xlabel("contribution (Shapley value), % (cumulative: %-quarters)", fontsize=8)
    fig.tight_layout()
    save(fig, "shapley")


def counterfactuals():
    cf = json.loads((RES / "counterfactuals.json").read_text())
    show = ["real_rate_rule", "no_htm_income", "no_habit_feedback", "myopic_ricardian"]
    cols = {"real_rate_rule": "#0072B2", "no_htm_income": "#D55E00",
            "no_habit_feedback": "#CC79A7", "myopic_ricardian": "#009E73"}
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    for ax, shock in zip(axes, ("eps_m", "eps_a")):
        base = csv(f"ladder_{shock}_Y")["habits+hand_to_mouth"]
        ax.plot(np.arange(QUARTERS), base[:QUARTERS], color="black", linewidth=2.2, label="baseline")
        for name in show:
            d = csv(f"cf_{name}_{shock}")
            ax.plot(np.arange(QUARTERS), d["Y"][:QUARTERS], color=cols[name],
                    label=cf["counterfactuals"][name]["label"])
        ax.axhline(0, color="0.4", linewidth=0.8)
        ax.set_title(f"Output after a {SHOCK_TITLES[shock]}: counterfactuals", fontsize=10)
        ax.set_xlabel("quarters")
        ax.set_ylabel("% deviation from steady state")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.tight_layout(rect=(0, 0.16, 1, 1))
    fig.legend(handles, labels, loc="lower center", ncol=2, fontsize=8, frameon=False)
    save(fig, "counterfactuals")


def propagation():
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4))
    for ax, shock in zip(axes, ("eps_m", "eps_a")):
        for v, col in (("Y", "black"), ("CR", "#0072B2"), ("CH", "#D55E00")):
            d = csv(f"propagation_{shock}_{v}")
            ax.plot(np.arange(12), d["one_period"][:12], color=col, marker="o", markersize=3,
                    label={"Y": "output", "CR": "Ricardian consumption",
                           "CH": "hand-to-mouth consumption"}[v])
        ax.axhline(0, color="0.4", linewidth=0.8)
        ax.set_title(f"One-period {SHOCK_TITLES[shock]}", fontsize=10)
        ax.set_xlabel("quarters")
        ax.set_ylabel("% deviation from steady state")
    axes[1].legend(fontsize=8, frameon=False)
    save(fig, "propagation")


def robustness():
    path = RES / "robustness.json"
    if not path.exists():
        return
    rob = json.loads(path.read_text())
    fig, axes = plt.subplots(2, 2, figsize=(10.5, 7.4))
    axes = axes.ravel()
    for ax, name in zip(axes[:2], ("lam", "h")):
        rows = [r for r in rob["one_at_a_time"][name] if r["determinate"]]
        x = [r["value"] for r in rows]
        for key in ("shock_rate", "policy_inflation", "htm_income", "fisher"):
            ax.plot(x, [r["q1"]["channels_impact"][key] for r in rows], marker="o",
                    color=COLORS[key], label=NAMES[key],
                    markeredgecolor="0.3" if key == "fisher" else None)
        ax.plot(x, [r["q1"]["Y_impact"] for r in rows], color="black", marker="s", label="total")
        ax.axhline(0, color="0.4", linewidth=0.8)
        ax.set_xlabel({"lam": "hand-to-mouth share λ", "h": "habit h"}[name])
        ax.set_ylabel("% (impact, monetary shock)")
        ax.set_title(f"Output channels on impact vs {'λ' if name == 'lam' else 'h'}", fontsize=10)
    top_handles, top_labels = axes[0].get_legend_handles_labels()
    ax = axes[2]
    joint = rob["joint_lam_h"]
    lams = sorted({r["lam"] for r in joint})
    hs = sorted({r["h"] for r in joint})
    Z = np.full((len(hs), len(lams)), np.nan)
    for r in joint:
        if r["determinate"]:
            Z[hs.index(r["h"]), lams.index(r["lam"])] = r["Y_impact_eps_m"]
    lim = np.nanmax(np.abs(Z))
    im = ax.imshow(Z, origin="lower", cmap="RdBu", vmin=-lim, vmax=lim, aspect="auto",
                   extent=[lams[0] - 0.025, lams[-1] + 0.025, hs[0] - 0.05, hs[-1] + 0.05])
    for r in joint:
        if not r["determinate"]:
            ax.plot(r["lam"], r["h"], marker="x", color="0.2", markersize=5)
    lg = np.linspace(0.001, 0.4, 200)
    mc = 5 / 6
    hb = 1 - 1 / (1 / (lg * mc) - 2)
    ok = (hb > 0) & (hb < 0.8)
    ax.plot(lg[ok], hb[ok], color="black", linewidth=1)
    ax.add_patch(plt.Rectangle((0, 0), 0.3, 0.7, fill=False, linestyle=":", color="0.2"))
    ax.set_xlabel("hand-to-mouth share λ")
    ax.set_ylabel("habit h")
    ax.set_title("Output on impact (monetary shock)\n×: indeterminate; line: $s_H\\chi_0 = 1$; "
                 "dotted: validated ranges", fontsize=9)
    fig.colorbar(im, ax=ax, label="%")
    # the real-rate rule: computed output on impact against the closed form, over s_H chi0
    ax = axes[3]
    pts = [(r["s_H_chi0"], r["q2"]) for rows in rob["one_at_a_time"].values() for r in rows
           if r["determinate"] and "s_H_chi0" in r]
    ok = [(x, q) for x, q in pts if q["real_rate_rule_well_posed"]]
    bad = sorted({round(x, 6) for x, q in pts if not q["real_rate_rule_well_posed"]})
    ax.scatter([x for x, _ in ok], [q["Y_impact_real_rate_rule_closed_form"] for _, q in ok],
               s=60, facecolors="none", edgecolors="black", label="closed form", zorder=3)
    ax.scatter([x for x, _ in ok], [q["Y_impact_real_rate_rule"] for _, q in ok],
               s=14, color=COLORS["policy_inflation"], label="computed (well posed)", zorder=4)
    for i, x in enumerate(bad):
        ax.axvline(x, color="0.5", linestyle=":", linewidth=1,
                   label="ill-posed point" if i == 0 else None)
    ax.axhline(0, color="0.4", linewidth=0.8)
    ax.axvline(1, color="black", linewidth=1)
    ax.set_xlabel("$s_H\\chi_0$ (one parameter at a time)")
    ax.set_ylabel("% (impact, technology shock)")
    ax.set_title("Output under a fixed real rate: sign flips at $s_H\\chi_0 = 1$", fontsize=10)
    ax.legend(fontsize=7, frameon=False, loc="upper left")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.legend(top_handles, top_labels, loc="upper center", ncol=3, fontsize=8, frameon=False)
    save(fig, "robustness")


def main():
    channels()
    ricardian()
    ladder()
    counterfactuals()
    propagation()
    robustness()


if __name__ == "__main__":
    main()
