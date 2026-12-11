#!/usr/bin/env python3
"""Report what solution resources exist for DSGE models in a project.

usage:
  python3 solution_status.py [PATH] [--json] [--diff] [--hash]

PATH is a model folder (models/<model-name>, containing model.tex) or a folder of
models (default: ./models). For each model it reports whether model.tex and
solution/ exist, what solution/manifest.json records (status, solutions, steps done,
open issues), which deliverables are present, and whether model.tex changed since
the solution was built (its SHA-256 against the manifest's model_tex_sha256).

  --diff   if model.tex changed, print a unified diff against solution/model-snapshot.tex
  --hash   print only the SHA-256 of each model.tex (for writing the manifest)
  --json   machine-readable output
Standard library only.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import sys
from pathlib import Path

DELIVERABLES = {
    "code": "code",
    "technical report": "technical-report.md",
    "report source": "report/report.tex",
    "report pdf": "report/report.pdf",
    "handoff": "handoff.md",
    "model snapshot": "model-snapshot.tex",
    "manifest": "manifest.json",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(model_dir: Path, want_diff: bool) -> dict:
    tex = model_dir / "model.tex"
    sol = model_dir / "solution"
    info = {"model": model_dir.name, "path": str(model_dir), "model_tex": tex.exists(),
            "model_tex_sha256": sha256(tex) if tex.exists() else None,
            "solution_dir": sol.is_dir(), "deliverables": {}, "freshness": "no solution",
            "manifest": None, "manifest_error": None, "diff": None}
    if not sol.is_dir():
        return info
    for label, rel in DELIVERABLES.items():
        p = sol / rel
        present = p.is_dir() and any(p.iterdir()) if rel == "code" else p.is_file()
        info["deliverables"][label] = present
    man_path = sol / "manifest.json"
    if man_path.is_file():
        try:
            info["manifest"] = json.loads(man_path.read_text())
        except json.JSONDecodeError as exc:
            info["manifest_error"] = f"manifest.json is not valid JSON: {exc}"
    man = info["manifest"] or {}
    recorded = man.get("model_tex_sha256")
    if not tex.exists():
        info["freshness"] = "model.tex missing"
    elif not recorded:
        info["freshness"] = "unknown (no model_tex_sha256 in manifest)"
    elif recorded == info["model_tex_sha256"]:
        info["freshness"] = "current"
    else:
        info["freshness"] = "STALE: model.tex changed since the solution was built"
        snap = sol / "model-snapshot.tex"
        if want_diff and snap.is_file():
            info["diff"] = "".join(difflib.unified_diff(
                snap.read_text().splitlines(keepends=True), tex.read_text().splitlines(keepends=True),
                fromfile="solution/model-snapshot.tex", tofile="model.tex"))
    return info


def render(info: dict) -> str:
    out = [f"Model: {info['model']}  ({info['path']})"]
    if not info["model_tex"]:
        out.append("  model.tex: MISSING (specify the model with setup-dsge first)")
    else:
        out.append(f"  model.tex: present, sha256 {info['model_tex_sha256'][:12]}...")
    if not info["solution_dir"]:
        out.append("  solution/: none (no earlier dev-solve-dsge run)")
        return "\n".join(out)
    out.append(f"  build vs model.tex: {info['freshness']}")
    if info["manifest_error"]:
        out.append(f"  {info['manifest_error']}")
    man = info["manifest"] or {}
    if man:
        out.append(f"  manifest: status={man.get('status', '?')}, updated={man.get('updated', '?')}")
        brief = man.get("brief", {})
        if brief:
            out.append(f"  target: {brief.get('target', '?')} | purpose: {brief.get('purpose', '?')}")
        sols = man.get("solutions", [])
        if sols:
            out.append("  solutions:")
            for s in sols:
                flags = [s.get("status", "?")]
                if s.get("default"):
                    flags.append("default")
                if s.get("proposed_by"):
                    flags.append(f"proposed by {s['proposed_by']}")
                out.append(f"    {s.get('concept', '?'):<14} {s.get('method', '?'):<28} {', '.join(flags)}")
        if man.get("steps_done"):
            out.append(f"  steps done: {', '.join(man['steps_done'])}")
        issues = man.get("open_issues") or []
        out.append(f"  open issues: {'; '.join(issues) if issues else 'none recorded'}")
    marks = "  ".join(f"[{'x' if ok else ' '}] {label}" for label, ok in info["deliverables"].items())
    out.append(f"  deliverables: {marks}")
    if info["diff"]:
        out.append("  diff (snapshot -> current model.tex):")
        out.append("".join("    " + line for line in info["diff"].splitlines(keepends=True)).rstrip())
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Report solution resources of DSGE models.")
    ap.add_argument("path", nargs="?", default="models", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--diff", action="store_true")
    ap.add_argument("--hash", action="store_true")
    args = ap.parse_args(argv)

    if not args.path.exists():
        print(f"{args.path} does not exist: no models yet (use setup-dsge to specify one).")
        return 1
    if (args.path / "model.tex").exists() or (args.path / "solution").is_dir():
        model_dirs = [args.path]
    else:
        model_dirs = sorted(p for p in args.path.iterdir()
                            if p.is_dir() and ((p / "model.tex").exists() or (p / "solution").is_dir()))
    if not model_dirs:
        print(f"No model folders with model.tex under {args.path} (use setup-dsge first).")
        return 1

    if args.hash:
        for d in model_dirs:
            tex = d / "model.tex"
            print(f"{sha256(tex) if tex.exists() else 'MISSING'}  {tex}")
        return 0
    infos = [inspect(d, args.diff) for d in model_dirs]
    if args.json:
        print(json.dumps(infos, indent=2))
    else:
        print("\n\n".join(render(i) for i in infos))
    return 0


if __name__ == "__main__":
    sys.exit(main())
