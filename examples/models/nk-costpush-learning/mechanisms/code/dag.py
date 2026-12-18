#!/usr/bin/env python3
"""Validate, analyze and render the DAG of a DSGE model.

usage:
  python3 dag.py SPEC.json                     validate and print a text summary
  python3 dag.py SPEC.json --text FILE.txt     also save the summary (for the technical report)
  python3 dag.py SPEC.json --mermaid FILE.mmd  Mermaid flowchart (for Markdown)
  python3 dag.py SPEC.json --tikz FILE.tex     TikZ picture to \\input in the LaTeX report
                                               (preamble: \\usepackage{tikz}
                                               \\usetikzlibrary{arrows.meta})
  python3 dag.py SPEC.json --dot FILE.dot      Graphviz source
  python3 dag.py SPEC.json --plot FILE.pdf     drawing with matplotlib (pdf or png)
  python3 dag.py SPEC.json --structure [FILE]  causal ordering: which equations determine
                                               which variables, block by block (Simon 1953)
  python3 dag.py SPEC.json --loops [FILE]      feedback loops through the equilibrium
                                               conditions (needs "equilibrium" in the spec;
                                               at most --max-loops N, default 200)

--structure and --loops print a report and, given FILE, also save it (as JSON if FILE
ends in .json). Exits with status 1 and lists every problem if the DAG is invalid, and
with status 1 if --structure finds the system structurally singular.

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

A behavioral DAG (mechanisms-dsge) also pairs each target with the unknown it
determines: "equilibrium": {"goods": "Y", "nkpc": "pi"} says that goods-market clearing
determines output and the Phillips curve inflation. Write such a target in a block of
its own as F - u (goods = demand - Y), so that u enters it only as the normalization;
--loops leaves out that edge unless the block also uses u shifted. Drawings label the
target "goods = 0 => Y".

--structure reads the DAG as equations in variables. Each block output that is not a
target is defined by an equation, each target is an equation, and the variables are
the unknowns and the block outputs; exogenous inputs and parameters are given.
Variables are whole time paths, so time shifts play no role. Incidence is block-level
(an output depends on every input of its block): splitting a block into smaller ones
can only refine the ordering. The report lists causal blocks in an order in which they
can be solved: a recursive block determines one variable given the earlier blocks, a
simultaneous block several variables jointly.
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

    for key, vals in (("exogenous", exo), ("unknowns", unk), ("targets", tgt)):
        twice = sorted({str(v) for v in vals if vals.count(v) > 1})
        if twice:
            errors.append(f"'{key}' lists {', '.join(twice)} more than once")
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

    pairing = spec.get("equilibrium")
    if pairing is not None:
        if not isinstance(pairing, dict) or not all(isinstance(u, str) for u in pairing.values()):
            errors.append("'equilibrium' must map each target to the name of the unknown it determines")
            pairing = None
        else:
            for t, u in pairing.items():
                if t not in tgt:
                    errors.append(f"equilibrium: '{t}' is not a target")
                if u not in unk:
                    errors.append(f"equilibrium: '{u}', paired with '{t}', is not an unknown")
            missing = [t for t in tgt if t not in pairing]
            if missing:
                errors.append("equilibrium: no unknown is paired with target(s) " + ", ".join(missing))
            vals = list(pairing.values())
            twice = sorted({u for u in vals if vals.count(u) > 1})
            if twice:
                errors.append("equilibrium: paired with more than one target: " + ", ".join(twice))
            for t, u in pairing.items():
                blk = by_name.get(producer.get(t))
                if blk is None or u not in unk:
                    continue
                if not any(parse_var(i) == (u, 0) for i in blk.get("inputs", [])):
                    warnings.append(
                        f"target '{t}' is paired with '{u}', but its block '{blk['name']}' does "
                        f"not take '{u}' as an input, so it cannot be read as F - {u} = 0; "
                        "feedback-round decompositions need that form")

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
             "preds": preds, "by_name": by_name, "terminal": terminal,
             "pairing": dict(pairing or {})}
    return errors, warnings, graph


# ---------------------------------------------------------------------------
# Causal structure (Simon 1953) and feedback loops
# ---------------------------------------------------------------------------

def _equations(g: dict):
    """The DAG as equations in variables (see the module docstring). Returns the
    equations ('def', output) and ('target', target) in computation order, the
    variables, each equation's incidence, its exogenous inputs and its block."""
    tgt = set(g["tgt"])
    variables = list(g["unk"])
    for b in g["order"]:
        for o in g["by_name"][b]["outputs"]:
            base = parse_var(o)[0]
            if base not in tgt:
                variables.append(base)
    is_var = set(variables)
    eqs, inc, exo_of, block_of = [], {}, {}, {}
    for b in g["order"]:
        blk = g["by_name"][b]
        ins = [parse_var(i)[0] for i in blk.get("inputs", [])]
        endo = list(dict.fromkeys(i for i in ins if i in is_var))
        exo = list(dict.fromkeys(i for i in ins if i in g["exo"]))
        for o in blk["outputs"]:
            base = parse_var(o)[0]
            e = ("target", base) if base in tgt else ("def", base)
            eqs.append(e)
            inc[e] = endo if e[0] == "target" else [base] + endo
            exo_of[e], block_of[e] = exo, b
    return eqs, variables, inc, exo_of, block_of


def _matching(eqs, inc):
    """Maximum matching of equations to variables, by augmenting paths (BFS)."""
    m_eq, m_var = {}, {}
    for e0 in eqs:
        parent, seen, queue, free = {}, set(), [e0], None
        while queue and free is None:
            e = queue.pop(0)
            for v in inc[e]:
                if v in seen:
                    continue
                seen.add(v)
                parent[v] = e
                if v not in m_var:
                    free = v
                    break
                queue.append(m_var[v])
        v = free
        while v is not None:
            e = parent[v]
            nxt = m_eq.get(e)
            m_eq[e], m_var[v] = v, e
            v = None if e == e0 else nxt
    return m_eq, m_var


def _tarjan(nodes, succ):
    """Strongly connected components (iterative Tarjan)."""
    index, low, on, stack, comps, n = {}, {}, set(), [], [], 0
    for root in nodes:
        if root in index:
            continue
        index[root] = low[root] = n
        n += 1
        stack.append(root)
        on.add(root)
        work = [(root, iter(succ[root]))]
        while work:
            v, it = work[-1]
            for w in it:
                if w not in index:
                    index[w] = low[w] = n
                    n += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(succ[w])))
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            else:
                work.pop()
                if work:
                    u = work[-1][0]
                    low[u] = min(low[u], low[v])
                if low[v] == index[v]:
                    comp = []
                    while True:
                        w = stack.pop()
                        on.discard(w)
                        comp.append(w)
                        if w == v:
                            break
                    comps.append(comp)
    return comps


def _n(k: int, word: str) -> str:
    return f"{k} {word}" + ("" if k == 1 else "s")


def _eq_label(e: dict) -> str:
    return f"{e['name']} = 0 ({e['block']})" if e["kind"] == "target" else f"{e['name']} ({e['block']})"


def structure(spec: dict, g: dict) -> dict:
    """Causal ordering (Simon 1953): the Dulmage-Mendelsohn decomposition of the
    equation-variable incidence into blocks that can be solved one after another.
    The blocks do not depend on which perfect matching is used to find them."""
    eqs, variables, inc, exo_of, block_of = _equations(g)
    m_eq, m_var = _matching(eqs, inc)
    as_dict = lambda e: {"kind": e[0], "name": e[1], "block": block_of[e]}
    eq_pos = {e: i for i, e in enumerate(eqs)}
    pos = {v: i for i, v in enumerate(variables)}
    res = {"title": spec.get("title", ""), "n_equations": len(eqs), "n_targets": len(g["tgt"]),
           "n_variables": len(variables), "n_unknowns": len(g["unk"]),
           "nonsingular": len(m_eq) == len(eqs) == len(variables)}

    if not res["nonsingular"]:
        # coarse decomposition: alternating paths from unmatched equations (over-determined
        # part) and from unmatched variables (under-determined part)
        users = {}
        for e in eqs:
            for v in inc[e]:
                users.setdefault(v, []).append(e)
        over_e = {e for e in eqs if e not in m_eq}
        over_v, todo = set(), list(over_e)
        while todo:
            for v in inc[todo.pop()]:
                if v not in over_v:
                    over_v.add(v)
                    if m_var.get(v) is not None and m_var[v] not in over_e:
                        over_e.add(m_var[v])
                        todo.append(m_var[v])
        under_v = {v for v in variables if v not in m_var}
        under_e, todo = set(), list(under_v)
        while todo:
            for e in users.get(todo.pop(), []):
                if e not in under_e:
                    under_e.add(e)
                    if m_eq.get(e) is not None and m_eq[e] not in under_v:
                        under_v.add(m_eq[e])
                        todo.append(m_eq[e])
        res["overdetermined"] = {"equations": [as_dict(e) for e in sorted(over_e, key=eq_pos.get)],
                                 "variables": sorted(over_v, key=pos.get)}
        res["underdetermined"] = {"equations": [as_dict(e) for e in sorted(under_e, key=eq_pos.get)],
                                  "variables": sorted(under_v, key=pos.get)}
        return res

    # fine decomposition: w -> v when the equation matched to v involves w
    succ = {v: [] for v in variables}
    for v in variables:
        for w in inc[m_var[v]]:
            if w != v:
                succ[w].append(v)
    comps = _tarjan(variables, succ)
    comp_of = {v: i for i, c in enumerate(comps) for v in c}
    preds = [set() for _ in comps]
    for w in variables:
        for v in succ[w]:
            if comp_of[w] != comp_of[v]:
                preds[comp_of[v]].add(comp_of[w])
    first = [min(pos[v] for v in c) for c in comps]
    indeg = [len(p) for p in preds]
    succ_c = [set() for _ in comps]
    for i, ps in enumerate(preds):
        for p in ps:
            succ_c[p].add(i)
    order, ready = [], [i for i in range(len(comps)) if indeg[i] == 0]
    while ready:
        ready.sort(key=first.__getitem__)
        i = ready.pop(0)
        order.append(i)
        for j in succ_c[i]:
            indeg[j] -= 1
            if indeg[j] == 0:
                ready.append(j)
    cid = {c: f"C{k + 1}" for k, c in enumerate(order)}
    res["blocks"] = []
    for c in order:
        vs = sorted(comps[c], key=pos.get)
        es = sorted((m_var[v] for v in vs), key=eq_pos.get)
        res["blocks"].append({
            "id": cid[c], "simultaneous": len(vs) > 1, "variables": vs,
            "equations": [as_dict(e) for e in es],
            "exogenous": list(dict.fromkeys(x for e in es for x in exo_of[e])),
            "after": [cid[p] for p in sorted(preds[c], key=order.index)]})
    res["pairing"] = [{"target": t, "unknown": u,
                       "target_block": cid[comp_of[m_eq[("target", t)]]],
                       "unknown_block": cid[comp_of[u]]} for t, u in g["pairing"].items()]
    return res


def structure_text(res: dict) -> str:
    n_out = res["n_variables"] - res["n_unknowns"]
    L = ["Causal structure" + (f" of '{res['title']}'" if res["title"] else "") + " (Simon 1953)",
         f"  {_n(res['n_equations'], 'equation')} ({_n(n_out, 'block output')}, "
         f"{_n(res['n_targets'], 'equilibrium condition')}) in {_n(res['n_variables'], 'variable')} "
         f"({_n(res['n_unknowns'], 'unknown')}, {_n(n_out, 'block output')}).",
         "  Variables are whole time paths. Incidence is block-level: each output is taken to",
         "  depend on every input of its block, so smaller blocks can only refine the ordering.", ""]
    if not res["nonsingular"]:
        o, u = res["overdetermined"], res["underdetermined"]
        L.append("STRUCTURALLY SINGULAR: the equations cannot each be assigned a variable of their "
                 "own, so the system has no unique solution for any parameter values.")
        if o["equations"]:
            L.append(f"  Over-determined part: {_n(len(o['equations']), 'equation')} "
                     f"({'; '.join(map(_eq_label, o['equations']))}) in only "
                     f"{_n(len(o['variables']), 'variable')} ({', '.join(o['variables']) or '-'}).")
        if u["variables"]:
            L.append(f"  Under-determined part: {_n(len(u['variables']), 'variable')} "
                     f"({', '.join(u['variables'])}) in only {_n(len(u['equations']), 'equation')} "
                     f"({'; '.join(map(_eq_label, u['equations'])) or '-'}).")
        L.append("  Look for an unknown that no condition depends on, or conditions that can only "
                 "pin down the same variables.")
        return "\n".join(L) + "\n"
    for b in res["blocks"]:
        kind = f"simultaneous, {len(b['variables'])} equations" if b["simultaneous"] else "recursive"
        L.append(f"{b['id']}  {kind}")
        L.append(f"      determines  {', '.join(b['variables'])}")
        L.append(f"      equations   {'; '.join(map(_eq_label, b['equations']))}")
        if b["exogenous"]:
            L.append(f"      exogenous   {', '.join(b['exogenous'])}")
        if b["after"]:
            L.append(f"      after       {', '.join(b['after'])}")
    L.append("")
    blocks = res["blocks"]
    largest = max(blocks, key=lambda b: len(b["variables"]))
    if len(blocks) == 1:
        L.append("One simultaneous block: no variable can be determined before the others.")
    else:
        L.append(f"{len(blocks)} causal blocks, solvable in the order listed: none depends on a later one.")
        if largest["simultaneous"]:
            L.append(f"Largest simultaneous block: {largest['id']} ({len(largest['variables'])} of "
                     f"{res['n_variables']} variables).")
        else:
            L.append("Every block is recursive: the equations can be solved one at a time.")
    cross = [p for p in res.get("pairing", []) if p["target_block"] != p["unknown_block"]]
    if cross:
        L.append("Pairings that cross causal blocks (the condition determines variables of one "
                 "block, its paired unknown lies in another; loops through it are not feedback):")
        L += [f"  {p['target']} = 0 => {p['unknown']}: condition in {p['target_block']}, "
              f"{p['unknown']} in {p['unknown_block']}" for p in cross]
    elif res.get("pairing"):
        L.append("Each equilibrium condition lies in the causal block of the unknown it is paired with.")
    return "\n".join(L) + "\n"


def loops(spec: dict, g: dict, max_loops: int = 200, max_steps: int = 2_000_000):
    """Simple cycles through the equilibrium conditions. Nodes are the unknowns and the
    blocks; an edge runs from an unknown or a block to each block that uses it, and from
    the block computing a target to the unknown the target is paired with. Returns the
    loops, shortest first, and why the search stopped early ('' if it did not)."""
    pairing, unk, tgt = g["pairing"], g["unk"], set(g["tgt"])
    producer, by_name = g["producer"], g["by_name"]
    nodes = [("u", u) for u in unk] + [("b", b) for b in g["order"]]
    pos = {n: i for i, n in enumerate(nodes)}
    own = {}
    for t, u in pairing.items():
        own.setdefault(producer[t], set()).add(u)
    label = {}
    for b in g["order"]:
        forms = {}
        for inp in by_name[b].get("inputs", []):
            base, _ = parse_var(inp)
            if base in unk:
                src = ("u", base)
            elif base in producer and base not in tgt:
                src = ("b", producer[base])
            else:
                continue
            forms.setdefault(src, []).append(str(inp).replace(" ", ""))
        for src, fs in forms.items():
            fs = list(dict.fromkeys(fs))
            plain = src[0] == "u" and fs == [src[1]]
            if plain and src[1] in own.get(b, ()):
                continue        # u enters its own condition F - u = 0 only as the normalization
            label[(src, ("b", b))] = "-->" if plain else f"-[{', '.join(fs)}]->"
    for t, u in pairing.items():
        label[(("b", producer[t]), ("u", u))] = f"=[{t} = 0]=>"
    cond_of = {u: t for t, u in pairing.items()}
    succ = {}
    for a, b in label:
        succ.setdefault(a, []).append(b)
    for a in succ:
        succ[a].sort(key=pos.get)

    found, steps, stop = [], 0, ""
    for s in [("u", u) for u in unk]:        # every loop contains an unknown
        allowed = {n for n in nodes if pos[n] >= pos[s]}
        rev = {}
        for a in allowed:
            for b in succ.get(a, []):
                if b in allowed:
                    rev.setdefault(b, []).append(a)
        reach, todo = {s}, [s]               # nodes that can get back to s
        while todo:
            for p in rev.get(todo.pop(), []):
                if p not in reach:
                    reach.add(p)
                    todo.append(p)
        path, on_path = [s], {s}
        its = [iter([n for n in succ.get(s, []) if n in reach])]
        while its and not stop:
            steps += 1
            nxt = next(its[-1], None)
            if nxt is None:
                its.pop()
                on_path.discard(path.pop())
            elif nxt == s:
                found.append(list(path))
                if len(found) >= max_loops:
                    stop = f"stopped after {max_loops} loops; raise --max-loops to see more"
            elif nxt not in on_path:
                path.append(nxt)
                on_path.add(nxt)
                its.append(iter([n for n in succ.get(nxt, []) if n in reach]))
            if steps > max_steps and not stop:
                stop = f"stopped after {max_steps} search steps; the graph has very many loops"
        if stop:
            break

    out = []
    for cyc in found:
        text = cyc[0][1] + "".join(f" {label[(a, b)]} {b[1]}" for a, b in zip(cyc, cyc[1:] + cyc[:1]))
        us = [n[1] for n in cyc if n[0] == "u"]
        out.append({"text": text, "edges": len(cyc), "unknowns": us,
                    "conditions": [cond_of[u] for u in us],
                    "blocks": [n[1] for n in cyc if n[0] == "b"]})
    out.sort(key=lambda c: (c["edges"], c["text"]))
    return out, stop


def loops_text(spec: dict, found: list, stop: str) -> str:
    title = spec.get("title", "")
    L = ["Feedback loops" + (f" of '{title}'" if title else ""),
         "  Each loop runs from an unknown through the blocks that use it to an equilibrium",
         "  condition, which determines an unknown (=[t = 0]=>). An unknown entering its own",
         "  condition unshifted (the -u of F - u = 0) is how the condition determines it, not",
         "  a loop, so that edge is left out.", ""]
    if not found:
        L.append("No loops: no unknown feeds back on any unknown through the equilibrium conditions.")
    for k, c in enumerate(found, 1):
        n = len(c["conditions"])
        L.append(f"{k:3d}. [{n} condition{'s' if n > 1 else ''}] {c['text']}")
    if stop:
        L.append(f"Search {stop}.")
    return "\n".join(L) + "\n"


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

    def reorder(L, nbrs):
        # keys first: list.sort empties the list while it sorts, so pos() must not run then
        key = {n: (sum(pos(m) for m in nbrs[n]) / len(nbrs[n]) if nbrs.get(n) else pos(n))
               for n in layers[L]}
        layers[L].sort(key=key.get)

    for _ in range(8):
        for L in sorted(layers)[1:]:
            reorder(L, pred_of)
        for L in sorted(layers, reverse=True)[1:]:
            reorder(L, succ_of)
    coords = {n: (layer[n], -pos(n)) for lay in layers.values() for n in lay}
    return nodes, edges, coords, chains


# ---------------------------------------------------------------------------
# Renderers
# ---------------------------------------------------------------------------

def text_summary(spec, g, warnings) -> str:
    lines = [f"DAG: {spec.get('title', '(untitled)')}",
             f"Exogenous inputs ({len(g['exo'])}): {', '.join(g['exo']) or '-'}",
             f"Unknowns ({len(g['unk'])}): {', '.join(g['unk'])}",
             f"Targets ({len(g['tgt'])}): {', '.join(g['tgt'])}"]
    if g["pairing"]:
        lines.append("Equilibrium pairing (condition => unknown it determines): "
                     + ", ".join(f"{t} => {u}" for t, u in g["pairing"].items()))
    lines.append("Blocks in computation order:")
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
            text += _closes(spec, n["key"])
        a, b = shapes[n["kind"]]
        out.append(f"  {n['id']}{a}{text.replace(chr(34), '#quot;')}{b}:::{n['kind']}")
    for s, d, label in edges:
        out.append(f'  {s} -->|"{label}"| {d}' if label else f"  {s} --> {d}")
    out += ["  classDef exo fill:#fde7d3,stroke:#b5651d",
            "  classDef unk fill:#dfe9f7,stroke:#2b5c9e",
            "  classDef blk fill:#f4f4f4,stroke:#444",
            "  classDef tgt fill:#e1f3e1,stroke:#2e7d32"]
    return "\n".join(out) + "\n"


def _closes(spec, t: str) -> str:
    """Suffix of a target's label: ' = 0', plus the unknown it determines if paired."""
    u = (spec.get("equilibrium") or {}).get(t)
    return f" = 0 ⇒ {u}" if u else " = 0"


_TEX_SPECIAL = {"\\": r"\textbackslash{}", "_": r"\_", "&": r"\&", "%": r"\%", "#": r"\#",
                "{": r"\{", "}": r"\}", "^": r"\^{}", "~": r"\~{}", "$": r"\$"}


def _tex_escape(s: str) -> str:
    """Plain text (names, notes) for LaTeX text mode, in one pass, so that what one
    replacement inserts is never escaped again."""
    return "".join(_TEX_SPECIAL.get(c, c) for c in s)


_EM_SMALL, _EM_SCRIPT = 0.35, 0.28          # cm per em of \small and \scriptsize at 11pt
_NARROW = set(" .,:;()[]|'!-1ijl")


def _width_cm(tex: str, em: float) -> float:
    """Generous estimate of the printed width (cm) of one line of LaTeX in a font whose em
    is em cm: a command or an escaped character counts one em, and so does = (math adds
    space around it); braces, ^, _ and $ count nothing. It only spaces the columns, so
    it errs wide: that costs a little room, never an edge drawn inside a node."""
    s = re.sub(r"\\[A-Za-z]+\s*(\{\})?|\\.", "\0", tex)
    s = re.sub(r"[{}$^_]", "", s)
    return em * sum(0.9 if c in "\0=" else 0.34 if c in _NARROW else 0.56 for c in s)


def tikz(spec, nodes, edges, coords, chains, gap_min=1.2, gap_max=2.2, ysep=1.35,
         pad=0.25) -> str:
    """Each layer is a column as wide as its widest node. An edge leaves its source on
    the east side and enters its target on the west side along short horizontal stubs,
    and crosses each layer it skips horizontally at its own waypoint, so slanted
    segments run only in the gaps between columns: an edge never cuts through a node,
    however wide the nodes or steep the edge. Each gap is as wide as its steepest
    segment and widest label need, between gap_min and gap_max (cm)."""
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
           "  arr/.style={-{Latex[length=2mm]}, semithick, rounded corners=3pt}]"]
    text, width = {}, {}
    for n in nodes:
        if n["kind"] == "blk":
            name = _tex_escape(n["key"])
            note = by_name[n["key"]].get("note")
            text[n["id"]] = name + ("\\\\{\\scriptsize " + _tex_escape(note) + "}" if note else "")
            w = max(_width_cm(name, _EM_SMALL),
                    _width_cm(_tex_escape(note), _EM_SCRIPT) if note else 0.0)
        elif n["kind"] == "tgt":
            u = (spec.get("equilibrium") or {}).get(n["key"])
            text[n["id"]] = lab(n["key"]) + (" $=0\\Rightarrow$ " + lab(u) if u else " $=0$")
            w = _width_cm(text[n["id"]], _EM_SMALL) + 0.1             # double border
        else:
            text[n["id"]] = lab(n["key"])
            w = _width_cm(text[n["id"]], _EM_SMALL)
        width[n["id"]] = w + 0.3                                         # inner sep, border
    layer = {c: int(x) for c, (x, _) in coords.items()}
    n_layers = max(layer.values()) + 1
    colw = [max([w for i, w in width.items() if layer[i] == L], default=0.0)
            for L in range(n_layers)]

    def y(c):
        return coords[c][1] * ysep

    def edge_label(label):
        return ", ".join(lab(p) for p in label.split(", "))

    gap = [gap_min] * (n_layers - 1)             # gap L lies between layers L and L + 1
    for (s, d, label), chain in zip(edges, chains):
        for a, b in zip(chain, chain[1:]):       # consecutive layers: one slanted segment
            gap[layer[a]] = max(gap[layer[a]], min(gap_max, 0.35 * abs(y(a) - y(b))))
        if label:                                # it sits in the gap before the target
            gap[layer[d] - 1] = max(gap[layer[d] - 1],
                                    _width_cm(edge_label(label), _EM_SCRIPT) + 0.3)
    xc = [colw[0] / 2]
    for L in range(1, n_layers):
        xc.append(xc[-1] + colw[L - 1] / 2 + gap[L - 1] + colw[L] / 2)

    def xl(c):
        return xc[layer[c]] - colw[layer[c]] / 2 - pad

    def xr(c):
        return xc[layer[c]] + colw[layer[c]] / 2 + pad

    def left(c):
        return f"({xl(c):.2f},{y(c):.2f})"

    def right(c):
        return f"({xr(c):.2f},{y(c):.2f})"

    for n in nodes:
        out.append(f"  \\node[{n['kind']}] ({n['id']}) at ({xc[layer[n['id']]]:.2f},"
                   f"{y(n['id']):.2f}) {{{text[n['id']]}}};")
    # A label sits on the last slanted segment, in the gap before the target. Segments
    # that fan out from one point separate toward their ends, and segments that fan in
    # separate toward their starts, so a label prefers the end away from the point where
    # labeled segments meet (the middle when they meet at both ends or at neither), then
    # takes the nearest position whose box clears the labels already placed.
    fan_in, fan_out = {}, {}
    for (s, d, label), chain in zip(edges, chains):
        if label:
            fan_in[d] = fan_in.get(d, 0) + 1
            fan_out[chain[-2]] = fan_out.get(chain[-2], 0) + 1
    placed, label_pos = [], {}
    for i, ((s, d, label), chain) in enumerate(zip(edges, chains)):
        if not label:
            continue
        a = chain[-2]
        fans_in, fans_out = fan_in[d] > 1, fan_out[a] > 1
        first = 0.3 if fans_in and not fans_out else 0.7 if fans_out and not fans_in else 0.5
        w, h = _width_cm(edge_label(label), _EM_SCRIPT) + 0.15, 0.4

        def box(t):
            cx, cy = xr(a) + t * (xl(d) - xr(a)), y(a) + t * (y(d) - y(a))
            return cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2

        def overlap(b):
            return sum(max(0.0, min(b[2], p[2]) - max(b[0], p[0]))
                       * max(0.0, min(b[3], p[3]) - max(b[1], p[1])) for p in placed)

        cands = [first] + [t for t in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8) if t != first]
        label_pos[i] = min(cands, key=lambda t: (overlap(box(t)) > 0, overlap(box(t)),
                                                 abs(t - first)))
        placed.append(box(label_pos[i]))
    for i, ((s, d, label), chain) in enumerate(zip(edges, chains)):
        pts = [f"({s}.east)", right(s)]
        for c in chain[1:-1]:                     # a layer the edge skips: cross it level
            pts += [left(c), right(c)]
        node = f"node[lab, pos={label_pos[i]}] {{{edge_label(label)}}} " if label else ""
        out.append(f"  \\draw[arr] {' -- '.join(pts)} -- {node}{left(d)} -- ({d}.west);")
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
            text += _closes(spec, n["key"])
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
        raise RuntimeError("matplotlib is not installed in this Python: run dag.py with the "
                           "model's environment, or use --tikz, --mermaid or --dot") from None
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
            text += _closes(spec, n["key"])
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


def _save(path: Path, obj, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + "\n" if path.suffix.lower() == ".json" else text)
    print(f"wrote {path}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate, analyze and render a DSGE model's DAG.")
    ap.add_argument("spec", type=Path)
    ap.add_argument("--text", type=Path, help="save the text summary here")
    ap.add_argument("--mermaid", type=Path)
    ap.add_argument("--tikz", type=Path)
    ap.add_argument("--dot", type=Path)
    ap.add_argument("--plot", type=Path, help="pdf or png, needs matplotlib")
    ap.add_argument("--structure", nargs="?", const="-", metavar="FILE",
                    help="causal ordering; also save it to FILE (.json for JSON)")
    ap.add_argument("--loops", nargs="?", const="-", metavar="FILE",
                    help="feedback loops through the equilibrium conditions; also save to FILE")
    ap.add_argument("--max-loops", type=int, default=200, metavar="N")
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
    plot_error = None
    if args.plot:              # a failed drawing must not cost the analyses below
        args.plot.parent.mkdir(parents=True, exist_ok=True)
        try:
            plot(spec, nodes, edges, coords, chains, args.plot)
            print(f"wrote {args.plot}")
        except RuntimeError as exc:
            plot_error = str(exc)
            print(f"warning: {args.plot} not written: {plot_error}")
    status = 0
    if args.structure:
        res = structure(spec, g)
        report = structure_text(res)
        print("\n" + report, end="")
        if args.structure != "-":
            _save(Path(args.structure), res, report)
        status = 0 if res["nonsingular"] else 1
    if args.loops:
        if not g["pairing"]:
            print('\nerror: --loops needs "equilibrium" in the spec, pairing each target with '
                  "the unknown it determines")
            return 1
        found, stop = loops(spec, g, args.max_loops)
        report = loops_text(spec, found, stop)
        print("\n" + report, end="")
        if args.loops != "-":
            _save(Path(args.loops), {"title": spec.get("title", ""), "loops": found,
                                     "stopped_early": stop}, report)
    if plot_error:
        print(f"\nerror: {args.plot} was not written: {plot_error}")
        return 1
    return status


if __name__ == "__main__":
    sys.exit(main())
