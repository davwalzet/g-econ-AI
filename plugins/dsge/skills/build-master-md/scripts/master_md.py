#!/usr/bin/env python3
"""Build and check the project map: the managed section of CLAUDE.md that build-master-md writes.

usage:
  python3 master_md.py scan  [ROOT] [--json]
  python3 master_md.py write DRAFT [ROOT] [--file CLAUDE.md]
  python3 master_md.py stamp [ROOT] [--file CLAUDE.md]
  python3 master_md.py check [ROOT] [--file CLAUDE.md] [--refs]

ROOT is the project root (default: the current folder). --file is the map file, relative
to ROOT (default CLAUDE.md); a model's own map is models/<model-name>/CLAUDE.md.

scan   Inventory for drafting the map: the existing map, each model under models/ (model.tex
       sections, each stage's manifest, document headings, code files with their first
       docstring line, DAG blocks, freshness), solve-dsge result folders, and every other
       resource in ROOT.
write  Puts DRAFT (markdown) between the markers <!-- project-map:start --> and
       <!-- project-map:end --> of the map file. The file's other content is kept; with no
       markers the block is appended, and a missing file is created. Then stamps.
stamp  Records the SHA-256 (12 hex digits) of every file the map cites, and of the list of
       entries of every folder it cites, in an HTML comment inside the block. Claude Code strips block-level HTML comments before
       the file reaches the model, so markers and stamps cost no context.
check  Checks every map in ROOT (the map file and models/*/CLAUDE.md with markers):
       - each cited path exists; each section reference (§5.1, §"Recipes") names a
         heading of the cited .md or .tex file (--refs lists them with their titles);
       - coverage: every model, every entry of a model folder and every top-level
         resource is cited somewhere (entries matched by the root .gitignore, such as
         the private learning/ record of teach-and-test, are not resources);
       - freshness: cited sources whose hash changed since the stamp, or never stamped;
       - size: lines and estimated tokens (characters / 4) without HTML comments;
       - leftover template placeholders such as <model-name>, and absolute paths.
       Exit status 1 when something needs action (error, stale, uncovered).

Conventions the check applies:
- Paths are in backticks or markdown links, relative to the map file's folder; inside a
  section whose heading starts with a model's name ("## tank-habits ..."), relative to
  that model's folder. Folders end with a slash.
- A bare file name (no slash) is looked up in the folders cited before it in its list item
  (continuation lines included) and in the folder its table column's header cites; failing that, it must be unique under
  the section's folder.
- In commands (code spans with spaces, fenced blocks) only tokens with a slash are paths.
- A section reference (§5.1, §"Recipes") applies to the last .md or .tex file cited before
  it on its line; failing that, to the file a heading above names with § = `file`.
  Section signs inside backticks are examples, not references.
Standard library only.
"""

from __future__ import annotations

import argparse
import ast
import datetime as _dt
import hashlib
import json
import re
import sys
from pathlib import Path

START = "<!-- project-map:start"
END = "<!-- project-map:end -->"
START_LINE = ("<!-- project-map:start (written by the build-master-md skill; after editing by "
              "hand, run its stamp command) -->")
SOURCES = "<!-- project-map:sources"

IGNORE = {".git", ".hg", ".svn", ".venv", "venv", "env", "__pycache__", "node_modules",
          ".pytest_cache", ".mypy_cache", ".ruff_cache", ".ipynb_checkpoints", ".idea",
          ".vscode", ".claude", ".DS_Store", ".tox", "build", "dist", ".cache"}
EXT = {".tex", ".md", ".py", ".json", ".pdf", ".csv", ".toml", ".txt", ".mmd", ".png",
       ".jpg", ".svg", ".yaml", ".yml", ".ipynb", ".m", ".mod", ".jl", ".r", ".do", ".dta",
       ".xlsx", ".xls", ".bib", ".sty", ".cfg", ".ini", ".sh", ".html", ".parquet", ".mat",
       ".npz", ".npy", ".pkl", ".h5", ".zip", ".docx", ".pptx", ".dat", ".log", ".lock"}
BAD = set('<>*{}$~=()[]"\'|\\@,;')
TARGET_LINES, TARGET_CHARS = 180, 12000
CAP_LINES, CAP_CHARS = 250, 16000

FENCE = re.compile(r"^\s*(```|~~~)")
SPAN = re.compile(r"`([^`\n]+)`")
LINK = re.compile(r"(?<!!)\[[^\]\n]*\]\(([^)\s]+)\)")
SECREF = re.compile(r"§\s*(\d+(?:\.\d+)*|\"[^\"\n]+\")")
COMMENT = re.compile(r"<!--.*?-->", re.S)
PLACEHOLDER = re.compile(r"<[a-z][a-z0-9 _/.-]*>")
TEXT_EXT = {".py", ".md", ".tex", ".txt", ".jl", ".m", ".r", ".sh", ".toml", ".yaml", ".yml",
            ".cfg", ".ini", ".bib", ".mod", ".do"}


def decomment(text: str) -> str:
    """Remove HTML comments, keeping line numbers."""
    return COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), text)


_NAMES: dict = {}


def by_name(base: Path, name: str):
    """Files and folders named `name` anywhere under base (cached)."""
    key = base.resolve()
    if key not in _NAMES:
        idx = {}
        stack = [base]
        while stack:
            d = stack.pop()
            try:
                entries = list(d.iterdir())
            except OSError:
                continue
            for q in entries:
                if ignored(q):
                    continue
                idx.setdefault(q.name, []).append(q)
                if q.is_dir():
                    stack.append(q)
        _NAMES[key] = idx
    return _NAMES[key].get(name.rstrip("/"), [])


# ---------------------------------------------------------------- helpers

def ignored(p: Path) -> bool:
    n = p.name
    return n in IGNORE or n.startswith(".") or n.endswith((".egg-info", ".pyc"))


def gitignored(root: Path):
    """Simple patterns of root/.gitignore that apply to top-level entries."""
    gi = root / ".gitignore"
    if not gi.is_file():
        return []
    pats = []
    for line in gi.read_text(errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "!")):
            continue
        core = line.strip("/")
        if "/" not in core:
            pats.append(core)
    return pats


def top_entries(root: Path, skip=()):
    """Top-level entries that are resources: not ignored, not gitignored, not in skip."""
    import fnmatch
    pats = gitignored(root)
    return [e for e in sorted(root.iterdir())
            if not ignored(e) and e.name not in skip
            and not any(fnmatch.fnmatch(e.name, pt) for pt in pats)]


def walk(p: Path):
    if p.is_file():
        yield p
        return
    for q in sorted(p.iterdir()):
        if ignored(q):
            continue
        if q.is_dir():
            yield from walk(q)
        else:
            yield q


def fhash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def shash(p: Path) -> str | None:
    """12-hex hash of a file's content, or of a folder's entries (names, not contents).

    A line that cites a folder describes what the folder holds; the files it describes in
    detail are cited, and hashed, themselves."""
    if p.is_file():
        return fhash(p)[:12]
    if p.is_dir():
        names = sorted(q.name + ("/" if q.is_dir() else "") for q in p.iterdir() if not ignored(q))
        return hashlib.sha256("\n".join(names).encode()).hexdigest()[:12]
    return None


def rel(p: Path, root: Path) -> str:
    try:
        r = p.resolve().relative_to(root.resolve())
    except ValueError:
        return str(p)
    s = r.as_posix()
    return s + "/" if p.is_dir() and s != "." else s


def load_json(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def norm(title: str) -> str:
    t = re.sub(r"\\[A-Za-z]+\*?", " ", title)
    t = re.sub(r"^\s*[\dA-Z]+(\.\d+)*\.?\s+", "", t) if re.match(r"^\s*\d", t) else t
    return " ".join(re.sub(r"[^0-9a-z]+", " ", t.lower()).split())


def balanced(text: str, i: int) -> str:
    """Content of the brace group opening at text[i] == '{'."""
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


# ---------------------------------------------------------------- headings

def md_headings(p: Path):
    """[(key or None, title)] for the headings of a markdown file, outside code blocks."""
    out, fence = [], False
    for line in p.read_text(errors="ignore").splitlines():
        if FENCE.match(line):
            fence = not fence
            continue
        m = None if fence else re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if m:
            title = m.group(2)
            n = re.match(r"(\d+(?:\.\d+)*)\.?\s", title + " ")
            out.append((n.group(1) if n else None, title))
    return out


def tex_headings(p: Path):
    """[(key or None, title)] numbered as LaTeX numbers \\section and \\subsection."""
    text = re.sub(r"(?<!\\)%.*", "", p.read_text(errors="ignore"))
    out, appendix, sec, sub, subsub = [], False, 0, 0, 0
    pat = re.compile(r"\\appendix\b|\\(section|subsection|subsubsection)(\*?)\s*(?:\[[^\]]*\])?\s*\{")
    for m in pat.finditer(text):
        if m.group(0).startswith("\\appendix"):
            appendix, sec = True, 0
            continue
        title = " ".join(balanced(text, m.end() - 1).split())
        if m.group(2):
            out.append((None, title))
            continue
        level = m.group(1)
        if level == "section":
            sec, sub, subsub = sec + 1, 0, 0
        elif level == "subsection":
            sub, subsub = sub + 1, 0
        else:
            subsub += 1
        head = chr(64 + sec) if appendix else str(sec)
        key = head + (f".{sub}" if level != "section" else "") + (f".{subsub}" if level == "subsubsection" else "")
        out.append((key, title))
    return out


def headings(p: Path):
    if p.suffix == ".md":
        return md_headings(p)
    if p.suffix == ".tex":
        return tex_headings(p)
    return []


def resolve_section(p: Path, ref: str):
    """Title of the heading that §ref names in p, or None."""
    hs = headings(p)
    if ref.startswith('"'):
        want = norm(ref.strip('"'))
        for _, title in hs:
            if norm(title) == want or norm(title).startswith(want):
                return title
        return None
    for key, title in hs:
        if key == ref:
            return title
    return None


# ---------------------------------------------------------------- map parsing

def split_block(text: str):
    """(before, block, after) around the markers, or None if there are none."""
    s, e = text.find(START), text.find(END)
    if s < 0 or e < 0 or e < s:
        return None
    s_end = text.find("-->", s) + 3
    return text[:s], text[s_end:e], text[e + len(END):]


def strip_sources(block: str):
    """(block without the sources comment, recorded sources dict, built date)."""
    i = block.find(SOURCES)
    if i < 0:
        return block, {}, None
    j = block.find("-->", i)
    payload = block[i + len(SOURCES):j]
    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        data = {}
    return block[:i] + block[j + 3:], data.get("sources", {}), data.get("built")


def model_names(root: Path):
    m = root / "models"
    return sorted(d.name for d in m.iterdir() if d.is_dir() and not ignored(d)) if m.is_dir() else []


def path_like(tok: str, bases) -> str | None:
    tok = tok.strip().rstrip(".:")
    if not tok or tok.startswith(("-", "http", "#")) or any(c in BAD for c in tok):
        return None
    if tok.endswith("/") or Path(tok).suffix.lower() in EXT:
        return tok
    first = tok.split("/")[0]
    if "/" in tok and any((b / first).is_dir() for b in bases):
        return tok
    return None


def locate(tok: str, bases, context=()):
    """(path or None, problem or None) for a cited token.

    context: folders the line or the table column names before the token; a bare name is
    looked up there first, then under the section's base folder."""
    bare = "/" not in tok.rstrip("/")
    if bare:
        hit = next((d / tok for d in context if (d / tok).exists()), None)
        if hit is not None:
            return hit, None
    hit = next((b / tok for b in bases if (b / tok).exists()), None)
    if hit is not None:
        return hit, None
    if bare:
        matches = by_name(bases[0], tok)
        if len(matches) == 1:
            return matches[0], None
        if len(matches) > 1:
            where = ", ".join(sorted(str(m.relative_to(bases[0])) for m in matches)[:4])
            return None, f"`{tok}` is ambiguous ({where}): give its path"
    return None, f"`{tok}` not found"


def scan_refs(block: str, mapfile: Path, root: Path, offset: int = 1):
    """Cited paths and section references of a map block.

    Returns dicts with: line (in the file when offset is the block's first line), token,
    kind ('path', 'link', 'sec' or 'abs'), path (resolved, or None) and problem; for 'sec'
    also ref, file (the cited file it applies to) and cited (its token)."""
    models = set(model_names(root))
    here = mapfile.parent
    out, fence, base, secdefault = [], False, here, {}
    prev, table_dirs, item_dirs = "", {}, []
    for n, line in enumerate(decomment(block).splitlines(), offset):
        if not line.strip() or re.match(r"^\s*([-*+]|\d+[.)]|#{1,6}|\|)\s", line) or not line[:1].isspace():
            item_dirs = []      # a new list item, heading, table row or paragraph
        if FENCE.match(line):
            fence = not fence
            continue
        is_row = not fence and line.lstrip().startswith("|")
        if not is_row:
            table_dirs = {}
        elif re.match(r"^\s*\|?\s*:?-{3,}", line):
            table_dirs = {}
            for i, cell in enumerate(prev.split("|")):
                for sp in SPAN.findall(cell):
                    if sp.endswith("/"):
                        hit, _ = locate(sp, list(dict.fromkeys([base, here, root])))
                        if hit is not None and hit.is_dir():
                            table_dirs[i] = hit
            prev = line
            continue
        prev = line
        h = re.match(r"^##\s+([\w.-]+)", line)
        if h and not fence:
            base = here / "models" / h.group(1) if h.group(1) in models and here == root else here
        bases = list(dict.fromkeys([base, here, root]))
        hd = None if fence else re.match(r"^(#{1,6})\s", line)
        if hd:
            level = len(hd.group(1))
            secdefault = {k: v for k, v in secdefault.items() if k < level}
            d = re.search(r"§\s*=\s*`([^`]+)`", line)
            if d:
                secdefault[level] = (d.group(1),) + locate(d.group(1), bases)[:1]
        spans = [(m.start(), m.group(1)) for m in SPAN.finditer(line)] if not fence else [(0, line)]
        span_ranges = [(m.start(), m.end()) for m in SPAN.finditer(line)] if not fence else []
        found, line_dirs = [], item_dirs
        for pos, span in spans:
            command = fence or len(span.split()) > 1
            col = line[:pos].count("|") if is_row else None
            for t in re.finditer(r"\S+", span):
                tok = t.group(0)
                if command and "/" not in tok:
                    continue    # a command's bare file names are relative to where it runs
                if tok.startswith(("/", "~/")) and len(tok) > 2 and "/" in tok[1:]:
                    out.append(dict(line=n, token=tok, kind="abs", path=None, problem=None))
                    continue
                pl = path_like(tok, bases)
                if not pl:
                    continue
                context = list(reversed(line_dirs))
                if col is not None and col in table_dirs:
                    context.append(table_dirs[col])
                hit, problem = locate(pl, bases, context)
                found.append((pos + t.start(), pl, hit))
                out.append(dict(line=n, token=pl, kind="path", path=hit, problem=problem))
                if hit is not None and hit.is_dir():
                    line_dirs.append(hit)
        if not fence:
            for m in LINK.finditer(line):
                target = m.group(1).split("#")[0]
                if not target or re.match(r"[a-z]+:", target):
                    continue
                hit, problem = locate(target, bases)
                found.append((m.start(), target, hit))
                out.append(dict(line=n, token=target, kind="link", path=hit, problem=problem))
            found.sort(key=lambda x: x[0])
            for m in SECREF.finditer(line):
                if any(a <= m.start() < b for a, b in span_ranges):
                    continue    # an example in backticks, not a reference
                prior = [f for f in found if f[0] < m.start() and Path(f[1]).suffix in (".md", ".tex")]
                if prior:
                    cited, file = prior[-1][1], prior[-1][2]
                elif secdefault and not hd:
                    cited, file = secdefault[max(secdefault)]
                else:
                    cited, file = None, None
                out.append(dict(line=n, token=m.group(0), kind="sec", ref=m.group(1),
                                file=file, cited=cited))
    return out


def map_files(root: Path, main: Path):
    files = [main] if main.is_file() else []
    for name in model_names(root):
        p = root / "models" / name / "CLAUDE.md"
        if p.is_file() and p != main and START in p.read_text(errors="ignore"):
            files.append(p)
    return files


# ---------------------------------------------------------------- write / stamp

def render_sources(sources: dict) -> str:
    built = _dt.date.today().isoformat()
    body = json.dumps({"built": built, "sources": dict(sorted(sources.items()))}, indent=1)
    return f"{SOURCES}\n{body}\n-->"


def stamp_block(block: str, mapfile: Path, root: Path) -> str:
    clean, _, _ = strip_sources(block)
    sources = {}
    for r in scan_refs(clean, mapfile, root):
        if r["kind"] in ("path", "link") and r["path"] is not None:
            sources[rel(r["path"], root)] = shash(r["path"])
    return "\n" + clean.strip() + "\n\n" + render_sources(sources) + "\n"


def install(mapfile: Path, draft: str, root: Path) -> str:
    text = mapfile.read_text() if mapfile.is_file() else ""
    parts = split_block(text)
    block = "\n" + draft.strip() + "\n"
    block = stamp_block(block, mapfile, root)
    if parts:
        before, _, after = parts
        new = before + START_LINE + "\n" + block + END + after
    else:
        sep = "" if not text.strip() else text.rstrip() + "\n\n"
        new = sep + START_LINE + "\n" + block + END + "\n"
    mapfile.parent.mkdir(parents=True, exist_ok=True)
    mapfile.write_text(new)
    return new


def cmd_write(args) -> int:
    root, mapfile = Path(args.root), Path(args.root) / args.file
    draft = Path(args.draft).read_text()
    if START in draft or END in draft:
        print("DRAFT must not contain the markers: write puts them around it.")
        return 1
    install(mapfile, draft, root)
    print(f"wrote the project map into {rel(mapfile, root)}; now run: check")
    return 0


def cmd_stamp(args) -> int:
    root, mapfile = Path(args.root), Path(args.root) / args.file
    if not mapfile.is_file():
        print(f"{args.file} does not exist")
        return 1
    text = mapfile.read_text()
    parts = split_block(text)
    if not parts:
        print(f"{args.file} has no project-map markers: use write")
        return 1
    before, block, after = parts
    new_block = stamp_block(block, mapfile, root)
    mapfile.write_text(before + START_LINE + "\n" + new_block + END + after)
    n = len(strip_sources(new_block)[1])
    print(f"stamped {n} sources in {rel(mapfile, root)}")
    return 0


# ---------------------------------------------------------------- check

def check_one(mapfile: Path, root: Path, show_refs: bool):
    text = mapfile.read_text(errors="ignore")
    res = dict(file=rel(mapfile, root), errors=[], stale=[], warnings=[], refs=[], cited=set(),
               model_cited={})
    parts = split_block(text)
    if not parts:
        res["errors"].append("no project-map markers (use write)")
        return res
    before, block, _ = parts
    offset = before.count("\n") + 1
    clean, recorded, built = strip_sources(block)
    compact = COMMENT.sub("", clean).strip()
    visible = decomment(clean)
    whole = COMMENT.sub("", text).strip().splitlines()
    res["size"] = (len(compact.splitlines()), len(compact), len(whole))
    res["built"] = built
    refs = scan_refs(clean, mapfile, root, offset)
    models = set(model_names(root))
    cur_model = None
    # map each line to the model section it is in (root map) or to the sub-map's model
    sub_model = mapfile.parent.name if mapfile.parent.parent == root / "models" else None
    sections, fence = {}, False
    for n, line in enumerate(visible.splitlines(), offset):
        if FENCE.match(line):
            fence = not fence
        h = re.match(r"^##\s+([\w.-]+)", line)
        if h and not fence:
            cur_model = h.group(1) if h.group(1) in models else None
        sections[n] = sub_model or cur_model
    for r in refs:
        if r["kind"] == "abs":
            res["errors"].append(f"line {r['line']}: absolute path `{r['token']}`: make it relative")
        elif r["kind"] in ("path", "link"):
            if r["path"] is None:
                res["errors"].append(f"line {r['line']}: {r['problem']}")
            else:
                key = rel(r["path"], root)
                res["cited"].add(key)
                m = sections.get(r["line"])
                if m:
                    res["model_cited"].setdefault(m, set()).add(key)
        elif r["kind"] == "sec":
            if r["file"] is None:
                if r["cited"] is None:
                    res["errors"].append(f"line {r['line']}: {r['token']} follows no .md or .tex file on its line")
                continue
            title = resolve_section(r["file"], r["ref"])
            if title is None:
                keys = [k for k, _ in headings(r["file"]) if k]
                span = f" (numbered: {keys[0]}–{keys[-1]})" if keys else " (no numbered sections)"
                res["errors"].append(f"line {r['line']}: {r['token']} not in {rel(r['file'], root)}{span}")
            else:
                res["refs"].append(f"line {r['line']}: {rel(r['file'], root)} {r['token']} → \"{title}\"")
    # freshness
    lines_of = {}
    for r in refs:
        if r["kind"] in ("path", "link") and r["path"] is not None:
            lines_of.setdefault(rel(r["path"], root), []).append(r["line"])
    for key, h in sorted(recorded.items()):
        p = root / key
        now = shash(p)
        where = ", ".join(map(str, sorted(set(lines_of.get(key, [])))[:6])) or "no longer cited"
        if now is None:
            res["stale"].append(f"{key} was removed (cited on lines {where})")
        elif now != h:
            res["stale"].append(f"{key} changed since {built} (cited on lines {where})")
    unstamped = sorted(k for k in lines_of if k not in recorded)
    if unstamped:
        res["warnings"].append(f"{len(unstamped)} cited source(s) not stamped (e.g. {unstamped[0]}): "
                               "verify the lines that cite them, then run stamp")
    # placeholders
    fence = False
    for n, line in enumerate(visible.splitlines(), offset):
        if FENCE.match(line):
            fence = not fence
            continue
        if fence:
            continue
        bare = SPAN.sub("", line)
        for m in PLACEHOLDER.finditer(bare):
            res["warnings"].append(f"line {n}: template placeholder {m.group(0)}")
    nl, nc, nw = res["size"]
    if nl > CAP_LINES or nc > CAP_CHARS:
        res["errors"].append(f"map is {nl} lines, about {nc // 4} tokens: above the cap "
                             f"({CAP_LINES} lines, {CAP_CHARS // 4} tokens); move model detail into "
                             "models/<model-name>/CLAUDE.md")
    elif nl > TARGET_LINES or nc > TARGET_CHARS:
        res["warnings"].append(f"map is {nl} lines, about {nc // 4} tokens: above the target "
                               f"({TARGET_LINES} lines, {TARGET_CHARS // 4} tokens)")
    if nw > 200 and nl <= 200:
        res["warnings"].append(f"the whole file is {nw} lines (Claude Code's guidance: under 200)")
    if not show_refs:
        res["refs"] = []
    return res


def coverage(root: Path, results: list, main: Path):
    cited = set().union(*(r["cited"] for r in results)) if results else set()
    model_cited = {}
    for r in results:
        for m, s in r["model_cited"].items():
            model_cited.setdefault(m, set()).update(s)
    missing = []
    mapnames = {rel(Path(root / r["file"]), root) for r in results}
    root_cited = next((r["cited"] for r in results if r["file"] == rel(main, root)), set())
    for name in model_names(root):
        mdir = root / "models" / name
        sub = mdir / "CLAUDE.md"
        has_sub = sub.is_file() and START in sub.read_text(errors="ignore")
        if name not in model_cited and not has_sub:
            missing.append(f"models/{name}/: no section '## {name}' in the map and no models/{name}/CLAUDE.md")
            continue
        if has_sub and not any(c == f"models/{name}/CLAUDE.md" for c in root_cited):
            missing.append(f"models/{name}/CLAUDE.md is not cited by the root map")
        within = model_cited.get(name, set()) | {c for c in cited if c.startswith(f"models/{name}/")}
        for entry in sorted(mdir.iterdir()):
            if ignored(entry) or entry.name == "CLAUDE.md":
                continue
            key = rel(entry, root)
            if not any(c == key or c.startswith(key.rstrip("/") + "/") for c in within):
                missing.append(f"{key}: not cited in the map of {name}")
    for entry in top_entries(root, skip=("models", main.name)):
        if rel(entry, root) in mapnames:
            continue
        key = rel(entry, root)
        if not any(c == key or c.startswith(key.rstrip("/") + "/") for c in cited):
            missing.append(f"{key}: not cited in the map")
    return missing


def cmd_check(args) -> int:
    root, main = Path(args.root), Path(args.root) / args.file
    files = map_files(root, main)
    if not files:
        print(f"no project map: {args.file} does not exist (use write)")
        return 1
    results = [check_one(f, root, args.refs) for f in files]
    missing = coverage(root, results, main)
    action = bool(missing)
    for r in results:
        if "size" in r:
            nl, nc, nw = r["size"]
            print(f"Map: {r['file']} — {nl} lines, about {nc // 4} tokens in context "
                  f"(HTML comments excluded); stamped {r['built'] or 'never'}")
        else:
            print(f"Map: {r['file']}")
        for e in r["errors"]:
            print(f"  [error] {e}")
        for s in r["stale"]:
            print(f"  [stale] {s}")
        for w in r["warnings"]:
            print(f"  [warn] {w}")
        if r["refs"]:
            print("  section references:")
            for x in r["refs"]:
                print(f"    {x}")
        action |= bool(r["errors"] or r["stale"])
        if not (r["errors"] or r["stale"]):
            n = len(r["cited"])
            print(f"  [ok] {n} cited paths exist, section references resolve, nothing stale")
    for m in missing:
        print(f"  [uncovered] {m}")
    print("Result: " + ("needs action" if action else "OK"))
    return 1 if action else 0


# ---------------------------------------------------------------- scan

def first_doc(p: Path) -> str:
    try:
        text = p.read_text(errors="ignore")
    except OSError:
        return ""
    if p.suffix == ".py":
        try:
            doc = ast.get_docstring(ast.parse(text))
        except (SyntaxError, ValueError):
            doc = None
        if doc:
            return doc.strip().splitlines()[0][:110]
    for line in text.splitlines()[:25]:
        s = line.strip()
        if s.startswith(("#!", "# -*-")):
            continue
        m = re.match(r"^(#|%|//|--)\s*(.+)", s)
        if m:
            return m.group(2)[:110]
    return ""


def heading_line(p: Path, limit=45) -> str:
    """Headings of p (after its title) in the form a map cites them."""
    hs = headings(p)
    if p.suffix == ".md" and hs:
        hs = hs[1:]
    items = [f"§{k} {t[len(k):].strip(' .')[:40]}" if k and t.startswith(k) else
             (f"§{k} {t[:40]}" if k else f'§"{t[:40]}"') for k, t in hs[:limit]]
    return "; ".join(items)


def pdf_title(p: Path) -> str:
    try:
        head = p.read_bytes()[:400000]
    except OSError:
        return ""
    m = re.search(rb"/Title\s*\(((?:\\.|[^\\)])*)\)", head)
    if not m:
        return ""
    t = m.group(1).decode("latin-1", errors="ignore")
    return t if t.isprintable() and t.strip() else ""


def describe(f: Path) -> str:
    if f.suffix.lower() == ".pdf":
        t = pdf_title(f)
        return f"PDF title: {t}" if t else ""
    if f.suffix.lower() == ".md":
        hs = md_headings(f)
        return hs[0][1] if hs else ""
    return first_doc(f) if f.suffix.lower() in TEXT_EXT else ""


def code_lines(d: Path, root: Path, cap=45):
    out = []
    files = [f for f in walk(d) if f.suffix.lower() in (".py", ".jl", ".m", ".r", ".mod", ".sh")]
    for f in files[:cap]:
        out.append(f"      {rel(f, root)}: {first_doc(f)}")
    if len(files) > cap:
        out.append(f"      (+{len(files) - cap} more)")
    return out


def dag_lines(p: Path):
    d = load_json(p)
    if not isinstance(d, dict):
        return [f"      {p.name}: not valid JSON"]
    out = [f"      {p.name}: {d.get('title', '')}; exogenous {d.get('exogenous')}; unknowns "
           f"{d.get('unknowns')}; targets {d.get('targets')}"]
    if d.get("equilibrium"):
        out.append(f"        equilibrium (target: variable it determines): {d['equilibrium']}")
    for b in d.get("blocks", []):
        out.append(f"        {b.get('name')}: {','.join(b.get('inputs', []))} -> "
                   f"{','.join(b.get('outputs', []))}  [{b.get('note', '')}]")
    return out


def folder_summary(d: Path, root: Path, cap=12):
    files = list(walk(d))
    by_ext = {}
    for f in files:
        by_ext[f.suffix.lower() or "(none)"] = by_ext.get(f.suffix.lower() or "(none)", 0) + 1
    exts = ", ".join(f"{k} {v}" for k, v in sorted(by_ext.items(), key=lambda x: -x[1]))
    out = [f"  {rel(d, root)}: {len(files)} files ({exts})"]
    for f in files[:cap]:
        doc = describe(f)
        out.append(f"    {rel(f, root)}" + (f": {doc}" if doc else ""))
    if len(files) > cap:
        out.append(f"    (+{len(files) - cap} more)")
    return out


def scan_model(mdir: Path, root: Path):
    out = [f"\nModel {mdir.name} ({rel(mdir, root)})"]
    tex = mdir / "model.tex"
    cur = fhash(tex) if tex.is_file() else None
    if tex.is_file():
        t = re.search(r"\\title\{", tex.read_text(errors="ignore"))
        title = balanced(tex.read_text(errors="ignore"), t.end() - 1) if t else ""
        out.append(f"  model.tex: \"{' '.join(title.split())}\"; sha256 {cur[:12]}")
        out.append("    sections: " + heading_line(tex))
    else:
        out.append("  model.tex: missing")
    sol, mech = mdir / "solution", mdir / "mechanisms"
    if sol.is_dir():
        m = load_json(sol / "manifest.json") or {}
        fresh = ("current vs model.tex" if m.get("model_tex_sha256") == cur else "STALE vs model.tex") if cur else "?"
        out.append(f"  solution/: status={m.get('status')}, updated={m.get('updated')}, "
                   f"target={(m.get('brief') or {}).get('target')}, build {fresh}")
        for s in m.get("solutions", []):
            acc = f"; accuracy {s['accuracy']}" if s.get("accuracy") else ""
            out.append(f"    solution: {s.get('concept')} / {s.get('method')} — {s.get('status')}"
                       f"{', default' if s.get('default') else ''}{acc}")
        pkg = m.get("package") or {}
        out.append(f"    package: {pkg}; comparison: {m.get('comparison')}")
        out.append(f"    open issues: {m.get('open_issues') or 'none'}")
        out.append("    entries: " + ", ".join(rel(e, sol) for e in sorted(sol.iterdir()) if not ignored(e)))
        for doc in ("technical-report.md", "handoff.md"):
            if (sol / doc).is_file():
                out.append(f"    {doc} sections: {heading_line(sol / doc)}")
        for p in sorted((sol / "dag").glob("*.json")) if (sol / "dag").is_dir() else []:
            out += dag_lines(p)
        code = sol / (pkg.get("path") or "code")
        if code.is_dir():
            out.append("    code:")
            out += code_lines(code, root)
    if mech.is_dir():
        m = load_json(mech / "manifest.json") or {}
        sm = fhash(sol / "manifest.json")[:12] if (sol / "manifest.json").is_file() else None
        f1 = "current vs model.tex" if cur and m.get("model_tex_sha256") == cur else "STALE vs model.tex"
        f2 = "current vs solution" if sm and (m.get("solution_manifest_sha256") or "")[:12] == sm else "STALE vs solution"
        out.append(f"  mechanisms/: status={m.get('status')}, updated={m.get('updated')}, "
                   f"order={m.get('order')}; analysis {f1}, {f2}")
        for q in m.get("questions", []):
            out.append(f"    {q.get('id')}: {q.get('impulse') or q.get('question') or q.get('text')} -> "
                       f"{q.get('outcomes', '')} [{q.get('status')}] ({q.get('where', '')})")
        if m.get("parent"):
            out.append(f"    parent: {m['parent']}")
        for i, f in enumerate(m.get("findings", []), 1):
            out.append(f"    finding {i}: {f[:160]}{'…' if len(f) > 160 else ''}")
        out.append(f"    open issues: {m.get('open_issues') or 'none'}")
        out.append("    entries: " + ", ".join(rel(e, mech) for e in sorted(mech.iterdir()) if not ignored(e)))
        if (mech / "technical-report.md").is_file():
            out.append(f"    technical-report.md sections: {heading_line(mech / 'technical-report.md')}")
        for p in sorted((mech / "dag").glob("*.json")) if (mech / "dag").is_dir() else []:
            out += dag_lines(p)
        if (mech / "code").is_dir():
            out.append("    code:")
            out += code_lines(mech / "code", root)
        res = mech / "results"
        if res.is_dir():
            out.append(f"    results/: {len(list(walk(res)))} files")
    for entry in sorted(mdir.iterdir()):
        if ignored(entry) or entry.name in ("model.tex", "solution", "mechanisms"):
            continue
        if entry.name == "results" and entry.is_dir():
            tasks = [d for d in sorted(entry.iterdir()) if d.is_dir() and not ignored(d)]
            out.append(f"  results/ (solve-dsge tasks): {len(tasks)}")
            for d in tasks[-15:]:
                readme = d / "README.md"
                title = md_headings(readme)[0][1] if readme.is_file() and md_headings(readme) else ""
                out.append(f"    {rel(d, root)}: {title}")
        elif entry.is_dir():
            out += ["  " + x for x in folder_summary(entry, root)]
        else:
            out.append(f"  {rel(entry, root)}: {describe(entry)}")
    return out


def cmd_scan(args) -> int:
    root = Path(args.root)
    out = [f"Project root: {root.resolve().name}/ (paths below are relative to it)"]
    main = root / args.file
    if main.is_file():
        text = main.read_text(errors="ignore")
        parts = split_block(text)
        if parts:
            before, block, after = parts
            clean, recorded, built = strip_sources(block)
            nl = len(COMMENT.sub("", clean).strip().splitlines())
            other = len((before + after).strip().splitlines())
            out.append(f"Existing map: {args.file}, {nl} lines, stamped {built}, {len(recorded)} sources; "
                       f"{other} lines of other content outside the markers (keep them)")
        else:
            out.append(f"Existing {args.file} without a project map: "
                       f"{len(text.strip().splitlines())} lines of the user's content (keep them)")
    else:
        out.append(f"No {args.file} yet")
    for name in model_names(root):
        out += scan_model(root / "models" / name, root)
    others = top_entries(root, skip=("models", args.file))
    if others:
        out.append("\nOther resources")
        for e in others:
            out += folder_summary(e, root) if e.is_dir() else [f"  {rel(e, root)}: {describe(e)}"]
    if args.json:
        print(json.dumps({"lines": out}, indent=1))
    else:
        print("\n".join(out))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build and check the project map in CLAUDE.md.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("root", nargs="?", default=".")
    s.add_argument("--file", default="CLAUDE.md")
    s.add_argument("--json", action="store_true")
    w = sub.add_parser("write")
    w.add_argument("draft")
    w.add_argument("root", nargs="?", default=".")
    w.add_argument("--file", default="CLAUDE.md")
    t = sub.add_parser("stamp")
    t.add_argument("root", nargs="?", default=".")
    t.add_argument("--file", default="CLAUDE.md")
    c = sub.add_parser("check")
    c.add_argument("root", nargs="?", default=".")
    c.add_argument("--file", default="CLAUDE.md")
    c.add_argument("--refs", action="store_true")
    args = ap.parse_args(argv)
    if not Path(args.root).is_dir():
        print(f"{args.root} is not a folder")
        return 1
    return {"scan": cmd_scan, "write": cmd_write, "stamp": cmd_stamp, "check": cmd_check}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
