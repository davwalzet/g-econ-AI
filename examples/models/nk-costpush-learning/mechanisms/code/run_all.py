"""Regenerate every number, table and figure of the mechanism analysis of NK-CPL.

    python models/nk-costpush-learning/mechanisms/code/run_all.py      # everything (a few minutes)
    python models/nk-costpush-learning/mechanisms/code/run_all.py --skip-robustness

Runs the analyses in order, then make_figures.py and make_tables.py. Prints one line per
check with its number; exits non-zero if any check fails."""

from __future__ import annotations

import argparse
import importlib
import sys
import time
from pathlib import Path

CODE = Path(__file__).resolve().parent
sys.path.insert(0, str(CODE))
sys.path.insert(0, str(CODE / "analyses"))

ANALYSES = ["consistency", "structure", "building_blocks", "q1_persistent", "q2_transitory",
            "propagation", "counterfactuals", "ladder", "robustness"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--skip-robustness", action="store_true",
                    help="keep results/robustness.json from the last full run")
    args = ap.parse_args(argv)
    from common import CheckFailed

    failed = []
    for name in ANALYSES:
        if name == "robustness" and args.skip_robustness:
            print(f"[skip] {name}")
            continue
        t0 = time.time()
        try:
            for label, value in importlib.import_module(name).main():
                shown = f"{value:.2e}" if isinstance(value, float) else value
                print(f"[ok]   {label}: {shown}")
        except CheckFailed as exc:
            failed.append(name)
            print(f"[FAIL] {name}: {exc}")
        print(f"       ({name}: {time.time() - t0:.1f} s)")
    import make_figures
    import make_tables

    make_figures.main()
    print(f"[ok]   figures written to report/figures/")
    print(f"[ok]   {make_tables.main()} numbers in report/numbers.tex; tables in report/tables/")
    if failed:
        print(f"FAILED: {', '.join(failed)}")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
