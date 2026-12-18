"""Every number of the reports: solution/results/ (accuracy.json, results.json, CSVs).

Run from anywhere:  python models/nk-costpush-learning/solution/code/scripts/run_benchmarks.py
"""

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

import nk_costpush_learning as m
from nk_costpush_learning import accuracy

SOLUTION = Path(__file__).resolve().parents[2]
RESULTS = SOLUTION / "results"
SHOCKS = ["eps_P", "eps_T", "eps_b", "eps_m"]


def timing(n: int = 200) -> dict:
    m.solve()                                   # compile once
    t0 = time.perf_counter()
    for _ in range(n):
        m.solve()
    return {"solve_seconds_mean": (time.perf_counter() - t0) / n, "solves": n}


def random_draw_accuracy(n: int = 50) -> dict:
    """Accuracy at random draws from DRAW_RANGES (outside the validated defaults)."""
    worst = {"qz_vs_sequence_space": 0.0, "jacobian_rel_error": 0.0,
             "augmentation": 0.0, "forecast_error_corr": 0.0}
    failed = []
    for d in accuracy.random_params(n, seed=7):
        try:
            worst["qz_vs_sequence_space"] = max(worst["qz_vs_sequence_space"],
                                                accuracy.qz_vs_sequence_space(d)["max_abs_diff"])
            worst["jacobian_rel_error"] = max(worst["jacobian_rel_error"],
                                              accuracy.jacobian_check(d)["max_rel_error"])
            worst["augmentation"] = max(worst["augmentation"],
                                        accuracy.augmentation_check(d)["max_abs_diff"])
            if not d["full_info"]:
                worst["forecast_error_corr"] = max(
                    worst["forecast_error_corr"],
                    accuracy.rational_forecast_errors(d)["max_abs_corr_with_lagged_info"])
        except m.SolverError as e:
            failed.append({"error": type(e).__name__, "phi_pi": d["phi_pi"]})
    return {"draws": n, "failed": failed, "worst": worst}


def irf_summary(sol, shock, H=80) -> dict:
    d = sol.irf(shock, H)
    return {"Pi_impact": d["Pi"][0], "Pi_peak": d["Pi"].max(), "Pi_cum8_pp": d["Pi"][:8].sum() / 4,
            "Y_impact": d["Y"][0], "Y_trough": d["Y"].min(), "Y_trough_quarter": int(d["Y"].idxmin()),
            "Y_cum20": d["Y"][:20].sum(), "R_peak": d["R"].max(), "r_impact": d["r"][0],
            "Epi4_impact": d["Epi4"][0], "uP_hat_impact": d["uP_hat"][0],
            "uP_impact": d["uP"][0], "u_impact": d["u"][0],
            "fe_pi_sum_after_impact": d["fe_pi"][1:].sum()}


def signal_to_noise(ratios=None) -> pd.DataFrame:
    """Kalman gain and impact responses relative to full information as sigma_P/sigma_T
    varies (sigma_T at its default). Illustration outside the validated defaults."""
    ratios = np.round(np.geomspace(0.05, 3.0, 25), 4) if ratios is None else ratios
    sT = m.default_params()["sigma_T"]
    rows = []
    for q in ratios:
        over = {"sigma_P": float(q * sT)}
        L, F = m.solve(over), m.solve(dict(over, full_info=1))
        rows.append({"sigma_P_over_sigma_T": q, "k": m.derived_params(over)["k"],
                     "PiP_learning": L.irf("eps_P", 1)["Pi"][0], "PiP_full": F.irf("eps_P", 1)["Pi"][0],
                     "PiT_learning": L.irf("eps_T", 1)["Pi"][0], "PiT_full": F.irf("eps_T", 1)["Pi"][0],
                     "std_Pi_learning": L.moments().loc["Pi", "std"],
                     "std_Pi_full": F.moments().loc["Pi", "std"],
                     "ac1_Pi_learning": L.moments().loc["Pi", "autocorr1"],
                     "ac1_Pi_full": F.moments().loc["Pi", "autocorr1"]})
    return pd.DataFrame(rows)


def main():
    RESULTS.mkdir(exist_ok=True)
    acc = accuracy.all_fast_checks()
    acc["determinacy"] = accuracy.determinacy_phi_pi()
    acc["timing"] = timing()
    acc["random_draws"] = random_draw_accuracy()
    (RESULTS / "accuracy.json").write_text(json.dumps(acc, indent=2, default=float))

    res = {"derived": m.derived_params(), "irf_summary": {}, "moments": {}}
    for fi, tag in ((0, "learning"), (1, "full")):
        sol = m.solve({"full_info": fi})
        res["irf_summary"][tag] = {s: irf_summary(sol, s) for s in SHOCKS}
        for s in SHOCKS:
            sol.irf(s, 40).to_csv(RESULTS / f"irf_{s}_{tag}.csv")
        mo = sol.moments()
        mo.to_csv(RESULTS / f"moments_{tag}.csv")
        sol.variance_decomposition().to_csv(RESULTS / f"variance_decomposition_{tag}.csv")
        res["moments"][tag] = mo.loc[["Y", "Pi", "R", "w", "Epi1", "fe_pi", "belief_error"]] \
            .replace({np.nan: None}).to_dict(orient="index")
    (RESULTS / "results.json").write_text(json.dumps(res, indent=2, default=float))
    signal_to_noise().to_csv(RESULTS / "signal_to_noise.csv", index=False)
    print(json.dumps({k: acc[k] for k in ("blanchard_kahn", "timing", "determinacy")}, indent=1))
    print("random draws:", acc["random_draws"]["worst"], "failed:", len(acc["random_draws"]["failed"]))


if __name__ == "__main__":
    main()
