"""Impulse-response figures for the solution report: solution/report/figures/irf-*.{pdf,png}."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import tank_habits as m  # noqa: E402

FIGURES = Path(__file__).resolve().parents[2] / "report" / "figures"
PANELS = [("Y", "Output"), ("CR", "Ricardian consumption"), ("CH", "Hand-to-mouth consumption"),
          ("N", "Hours"), ("W", "Real wage"), ("Pi", "Inflation"), ("R", "Nominal rate"),
          ("r", "Real rate")]
TITLES = {"eps_a": "Technology shock (1 s.d.)", "eps_m": "Monetary policy shock (1 s.d.)"}


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    sol = m.solve()
    units = m.metadata()["variables"]
    for shock, title in TITLES.items():
        irf = sol.irf(shock, 21)
        fig, axes = plt.subplots(2, 4, figsize=(11, 5), sharex=True)
        for ax, (var, name) in zip(axes.flat, PANELS):
            ax.plot(irf.index, irf[var], color="#0072B2", lw=1.8)
            ax.axhline(0, color="black", lw=0.6)
            ax.set_title(name, fontsize=10)
            ax.set_ylabel("%" if units[var]["units"].startswith("%") else "pp, annualized",
                          fontsize=8)
        for ax in axes[1]:
            ax.set_xlabel("quarters")
        fig.suptitle(title)
        fig.tight_layout()
        for ext in ("pdf", "png"):
            fig.savefig(FIGURES / f"irf-{shock}.{ext}", dpi=150)
        plt.close(fig)
        print(f"wrote {FIGURES / f'irf-{shock}.pdf'}")


if __name__ == "__main__":
    main()
