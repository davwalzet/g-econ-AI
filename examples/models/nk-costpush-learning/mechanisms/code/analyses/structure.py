"""The behavioral DAG's renderings, causal structure and feedback loops (vendored dag.py),
each loop named in economic terms and attributed to the modification that adds it."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from common import CODE, FIGURES, MECH, require, write_json

DAG = MECH / "dag"

# Economic names of the loops, by the blocks they pass through, in order.
LOOP_NAMES = {
    ("wage_index",): "real-wage persistence: last quarter's real wage carries over",
    ("pricing", "phillips"): "price indexation to last quarter's inflation",
    ("household", "goods_market"): "habit: output raises next quarter's habit stock and so "
                                   "consumption",
    ("union", "wage_index"): "unions' wage setting responds to the real wage itself",
    ("policy", "fisher", "household", "goods_market"): "policy's response to output, through "
                                                       "the real rate",
    ("wage_index", "marginal_cost", "pricing", "phillips"):
        "price-wage loop: inflation erodes the real wage under sticky nominal wages, which "
        "lowers marginal cost and inflation",
    ("union", "wage_index", "marginal_cost", "pricing", "phillips"):
        "wage indexation to last quarter's inflation",
    ("fisher", "household", "union", "wage_index", "marginal_cost", "pricing", "phillips"):
        "expected inflation lowers the real rate, raises consumption, the MRS, wages, "
        "marginal cost and inflation",
    ("policy", "fisher", "household", "union", "wage_index", "marginal_cost", "pricing",
     "phillips"):
        "policy's response to inflation, through consumption, the MRS, wages and marginal "
        "cost",
    ("union", "wage_index", "marginal_cost", "pricing", "phillips", "fisher", "household",
     "goods_market"):
        "habit in the MRS raises wages and inflation; expected inflation in the real rate "
        "moves demand",
    ("labor_demand", "union", "wage_index", "marginal_cost", "pricing", "phillips", "fisher",
     "household", "goods_market"):
        "Phillips curve (hours, MRS, wages, inflation), then expected inflation in the real "
        "rate",
    ("union", "wage_index", "marginal_cost", "pricing", "phillips", "policy", "fisher",
     "household", "goods_market"):
        "habit in the MRS raises wages and inflation; policy's response to inflation moves "
        "demand",
    ("labor_demand", "union", "wage_index", "marginal_cost", "pricing", "phillips", "policy",
     "fisher", "household", "goods_market"):
        "Phillips curve (hours, MRS, wages, inflation), then policy's response to inflation",
}


def run_dag(spec, *args):
    cmd = [sys.executable, str(CODE / "dag.py"), str(spec), *map(str, args)]
    out = subprocess.run(cmd, capture_output=True, text=True)
    require(out.returncode == 0, f"dag.py failed on {spec.name}:\n{out.stdout}\n{out.stderr}")
    return out.stdout


def attribution(loop):
    """Which modification adds a loop (the rest are the parent's), and whether it is active
    at the defaults."""
    text = loop["text"]
    if "Pi(-1)" in text:
        return "indexation", False          # iota_p = iota_w = 0 at the defaults
    if "Y(-1)" in text:
        return "habits", True
    return "parent", True


def main():
    spec = DAG / "behavioral.json"
    report = DAG / "behavioral-report.json"     # the same DAG with short notes, for figures
    run_dag(spec, "--text", DAG / "behavioral.txt", "--mermaid", DAG / "behavioral.mmd",
            "--structure", DAG / "structure.txt", "--loops", DAG / "loops.txt")
    run_dag(report, "--tikz", FIGURES / "dag-behavioral.tex",
            "--plot", FIGURES / "dag-behavioral.pdf")
    run_dag(report, "--plot", FIGURES / "dag-behavioral.png")
    with open(spec) as f1, open(report) as f2:
        a_, b_ = json.load(f1), json.load(f2)
    require([(b["name"], b["inputs"], b["outputs"]) for b in a_["blocks"]]
            == [(b["name"], b["inputs"], b["outputs"]) for b in b_["blocks"]]
            and a_["equilibrium"] == b_["equilibrium"],
            "dag/behavioral-report.json differs from dag/behavioral.json beyond the notes")
    with tempfile.TemporaryDirectory() as tmp:
        s, lp = Path(tmp) / "s.json", Path(tmp) / "l.json"
        run_dag(spec, "--structure", s, "--loops", lp)
        st, loops = json.loads(s.read_text()), json.loads(lp.read_text())
    named = []
    for l in loops["loops"]:
        by, active = attribution(l)
        named.append({"loop": l["text"], "conditions": l["conditions"],
                      "name": LOOP_NAMES.get(tuple(l["blocks"]), "unnamed"),
                      "added_by": by, "active_at_defaults": active})
    out = {
        "causal_blocks": [{"id": b["id"], "simultaneous": b["simultaneous"],
                           "variables": b["variables"]} for b in st["blocks"]],
        "n_loops": len(named), "loops": named,
        "added_by_habits": [l["name"] for l in named if l["added_by"] == "habits"],
        "inactive_at_defaults": [l["name"] for l in named if not l["active_at_defaults"]],
        "learning": "adds no block and no loop: beliefs live outside the DAG, in the "
                    "exogenous path agents expect (behavioral_model.impulse); the DAG is the "
                    "same under learning and full information",
        "smoothing": "adds no loop: R(-1) is a state inside the policy block",
    }
    write_json("structure", out)
    require(all(l["name"] != "unnamed" for l in named), "a feedback loop has no economic name")
    return [("structure: feedback loops", out["n_loops"]),
            ("structure: loops added by habits", len(out["added_by_habits"])),
            ("structure: loops inactive at the defaults (indexation)",
             len(out["inactive_at_defaults"]))]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value}")
