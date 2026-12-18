---
name: create-article
description: Writes a short article, a paper-style synthesis of five to eight pages, about a DSGE model from what setup-dsge, dev-solve-dsge and mechanisms-dsge already produced, without rerunning anything. It is written for someone new to the project who has little time, and answers three questions. What is the model? How is it solved? Which mechanisms does it reveal that go beyond textbook knowledge? Each claim carries a number from the project's results and a pointer to the file and section that holds the details. Delivers a compiled LaTeX article. Use when the user asks for an article, short paper, write-up, synthesis, summary or overview of a model and its results, or wants to brief a coauthor, supervisor, referee or new team member on the project. If the model has no mechanism analysis yet, use mechanisms-dsge first; for an agent-facing map of the project, use build-master-md.
---

# Writing a short article on a DSGE model

This plugin takes a DSGE model through four stages: setting it up, solving it, studying it
and estimating it. Each stage leaves exhaustive documents:
- the specification, `model.tex`;
- the solution's technical report, handoff and report;
- the mechanism analysis's technical report, report and results.

They are written for agents who extend the work, and for economists who read every
section. This skill writes for the person who reads first: someone who has just been
handed the project and has little time.

The skill reads what the stages wrote and computes nothing. It is done when such a reader,
in 15 to 20 minutes, knows:
1. **what the model is**: its parent, what it adds, and the few equations and numbers
   that drive its results;
2. **how it is solved**: the concept, the method, how accurately, and how to run it;
3. **what it reveals beyond standard knowledge**: two to four mechanisms that the
   textbook parent does not deliver, each with its number, its evidence and its limits;

and knows where in the project to find the details of each.

## What this skill delivers

Everything goes into `models/<model-name>/article/`; nothing else in the project changes.

| Deliverable | Path | Purpose |
|---|---|---|
| Article | `article.tex`, compiled to `article.pdf` | Five to eight pages, about 2,500 words, built on [references/article-template.tex](references/article-template.tex) |
| Manifest | `manifest.json` | The reader, the insights, the gaps found, and the hashes of the sources the article was written from |

The article is not a shorter mechanisms report. That report explains every question in
full. The article selects the few results that matter most to a newcomer, connects the
three stages, and points to where each detail lives.

## Principles

- **Read, never rerun.** The article reports what the stages found.
  - Never run the solver, the analyses, `run_all.py`, the figure or table scripts, or the
    tests, and never compute a new number. Compiling the article is the only thing
    that runs.
  - If a stage is stale or a needed number is missing, the fix belongs to that stage's
    skill: say so.
- **The project holds the details; the article holds the argument.** Every section ends
  with a pointer to the file and section that holds its details, and the article ends
  with a map of them. Leave out whatever a pointer can carry.
- **Lead with what the reader could not have guessed.** The textbook parent is the
  benchmark ([references/writing-guide.md](references/writing-guide.md), section 3).
  What the parent already delivers gets a clause; what it misses gets the space.
- **Every number traceable.** A number in the article is either generated (`\val`, from
  the mechanisms' numbers.tex) or quoted with its source (`\quoted`). The check verifies
  that the source contains it.
- **Honest about scope.**
  - "Beyond the textbook" means beyond the parent, not new to the literature.
  - Say whether each number is accounting or a counterfactual.
  - Say where each finding stops holding.
- **Ask at one decision point.** The user decides the reader and the story, meaning which
  insights carry the article. Propose a default for each, and don't ask again about what
  the request already settles.

## Tools

`<skill-dir>/scripts/article_status.py` (standard library). Run it from the project root,
the folder that contains `models/`:

| Command | What it does |
|---|---|
| `inventory models/<model-name>` | The stages' status and freshness. Their questions, findings and open issues. The numbered sections of each document, which are what pointers cite. The stage reports' figures with their captions. The keys of numbers.tex by prefix. Whether any source of an existing article has changed |
| `check models/<model-name>` | A static check of article.tex. Errors: a `\val` key not in numbers.tex; a `\quoted` value its source does not contain; a `\detailsin` path or section that does not exist; missing files; unbalanced braces or environments; placeholders. Warnings: unsourced decimals, sections without a pointer, length over the budget |
| `stamp models/<model-name>` | Runs the check. If it passes, records the hash of every source the article cites in `article/manifest.json` |

The template defines three macros, and every number and pointer goes through them:

| Macro | Prints | Use for |
|---|---|---|
| `\val{key}` | the value of `key` in `../mechanisms/report/numbers.tex` | every number the mechanism analysis generated: the first choice |
| `\quoted{value}{source}` | the value, in math mode | any other number, as the source writes it. The source is a path relative to the model folder, optionally followed by `§section`: `\quoted{3.5\times10^{-16}}{solution/technical-report.md §8}` |
| `\detailsin{path}{section}` | `[path, § section]` | the pointer at the end of each section and subsection, and in the map of details. Section: a number, a heading's title, a list of them, or empty |

## Workflow

Step 3 ends at a checkpoint with the user. Keep a todo list of the steps. Run commands
from the project root; `<skill-dir>` stands for this skill's directory.

### 1. Find the model and check its stages

- Find the model folder under `models/`. If the request does not make clear which model
  is meant and there are several, ask.
- Run `python3 <skill-dir>/scripts/article_status.py inventory models/<model-name>`.
- The article needs a `model.tex` and a complete solution that is current with it. The
  mechanism analysis is needed for the third question.
- **A stage that is stale or in progress**: stop and tell the user which one, since the
  article would report outdated numbers. Propose to bring it up to date first, with
  dev-solve-dsge or mechanisms-dsge. Write the article anyway only if the user chooses
  to, and then say in its "How to read this" paragraph which stage is out of date.
- **No mechanism analysis**: the article can say what the model is and how it is
  solved, but it cannot back any claim about mechanisms. Recommend mechanisms-dsge first.
  If the user wants the article now:
  - section 4 becomes "What the solution shows": the solver's results from
    `solution/results/` and the solution report, with no claims about channels;
  - the caveats say that the mechanisms were not analyzed.
- **An existing article**: the inventory says whether any source changed since the
  article was stamped.
  - If nothing changed, read the article and its manifest, and ask what the user wants:
    another reader, a shorter version, a different story, a fix.
  - If sources changed, read what changed (the stages' changelogs) and update every
    claim it affects. `\val` numbers update when the article is recompiled, but the
    sentences around them may no longer hold: reread each one.

### 2. Read the project

Read [references/writing-guide.md](references/writing-guide.md), sections 1 to 3. Start
from the project map if the project's or the model's CLAUDE.md has one, then read the
sources in the order of section 2 of the guide. Read the sections that hold what the
article needs, not whole files. Keep notes in a scratch file: one line per candidate
insight, with its number, its source and its class.

### 3. Choose the reader and the story (checkpoint)

Classify the findings, and pick two to four insights (writing-guide.md, section 3). Then
show the user:
- the reader. Default: an economist who knows the model class but not this project;
- the working title: the central result as a phrase;
- each insight: the claim, its number, its class (sharpened or beyond), and the evidence
  with its source;
- what the analysis confirms as textbook, which gets a clause, and what is left out;
- the figures, from the inventory;
- the length.

Ask the user to confirm or adjust. If the request already settles these, or the user
asked not to be asked, state your choices in one short message and go on.

### 4. Write the article

Read [references/writing-guide.md](references/writing-guide.md), sections 4 to 6.

1. Create `article/`, and copy [references/article-template.tex](references/article-template.tex)
   to `article/article.tex`.
2. Write section 4, the insights, first. Then write sections 2 and 3, then 5 and 6. Write
   the introduction and the abstract last, since they summarize what the rest says.
3. Every number goes through `\val` or `\quoted`. If a number the article needs does not
   exist in the sources, write around it and record the gap (step 7); never compute it.
4. End every section and subsection with a `\detailsin` pointer, and fill the map of
   details.
5. Include only the stages' own figures, by relative path, with captions written for the
   article.

### 5. Check

- Run `python3 <skill-dir>/scripts/article_status.py check models/<model-name>`. Fix
  every error. Fix each warning, or have a reason to keep it.
- **Check the facts.** The script verifies that a quoted number appears in its source,
  not that it means what the sentence says. So, for every number:
  - reread the source passage, and confirm the units, the shock and its size, the
    horizon, the regime (e.g. learning or full information), the sign, and whether it
    is accounting or a counterfactual;
  - for a `\val` key, confirm that the key is the claim's number. Its name says what it
    is (`q1.learning.Pi.impact`), and the mechanisms report uses the same keys in its
    sentences.
- **Check the pointers.** Open each one, and confirm that the section it names holds the
  detail.
- **Do the cold-reader test** (writing-guide.md, section 7).

### 6. Compile and look

- In `article/`, run `tectonic article.tex` (or `latexmk -pdf article.tex`).
- Fix every error and every warning that affects the output: a `??` from a missing
  `\val` key, an overfull table, a figure that is too large.
- Look at every page of the PDF. The article should run to five to eight pages; if it
  is longer, cut it.
- If no TeX distribution is installed, ask the user whether to install one. Until then,
  deliver the .tex that passes the check, and say that the PDF is missing.

### 7. Write the manifest and stamp

Set `article/manifest.json` to its final state, then run `article_status.py stamp
models/<model-name>`, which adds the source hashes:

```json
{
  "model": "nk-costpush-learning",
  "status": "complete",
  "updated": "2026-12-18",
  "reader": "an economist who knows New Keynesian models, new to this project",
  "title": "Learning about cost-push shocks: why wages absorb most of the effect",
  "insights": [
    {"claim": "Expected real wages offset 84% of the learning effect on firms' expected cost push",
     "class": "beyond", "evidence": "mechanisms/technical-report.md §5.1, §6",
     "numbers": ["q1.hyp.impact.offset.pct", "cf.myopic_wages.eps_P.kept.Pi.impact"]}
  ],
  "textbook": ["What the analysis confirms that the parent already delivers"],
  "gaps": ["A number or figure the article needed that no stage produced, and the skill that would produce it"],
  "source_issues": ["Disagreements between sources, as reported to the user"],
  "documents": {"source": "article.tex", "article": "article.pdf"},
  "sources": {"model.tex": "63914ac53dd2"},
  "stamped": "2026-12-18"
}
```

- `status` is `in-progress` until step 8, then `complete`.
- `stamp` writes `sources` and `stamped`; don't write them by hand.

### 8. Wrap up

Tell the user, briefly:
- where the article is, and its length in pages, words and reading time;
- the insights, one line each with its number;
- the gaps and source issues you found, each with the skill that would fix it;
- anything stale.

If the project's CLAUDE.md has a project map (between `<!-- project-map:start -->` and
`<!-- project-map:end -->`), refresh it with the build-master-md skill so that it routes
to the article. If there is none, offer to build one.

## Rules

- Write only into `models/<model-name>/article/` and your scratch folder. Never change
  model.tex, `solution/` or `mechanisms/`, not even a typo in a report. Report what you
  find to the user instead.
- Never run the project's code (the solver, the analyses, their scripts and tests), and
  never compute a new number. Compiling the article is the only exception.
- Never draw a new figure or regenerate an existing one.
- Cite only works that the project's documents cite, and never claim that a result is
  new to the literature.
- When two sources disagree, never choose silently. Prefer the generated file (results/,
  numbers.tex) over prose, tell the user, and record it in the manifest's
  `source_issues`.
