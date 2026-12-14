#!/usr/bin/env python3
"""Report what mechanism-analysis resources exist for DSGE models in a project.

usage:
  python3 mechanisms_status.py [PATH] [--json] [--hash]

PATH is a model folder (models/<model-name>) or a folder of models (default: ./models).
For each model it reports whether model.tex and a solution exist, whether mechanisms/
exists, what mechanisms/manifest.json records (status, questions, steps done, open
issues), which deliverables are present, and whether the analysis is current: the
SHA-256 of model.tex and of solution/manifest.json against the values the analysis
recorded (model_tex_sha256, solution_manifest_sha256).

When mechanisms/report/report.tex exists it also checks the report's LaTeX without
compiling it, which is the only check when no TeX installation is available: braces and
environments balance; every \\val{key} is defined in numbers.tex; no value in
numbers.tex sets math with $...$ (\\val must work inside math too, so values use
\\ensuremath); every \\input and \\includegraphics file exists; no table row has more
cells than its tabular has columns; no generated file (numbers.tex, tables/,
figures/*.tex) has _ ^ # in text mode, or & in a number; no \\resizebox wraps a table
file that contains \\par. Problems are errors; text mode < > | (wrong glyphs without T1
fonts) are warnings.

  --hash   print the two hashes to record in mechanisms/manifest.json
  --json   machine-readable output
Exit status 1 if a report check finds an error. Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

DELIVERABLES = {
    "behavioral DAG": "dag/behavioral.json",
    "code": "code/run_all.py",
    "technical report": "technical-report.md",
    "report source": "report/report.tex",
    "report pdf": "report/report.pdf",
    "manifest": "manifest.json",
}


def sha256(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def _load(path: Path):
    if not path.is_file():
        return None, None
    try:
        return json.loads(path.read_text()), None
    except json.JSONDecodeError as exc:
        return None, f"{path.name} is not valid JSON: {exc}"


_MATH_ENVS = r"(equation|align|gather|multline|eqnarray|displaymath|math|tikzpicture)\*?"
_ARG_CMDS = (r"label|ref|eqref|pageref|autoref|cite[pt]?|input|include|InputIfFileExists|"
             r"includegraphics|val|setval|url|href|bibitem|graphicspath|usepackage|"
             r"documentclass|usetikzlibrary|PackageWarning|begin|end|newcommand|"
             r"renewcommand|DeclareRobustCommand|ifcsname|csname|numberwithin|hypersetup")


def _strip_comments(text: str) -> str:
    return re.sub(r"(?<!\\)%.*", "", text)


def _drop_ensuremath(text: str) -> str:
    """text without its \\ensuremath{...} groups, nested braces included."""
    out, i, key = [], 0, "\\ensuremath{"
    while (j := text.find(key, i)) >= 0:
        out.append(text[i:j] + " ")
        k, depth = j + len(key), 1
        while k < len(text) and depth:
            if text[k] in "{}" and text[k - 1] != "\\":
                depth += 1 if text[k] == "{" else -1
            k += 1
        i = k
    return "".join(out) + text[i:]


def _text_mode(text: str) -> str:
    """text with math, command arguments that are names (labels, files, keys) and
    escaped characters removed: what is left is typeset in text mode."""
    t = text.replace(r"\\", " ").replace(r"\$", "").replace(r"\_", "").replace(r"\&", "") \
        .replace(r"\#", "").replace(r"\%", "").replace(r"\^", "")
    t = re.sub(r"\\begin\{" + _MATH_ENVS + r"\}.*?\\end\{\1\*?\}", " ", t, flags=re.S)
    t = re.sub(r"\$\$.*?\$\$|\$.*?\$|\\\(.*?\\\)|\\\[.*?\\\]", " ", t, flags=re.S)
    t = _drop_ensuremath(t)
    # column specifications, such as >{\raggedright\arraybackslash}p{3cm}, are not text
    spec = r"\{(?:[^{}]|\{[^{}]*\})*\}"
    t = re.sub(r"\\begin\{(?:tabular\*|tabularx)\}\{[^{}]*\}" + spec, " ", t)
    t = re.sub(r"\\begin\{(?:tabular|array)\}(?:\[[^\]]*\])?" + spec, " ", t)
    t = re.sub(r"\\(" + _ARG_CMDS + r")\*?(\[[^\]]*\])?\{[^{}]*\}", " ", t)
    return t


def _balance(text: str, where: str, errors: list):
    # a line break \\ first, so that \\{ is not read as an escaped brace
    t = _strip_comments(text).replace(r"\\", "").replace(r"\{", "").replace(r"\}", "")
    depth = 0
    for i, c in enumerate(t):
        depth += (c == "{") - (c == "}")
        if depth < 0:
            errors.append(f"{where}: unmatched '}}' near line {t[:i].count(chr(10)) + 1}")
            return
    if depth:
        errors.append(f"{where}: {depth} unclosed '{{'")
    stack = []
    for m in re.finditer(r"\\(begin|end)\{([^{}]*)\}", t):
        if m.group(1) == "begin":
            stack.append(m.group(2))
        elif not stack or stack.pop() != m.group(2):
            errors.append(f"{where}: \\end{{{m.group(2)}}} does not close the open environment")
            return
    if stack:
        errors.append(f"{where}: unclosed environment(s) {', '.join(stack)}")


def _columns(spec: str) -> int:
    spec = re.sub(r"[@!<>]\{[^{}]*\}", "", spec)
    spec = re.sub(r"\*\{(\d+)\}\{([^{}]*)\}", lambda m: m.group(2) * int(m.group(1)), spec)
    spec = re.sub(r"[pmb]\{[^{}]*\}", "l", spec)
    return sum(1 for c in spec if c in "lcrXSL")


def check_report(mech: Path) -> dict:
    """Static checks of mechanisms/report/report.tex and the files it uses."""
    rep = mech / "report"
    errors, warnings = [], []
    main = rep / "report.tex"
    text = main.read_text(errors="replace")
    _balance(text, "report.tex", errors)
    body = _strip_comments(text)
    numbers = rep / "numbers.tex"
    defined = set()
    generated = []                       # (name, text) of files the report inputs
    if numbers.is_file():
        ntext = numbers.read_text(errors="replace")
        defined = set(re.findall(r"\\setval\{([^{}]*)\}", ntext))
        generated.append(("numbers.tex", ntext))
    elif "\\val{" in body:
        errors.append("report.tex cites \\val keys but report/numbers.tex is missing "
                      "(run code/run_all.py)")
    for m in re.finditer(r"\\(input|include)\{([^{}]*)\}", body):
        path = rep / m.group(2)
        path = path if path.suffix else path.with_suffix(".tex")
        if not path.is_file():
            errors.append(f"\\{m.group(1)}{{{m.group(2)}}}: file not found")
        else:
            generated.append((str(path.relative_to(rep)), path.read_text(errors="replace")))
    graphics = [rep / g for g in re.findall(r"\\graphicspath\{\{([^{}]*)\}", text)] or [rep]
    for g in re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^{}]*)\}", body):
        cands = [d / (g + ext) for d in [rep, *graphics] for ext in ("", ".pdf", ".png", ".jpg")]
        if not any(c.is_file() for c in cands):
            errors.append(f"\\includegraphics{{{g}}}: file not found in report/ or its graphicspath")
    used = set(re.findall(r"\\val\{([^{}]*)\}", body + "".join(t for _, t in generated)))
    missing = sorted(used - defined) if numbers.is_file() else []
    if missing:
        errors.append(f"{len(missing)} \\val key(s) not in numbers.tex (they print ??): "
                      + ", ".join(missing[:12]) + (" ..." if len(missing) > 12 else ""))
    for m in re.finditer(r"\\resizebox\{[^{}]*\}\{[^{}]*\}\{\\input\{([^{}]*)\}\}", body):
        path = rep / m.group(1)
        path = path if path.suffix else path.with_suffix(".tex")
        if path.is_file() and re.search(r"\\par\b", path.read_text(errors="replace")):
            errors.append(f"\\resizebox around {m.group(1)}, which contains \\par: LaTeX "
                          "cannot box a paragraph; move the note to the caption")
    for name, t in generated:
        _balance(t, name, errors)
        tm = _text_mode(_strip_comments(t))
        if name == "numbers.tex":
            pairs = re.findall(r"\\setval\{([^{}]*)\}\{(.*)\}\s*$", t, flags=re.M)
            dollar = [key for key, val in pairs if re.search(r"(?<!\\)\$", val)]
            if dollar:
                errors.append(f"numbers.tex: {len(dollar)} value(s) set math with $...$ ("
                              + ", ".join(dollar[:4]) + (", ..." if len(dollar) > 4 else "")
                              + "); \\val inside math would end math mode there, an error in "
                              "an equation: write \\ensuremath{...} instead")
            for key, val in pairs:
                vt = _text_mode(val)
                if re.search(r"[_^#&]", vt):
                    errors.append(f"numbers.tex: {key} has _ ^ # or & outside math: {val[:60]}")
            continue
        bad = sorted(set(re.findall(r"[_^#]", tm)))
        if bad:
            errors.append(f"{name}: {' '.join(bad)} in text mode (escape it or put it in math)")
        if "tikzpicture" not in t and re.search(r"[<>|]", tm):
            warnings.append(f"{name}: < > or | in text mode prints a wrong glyph without "
                            "\\usepackage[T1]{fontenc}; write $<$ or use math")
        for tab in re.finditer(r"\\begin\{tabular\}\{((?:[^{}]|\{[^{}]*\})*)\}(.*?)\\end\{tabular\}",
                               t, flags=re.S):
            ncol = _columns(tab.group(1))
            for row in re.split(r"\\\\", tab.group(2)):
                row = re.sub(r"\\(toprule|midrule|bottomrule|hline|cmidrule(\([^)]*\))?\{[^{}]*\})",
                             "", row).strip()
                if not row:
                    continue
                cells = len(re.findall(r"(?<!\\)&", row)) + 1 + sum(
                    int(k) - 1 for k in re.findall(r"\\multicolumn\{(\d+)\}", row))
                if cells > ncol:
                    errors.append(f"{name}: a row has {cells} cells for {ncol} columns: "
                                  f"{row[:50]}...")
                    break
    return {"errors": errors, "warnings": warnings, "val_keys_used": len(used),
            "val_keys_defined": len(defined)}


def inspect(model_dir: Path) -> dict:
    tex, sol, mech = model_dir / "model.tex", model_dir / "solution", model_dir / "mechanisms"
    sol_man, sol_err = _load(sol / "manifest.json")
    info = {"model": model_dir.name, "path": str(model_dir),
            "model_tex_sha256": sha256(tex),
            "solution_manifest_sha256": sha256(sol / "manifest.json"),
            "solution": None if sol_man is None else
            {"status": sol_man.get("status"), "updated": sol_man.get("updated"),
             "solutions": [f"{s.get('concept')}:{s.get('method')}"
                           for s in sol_man.get("solutions", []) if s.get("default")]},
            "solution_error": sol_err, "mechanisms_dir": mech.is_dir(), "deliverables": {},
            "manifest": None, "manifest_error": None, "freshness": []}
    if not mech.is_dir():
        return info
    info["deliverables"] = {label: (mech / rel).is_file() for label, rel in DELIVERABLES.items()}
    info["manifest"], info["manifest_error"] = _load(mech / "manifest.json")
    if (mech / "report" / "report.tex").is_file():
        info["report_check"] = check_report(mech)
    man = info["manifest"] or {}
    for key, current, what, fix in (
            ("model_tex_sha256", info["model_tex_sha256"], "model.tex",
             "the model changed: the analysis may no longer describe it"),
            ("solution_manifest_sha256", info["solution_manifest_sha256"], "solution/manifest.json",
             "the solution changed: rerun code/run_all.py and compare the numbers")):
        recorded = man.get(key)
        if current is None:
            info["freshness"].append(f"{what} missing")
        elif not recorded:
            info["freshness"].append(f"{what}: unknown (no {key} in the manifest)")
        elif recorded == current:
            info["freshness"].append(f"{what}: current")
        else:
            info["freshness"].append(f"{what}: STALE, {fix}")
    return info


def render(info: dict) -> str:
    out = [f"Model: {info['model']}  ({info['path']})"]
    if info["model_tex_sha256"] is None:
        out.append("  model.tex: MISSING (specify the model with setup-dsge first)")
    else:
        out.append(f"  model.tex: present, sha256 {info['model_tex_sha256'][:12]}...")
    if info["solution_error"]:
        out.append(f"  solution: {info['solution_error']}")
    elif info["solution"] is None:
        out.append("  solution: none (solve the model with dev-solve-dsge first)")
    else:
        s = info["solution"]
        out.append(f"  solution: status={s['status']}, updated={s['updated']}, defaults: "
                   f"{', '.join(s['solutions']) or '-'}")
    if not info["mechanisms_dir"]:
        out.append("  mechanisms/: none (no earlier mechanisms-dsge run)")
        return "\n".join(out)
    for f in info["freshness"]:
        out.append(f"  analysis vs {f}")
    if info["manifest_error"]:
        out.append(f"  {info['manifest_error']}")
    man = info["manifest"] or {}
    if man:
        out.append(f"  manifest: status={man.get('status', '?')}, updated={man.get('updated', '?')}, "
                   f"order={man.get('order', '?')}")
        qs = man.get("questions") or []
        if qs:
            done = sum(1 for q in qs if q.get("status") == "answered")
            out.append(f"  questions: {done} of {len(qs)} answered")
            for q in qs:
                outs = ", ".join(q.get("outcomes", [])) if isinstance(q.get("outcomes"), list) \
                    else q.get("outcomes", "?")
                out.append(f"    {q.get('id', '?')}: {q.get('impulse', '?')} -> {outs} "
                           f"[{q.get('status', '?')}]")
        if man.get("steps_done"):
            out.append(f"  steps done: {', '.join(man['steps_done'])}")
        issues = man.get("open_issues") or []
        out.append(f"  open issues: {'; '.join(issues) if issues else 'none recorded'}")
    marks = "  ".join(f"[{'x' if ok else ' '}] {label}" for label, ok in info["deliverables"].items())
    out.append(f"  deliverables: {marks}")
    rc = info.get("report_check")
    if rc:
        state = "OK" if not rc["errors"] else f"{len(rc['errors'])} ERROR(S)"
        out.append(f"  report.tex check (static, no compilation): {state}; "
                   f"{rc['val_keys_used']} \\val keys used, {rc['val_keys_defined']} defined")
        out += [f"    error: {e}" for e in rc["errors"]]
        out += [f"    warning: {w}" for w in rc["warnings"]]
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Report mechanism-analysis resources of DSGE models.")
    ap.add_argument("path", nargs="?", default="models", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--hash", action="store_true")
    args = ap.parse_args(argv)

    if not args.path.exists():
        print(f"{args.path} does not exist: no models yet (use setup-dsge to specify one).")
        return 1
    is_model = lambda p: (p / "model.tex").exists() or (p / "solution").is_dir() \
        or (p / "mechanisms").is_dir()
    model_dirs = [args.path] if is_model(args.path) else \
        sorted(p for p in args.path.iterdir() if p.is_dir() and is_model(p))
    if not model_dirs:
        print(f"No model folders under {args.path} (use setup-dsge first).")
        return 1

    if args.hash:
        for d in model_dirs:
            for name in ("model.tex", "solution/manifest.json"):
                print(f"{sha256(d / name) or 'MISSING':<64}  {d / name}")
        return 0
    infos = [inspect(d) for d in model_dirs]
    print(json.dumps(infos, indent=2) if args.json else "\n\n".join(render(i) for i in infos))
    return 1 if any((i.get("report_check") or {}).get("errors") for i in infos) else 0


if __name__ == "__main__":
    sys.exit(main())
