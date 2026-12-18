"""Command line: python -m nk_costpush_learning {check, info, steady-state, irf, simulate}."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent          # solution/code
SOLUTION = CODE.parent
MODEL_TEX = SOLUTION.parent / "model.tex"
MANIFEST = SOLUTION / "manifest.json"


def _sets(items):
    out = {}
    for item in items or []:
        k, _, v = item.partition("=")
        out[k] = float(v)
    return out


def check() -> int:
    try:
        import numpy, scipy, sympy, pandas  # noqa: F401
    except ImportError as e:
        print(f"FAIL: missing dependency ({e})")
        return 1
    if MANIFEST.exists() and MODEL_TEX.exists():
        recorded = json.loads(MANIFEST.read_text()).get("model_tex_sha256")
        current = hashlib.sha256(MODEL_TEX.read_bytes()).hexdigest()
        if recorded and recorded != current:
            print("STALE: model.tex changed since the solution was built; use dev-solve-dsge")
            return 1
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                        str(CODE / "tests")], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-3000:], r.stderr[-2000:])
        print("FAIL: tests failed")
        return 1
    print(r.stdout.strip().splitlines()[-1])
    print("PASS")
    return 0


def main(argv=None) -> int:
    import nk_costpush_learning as m
    ap = argparse.ArgumentParser(prog="python -m nk_costpush_learning")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("info")
    s = sub.add_parser("steady-state")
    s.add_argument("--set", nargs="*", default=[])
    s.add_argument("--json", action="store_true")
    for name in ("irf", "simulate"):
        q = sub.add_parser(name)
        q.add_argument("--method", default=None)
        q.add_argument("--set", nargs="*", default=[])
        q.add_argument("--out", required=True)
        if name == "irf":
            q.add_argument("--shock", required=True)
            q.add_argument("--horizon", type=int, default=40)
            q.add_argument("--size", type=float, default=1.0)
        else:
            q.add_argument("--periods", type=int, required=True)
            q.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    if a.cmd == "check":
        return check()
    if a.cmd == "info":
        print(json.dumps({"methods": m.available_methods(), **m.metadata()}, indent=2,
                         default=str))
        return 0
    if a.cmd == "steady-state":
        ss = m.steady_state(_sets(a.set))
        print(json.dumps(ss, indent=2) if a.json else
              "\n".join(f"{k:7s} {v:.10g}" for k, v in ss.items()))
        return 0
    sol = m.solve(_sets(a.set), a.method)
    print(f"information: {sol.info['information']}; Kalman gain k = {sol.info['kalman_gain']:.4f}")
    df = (sol.irf(a.shock, a.horizon, a.size) if a.cmd == "irf"
          else sol.simulate(a.periods, seed=a.seed))
    df.to_csv(a.out)
    print(f"wrote {a.out}")
    for w in sol.info["warnings"]:
        print("WARNING:", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
