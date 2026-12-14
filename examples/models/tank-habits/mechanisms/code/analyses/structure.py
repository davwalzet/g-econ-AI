"""The behavioral DAG's renderings, causal structure and feedback loops (vendored dag.py),
for TANK-H and for the parent, and the loops the modifications add, named."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from common import CODE, FIGURES, MECH, require, write_json

DAG = MECH / "dag"

# Economic names of the loops, by the blocks they pass through (first block after the
# unknown, as a tuple). Loops through pricing's Y input carry nothing to first order.
LOOP_NAMES = {
    ("ricardian", "aggregation", "goods_market"):
        "habit: output (aggregate consumption) raises next period's habit stock and so "
        "Ricardian consumption",
    ("labor_demand", "hand_to_mouth", "aggregation", "goods_market"):
        "hand-to-mouth income through hours (Keynesian cross)",
    ("union", "hand_to_mouth", "aggregation", "goods_market"):
        "hand-to-mouth income through the wage: consumption in the union's MRS",
    ("labor_demand", "union", "hand_to_mouth", "aggregation", "goods_market"):
        "hand-to-mouth income through the wage: hours in the union's MRS",
    ("policy", "fisher", "ricardian", "aggregation", "goods_market"):
        "policy's response to output, through the real rate",
    ("policy", "fisher", "household", "goods_market"):
        "policy's response to output, through the real rate",
}


def _name(loop):
    blocks = tuple(loop["blocks"])
    if "pricing" in blocks and blocks[0] == "pricing":
        return "through pricing's Y(+1)/Y weight: zero to first order"
    if "phillips" in blocks:
        tail = "the policy rule's response to inflation" if "policy" in blocks else \
               "expected inflation in the real rate (Fisher)"
        via = "hours and the wage" if blocks[0] == "labor_demand" else "the wage"
        return f"Phillips curve (output -> {via} -> marginal cost -> inflation), then {tail}"
    return LOOP_NAMES.get(blocks, "unnamed")


def run_dag(spec, *args):
    cmd = [sys.executable, str(CODE / "dag.py"), str(spec), *map(str, args)]
    out = subprocess.run(cmd, capture_output=True, text=True)
    require(out.returncode == 0, f"dag.py failed on {spec.name}:\n{out.stdout}\n{out.stderr}")
    return out.stdout


def analyze(spec):
    with tempfile.TemporaryDirectory() as tmp:
        s, lp = Path(tmp) / "s.json", Path(tmp) / "l.json"
        run_dag(spec, "--structure", s, "--loops", lp)
        return json.loads(s.read_text()), json.loads(lp.read_text())


def main():
    spec, parent = DAG / "behavioral.json", DAG / "behavioral-parent.json"
    run_dag(spec, "--text", DAG / "behavioral.txt", "--mermaid", DAG / "behavioral.mmd",
            "--structure", DAG / "structure.txt", "--loops", DAG / "loops.txt",
            "--tikz", FIGURES / "dag-behavioral.tex", "--plot", FIGURES / "dag-behavioral.pdf")
    run_dag(spec, "--plot", FIGURES / "dag-behavioral.png")
    run_dag(parent, "--structure", DAG / "structure-parent.txt", "--loops", DAG / "loops-parent.txt")
    st, lp = analyze(spec)
    st_p, lp_p = analyze(parent)
    renamed = {"labor_supply": "union", "household": "ricardian"}
    parent_keys = {tuple(renamed.get(b, b) for b in l["blocks"]) for l in lp_p["loops"]}
    loops = []
    for l in lp["loops"]:
        key = tuple(b for b in l["blocks"] if b not in ("aggregation",))
        in_parent = any(tuple(b for b in k if b != "aggregation") == key for k in parent_keys)
        loops.append({"loop": l["text"], "conditions": l["conditions"], "name": _name(l),
                      "in_parent": in_parent})
    out = {
        "causal_blocks": [{"id": b["id"], "simultaneous": b["simultaneous"],
                           "variables": b["variables"]} for b in st["blocks"]],
        "causal_blocks_parent": [{"id": b["id"], "simultaneous": b["simultaneous"],
                                  "variables": b["variables"]} for b in st_p["blocks"]],
        "n_loops": len(lp["loops"]), "n_loops_parent": len(lp_p["loops"]),
        "loops": loops,
        "added_by_modifications": [l["name"] for l in loops if not l["in_parent"]],
    }
    write_json("structure", out)
    require(all(l["name"] != "unnamed" for l in loops), "a feedback loop has no economic name")
    return [("structure: feedback loops (TANK-H / parent)", f"{out['n_loops']} / {out['n_loops_parent']}"),
            ("structure: loops added by the modifications", len(out["added_by_modifications"]))]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value}")
