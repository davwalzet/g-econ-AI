"""Figures of the human report: solution/report/figures/ (PDF, PNG and the plotted CSV).

Run run_benchmarks.py first (signal_to_noise.csv).
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

import nk_costpush_learning as m  # noqa: E402

SOLUTION = Path(__file__).resolve().parents[2]
FIG = SOLUTION / "report" / "figures"
RESULTS = SOLUTION / "results"
# Categorical slots 1-2 of the dataviz reference palette (validated, light surface).
LEARN, FULL = "#257de0", "#f47230"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": TEXT2, "axes.labelcolor": TEXT,
                     "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.titlesize": 9.5,
                     "axes.titleweight": "bold", "axes.titlecolor": TEXT,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})

PANELS = [("Pi", "Inflation", "ann. pp"), ("Y", "Output", "% dev."),
          ("R", "Nominal rate", "ann. pp"), ("Epi4", "Expected inflation, next 4 q", "ann. pp"),
          ("uP_hat", "Persistent component: belief", "ann. pp"),
          ("fe_pi", "Inflation forecast error", "ann. pp")]
TITLES = {"eps_P": "persistent cost-push shock (+1 s.d. of $\\varepsilon^P$)",
          "eps_T": "transitory cost-push shock (+1 s.d. of $\\varepsilon^T$)"}


def save(fig, name):
    for ext in ("pdf", "png"):
        fig.savefig(FIG / f"{name}.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)


def irf_figure(shock: str, H: int = 24):
    L = m.solve().irf(shock, H)
    F = m.solve({"full_info": 1}).irf(shock, H)
    fig, axes = plt.subplots(2, 3, figsize=(9.0, 5.0))
    for ax, (v, title, unit) in zip(axes.flat, PANELS):
        ax.axhline(0, color=TEXT2, lw=0.8)
        ax.grid(True, color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.plot(F.index, F[v], color=FULL, lw=2, label="full information")
        ax.plot(L.index, L[v], color=LEARN, lw=2, label="learning")
        if v == "uP_hat":
            ax.plot(L.index, L["uP"], color=TEXT, lw=1.2, ls=":",
                    label="true $u^P$ (= full-info belief)")
        ax.set_title(title, loc="left")
        ax.set_ylabel(unit)
        ax.set_xlim(0, H - 1)
        if v == "uP_hat":
            ax.legend(frameon=False, fontsize=7.5, loc="upper right")
    for ax in axes[1]:
        ax.set_xlabel("quarters")
    h, lab = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, lab, loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 1.02))
    fig.suptitle(f"Responses to a {TITLES[shock]}", y=1.07, fontsize=10.5, color=TEXT)
    fig.tight_layout()
    save(fig, f"irf-{shock}")
    pd.concat({"learning": L[[p[0] for p in PANELS] + ["uP"]],
               "full": F[[p[0] for p in PANELS]]}, axis=1).to_csv(FIG / f"irf-{shock}.csv")


def signal_to_noise_figure():
    d = pd.read_csv(RESULTS / "signal_to_noise.csv")
    q0 = m.default_params()["sigma_P"] / m.default_params()["sigma_T"]
    fig, axes = plt.subplots(1, 2, figsize=(8.0, 3.0))
    ax = axes[0]
    ax.plot(d["sigma_P_over_sigma_T"], d["k"], color=LEARN, lw=2)
    ax.set_title("Kalman gain on the persistent component, k", loc="left")
    ax.set_ylim(0, 1)
    ax = axes[1]
    ax.axhline(1, color=TEXT2, lw=0.8)
    # Both lines are learning relative to full information: one color, two dash styles.
    ax.plot(d["sigma_P_over_sigma_T"], d["PiP_learning"] / d["PiP_full"], color=LEARN, lw=2)
    ax.plot(d["sigma_P_over_sigma_T"], d["PiT_learning"] / d["PiT_full"], color=LEARN, lw=2,
            ls=(0, (5, 2)))
    ax.text(0.055, 0.60, "persistent shock (solid)", color=TEXT, fontsize=8, va="bottom")
    ax.text(0.055, 1.60, "transitory shock (dashed)", color=TEXT, fontsize=8, va="bottom")
    ax.set_title("Impact inflation, learning / full information", loc="left")
    for ax in axes:
        ax.set_xscale("log")
        ax.grid(True, color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.axvline(q0, color=TEXT2, lw=0.8, ls="--")
        ax.set_xlabel("signal-to-noise ratio $\\sigma_P/\\sigma_T$ (log scale; dashed: default)")
    fig.tight_layout()
    save(fig, "signal-to-noise")
    d.to_csv(FIG / "signal-to-noise.csv", index=False)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    for s in ("eps_P", "eps_T"):
        irf_figure(s)
    signal_to_noise_figure()
    print("wrote", sorted(p.name for p in FIG.iterdir()))


if __name__ == "__main__":
    main()
