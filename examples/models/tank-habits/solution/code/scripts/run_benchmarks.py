"""Accuracy numbers and impulse responses for the reports: solution/results/."""

import json
from pathlib import Path

import numpy as np

import tank_habits as m
from tank_habits import accuracy

SOLUTION = Path(__file__).resolve().parents[2]
RESULTS = SOLUTION / "results"


def main():
    RESULTS.mkdir(exist_ok=True)
    sol = m.solve()
    out = {"defaults": accuracy.summary(sol), "solve_seconds": sol.info["solve_seconds"]}
    # accuracy over random draws from the validated ranges (all parameters jointly)
    rng = np.random.default_rng(0)
    meta = m.metadata()["parameters"]
    worst = {"steady_state_residual": 0.0, "jacobian_analytical_vs_fd": 0.0,
             "qz_vs_sequence_space": 0.0}
    solved, failed = 0, []
    for _ in range(50):
        over = {k: float(rng.uniform(*d["validated"])) for k, d in meta.items()
                if d["validated"] is not None}
        try:
            s = m.solve(over)
        except m.SolverError as e:
            failed.append({"lam": round(over["lam"], 3), "h": round(over["h"], 3),
                           "phi_pi": round(over["phi_pi"], 3), "error": type(e).__name__})
            continue
        solved += 1
        a = accuracy.summary(s)
        for key in worst:
            worst[key] = max(worst[key], a[key])
    out["random_draws"] = {"draws": 50, "solved": solved, "failed": len(failed),
                           "worst": worst, "failures": failed}
    (RESULTS / "accuracy.json").write_text(json.dumps(out, indent=2, default=float))
    for shock in ("eps_a", "eps_m"):
        sol.irf(shock, 40).to_csv(RESULTS / f"irf_{shock}.csv")
    sol.moments().to_csv(RESULTS / "moments.csv")
    print(json.dumps(out["defaults"], indent=2, default=float))
    print(f"random draws: {solved} solved, {len(failed)} failed "
          f"({sorted(set(f['error'] for f in failed))}); worst {worst}")


if __name__ == "__main__":
    main()
