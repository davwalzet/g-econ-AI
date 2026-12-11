#!/usr/bin/env python3
"""Validate and render the computational DAG of a DSGE model.

usage:
  python3 dag.py SPEC.json                     validate and print a text summary
  python3 dag.py SPEC.json --text FILE.txt     also save the summary (for the technical report)
  python3 dag.py SPEC.json --mermaid FILE.mmd  Mermaid flowchart (for Markdown)
  python3 dag.py SPEC.json --tikz FILE.tex     TikZ picture to \\input in the LaTeX report
                                               (preamble: \\usepackage{tikz}
                                               \\usetikzlibrary{arrows.meta})
  python3 dag.py SPEC.json --dot FILE.dot      Graphviz source
  python3 dag.py SPEC.json --plot FILE.pdf     drawing with matplotlib (pdf or png)

Exits with status 1 and lists every problem if the DAG is invalid.

The spec (JSON; YAML too if PyYAML is installed) describes the model as blocks that
map inputs to outputs. Sources are exogenous inputs (shocks, exogenous paths) and
unknowns (what the solver guesses); targets are block outputs that must be zero in
equilibrium. There must be as many unknowns as targets.

{
  "title": "RBC: dynamics",
  "exogenous": ["Z"],
  "unknowns": ["K", "L"],
  "targets": ["euler", "goods_mkt"],
  "parameters": [],                       optional: inputs that are parameters (not drawn)
  "labels": {"K": "$K$"},                 optional: LaTeX labels for --tikz
  "blocks": [
    {"name": "firm", "inputs": ["K(-1)", "L", "Z"], "outputs": ["Y", "r", "w"],
     "note": "eqs. (5)-(7)"},
    {"name": "labor_supply", "inputs": ["w", "L"], "outputs": ["C"], "note": "eq. (2)"},
    {"name": "euler", "inputs": ["C", "C(+1)", "r(+1)"], "outputs": ["euler"],
     "note": "eq. (1)"},
    {"name": "goods_market", "inputs": ["Y", "C", "K", "K(-1)"],
     "outputs": ["goods_mkt"], "note": "eq. (8)"}
  ]
}

Inputs may carry a time shift, K(-1) or r(+1): blocks map whole sequences to whole
sequences, so dependencies ignore the shift, but labels show it. A block must not take
its own output as an input, not even shifted: compute an expression that needs C(+1)
in a block downstream of the one that computes C (as "euler" above), and let a block
that computes a variable recursively over time (K_t from K_{t-1} and I_t) list only
its other inputs.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_SHIFT = re.compile(r"^\s*([^()\s]+)\s*(?:\(\s*([+-]?\d+)\s*\))?\s*$")


def parse_var(s: str):
    m = _SHIFT.match(str(s))
    if not m:
        raise ValueError(f"cannot parse variable '{s}' (expected e.g. K, K(-1), r(+1))")
    return m.group(1), (int(m.group(2)) if m.group(2) else 0)


def load_spec(path: Path) -> dict:
    text = path.read_text()
    if path.suffix.lower() in (".yaml", ".yml"):
        try:
            import yaml  # type: ignore
        except ImportError:
            sys.exit("PyYAML is not installed: write the spec as JSON instead.")
        return yaml.safe_load(text)
    return json.loads(text)


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate(spec: dict):
    errors, warnings = [], []
    for key in ("blocks", "unknowns", "targets"):
        if key not in spec:
            errors.append(f"missing key '{key}'")
    if errors:
        return errors, warnings, None
    exo = list(spec.get("exogenous", []))
    unk = list(spec["unknowns"])
    tgt = list(spec["targets"])
    params = set(spec.get("parameters", []))
    blocks = spec["blocks"]
    if not blocks:
        errors.append("no blocks")

    for v in set(exo) & set(unk):
        errors.append(f"'{v}' is listed both as exogenous and as unknown")
    sources = set(exo) | set(unk)

    names, producer = set(), {}
    for i, b in enumerate(blocks):
        name = b.get("name")
        if not name:
            errors.append(f"block #{i + 1} has no name")
            continue
        if name in names:
            errors.append(f"block name '{name}' is used twice")
        names.add(name)
        if not b.get("outputs"):
            errors.append(f"block '{name}' has no outputs")
        for o in b.get("outputs", []):
            base, shift = parse_var(o)
            if shift:
                errors.append(f"output '{o}' of block '{name}' has a time shift; outputs are whole sequences")
            if base in producer:
                errors.append(f"'{base}' is an output of both '{producer[base]}' and '{name}'")
            elif base in sources:
                kind = "unknown" if base in unk else "exogenous input"
                errors.append(f"'{base}' is an {kind} and also an output of block '{name}'")
            producer[base] = name

    for b in blocks:
        name = b.get("name", "?")
        outs = {parse_var(o)[0] for o in b.get("outputs", [])}
        for inp in b.get("inputs", []):
            base, _ = parse_var(inp)
            if base in outs:
                errors.append(
                    f"block '{name}' uses its own output '{base}' as an input ('{inp}'). "
                    f"Compute what needs '{inp}' in a downstream block; if '{name}' computes "
                    f"'{base}' recursively over time, list only its other inputs; or make "
                    f"'{base}' an unknown and add its equation as a target.")
            elif base not in sources and base not in producer and base not in params:
                errors.append(
                    f"input '{inp}' of block '{name}' is not an unknown, an exogenous input, "
                    "a parameter, or an output of any block")

    for t in tgt:
        if t not in producer:
            errors.append(f"target '{t}' is not an output of any block")
    if len(unk) != len(tgt):
        errors.append(f"{len(unk)} unknowns but {len(tgt)} targets: they must be equal")

    # block graph and topological order (Kahn)
    by_name = {b.get("name"): b for b in blocks if b.get("name")}
    preds = {n: set() for n in by_name}
    for n, b in by_name.items():
        for inp in b.get("inputs", []):
            base, _ = parse_var(inp)
            p = producer.get(base)
            if p and p != n:
                preds[n].add(p)
    indeg = {n: len(p) for n, p in preds.items()}
    succs = {n: set() for n in by_name}
    for n, ps in preds.items():
        for p in ps:
            succs[p].add(n)
    order, ready = [], [n for n in by_name if indeg[n] == 0]
    while ready:
        n = ready.pop(0)
        order.append(n)
        for s in sorted(succs[n], key=list(by_name).index):
            indeg[s] -= 1
            if indeg[s] == 0:
                ready.append(s)
    if len(order) < len(by_name):
        cyc = [n for n in by_name if n not in order]
        errors.append("cycle among blocks: " + ", ".join(cyc)
                      + " (break it by making one of the variables in the loop an unknown)")

    used = set()
    for b in blocks:
        used |= {parse_var(i)[0] for i in b.get("inputs", [])}
    for u in unk:
        if u not in used:
            warnings.append(f"unknown '{u}' is not used by any block")
    for e in exo:
        if e not in used:
            warnings.append(f"exogenous input '{e}' is not used by any block")
    terminal = [o for o in producer if o not in used and o not in tgt]

    graph = {"exo": exo, "unk": unk, "tgt": tgt, "producer": producer, "order": order,
             "preds": preds, "by_name": by_name, "terminal": terminal}
    return errors, warnings, graph


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------

def build_graph(spec: dict, g: dict):
    """Layered layout. Returns real nodes, edges (src, dst, label), coordinates (layer,
    y) for real and dummy nodes, and for each edge its chain of node ids: an edge that
    spans several layers runs through dummy waypoints, one per intermediate layer, so
    that it never passes through a node."""
    nodes, edges = [], []
    nid = {}

    def add(kind, key):
        nid[(kind, key)] = f"n{len(nodes)}"
        nodes.append({"id": nid[(kind, key)], "kind": kind, "key": key})

    for e in g["exo"]:
        add("exo", e)
    for u in g["unk"]:
        add("unk", u)
    for b in g["order"]:
        add("blk", b)
    for t in g["tgt"]:
        add("tgt", t)

    layer = {}
    for e in g["exo"]:
        layer[nid[("exo", e)]] = 0
    for u in g["unk"]:
        layer[nid[("unk", u)]] = 0
    for b in g["order"]:
        ps = g["preds"][b]
        layer[nid[("blk", b)]] = 1 + max([layer[nid[("blk", p)]] for p in ps], default=0)
    last = max([layer[nid[("blk", b)]] for b in g["order"]], default=0) + 1
    for t in g["tgt"]:
        layer[nid[("tgt", t)]] = last

    for b in g["order"]:
        forms = {}
        for inp in g["by_name"][b].get("inputs", []):
            base, shift = parse_var(inp)
            if base in g["exo"] or base in g["unk"]:
                src = nid[("exo" if base in g["exo"] else "unk", base)]
            elif base in g["producer"] and g["producer"][base] != b:
                src = nid[("blk", g["producer"][base])]
            else:
                continue
            forms.setdefault(src, []).append((base, str(inp).replace(" ", "")))
        for src, fs in forms.items():
            is_source = src in {nid.get(("exo", e)) for e in g["exo"]} | {nid.get(("unk", u)) for u in g["unk"]}
            if is_source and all(f == base for base, f in fs):
                label = ""
            else:
                label = ", ".join(dict.fromkeys(f for _, f in fs))
            edges.append((src, nid[("blk", b)], label))
    for t in g["tgt"]:
        edges.append((nid[("blk", g["producer"][t])], nid[("tgt", t)], ""))

    # route edges that span several layers through dummy waypoints
    chains, n_dummy = [], 0
    for s, d, _ in edges:
        chain = [s]
        for L in range(layer[s] + 1, layer[d]):
            dummy = f"d{n_dummy}"
            n_dummy += 1
            layer[dummy] = L
            chain.append(dummy)
        chain.append(d)
        chains.append(chain)

    # order nodes within layers (barycenter sweeps) to reduce crossings
    layers = {}
    for n in [n["id"] for n in nodes] + [f"d{i}" for i in range(n_dummy)]:
        layers.setdefault(layer[n], []).append(n)
    pred_of, succ_of = {}, {}
    for chain in chains:
        for a, b in zip(chain, chain[1:]):
            pred_of.setdefault(b, []).append(a)
            succ_of.setdefault(a, []).append(b)

    def pos(n):
        lay = layers[layer[n]]
        return lay.index(n) - (len(lay) - 1) / 2

    for _ in range(8):
        for L in sorted(layers)[1:]:
            layers[L].sort(key=lambda n: (sum(pos(p) for p in pred_of[n]) / len(pred_of[n])
                                          if pred_of.get(n) else pos(n)))
        for L in sorted(layers, reverse=True)[1:]:
            layers[L].sort(key=lambda n: (sum(pos(s) for s in succ_of[n]) / len(succ_of[n])
                                          if succ_of.get(n) else pos(n)))
    coords = {n: (layer[n], -pos(n)) for lay in layers.values() for n in lay}
    return nodes, edges, coords, chains


# ---------------------------------------------------------------------------
# Renderers
# ---------------------------------------------------------------------------

def text_summary(spec, g, warnings) -> str:
    lines = [f"DAG: {spec.get('title', '(untitled)')}",
             f"Exogenous inputs ({len(g['exo'])}): {', '.join(g['exo']) or '-'}",
             f"Unknowns ({len(g['unk'])}): {', '.join(g['unk'])}",
             f"Targets ({len(g['tgt'])}): {', '.join(g['tgt'])}",
             "Blocks in computation order:"]
    for i, b in enumerate(g["order"], 1):
        blk = g["by_name"][b]
        note = f"  [{blk['note']}]" if blk.get("note") else ""
        lines.append(f"  {i}. {b}{note}")
        lines.append(f"       in:  {', '.join(blk.get('inputs', [])) or '-'}")
        lines.append(f"       out: {', '.join(blk.get('outputs', []))}")
    if g["terminal"]:
        lines.append(f"Outputs used by no block and not targets: {', '.join(g['terminal'])}")
    lines.append(f"Valid: acyclic, every input resolved, {len(g['unk'])} unknowns = "
                 f"{len(g['tgt'])} targets.")
    lines += [f"Warning: {w}" for w in warnings]
    return "\n".join(lines) + "\n"


def mermaid(spec, nodes, edges) -> str:
    shapes = {"exo": ('(["', '"])'), "unk": ('[["', '"]]'), "blk": ('["', '"]'),
              "tgt": ('{{"', '"}}')}
    out = ["flowchart LR"]
    by_name = {b["name"]: b for b in spec["blocks"]}
    for n in nodes:
        text = n["key"]
        if n["kind"] == "blk" and by_name[n["key"]].get("note"):
            text += "<br/><small>" + by_name[n["key"]]["note"] + "</small>"
        if n["kind"] == "tgt":
            text += " = 0"
        a, b = shapes[n["kind"]]
        out.append(f"  {n['id']}{a}{text.replace(chr(34), '#quot;')}{b}:::{n['kind']}")
    for s, d, label in edges:
        out.append(f'  {s} -->|"{label}"| {d}' if label else f"  {s} --> {d}")
    out += ["  classDef exo fill:#fde7d3,stroke:#b5651d",
            "  classDef unk fill:#dfe9f7,stroke:#2b5c9e",
            "  classDef blk fill:#f4f4f4,stroke:#444",
            "  classDef tgt fill:#e1f3e1,stroke:#2e7d32"]
    return "\n".join(out) + "\n"


def _tex_escape(s: str) -> str:
    for a, b in (("\\", r"\textbackslash{}"), ("_", r"\_"), ("&", r"\&"), ("%", r"\%"),
                 ("#", r"\#"), ("{", r"\{"), ("}", r"\}")):
        s = s.replace(a, b)
    return s


def tikz(spec, nodes, edges, coords, chains, xsep=3.4, ysep=1.2) -> str:
    labels = spec.get("labels", {})

    def lab(v: str) -> str:
        v = v.strip()
        if v in labels:
            return labels[v]
        base, shift = parse_var(v)
        sh = f"({shift:+d})" if shift else ""
        if base in labels:
            b = labels[base]
            if len(b) > 1 and b.startswith("$") and b.endswith("$"):
                return f"${b[1:-1]}{sh}$"
            return b + (f"${sh}$" if sh else "")
        if re.fullmatch(r"[A-Za-z][0-9]*", base):
            return f"${base}{sh}$"
        return _tex_escape(base) + (f"${sh}$" if sh else "")

    by_name = {b["name"]: b for b in spec["blocks"]}
    title = spec.get("title", "")
    out = [f"% Generated by dag.py from the DAG spec '{title}'. Regenerate, do not edit.",
           "% Needs \\usepackage{tikz} and \\usetikzlibrary{arrows.meta}.",
           "\\begin{tikzpicture}[",
           "  exo/.style={draw, rounded corners=5pt, fill=orange!15, minimum height=6mm, font=\\small},",
           "  unk/.style={draw, fill=blue!10, minimum height=6mm, font=\\small},",
           "  blk/.style={draw, thick, fill=black!5, minimum height=8mm, align=center, font=\\small},",
           "  tgt/.style={draw, double, fill=green!12, minimum height=6mm, font=\\small},",
           "  lab/.style={font=\\scriptsize, fill=white, inner sep=1pt},",
           "  arr/.style={-{Latex[length=2mm]}, semithick}]"]
    for n in nodes:
        x, y = coords[n["id"]]
        if n["kind"] == "blk":
            text = _tex_escape(n["key"])
            note = by_name[n["key"]].get("note")
            if note:
                text += "\\\\{\\scriptsize " + _tex_escape(note) + "}"
        elif n["kind"] == "tgt":
            text = lab(n["key"]) + " $=0$"
        else:
            text = lab(n["key"])
        out.append(f"  \\node[{n['kind']}] ({n['id']}) at ({x * xsep:.2f},{y * ysep:.2f}) {{{text}}};")
    real = {n["id"] for n in nodes}
    for c, (x, y) in coords.items():
        if c not in real:
            out.append(f"  \\coordinate ({c}) at ({x * xsep:.2f},{y * ysep:.2f});")
    for (s, d, label), chain in zip(edges, chains):
        path = " -- ".join(f"({c})" for c in chain[:-1])
        node = ""
        if label:
            node = "node[lab] {" + ", ".join(lab(p) for p in label.split(", ")) + "} "
        style = "arr, rounded corners=6pt" if len(chain) > 2 else "arr"
        out.append(f"  \\draw[{style}] {path} -- {node}({chain[-1]});")
    out.append("\\end{tikzpicture}")
    return "\n".join(out) + "\n"


def dot(spec, nodes, edges) -> str:
    style = {"exo": 'shape=box, style="rounded,filled", fillcolor="#fde7d3"',
             "unk": 'shape=box, style=filled, fillcolor="#dfe9f7"',
             "blk": 'shape=box, style="filled,bold", fillcolor="#f4f4f4"',
             "tgt": 'shape=box, peripheries=2, style=filled, fillcolor="#e1f3e1"'}
    by_name = {b["name"]: b for b in spec["blocks"]}
    out = ["digraph DAG {", "  rankdir=LR;", '  node [fontname="Helvetica", fontsize=11];',
           '  edge [fontname="Helvetica", fontsize=9];']
    for n in nodes:
        text = n["key"]
        if n["kind"] == "blk" and by_name[n["key"]].get("note"):
            text += "\\n" + by_name[n["key"]]["note"]
        if n["kind"] == "tgt":
            text += " = 0"
        out.append(f'  {n["id"]} [label="{text}", {style[n["kind"]]}];')
    for s, d, label in edges:
        out.append(f'  {s} -> {d}' + (f' [label="{label}"];' if label else ";"))
    out.append("}")
    return "\n".join(out) + "\n"


def plot(spec, nodes, edges, coords, chains, path: Path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        sys.exit("matplotlib is not installed: use --tikz, --mermaid or --dot instead.")
    colors = {"exo": "#fde7d3", "unk": "#dfe9f7", "blk": "#f4f4f4", "tgt": "#e1f3e1"}
    by_name = {b["name"]: b for b in spec["blocks"]}
    nx = max(x for x, _ in coords.values()) + 1
    ny = max(sum(1 for c in coords.values() if c[0] == L) for L in range(int(nx)))
    fig, ax = plt.subplots(figsize=(2.8 * nx + 0.6, 0.75 * ny + 1.0))
    ax.set_xlim(-0.6, nx - 0.4)
    ax.set_ylim(-ny / 2 - 0.2, ny / 2 + 0.2)
    ax.axis("off")
    artists = {}
    for n in nodes:
        x, y = coords[n["id"]]
        text = n["key"]
        if n["kind"] == "blk" and by_name[n["key"]].get("note"):
            text += "\n" + by_name[n["key"]]["note"]
        if n["kind"] == "tgt":
            text += " = 0"
        box = "round,pad=0.35" if n["kind"] == "exo" else "square,pad=0.35"
        artists[n["id"]] = ax.text(
            x, y, text, ha="center", va="center", fontsize=9,
            bbox=dict(boxstyle=box, fc=colors[n["kind"]], ec="#333",
                      lw=1.4 if n["kind"] == "blk" else 0.9))
    line = dict(color="#333", lw=0.9)
    for (s, d, label), chain in zip(edges, chains):
        pts = [coords[c] for c in chain[1:-1]]
        if pts:   # source -> first waypoint, waypoints, last waypoint -> destination
            ax.annotate("", xy=pts[0], xycoords="data", xytext=(1, 0.5), textcoords=artists[s],
                        arrowprops=dict(arrowstyle="-", shrinkA=4, shrinkB=0, **line))
            if len(pts) > 1:
                ax.plot([p[0] for p in pts], [p[1] for p in pts], **line)
            ax.annotate("", xy=(0, 0.5), xycoords=artists[d], xytext=pts[-1], textcoords="data",
                        arrowprops=dict(arrowstyle="-|>", shrinkA=0, shrinkB=4, **line))
            start = pts[-1]
        else:
            ax.annotate("", xy=(0, 0.5), xycoords=artists[d], xytext=(1, 0.5),
                        textcoords=artists[s],
                        arrowprops=dict(arrowstyle="-|>", shrinkA=4, shrinkB=4, **line))
            start = coords[s]
        if label:
            (x0, y0), (x1, y1) = start, coords[d]
            ax.text(x0 + 0.5 * (x1 - x0), y0 + 0.5 * (y1 - y0), label, fontsize=7,
                    ha="center", va="center",
                    bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none"))
    ax.set_title(spec.get("title", ""), fontsize=10)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate and render a model's computational DAG.")
    ap.add_argument("spec", type=Path)
    ap.add_argument("--text", type=Path, help="save the text summary here")
    ap.add_argument("--mermaid", type=Path)
    ap.add_argument("--tikz", type=Path)
    ap.add_argument("--dot", type=Path)
    ap.add_argument("--plot", type=Path, help="pdf or png, needs matplotlib")
    args = ap.parse_args(argv)

    spec = load_spec(args.spec)
    try:
        errors, warnings, g = validate(spec)
    except ValueError as exc:
        errors, warnings, g = [str(exc)], [], None
    if errors:
        print(f"INVALID DAG: {args.spec}")
        for e in errors:
            print(f"  error: {e}")
        for w in warnings:
            print(f"  warning: {w}")
        return 1

    summary = text_summary(spec, g, warnings)
    print(summary, end="")
    nodes, edges, coords, chains = build_graph(spec, g)
    outputs = {"text": lambda: summary, "mermaid": lambda: mermaid(spec, nodes, edges),
               "tikz": lambda: tikz(spec, nodes, edges, coords, chains),
               "dot": lambda: dot(spec, nodes, edges)}
    for key, render in outputs.items():
        path = getattr(args, key)
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(render())
            print(f"wrote {path}")
    if args.plot:
        args.plot.parent.mkdir(parents=True, exist_ok=True)
        plot(spec, nodes, edges, coords, chains, args.plot)
        print(f"wrote {args.plot}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
