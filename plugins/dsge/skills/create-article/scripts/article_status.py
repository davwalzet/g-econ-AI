#!/usr/bin/env python3
"""Inventory, static check and source stamp for the article on a DSGE model (create-article).

usage:
  python3 article_status.py inventory MODEL_DIR [--json]
  python3 article_status.py check MODEL_DIR
  python3 article_status.py stamp MODEL_DIR

MODEL_DIR is models/<model-name>. The article is MODEL_DIR/article/article.tex; the paths
its \\quoted and \\detailsin commands cite are relative to MODEL_DIR.

inventory  What the earlier stages hold and whether each is complete and current, and the
           material for the article: the numbered sections of each document (what
           \\detailsin cites), the questions, findings and open issues of the manifests,
           the figures of the stage reports with their captions, and the keys of the
           mechanisms' numbers.tex by prefix. If article/ exists: whether any source it
           cites changed since it was stamped.
check      A static check of article/article.tex, without compiling it. Errors:
           - a \\val{key} that mechanisms/report/numbers.tex does not define;
           - a \\quoted{value}{source} whose source or section does not exist, or whose
             value the source does not contain (to the precision quoted; magnitudes are
             compared, and a fraction also matches as a percentage: 0.84 matches 84);
           - a \\detailsin{path}{section} whose path or section does not exist;
           - a missing \\includegraphics or \\input file;
           - unbalanced braces or environments; a <...> placeholder left over.
           Warnings: decimal numbers outside \\val and \\quoted; a figure that is not one
           of the stages' own; a section without a \\detailsin pointer; the length
           against the budget. Exit status 1 on any error.
stamp      Runs check, and if it passes records in article/manifest.json ("sources") the
           SHA-256 of every file the article cites and of model.tex and the two stage
           manifests, so that a later inventory shows which sources changed since.

Standard library only. It reads the project and writes nothing but article/manifest.json
(stamp).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ARTICLE = Path("article/article.tex")
MANIFEST = Path("article/manifest.json")
NUMBERS = Path("mechanisms/report/numbers.tex")
ANCHORS = ["model.tex", "solution/manifest.json", "mechanisms/manifest.json"]
DOCUMENTS = ["model.tex", "solution/technical-report.md", "solution/handoff.md",
             "mechanisms/technical-report.md"]
REPORTS = ["solution/report/report.tex", "mechanisms/report/report.tex"]
BUDGET = {"words": (2000, 3500), "abstract_words": 200, "figures": 4, "tables": 3}
EXEMPT_SECTIONS = re.compile(r"introduction|where the details|references", re.I)
FENCE = re.compile(r"^\s*(```|~~~)")
GRAPHICS_EXT = ("", ".pdf", ".png", ".jpg", ".jpeg")
NUMBER = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


# ---------------------------------------------------------------- files and text

def sha(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def load_json(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def strip_comments(text: str) -> str:
    """LaTeX comments removed, line structure kept, so line numbers stay right."""
    return "\n".join(re.sub(r"(?<!\\)%.*", "", line) for line in text.split("\n"))


def blank_verbatim(text: str) -> str:
    """Contents of verbatim environments and \\verb replaced by spaces (newlines kept)."""
    def blank(m):
        return re.sub(r"[^\n]", " ", m.group(0))
    text = re.sub(r"\\begin\{(verbatim\*?|lstlisting|Verbatim)\}.*?\\end\{\1\}", blank, text, flags=re.S)
    return re.sub(r"\\verb\*?(.).*?\1", blank, text)


def balanced(text: str, i: int) -> str:
    """Content of the brace group that opens at text[i] == '{'."""
    depth, j = 0, i
    while j < len(text):
        c = text[j]
        if c == "\\":
            j += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j]
        j += 1
    return text[i + 1:]


def command_args(text: str, name: str, n: int):
    """(start, end, [args]) for each \\name with n brace arguments; a leading [..] is skipped."""
    for m in re.finditer(r"\\" + name + r"(?![A-Za-z])\*?", text):
        j, args = m.end(), []
        while len(args) < n:
            while j < len(text) and text[j] in " \t\n":
                j += 1
            if j < len(text) and text[j] == "[" and not args:
                k = text.find("]", j)
                if k < 0:
                    break
                j = k + 1
                continue
            if j >= len(text) or text[j] != "{":
                break
            arg = balanced(text, j)
            args.append(arg)
            j += len(arg) + 2
        if len(args) == n:
            yield m.start(), j, args


def rel_to(model: Path, path: Path) -> str | None:
    """path relative to the model folder, normalized lexically (symlinks are not
    followed, so a stage folder that is a link stays inside the model), or None."""
    r = os.path.relpath(os.path.normpath(path), os.path.normpath(model))
    return None if r == ".." or r.startswith(".." + os.sep) else Path(r).as_posix()


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def oneline(s: str, cap: int = 160) -> str:
    s = " ".join(s.split())
    return s if len(s) <= cap else s[:cap - 1] + "…"


# ---------------------------------------------------------------- sections

def norm(title: str) -> str:
    t = re.sub(r"\\[A-Za-z]+\*?", " ", title)
    t = re.sub(r"^\s*[\dA-Z]+(\.\d+)*\.?\s+", "", t) if re.match(r"^\s*\d", t) else t
    return " ".join(re.sub(r"[^0-9a-z]+", " ", t.lower()).split())


def outline(p: Path):
    """(text, [(key, title, level, start)]) for a .md or .tex file.

    key is the section number ('5.1', 'A.2') or None; start is an offset into text."""
    raw = p.read_text(errors="ignore")
    out = []
    if p.suffix == ".md":
        fence, pos = False, 0
        for line in raw.splitlines(keepends=True):
            if FENCE.match(line):
                fence = not fence
            elif not fence:
                m = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line.rstrip("\n"))
                if m:
                    title = m.group(2)
                    k = re.match(r"(\d+(?:\.\d+)*)\.?\s", title + " ")
                    out.append((k.group(1) if k else None, title, len(m.group(1)), pos))
            pos += len(line)
        return raw, out
    if p.suffix == ".tex":
        text = strip_comments(raw)
        levels = {"section": 1, "subsection": 2, "subsubsection": 3}
        appendix, sec, sub, subsub = False, 0, 0, 0
        pat = re.compile(r"\\appendix\b|\\(section|subsection|subsubsection)(\*?)\s*(?:\[[^\]]*\])?\s*\{")
        for m in pat.finditer(text):
            if m.group(0).startswith("\\appendix"):
                appendix, sec = True, 0
                continue
            title = " ".join(balanced(text, m.end() - 1).split())
            level = m.group(1)
            if m.group(2):
                out.append((None, title, levels[level], m.start()))
                continue
            if level == "section":
                sec, sub, subsub = sec + 1, 0, 0
            elif level == "subsection":
                sub, subsub = sub + 1, 0
            else:
                subsub += 1
            head = chr(64 + sec) if appendix else str(sec)
            key = head + (f".{sub}" if level != "section" else "") + (f".{subsub}" if level == "subsubsection" else "")
            out.append((key, title, levels[level], m.start()))
        return text, out
    return raw, []


def find_section(p: Path, ref: str):
    """(title, text of the section) for §ref in p, or (None, None).

    ref is a number ('5.1', 'A') or a heading's title, with or without quotes."""
    text, heads = outline(p)
    ref = ref.strip().lstrip("§").strip()
    by_number = re.fullmatch(r"[A-Z]?\d*(\.\d+)*", ref) and ref
    want = norm(ref.strip('"'))
    for i, (key, title, level, start) in enumerate(heads):
        hit = key == ref if by_number else (norm(title) == want or norm(title).startswith(want))
        if hit:
            end = next((s for _, _, lv, s in heads[i + 1:] if lv <= level), len(text))
            return title, text[start:end]
    return None, None


def heading_summary(p: Path, max_level: int) -> list[str]:
    """Headings of a document as 'key title', top levels only."""
    _, heads = outline(p)
    if not heads:
        return []
    top = min(lv for _, _, lv, _ in heads)
    if p.suffix == ".md" and heads[0][2] == top and all(lv > top for _, _, lv, _ in heads[1:]):
        heads, top = heads[1:], top + 1     # drop the document title
    keep = [(k, t, lv) for k, t, lv, _ in heads if lv - top < max_level]
    out = []
    for k, t, lv in keep:
        t = re.sub(r"^\d+(\.\d+)*\.?\s+", "", t)
        out.append(("  " * (lv - top)) + (f"§{k} {t}" if k else f'§"{t}"'))
    return out


# ---------------------------------------------------------------- numbers

def numbers_in(text: str) -> list[float]:
    t = text.replace("\u2212", "-").replace("\u2013", "-").replace("\u2009", "")
    t = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", t)
    t = re.sub(r"\\times\s*10\^\{?([-+]?\d+)\}?", r"e\1", t)
    t = re.sub(r"\s*×\s*10\^?\{?([-+]?\d+)\}?", r"e\1", t)
    out = []
    for m in NUMBER.finditer(t):
        try:
            out.append(float(m.group(0)))
        except ValueError:
            pass
    return out


def numbers_in_json(obj) -> list[float]:
    if isinstance(obj, bool):
        return []
    if isinstance(obj, (int, float)):
        return [float(obj)]
    if isinstance(obj, str):
        return numbers_in(obj)
    if isinstance(obj, dict):
        return [x for v in obj.values() for x in numbers_in_json(v)]
    if isinstance(obj, list):
        return [x for v in obj for x in numbers_in_json(v)]
    return []


def parse_quoted(raw: str):
    """(value, tolerance) of a number as written in \\quoted, or None."""
    t = raw
    for a, b in (("\\ensuremath", ""), ("$", ""), ("\\,", ""), ("\\!", ""), ("\\;", ""),
                 ("~", ""), ("\u2212", "-"), ("\\cdot", "\\times"), ("\\text{-}", "-")):
        t = t.replace(a, b)
    t = t.replace("{", "").replace("}", "").replace(" ", "").replace("--", "-")
    t = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", t)
    m = re.fullmatch(r"([+-]?)(\d+)(?:\.(\d+))?(?:(?:\\times10\^|[eE])([+-]?\d+))?", t)
    if not m:
        return None
    sign, ip, fp, ex = m.groups()
    e = int(ex) if ex else 0
    value = (-1 if sign == "-" else 1) * float(f"{ip}.{fp or 0}") * 10 ** e
    tol = 0.5 * 10 ** (-(len(fp) if fp else 0)) * 10 ** e
    return value, tol


def contains(value: float, tol: float, candidates: list[float]) -> bool:
    lim = tol * (1 + 1e-9) + 1e-300
    v = abs(value)
    return any(abs(abs(y) - v) <= lim for x in candidates for y in (x, 100 * x))


# ---------------------------------------------------------------- inventory

def figure_captions(report: Path) -> list[tuple[Path | str, str]]:
    """[(figure file, caption)] for the figures of a report: a Path if the file was
    found, else the name as the report writes it."""
    if not report.is_file():
        return []
    text = strip_comments(report.read_text(errors="ignore"))
    gp = re.search(r"\\graphicspath\{\{([^}]*)\}", text)
    dirs = [report.parent / gp.group(1)] if gp else []
    dirs.append(report.parent)
    out = []
    for env in re.finditer(r"\\begin\{figure\*?\}(.*?)\\end\{figure\*?\}", text, re.S):
        body = env.group(1)
        cap = next(command_args(body, "caption", 1), None)
        caption = oneline(cap[2][0], 200) if cap else ""
        files = [a[0] for _, _, a in command_args(body, "includegraphics", 1)]
        files += [a[0] for _, _, a in command_args(body, "input", 1)]
        for f in files:
            hit = next((d / (f + ext) for d in dirs for ext in GRAPHICS_EXT + (".tex",) if (d / (f + ext)).is_file()), None)
            out.append((hit if hit else f, caption))
    return out


def stage_state(model: Path) -> dict:
    tex = model / "model.tex"
    cur = sha(tex)
    info = {"model": model.name, "path": str(model), "model_tex": None, "solution": None,
            "mechanisms": None, "documents": {}, "figures": [], "numbers": None, "article": None}
    if tex.is_file():
        t = re.search(r"\\title\{", tex.read_text(errors="ignore"))
        title = oneline(balanced(tex.read_text(errors="ignore"), t.end() - 1)) if t else ""
        info["model_tex"] = {"title": title, "sha256": cur[:12]}
    sol = load_json(model / "solution/manifest.json")
    if sol is not None:
        info["solution"] = {
            "status": sol.get("status"), "updated": sol.get("updated"),
            "current": bool(cur) and sol.get("model_tex_sha256") == cur,
            "purpose": (sol.get("brief") or {}).get("purpose"),
            "target": (sol.get("brief") or {}).get("target"),
            "solutions": [f"{s.get('concept')}/{s.get('method')} {s.get('status')}"
                          f"{' default' if s.get('default') else ''}" for s in sol.get("solutions", [])],
            "comparison": sol.get("comparison"),
            "open_issues": sol.get("open_issues") or []}
    mech = load_json(model / "mechanisms/manifest.json")
    if mech is not None:
        sm = sha(model / "solution/manifest.json")
        info["mechanisms"] = {
            "status": mech.get("status"), "updated": mech.get("updated"),
            "current_vs_model": bool(cur) and mech.get("model_tex_sha256") == cur,
            "current_vs_solution": bool(sm) and mech.get("solution_manifest_sha256") == sm,
            "order": mech.get("order"),
            "parent": mech.get("parent"),
            "questions": [f"{q.get('id')} [{q.get('status')}]: {q.get('impulse') or q.get('question')}"
                          f" ({q.get('where', '')})" for q in mech.get("questions", [])],
            "findings": mech.get("findings") or [],
            "open_issues": mech.get("open_issues") or []}
    for doc in DOCUMENTS:
        p = model / doc
        if p.is_file():
            info["documents"][doc] = heading_summary(p, 2)
    for rep in REPORTS:
        for f, cap in figure_captions(model / rep):
            if isinstance(f, Path):
                f = rel_to(model, f) or str(f)
            info["figures"].append({"file": f, "caption": cap})
    used = {f["file"] for f in info["figures"]}
    for rep in REPORTS:
        figdir = (model / rep).parent / "figures"
        if figdir.is_dir():
            for f in sorted(figdir.glob("*.pdf")):
                rel = rel_to(model, f)
                if rel not in used:
                    info["figures"].append({"file": rel, "caption": "(not in the stage report)"})
    nums = model / NUMBERS
    if nums.is_file():
        keys = re.findall(r"\\setval\{([^}]*)\}", nums.read_text(errors="ignore"))
        prefixes: dict[str, int] = {}
        for k in keys:
            prefixes[k.split(".")[0]] = prefixes.get(k.split(".")[0], 0) + 1
        info["numbers"] = {"file": str(NUMBERS), "keys": len(keys),
                           "prefixes": dict(sorted(prefixes.items(), key=lambda kv: -kv[1]))}
    art = model / "article"
    if art.is_dir():
        m = load_json(model / MANIFEST) or {}
        changed = [p for p, h in (m.get("sources") or {}).items()
                   if (sha(model / p) or "")[:12] != h]
        info["article"] = {"status": m.get("status"), "updated": m.get("updated"),
                           "tex": (model / ARTICLE).is_file(),
                           "pdf": (model / ARTICLE).with_suffix(".pdf").is_file(),
                           "stamped": bool(m.get("sources")), "changed_sources": changed}
    return info


def render_inventory(info: dict) -> str:
    out = [f"Model {info['model']} ({info['path']})"]
    mt = info["model_tex"]
    out.append(f"  model.tex: \"{mt['title']}\", sha256 {mt['sha256']}" if mt else "  model.tex: MISSING")
    s = info["solution"]
    if s:
        out.append(f"  solution/: status {s['status']} (updated {s['updated']}), "
                   f"{'current' if s['current'] else 'STALE'} vs model.tex")
        out.append(f"    purpose: {oneline(s['purpose'] or '-', 200)}")
        out.append(f"    target: {s['target']}; solutions: {'; '.join(s['solutions'])}")
        out.append(f"    comparison: {oneline(str(s['comparison']), 200)}")
        for o in s["open_issues"]:
            out.append(f"    open issue: {oneline(o, 200)}")
    else:
        out.append("  solution/: MISSING (no manifest.json)")
    m = info["mechanisms"]
    if m:
        out.append(f"  mechanisms/: status {m['status']} (updated {m['updated']}), order {m['order']}, "
                   f"{'current' if m['current_vs_model'] else 'STALE'} vs model.tex, "
                   f"{'current' if m['current_vs_solution'] else 'STALE'} vs solution")
        if m["parent"]:
            out.append(f"    parent: {oneline(json.dumps(m['parent'], ensure_ascii=False), 300)}")
        for q in m["questions"]:
            out.append(f"    {oneline(q, 220)}")
        for i, f in enumerate(m["findings"], 1):
            out.append(f"    finding {i}: {f}")
        for o in m["open_issues"]:
            out.append(f"    open issue: {oneline(o, 200)}")
    else:
        out.append("  mechanisms/: MISSING (no manifest.json)")
    for doc, heads in info["documents"].items():
        out.append(f"  {doc}:")
        out += [f"    {h}" for h in heads]
    if info["figures"]:
        out.append("  figures (reuse these; captions from the stage reports):")
        for f in info["figures"]:
            out.append(f"    {f['file']}: {f['caption']}")
    n = info["numbers"]
    if n:
        pre = ", ".join(f"{k} ({v})" for k, v in n["prefixes"].items())
        out.append(f"  {n['file']}: {n['keys']} keys; prefixes {pre}")
    a = info["article"]
    if a is None:
        out.append("  article/: none yet")
    else:
        state = ("not stamped" if not a["stamped"] else
                 "current" if not a["changed_sources"] else
                 "sources changed since the stamp: " + ", ".join(a["changed_sources"]))
        out.append(f"  article/: status {a['status']} (updated {a['updated']}); article.tex "
                   f"{'present' if a['tex'] else 'missing'}, article.pdf "
                   f"{'present' if a['pdf'] else 'missing'}; {state}")
    return "\n".join(out)


# ---------------------------------------------------------------- check

def resolve_graphics(base: Path, name: str):
    return next((base / (name + ext) for ext in GRAPHICS_EXT if (base / (name + ext)).is_file()), None)


def check(model: Path):
    """(errors, warnings, info, cited files) for the model's article."""
    errors, warnings, notes, cited = [], [], [], set()
    art = model / ARTICLE
    if not art.is_file():
        return [(0, f"{ARTICLE} does not exist")], [], [], cited
    raw = art.read_text(errors="ignore")
    text = blank_verbatim(strip_comments(raw))
    b0 = text.find("\\begin{document}")
    b1 = text.find("\\end{document}")
    if b0 < 0 or b1 < 0:
        errors.append((0, "no \\begin{document} ... \\end{document}"))
        b0, b1 = 0, len(text)
    body_start = b0 + len("\\begin{document}")
    # the body, with the preamble blanked: offsets in body are offsets in text, so
    # line_of(text, ...) gives the line of a match in body
    body = re.sub(r"[^\n]", " ", text[:body_start]) + text[body_start:b1]

    # balance
    depth = 0
    for m in re.finditer(r"(?<!\\)[{}]", text):
        depth += 1 if m.group(0) == "{" else -1
        if depth < 0:
            errors.append((line_of(text, m.start()), "unmatched }"))
            depth = 0
    if depth > 0:
        errors.append((0, f"{depth} unclosed {{"))
    stack = []
    for m in re.finditer(r"\\(begin|end)\{([^}]*)\}", text):
        if m.group(1) == "begin":
            stack.append((m.group(2), m.start()))
        elif not stack or stack[-1][0] != m.group(2):
            opened = "\\begin{" + stack[-1][0] + "}" if stack else "anything"
            errors.append((line_of(text, m.start()), f"\\end{{{m.group(2)}}} does not close {opened}"))
        else:
            stack.pop()
    for env, pos in stack:
        errors.append((line_of(text, pos), f"\\begin{{{env}}} is never closed"))

    # \val
    vals = list(command_args(body, "val", 1))
    if vals:
        nums = model / NUMBERS
        if not nums.is_file():
            errors.append((line_of(text, vals[0][0]), f"\\val used but {NUMBERS} does not exist"))
        else:
            cited.add(NUMBERS.as_posix())
            keys = set(re.findall(r"\\setval\{([^}]*)\}", nums.read_text(errors="ignore")))
            for start, _, (key,) in vals:
                if key.strip() not in keys:
                    errors.append((line_of(text, start), f"\\val{{{key}}}: no such key in {NUMBERS}"))

    # \quoted
    quoted = list(command_args(body, "quoted", 2))
    for start, _, (value, source) in quoted:
        ln = line_of(text, start)
        parsed = parse_quoted(value)
        if parsed is None:
            errors.append((ln, f"\\quoted{{{value}}}: not a number (put units such as \\% outside)"))
            continue
        sm = re.match(r"\s*([^\s§,]+)[\s,]*(?:§\s*(.+?))?\s*$", source)
        if not sm:
            errors.append((ln, f"\\quoted{{{value}}}{{{source}}}: source should be 'path' or 'path §section'"))
            continue
        path, ref = sm.group(1), sm.group(2)
        p = model / path
        if not p.is_file():
            errors.append((ln, f"\\quoted{{{value}}}: source {path} does not exist (paths are relative to {model})"))
            continue
        cited.add(path)
        if ref:
            title, scope = find_section(p, ref) if p.suffix in (".md", ".tex") else (None, None)
            if p.suffix not in (".md", ".tex"):
                warnings.append((ln, f"\\quoted{{{value}}}: § sections are checked only in .md and .tex; searching all of {path}"))
                scope = p.read_text(errors="ignore")
            elif title is None:
                errors.append((ln, f"\\quoted{{{value}}}: {path} has no section §{ref}"))
                continue
        else:
            scope = None
        if p.suffix == ".json" and scope is None:
            data = load_json(p)
            cands = numbers_in_json(data) if data is not None else numbers_in(p.read_text(errors="ignore"))
        else:
            cands = numbers_in(scope if scope is not None else p.read_text(errors="ignore"))
        if not contains(*parsed, cands):
            where = f"{path} §{ref}" if ref else path
            errors.append((ln, f"\\quoted{{{value}}}: {where} contains no number that rounds to it"))

    # \detailsin
    for start, _, (path, sec) in command_args(body, "detailsin", 2):
        ln = line_of(text, start)
        path = path.strip()
        p = model / path
        if not p.exists():
            errors.append((ln, f"\\detailsin{{{path}}}: does not exist (paths are relative to {model})"))
            continue
        if p.is_file():
            cited.add(path)
        for ref in [r for r in re.split(r"\s*,\s*", sec.strip()) if r]:
            if p.suffix not in (".md", ".tex"):
                warnings.append((ln, f"\\detailsin{{{path}}}{{{ref}}}: sections are checked only in .md and .tex files"))
            elif find_section(p, ref)[0] is None:
                errors.append((ln, f"\\detailsin{{{path}}}{{{ref}}}: no such section"))

    # figures and inputs
    figures = 0
    for start, _, (name,) in command_args(body, "includegraphics", 1):
        figures += 1
        ln = line_of(text, start)
        hit = resolve_graphics(art.parent, name.strip())
        if hit is None:
            errors.append((ln, f"\\includegraphics{{{name}}}: file not found (relative to article/)"))
            continue
        if rel_to(model, hit):
            cited.add(rel_to(model, hit))
        if not any(part in name for part in ("solution/report/figures", "mechanisms/report/figures")):
            warnings.append((ln, f"\\includegraphics{{{name}}}: not one of the stages' own figures"))
    for cmd in ("input", "include"):
        for start, _, (name,) in command_args(body, cmd, 1):
            name = name.strip()
            p = art.parent / (name if Path(name).suffix else name + ".tex")
            if not p.is_file():
                errors.append((line_of(text, start), f"\\{cmd}{{{name}}}: file not found (relative to article/)"))
            elif rel_to(model, p):
                cited.add(rel_to(model, p))

    # placeholders: anywhere outside comments (title, author and date too), and inside
    # verbatim (commands copied from the handoff)
    plain = strip_comments(raw)
    for m in re.finditer(r"<[^<>$\n\s=-][^<>$\n]*>", plain):
        errors.append((line_of(plain, m.start()), f"placeholder left: {oneline(m.group(0), 80)}"))

    # unsourced decimals
    scrub = body
    for name, n in (("val", 1), ("quoted", 2), ("detailsin", 2), ("includegraphics", 1), ("input", 1),
                    ("label", 1), ("ref", 1), ("eqref", 1), ("cite", 1), ("href", 1), ("url", 1),
                    ("nolinkurl", 1), ("hspace", 1), ("vspace", 1), ("resizebox", 2), ("setlength", 2),
                    ("needspace", 1)):
        for start, end, _ in command_args(scrub, name, n):
            scrub = scrub[:start] + re.sub(r"[^\n]", " ", scrub[start:end]) + scrub[end:]
    scrub = re.sub(r"\[[^\]\n]*\]", lambda m: re.sub(r"[^\n]", " ", m.group(0)), scrub)
    scrub = re.sub(r"\d+(\.\d+)?\s*(pt|em|ex|cm|mm|in|\\textwidth|\\textheight|\\linewidth|\\columnwidth)",
                   lambda m: re.sub(r"[^\n]", " ", m.group(0)), scrub)
    scrub = re.sub(r"p\{[^}]*\}", lambda m: re.sub(r"[^\n]", " ", m.group(0)), scrub)
    for m in re.finditer(r"(?<![\w.\\])\d+\.\d+", scrub):
        warnings.append((line_of(text, m.start()), f"number {m.group(0)} has no source: use \\val or \\quoted"))

    # pointers per section
    heads = [(m.start(), m.group(1), balanced(body, m.end() - 1))
             for m in re.finditer(r"\\(section|subsection)\*?\s*\{", body)]
    for i, (start, level, title) in enumerate(heads):
        if EXEMPT_SECTIONS.search(title):
            continue
        end = next((s for s, lv, _ in heads[i + 1:] if lv == "section" or lv == level), b1)
        if "\\detailsin" not in body[start:end]:
            warnings.append((line_of(text, start), f"{level} \"{oneline(title, 60)}\" points to no details (\\detailsin)"))

    # length
    abstract = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", body, re.S)
    words = count_words(body)
    # a table is a table float, or a table outside one (\captionof{table} or
    # \captionsetup{type=table}: the map of details is set so, to stay with its heading);
    # the map does not count
    floats = list(re.finditer(r"\\begin\{table\*?\}(.*?)\\end\{table\*?\}", body, re.S))
    tables = sum(1 for m in floats if "tab:details" not in m.group(1))
    marks = [m.start() for m in re.finditer(r"\\captionof\{table\}|\\captionsetup\{type=table\}", body)
             if not any(f.start() < m.start() < f.end() for f in floats)]
    for a, b in zip(marks, marks[1:] + [len(body)]):
        if "tab:details" not in body[a:min(b, a + 800)]:
            tables += 1
    lo, hi = BUDGET["words"]
    notes.append(f"length: about {words} words, {figures} figures, {tables} tables "
                 f"(budget {lo}-{hi} words, at most {BUDGET['figures']} figures and "
                 f"{BUDGET['tables']} tables besides the map of details)")
    if words > hi:
        warnings.append((0, f"about {words} words: above the budget of {hi}; cut, and point to the details instead"))
    if figures > BUDGET["figures"]:
        warnings.append((0, f"{figures} figures: above the budget of {BUDGET['figures']}"))
    if tables > BUDGET["tables"]:
        warnings.append((0, f"{tables} tables: above the budget of {BUDGET['tables']}"))
    if not abstract:
        warnings.append((0, "no abstract"))
    elif count_words(abstract.group(1)) > BUDGET["abstract_words"]:
        warnings.append((line_of(text, abstract.start()), f"abstract has about {count_words(abstract.group(1))} "
                         f"words: above {BUDGET['abstract_words']}"))
    notes.append(f"numbers: {len(vals)} \\val, {len(quoted)} \\quoted")
    return errors, warnings, notes, cited


def count_words(tex: str) -> int:
    t = re.sub(r"\\begin\{(equation|align|gather|multline)\*?\}.*?\\end\{\1\*?\}", " EQ ", tex, flags=re.S)
    t = re.sub(r"\\\[.*?\\\]", " EQ ", t, flags=re.S)
    t = re.sub(r"\$[^$]*\$", " x ", t)
    t = re.sub(r"\\(val|quoted)\{[^{}]*\}(\{[^{}]*\})?", " 0 ", t)
    t = re.sub(r"\\(begin|end|label|ref|eqref|includegraphics|input|detailsin|cite)\*?(\[[^\]]*\])?\{[^{}]*\}(\{[^{}]*\})?", " ", t)
    t = re.sub(r"\\[A-Za-z]+\*?", " ", t)
    return len(re.findall(r"[A-Za-z0-9][\w'’-]*", t))


def render_check(model: Path, errors, warnings, notes) -> str:
    out = [f"Article check: {model / ARTICLE}"]
    for ln, msg in sorted(errors):
        out.append(f"  ERROR   line {ln}: {msg}" if ln else f"  ERROR   {msg}")
    for ln, msg in sorted(warnings):
        out.append(f"  warning line {ln}: {msg}" if ln else f"  warning {msg}")
    out += [f"  {n}" for n in notes]
    out.append(f"  {len(errors)} errors, {len(warnings)} warnings")
    return "\n".join(out)


# ---------------------------------------------------------------- main

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Inventory, check and stamp for create-article.")
    ap.add_argument("command", choices=["inventory", "check", "stamp"])
    ap.add_argument("model", type=Path, help="models/<model-name>")
    ap.add_argument("--json", action="store_true", help="inventory as JSON")
    args = ap.parse_args(argv)
    model = args.model
    if not model.is_dir():
        print(f"{model} is not a folder; give models/<model-name>", file=sys.stderr)
        return 2
    if args.command == "inventory":
        info = stage_state(model)
        print(json.dumps(info, indent=1, ensure_ascii=False) if args.json else render_inventory(info))
        return 0
    errors, warnings, notes, cited = check(model)
    print(render_check(model, errors, warnings, notes))
    if args.command == "check":
        return 1 if errors else 0
    if errors:
        print("Not stamped: fix the errors first.")
        return 1
    mpath = model / MANIFEST
    manifest = load_json(mpath) or {"model": model.name}
    files = sorted(set(cited) | {a for a in ANCHORS if (model / a).is_file()})
    manifest["sources"] = {f: sha(model / f)[:12] for f in files if (model / f).is_file()}
    manifest["stamped"] = dt.date.today().isoformat()
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(f"Stamped {len(manifest['sources'])} sources into {mpath}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
