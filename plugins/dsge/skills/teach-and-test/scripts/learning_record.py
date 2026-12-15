#!/usr/bin/env python3
"""The learning record of teach-and-test: syllabus, questions, grades and scores.

usage (from the project root, the folder that contains models/):
  python3 learning_record.py init
  python3 learning_record.py start                 # begin a session: scores, what is due
  python3 learning_record.py learner TEXT          # note on the learner (background, goals)
  python3 learning_record.py syllabus FILE.json    # add or update learning objectives
  python3 learning_record.py round                 # begin a round: the plan
  python3 learning_record.py item FILE.json        # register a question with its key, BEFORE asking it
  python3 learning_record.py grade ID [--choice B] [--reason ok|weak|wrong]
                                      [--result OBJ=full|partial|none ...]
                                      [--confidence sure|fairly|guess] [--answer TEXT]
                                      [--feedback TEXT] [--skipped]
  python3 learning_record.py rekey ID --answer TEXT --why TEXT
  python3 learning_record.py misconception OBJ TEXT     (or: misconception --resolve N)
  python3 learning_record.py score [--save]
  python3 learning_record.py plan [--n 8]
  python3 learning_record.py history
  python3 learning_record.py export                # learning/progress.md

The record is learning/record.json; init lists learning/ in the project's .gitignore, so
it stays private. Scores are derived from the graded test questions alone, every time,
by these rules:
- An objective's credit is 0 (untested, or failed its latest test), 0.5 (demonstrated:
  answered correctly in a test) or 1 (mastered: correct again in a later test, at least
  two rounds later or in a later session). A wrong or partial answer in any later test
  sets it back to 0.
- A test answer counts as correct only if graded "full". A correct multiple-choice letter
  marked "guess" counts as partial. Two-tier items (a letter plus a one-sentence reason)
  are full only with the right letter and a reason graded "ok".
- Weights: level 1 (know) 1, level 2 (explain) 2, level 3 (apply) 2, level 4 (analyze) 3;
  code objectives count half. A part's score is 100 x sum(weight x credit) / sum(weight)
  over all its objectives, tested or not. A model's overall score is the mean of its parts.
- Test questions must fit the objective's level: plain multiple choice only for level 1,
  two-tier or open explanations for levels 2 and 3, open explanations for level 4. A test
  question may not repeat an earlier question (coaching or test); each objective is tested
  at most once per round.
Standard library only.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import random
import re
import sys
from pathlib import Path

REC = Path("learning") / "record.json"
PARTS = ("model", "solution", "mechanisms")
LEVELS = {1: "know", 2: "explain", 3: "apply", 4: "analyze"}
WEIGHT = {1: 1.0, 2: 2.0, 3: 2.0, 4: 3.0}
CODE_FACTOR = 0.5
FORMATS = ("mc", "two-tier", "explain")
TEST_FORMATS = {1: {"mc", "two-tier", "explain"}, 2: {"two-tier", "explain"},
                3: {"two-tier", "explain"}, 4: {"explain"}}
RESULTS = ("full", "partial", "none")
CONFIDENCE = ("sure", "fairly", "guess")
SIMILAR = 0.8
MAX_INTERVAL = 8


# ---------------------------------------------------------------- storage

def now() -> str:
    return _dt.datetime.now().isoformat(timespec="minutes")


def load(root: Path) -> dict:
    p = root / REC
    if not p.is_file():
        sys.exit("no learning record: run `learning_record.py init` first")
    return json.loads(p.read_text())


def save(root: Path, rec: dict) -> None:
    p = root / REC
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
    tmp.replace(p)


def current(rec: dict):
    if not rec["sessions"]:
        sys.exit("no session yet: run `learning_record.py start`")
    s = rec["sessions"][-1]
    return s["n"], s["rounds"]


# ---------------------------------------------------------------- derived state

def spaced(first, later) -> bool:
    """later is at least two rounds after first, or in a later session."""
    return later[0] > first[0] or (later[0] == first[0] and later[1] >= first[1] + 2)


def weight(o: dict) -> float:
    return WEIGHT[o["level"]] * (CODE_FACTOR if o.get("kind") == "code" else 1.0)


def states(rec: dict) -> dict:
    st = {o["id"]: dict(state="untested", credit=0.0, demo=None, last=None, interval=0,
                        tests=0, lapses=0) for o in rec["objectives"]}
    tests = [it for it in rec["items"] if it["mode"] == "test" and it.get("results")]
    tests.sort(key=lambda it: (it["session"], it["round"], it["id"]))
    for it in tests:
        when = (it["session"], it["round"])
        for oid, res in it["results"].items():
            s = st.get(oid)
            if s is None:
                continue
            s["tests"] += 1
            if res == "full":
                if s["state"] in ("untested", "gap"):
                    s.update(state="demonstrated", credit=0.5, demo=when)
                elif s["state"] == "demonstrated" and spaced(s["demo"], when):
                    s.update(state="mastered", credit=1.0, last=when, interval=1)
                elif s["state"] == "mastered":
                    if when[0] - s["last"][0] >= s["interval"]:
                        s["interval"] = min(2 * s["interval"], MAX_INTERVAL)
                    s["last"] = when
            else:
                if s["state"] in ("demonstrated", "mastered"):
                    s["lapses"] += 1
                s.update(state="gap", credit=0.0, demo=None, last=None, interval=0)
    return st


def due(rec: dict, st: dict, when) -> dict:
    """Objectives due for a test in the round `when`: confirmations and reviews."""
    out = {}
    for oid, s in st.items():
        if s["state"] == "demonstrated" and spaced(s["demo"], when):
            out[oid] = "confirm"
        elif s["state"] == "mastered" and when[0] - s["last"][0] >= s["interval"]:
            out[oid] = "review"
    return out


def scores(rec: dict, st: dict) -> dict:
    out = {}
    for o in rec["objectives"]:
        d = out.setdefault(o["model"], {}).setdefault(o["part"], dict(w=0.0, c=0.0, n={}))
        d["w"] += weight(o)
        d["c"] += weight(o) * st[o["id"]]["credit"]
        d["n"][st[o["id"]]["state"]] = d["n"].get(st[o["id"]]["state"], 0) + 1
    table = {}
    for model, parts in out.items():
        row = {p: round(100 * d["c"] / d["w"]) if d["w"] else None for p, d in parts.items()}
        vals = [v for v in row.values() if v is not None]
        row["overall"] = round(sum(vals) / len(vals)) if vals else None
        row["counts"] = {p: d["n"] for p, d in parts.items()}
        table[model] = row
    return table


def calibration(rec: dict) -> dict:
    out = {c: [0, 0] for c in CONFIDENCE}
    wrong_sure = []
    for it in rec["items"]:
        if it["mode"] != "test" or not it.get("results") or it.get("confidence") not in out:
            continue
        ok = all(r == "full" for r in it["results"].values()) and not it.get("guess_capped")
        out[it["confidence"]][0] += ok
        out[it["confidence"]][1] += 1
        if it["confidence"] == "sure" and not ok:
            wrong_sure.append(it["id"])
    return dict(by_confidence=out, wrong_but_sure=wrong_sure)


# ---------------------------------------------------------------- commands

def cmd_init(root: Path, args) -> int:
    (root / "learning").mkdir(exist_ok=True)
    p = root / REC
    if not p.is_file():
        rec = dict(version=1, created=now(), learner=[], objectives=[], sessions=[], items=[],
                   misconceptions=[], history=[], changes=[])
        save(root, rec)
        print(f"created {REC}")
    else:
        print(f"{REC} exists: resuming")
    gi = root / ".gitignore"
    lines = gi.read_text().splitlines() if gi.is_file() else []
    if not any(ln.strip().strip("/") == "learning" for ln in lines):
        with gi.open("a") as f:
            if lines and lines[-1].strip():
                f.write("\n")
            f.write("# Private learning record of teach-and-test\nlearning/\n")
        print("added learning/ to .gitignore")
    return 0


def cmd_learner(root: Path, args) -> int:
    rec = load(root)
    rec["learner"].append(dict(date=now(), note=args.text))
    save(root, rec)
    print("noted")
    return 0


def cmd_syllabus(root: Path, args) -> int:
    rec = load(root)
    new = json.loads(Path(args.file).read_text())
    if isinstance(new, dict):
        new = new.get("objectives", [])
    problems, ids = [], set()
    for o in new:
        oid = o.get("id")
        where = f"objective {oid or '?'}"
        if not oid or oid in ids:
            problems.append(f"{where}: missing or duplicate id")
        ids.add(oid)
        if o.get("part") not in PARTS:
            problems.append(f"{where}: part must be one of {PARTS}")
        if o.get("level") not in LEVELS:
            problems.append(f"{where}: level must be 1 (know), 2 (explain), 3 (apply) or 4 (analyze)")
        if o.get("kind", "economics") not in ("economics", "code"):
            problems.append(f"{where}: kind must be economics or code")
        for key in ("model", "statement", "source"):
            if not o.get(key):
                problems.append(f"{where}: {key} missing")
        src = (o.get("source") or "").split(" §")[0].strip()
        if src and not (root / src).exists():
            problems.append(f"{where}: source {src} not found (paths are relative to the project root)")
    known = {o["id"] for o in rec["objectives"]} | ids
    for o in new:
        for r in o.get("requires", []):
            if r not in known:
                problems.append(f"objective {o.get('id')}: requires unknown {r}")
    if problems:
        print("\n".join(problems))
        return 1
    by_id = {o["id"]: o for o in rec["objectives"]}
    for o in new:
        o.setdefault("kind", "economics")
        o.setdefault("requires", [])
        if o["id"] in by_id and by_id[o["id"]] != o:
            rec["changes"].append(dict(date=now(), objective=o["id"], old=by_id[o["id"]]))
        by_id[o["id"]] = o
    order = [o["id"] for o in rec["objectives"]] + [o["id"] for o in new if o["id"] not in
                                                     {x["id"] for x in rec["objectives"]}]
    rec["objectives"] = [by_id[i] for i in order]
    save(root, rec)
    count = {}
    for o in rec["objectives"]:
        k = (o["model"], o["part"])
        count.setdefault(k, {1: 0, 2: 0, 3: 0, 4: 0, "code": 0})
        count[k][o["level"]] += 1
        count[k]["code"] += o["kind"] == "code"
    print(f"syllabus: {len(rec['objectives'])} objectives")
    for (m, p), c in count.items():
        print(f"  {m} / {p}: know {c[1]}, explain {c[2]}, apply {c[3]}, analyze {c[4]} "
              f"({c['code']} on code)")
    return 0


def cmd_start(root: Path, args) -> int:
    rec = load(root)
    n = rec["sessions"][-1]["n"] + 1 if rec["sessions"] else 1
    rec["sessions"].append(dict(n=n, date=now(), rounds=0))
    save(root, rec)
    print(f"session {n} started")
    st = states(rec)
    print_scores(rec, st)
    d = due(rec, st, (n, 1))
    if d:
        print(f"due in this session: {len(d)} (" +
              ", ".join(f"{k} {v}" for k, v in list(d.items())[:12]) + ")")
    open_m = [m for m in rec["misconceptions"] if not m["resolved"]]
    if open_m:
        print("open misconceptions: " + "; ".join(f"[{i}] {m['objective']}: {m['text']}"
                                                   for i, m in enumerate(rec["misconceptions"])
                                                   if not m["resolved"]))
    return 0


def cmd_round(root: Path, args) -> int:
    rec = load(root)
    current(rec)
    rec["sessions"][-1]["rounds"] += 1
    save(root, rec)
    n, r = current(rec)
    print(f"session {n}, round {r}")
    return cmd_plan(root, argparse.Namespace(n=args.n))


def words(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2}


def cmd_item(root: Path, args) -> int:
    rec = load(root)
    n, r = current(rec)
    if r == 0:
        sys.exit("no round yet: run `learning_record.py round`")
    it = json.loads(Path(args.file).read_text())
    objs = {o["id"]: o for o in rec["objectives"]}
    problems = []
    mode, fmt = it.get("mode"), it.get("format")
    if mode not in ("coach", "test"):
        problems.append("mode must be coach or test")
    if fmt not in FORMATS:
        problems.append(f"format must be one of {FORMATS}")
    ids = it.get("objectives") or []
    if not ids or any(i not in objs for i in ids):
        problems.append(f"objectives must be known ids: {ids}")
    if not it.get("question"):
        problems.append("question missing")
    if fmt in ("mc", "two-tier"):
        opts = it.get("options") or []
        if not 3 <= len(opts) <= 5 or len(set(opts)) != len(opts):
            problems.append("give 3 to 5 distinct options")
        if it.get("answer") not in opts:
            problems.append("answer must be the exact text of the correct option")
    if fmt in ("two-tier", "explain") and not it.get("rubric"):
        problems.append("rubric missing: what a full answer (or a correct reason) must contain")
    if mode == "test" and not problems:
        for i in ids:
            if fmt not in TEST_FORMATS[objs[i]["level"]]:
                problems.append(f"{fmt} is not evidence for {i} (level {objs[i]['level']}, "
                                f"{LEVELS[objs[i]['level']]}): use {sorted(TEST_FORMATS[objs[i]['level']])}")
            if any(x["mode"] == "test" and x["session"] == n and x["round"] == r and i in x["objectives"]
                   for x in rec["items"]):
                problems.append(f"{i} already has a test question in this round")
        q = words(it["question"])
        for x in rec["items"]:
            other = words(x["question"])
            if q and other and len(q & other) / len(q | other) >= SIMILAR:
                problems.append(f"too close to {x['id']} ({x['mode']}): write a new question")
                break
    if problems:
        print("\n".join(problems))
        return 1
    item = dict(id=f"I{len(rec['items']) + 1:04d}", session=n, round=r, mode=mode, format=fmt,
                objectives=ids, question=it["question"], rubric=it.get("rubric", ""),
                source=it.get("source", ""), created=now())
    if fmt in ("mc", "two-tier"):
        opts = list(it["options"])
        if not it.get("keep_order"):
            random.shuffle(opts)
        item["options"] = opts
        item["key"] = "ABCDE"[opts.index(it["answer"])]
    rec["items"].append(item)
    save(root, rec)
    print(present(item))
    return 0


def present(item: dict) -> str:
    lines = [f"{item['id']} ({item['mode']}, {item['format']}; {', '.join(item['objectives'])})",
             item["question"]]
    for letter, opt in zip("ABCDE", item.get("options", [])):
        lines.append(f"  {letter}) {opt}")
    if item["format"] == "two-tier":
        lines.append("Answer: a letter and one sentence why.")
    if item["mode"] == "test":
        lines.append("Confidence: sure, fairly sure, or guess.")
    return "\n".join(lines)


def cmd_grade(root: Path, args) -> int:
    rec = load(root)
    it = next((x for x in rec["items"] if x["id"] == args.id), None)
    if it is None:
        sys.exit(f"no item {args.id}")
    if it.get("results") and not args.regrade:
        sys.exit(f"{args.id} is graded already (use --regrade to change it, with --feedback saying why)")
    res = {}
    fmt = it["format"]
    if args.skipped:
        res = {o: "none" for o in it["objectives"]}
    elif fmt in ("mc", "two-tier"):
        if not args.choice:
            sys.exit("give --choice")
        right = args.choice.strip().upper() == it["key"]
        if fmt == "mc":
            r = "full" if right else "none"
        else:
            if args.reason not in ("ok", "weak", "wrong"):
                sys.exit("give --reason ok|weak|wrong for a two-tier item")
            r = "full" if right and args.reason == "ok" else ("partial" if right and args.reason == "weak" else "none")
        res = {o: r for o in it["objectives"]}
        it["choice"] = args.choice.strip().upper()
        if args.reason:
            it["reason_grade"] = args.reason
    else:
        given = dict(kv.split("=", 1) for kv in args.result or [])
        missing = [o for o in it["objectives"] if o not in given]
        bad = [v for v in given.values() if v not in RESULTS]
        if missing or bad:
            sys.exit(f"give --result OBJ=full|partial|none for {it['objectives']}")
        res = {o: given[o] for o in it["objectives"]}
    if args.confidence:
        if args.confidence not in CONFIDENCE:
            sys.exit(f"confidence must be one of {CONFIDENCE}")
        it["confidence"] = args.confidence
        if args.confidence == "guess" and any(v == "full" for v in res.values()):
            res = {o: ("partial" if v == "full" else v) for o, v in res.items()}
            it["guess_capped"] = True
    elif it["mode"] == "test" and not args.skipped:
        sys.exit("give --confidence for a test item")
    if args.answer:
        it["answer"] = args.answer
    if args.feedback:
        it["feedback"] = args.feedback
    it["results"], it["graded"] = res, now()
    if args.skipped:
        it["skipped"] = True
    save(root, rec)
    tag = " (counts for the score)" if it["mode"] == "test" else " (practice: not scored)"
    print(f"{it['id']}: " + ", ".join(f"{o} {v}" for o, v in res.items()) + tag)
    if fmt in ("mc", "two-tier"):
        print(f"key {it['key']}: {it['options']['ABCDE'.index(it['key'])]}")
    return 0


def cmd_rekey(root: Path, args) -> int:
    rec = load(root)
    it = next((x for x in rec["items"] if x["id"] == args.id), None)
    if it is None or it["format"] not in ("mc", "two-tier"):
        sys.exit(f"{args.id} is not a multiple-choice item")
    if args.answer not in it["options"]:
        sys.exit("answer must be the exact text of one option")
    old = it["key"]
    it["key"] = "ABCDE"[it["options"].index(args.answer)]
    it.setdefault("rekeyed", []).append(dict(date=now(), old=old, new=it["key"], why=args.why))
    if it.get("choice"):
        right = it["choice"] == it["key"]
        rg = it.get("reason_grade", "ok")
        r = ("full" if right and (it["format"] == "mc" or rg == "ok")
             else "partial" if right and rg == "weak" else "none")
        if r == "full" and it.get("confidence") == "guess":
            r = "partial"
        it["results"] = {o: r for o in it["objectives"]}
    save(root, rec)
    print(f"{args.id}: key {old} -> {it['key']} ({args.why})")
    return 0


def cmd_misconception(root: Path, args) -> int:
    rec = load(root)
    if args.resolve is not None:
        rec["misconceptions"][args.resolve]["resolved"] = now()
        print(f"resolved [{args.resolve}]")
    else:
        if args.objective not in {o["id"] for o in rec["objectives"]}:
            sys.exit(f"unknown objective {args.objective}")
        n, r = current(rec)
        rec["misconceptions"].append(dict(objective=args.objective, text=" ".join(args.text),
                                          session=n, round=r, resolved=False))
        print(f"noted [{len(rec['misconceptions']) - 1}]")
    save(root, rec)
    return 0


def print_scores(rec: dict, st: dict) -> dict:
    table = scores(rec, st)
    if not table:
        print("no syllabus yet")
        return table
    print("Scores (lasting mastery, 0-100):")
    for model, row in table.items():
        parts = "  ".join(f"{p} {row[p]:>3}" for p in PARTS if row.get(p) is not None)
        print(f"  {model}: {parts}  | overall {row['overall']}")
        for p in PARTS:
            c = row["counts"].get(p)
            if c:
                print(f"    {p}: mastered {c.get('mastered', 0)}, demonstrated once "
                      f"{c.get('demonstrated', 0)}, gaps {c.get('gap', 0)}, untested {c.get('untested', 0)}")
    return table


def cmd_score(root: Path, args) -> int:
    rec = load(root)
    st = states(rec)
    table = print_scores(rec, st)
    cal = calibration(rec)
    seen = {c: v for c, v in cal["by_confidence"].items() if v[1]}
    if seen:
        print("Calibration (test answers fully right / answered): " +
              ", ".join(f"{c} {v[0]}/{v[1]}" for c, v in seen.items()) +
              (f"; wrong but sure: {', '.join(cal['wrong_but_sure'])}" if cal["wrong_but_sure"] else ""))
    if args.save and rec["sessions"]:
        n, r = current(rec)
        rec["history"].append(dict(session=n, round=r, date=now(),
                                   scores={m: {k: v for k, v in row.items() if k != "counts"}
                                           for m, row in table.items()}))
        save(root, rec)
        print("saved to the history")
    return 0


def cmd_plan(root: Path, args) -> int:
    rec = load(root)
    st = states(rec)
    n, r = current(rec)
    when = (n, max(r, 1))
    d = due(rec, st, when)
    objs = {o["id"]: o for o in rec["objectives"]}
    mis = {m["objective"] for m in rec["misconceptions"] if not m["resolved"]}

    def ready(o):
        return all(st[q]["state"] in ("demonstrated", "mastered") for q in o.get("requires", []))

    gaps = sorted((o for o in rec["objectives"] if st[o["id"]]["state"] == "gap"),
                  key=lambda o: (o["id"] not in mis, -weight(o)))
    new = [o for o in rec["objectives"] if st[o["id"]]["state"] == "untested"]
    new_ready = [o for o in new if ready(o)]
    blocked = [o for o in new if not ready(o)]
    print(f"Plan for session {n}, round {when[1]}:")
    if d:
        print("  test to confirm or review (no coaching needed first):")
        for oid, why in d.items():
            print(f"    {oid} [{why}] {objs[oid]['statement']}")
    coach = (gaps + new_ready)[: args.n]
    if coach:
        print("  coach, then test (gaps first, open misconceptions first; then new objectives in order):")
        for o in coach:
            flag = " [misconception]" if o["id"] in mis else ""
            print(f"    {o['id']} L{o['level']} {o['part']}{' code' if o['kind'] == 'code' else ''}"
                  f"{flag}: {o['statement']}  ({o['source']})")
    if blocked:
        print(f"  waiting for prerequisites: {', '.join(o['id'] for o in blocked[:10])}"
              + (" ..." if len(blocked) > 10 else ""))
    if not (d or coach):
        print("  nothing left to coach: every objective is demonstrated or mastered; test what is due")
    return 0


def cmd_history(root: Path, args) -> int:
    rec = load(root)
    if not rec["history"]:
        print("no saved scores yet (score --save)")
        return 0
    for h in rec["history"]:
        print(f"session {h['session']} round {h['round']} ({h['date']}): " +
              "; ".join(f"{m}: " + ", ".join(f"{k} {v}" for k, v in s.items()) for m, s in h["scores"].items()))
    return 0


def cmd_export(root: Path, args) -> int:
    rec = load(root)
    st = states(rec)
    table = scores(rec, st)
    out = ["# Learning progress (teach-and-test)", "", f"Updated {now()}. Private: learning/ is in .gitignore.", ""]
    out += ["## Scores (lasting mastery, 0-100)", "", "| Model | " + " | ".join(PARTS) + " | overall |",
            "|---|" + "---|" * (len(PARTS) + 1)]
    for m, row in table.items():
        out.append(f"| {m} | " + " | ".join(str(row.get(p, "")) for p in PARTS) + f" | {row['overall']} |")
    out += ["", "## History", ""]
    for h in rec["history"]:
        out.append(f"- session {h['session']}, round {h['round']}: " +
                   "; ".join(f"{m} " + ", ".join(f"{k} {v}" for k, v in s.items()) for m, s in h["scores"].items()))
    for state, title in (("mastered", "Mastered"), ("demonstrated", "Demonstrated once (confirm later)"),
                         ("gap", "Gaps"), ("untested", "Not tested yet")):
        rows = [o for o in rec["objectives"] if st[o["id"]]["state"] == state]
        out += ["", f"## {title} ({len(rows)})", ""]
        out += [f"- {o['id']} ({o['part']}, L{o['level']}): {o['statement']}" for o in rows]
    open_m = [m for m in rec["misconceptions"] if not m["resolved"]]
    out += ["", f"## Open misconceptions ({len(open_m)})", ""]
    out += [f"- {m['objective']}: {m['text']}" for m in open_m]
    p = root / "learning" / "progress.md"
    p.write_text("\n".join(out) + "\n")
    print(f"wrote {p.relative_to(root)}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="The learning record of teach-and-test.")
    ap.add_argument("--root", default=".", type=Path, help="project root (default: .)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    sub.add_parser("start")
    p = sub.add_parser("learner")
    p.add_argument("text")
    p = sub.add_parser("syllabus")
    p.add_argument("file")
    p = sub.add_parser("round")
    p.add_argument("--n", type=int, default=8)
    p = sub.add_parser("item")
    p.add_argument("file")
    p = sub.add_parser("grade")
    p.add_argument("id")
    p.add_argument("--choice")
    p.add_argument("--reason")
    p.add_argument("--result", nargs="*")
    p.add_argument("--confidence")
    p.add_argument("--answer")
    p.add_argument("--feedback")
    p.add_argument("--skipped", action="store_true")
    p.add_argument("--regrade", action="store_true")
    p = sub.add_parser("rekey")
    p.add_argument("id")
    p.add_argument("--answer", required=True)
    p.add_argument("--why", required=True)
    p = sub.add_parser("misconception")
    p.add_argument("objective", nargs="?")
    p.add_argument("text", nargs="*")
    p.add_argument("--resolve", type=int)
    p = sub.add_parser("score")
    p.add_argument("--save", action="store_true")
    p = sub.add_parser("plan")
    p.add_argument("--n", type=int, default=8)
    sub.add_parser("history")
    sub.add_parser("export")
    args = ap.parse_args(argv)
    root = args.root
    cmds = dict(init=cmd_init, start=cmd_start, learner=cmd_learner, syllabus=cmd_syllabus,
                round=cmd_round, item=cmd_item, grade=cmd_grade, rekey=cmd_rekey,
                misconception=cmd_misconception, score=cmd_score, plan=cmd_plan,
                history=cmd_history, export=cmd_export)
    return cmds[args.cmd](root, args)


if __name__ == "__main__":
    sys.exit(main())
