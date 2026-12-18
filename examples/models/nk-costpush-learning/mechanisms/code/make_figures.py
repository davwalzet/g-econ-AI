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
COLORS = {"u_surprise": "#E69F00", "u_anticipation": "#D55E00", "w_surprise": "#56B4E9",
          "w_anticipation": "#0072B2", "R": "#009E73", "Epi": "#CC79A7", "habit": "#999999",
          "habits": "#009E73", "learning": "#0072B2", "smoothing": "#E69F00"}
NAMES = {"u_surprise": "current cost-push", "u_anticipation": "expected cost-push",
         "w_surprise": "current real wage", "w_anticipation": "expected real wages",
         "R": "nominal rate", "Epi": "expected inflation (Fisher)", "habit": "habit stock",
         "habits": "external habits", "learning": "learning", "smoothing": "rate smoothing"}
REGIME = {"learning": ("learning", "#257de0", "-"), "full": ("full information", "#f47230", "--")}
SHOCK_TITLES = {"eps_P": "persistent cost-push shock", "eps_T": "transitory cost-push shock"}
PRICING = ["u_surprise", "u_anticipation", "w_surprise", "w_anticipation"]
HOUSEHOLD = ["R", "Epi", "habit"]


def csv(name):
    return np.genfromtxt(RES / f"{name}.csv", delimiter=",", names=True, deletechars="")


def js(name):
    return json.loads((RES / f"{name}.json").read_text())


def save(fig, name):
    for ax in fig.axes:
        if ax.get_xlabel() == "quarters":
            ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(FIG / f"{name}.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def style(ax, title, ylabel):
    ax.axhline(0, color="0.4", linewidth=0.6)
    ax.set_title(title, fontsize=10)
    ax.set_ylabel(ylabel, fontsize=9)
    ax.set_xlabel("quarters", fontsize=9)
    ax.tick_params(labelsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="0.92", linewidth=0.6)
    ax.set_axisbelow(True)


def signed(x):
    return "0.000" if abs(x) < 5e-4 else f"{x:+.3f}"


def stacked(ax, comps, total, keys):
    ax.margins(y=0.08)
    t = np.arange(QUARTERS)
    pos, neg = np.zeros(QUARTERS), np.zeros(QUARTERS)
    for k in keys:
        v = comps[k][:QUARTERS]
        if np.abs(v).max() < 1e-12:
            continue
        p, n = np.clip(v, 0, None), np.clip(v, None, 0)
        ax.bar(t, p, bottom=pos, color=COLORS[k], edgecolor="white", linewidth=0.4,
               width=0.8, label=NAMES[k])
        ax.bar(t, n, bottom=neg, color=COLORS[k], edgecolor="white", linewidth=0.4, width=0.8)
        pos, neg = pos + p, neg + n
    ax.plot(t, total[:QUARTERS], color="black", linewidth=1.6, label="total")


def channels(question, shock):
    d = csv(f"{question}_paths")
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.4), sharey="row")
    for j, info in enumerate(("learning", "full")):
        comps = {k: d[f"Pi_pricing_{k}_{info}"] for k in PRICING}
        stacked(axes[0, j], comps, d[f"Pi_{info}"], PRICING)
        style(axes[0, j], f"Inflation, {REGIME[info][0]}", "annualized pp")
        comps = {k: d[f"Y_household_{k}_{info}"] for k in HOUSEHOLD}
        stacked(axes[1, j], comps, d[f"Y_{info}"], HOUSEHOLD)
        style(axes[1, j], f"Output, {REGIME[info][0]}", "% deviation")
    axes[0, 0].legend(fontsize=7.5, frameon=False, loc="upper right")
    axes[1, 0].legend(fontsize=7.5, frameon=False, loc="lower right")
    fig.suptitle(f"{SHOCK_TITLES[shock]} (1 s.d.): inflation by input of price setting, "
                 "output by input of consumption", fontsize=10.5)
    fig.tight_layout()
    save(fig, f"{question.split('_')[0]}-channels")


def learning_effect():
    """The learning effect (learning minus full information) on inflation, by input of
    price setting, for both shocks."""
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4))
    for ax, (q, shock) in zip(axes, (("q1_persistent", "eps_P"), ("q2_transitory", "eps_T"))):
        d = csv(f"{q}_paths")
        comps = {k: d[f"Pi_pricing_{k}_learning"] - d[f"Pi_pricing_{k}_full"] for k in PRICING}
        stacked(ax, comps, d["Pi_learning"] - d["Pi_full"], PRICING)
        style(ax, f"Learning effect on inflation, {SHOCK_TITLES[shock]}", "annualized pp")
    axes[0].legend(fontsize=7.5, frameon=False, loc="lower right")
    fig.tight_layout()
    save(fig, "learning-effect")


def first_impression():
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.0))
    for j, (q, shock) in enumerate((("q1_persistent", "eps_P"), ("q2_transitory", "eps_T"))):
        d = csv(f"{q}_paths")
        t = np.arange(QUARTERS)
        for i, (v, unit) in enumerate((("Pi", "annualized pp"), ("Y", "% deviation"))):
            ax = axes[i, j]
            ax.plot(t, d[f"{v}_full"][:QUARTERS], color=REGIME["full"][1], linestyle="--",
                    linewidth=1.6, label="full information")
            ax.plot(t, d[f"{v}_learning"][:QUARTERS], color=REGIME["learning"][1],
                    linewidth=2.0, label="learning (total)")
            ax.plot(t, d[f"{v}_first_impression_learning"][:QUARTERS], color=REGIME["learning"][1],
                    linewidth=1.2, linestyle=":", label="learning: first impression (news at 0)")
            ax.plot(t, d[f"{v}_revisions_learning"][:QUARTERS], color="0.45", linewidth=1.2,
                    linestyle="-.", label="learning: revisions (news at t ≥ 1)")
            style(ax, f"{'Inflation' if v == 'Pi' else 'Output'}, {SHOCK_TITLES[shock]}", unit)
    axes[0, 0].legend(fontsize=7.5, frameon=False)
    fig.tight_layout()
    save(fig, "first-impression")


def counterfactuals():
    d = js("counterfactuals")
    names = ["baseline"] + list(d["counterfactuals"])
    labels = {"baseline": "baseline (Taylor rule)",
              **{k: v["label"] for k, v in d["counterfactuals"].items()}}
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.6), sharey=True)
    for ax, (v, s, unit) in zip(axes, (("Pi", "impact", "annualized pp"),
                                       ("Y", "cumulative", "% , sum over 20 quarters"))):
        vals = []
        for n in names:
            e = (d["baseline"]["eps_P"]["learning_effect"] if n == "baseline"
                 else d["counterfactuals"][n]["eps_P"]["learning_effect"])
            vals.append(e[v][s])
        y = np.arange(len(names))[::-1]
        ax.barh(y, vals, color=["black"] + ["#0072B2"] * (len(names) - 1), height=0.6)
        for yy, x in zip(y, vals):
            ax.text(x, yy, f" {signed(x)} ", va="center",
                    ha="left" if x >= 0 else "right", fontsize=7.5)
        ax.axvline(0, color="0.4", linewidth=0.6)
        ax.set_yticks(y, [labels[n] for n in names], fontsize=8)
        ax.set_title("Inflation on impact (annualized pp)" if v == "Pi"
                     else "Output, sum over 20 quarters (%)", fontsize=9.5)
        ax.tick_params(axis="x", labelsize=8)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        lo, hi = min(vals + [0]), max(vals + [0])
        pad = 0.25 * (hi - lo)
        ax.set_xlim(lo - pad, hi + pad)
    fig.suptitle("Learning effect (learning minus full information) after a persistent "
                 "cost-push shock, each counterfactual re-solved", fontsize=10)
    fig.tight_layout()
    save(fig, "counterfactuals")


def shapley():
    d = js("ladder")
    stats = [("Pi.impact", "inflation, impact (pp)"), ("Pi.cumulative", "price level, 8 q (%)"),
             ("Y.cumulative", "output, sum 20 q (%)")]
    fig, axes = plt.subplots(2, 3, figsize=(11, 4.8))
    players = list(d["players"])
    for i, shock in enumerate(("eps_P", "eps_T")):
        for j, (key, title) in enumerate(stats):
            ax = axes[i, j]
            sh = d["shocks"][shock]["shapley"][key]
            vals = [sh["phi"][p] for p in players]
            y = np.arange(len(players))[::-1]
            ax.barh(y, vals, color=[COLORS[p] for p in players], height=0.6)
            for yy, x in zip(y, vals):
                ax.text(x, yy, f" {signed(x)} ", va="center", ha="left" if x >= 0 else "right",
                        fontsize=7.5)
            ax.axvline(0, color="0.4", linewidth=0.6)
            ax.set_yticks(y, [NAMES[p] for p in players], fontsize=8)
            ax.set_title(f"{SHOCK_TITLES[shock].split(' cost')[0]}: {title}\n"
                         f"parent {sh['empty']:+.3f} → model {sh['full']:+.3f}", fontsize=8.5)
            ax.tick_params(axis="x", labelsize=7.5)
            lo, hi = min(vals + [0]), max(vals + [0])
            pad = 0.35 * (hi - lo) + 1e-9
            ax.set_xlim(lo - pad, hi + pad)
            for sp in ("top", "right"):
                ax.spines[sp].set_visible(False)
    fig.tight_layout()
    save(fig, "shapley")


def robustness():
    d = js("robustness")
    pts = d["points"]
    fig, axes = plt.subplots(2, 4, figsize=(11, 4.6), sharey=True)
    for ax, (name, rows) in zip(axes.ravel(), pts.items()):
        x = [r["value"] for r in rows]
        ax.plot(x, [r["share_expected_marginal_cost"] for r in rows], color="#0072B2",
                marker="o", markersize=4, linewidth=1.6, label="share through expected marginal cost")
        ax.plot(x, [r["wage_offset"] for r in rows], color="#D55E00", marker="s", markersize=4,
                linewidth=1.6, linestyle="--", label="wage offset of expected cost-push gap")
        ax.axhline(1.0, color="0.6", linewidth=0.6)
        ax.axhline(0.5, color="0.8", linewidth=0.6, linestyle=":")
        ax.set_title(name.replace("_", r"\_") if False else name, fontsize=9)
        ax.tick_params(labelsize=7.5)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[0, 0].legend(fontsize=7, frameon=False, loc="upper right")
    fig.suptitle("Persistent shock, impact: learning effect on inflation through firms' expected "
                 "marginal cost (F3) and the wage offset (F4), one parameter at a time",
                 fontsize=9.5)
    fig.tight_layout()
    save(fig, "robustness")


def main():
    channels("q1_persistent", "eps_P")
    channels("q2_transitory", "eps_T")
    learning_effect()
    first_impression()
    counterfactuals()
    shapley()
    if (RES / "robustness.json").exists():
        robustness()


if __name__ == "__main__":
    main()
