# Writing the project map

Read in step 3, before drafting. Contents: 1. Conventions · 2. What to read for each
node · 3. Each section of the template · 4. Resources outside the dsge layout ·
5. Several models · 6. A worked example · 7. Testing the map

## 1. Conventions

These conventions keep the map short and let `master_md.py check` verify it.
- **Paths** are in backticks, relative to the map file's folder. In a model's section
  (heading `## <model-name> (...)`), they are relative to that model's folder:
  `solution/handoff.md`, not `models/<model-name>/solution/handoff.md`. Folders end
  with `/`. Absolute paths are an error.
- **Bare file names** save tokens once their folder is clear. A bare name is looked up
  in two places:
  - the folders cited before it in the same list item, as in "Pipeline
    (`solution/code/pkg/`): `calibration.py` → `steady_state.py`";
  - the folder cited in its table column's header.

  Failing both, it must be unique in the model's folder. The check reports an ambiguous
  name, such as `make_figures.py` in both the solution and the mechanisms: give it its
  path.
- **Section references.** `§5.1` names a numbered heading of a markdown file, or a LaTeX
  section numbered the way LaTeX numbers it. `§"Recipes"` names an unnumbered heading by
  the start of its title.
  - A reference applies to the last .md or .tex file cited before it on its line.
  - A subsection heading can name a default file, as in
    "### Mechanisms (`mechanisms/`; § = `mechanisms/technical-report.md`)". Bare
    references below that heading then need no path.
  - A § inside backticks is an example, not a reference.
- **Numbers carry their source**: "output −0.198 % on impact (§5.1)". An agent can then
  quote the number, or open the section for more.
- **Commands**, in code spans with spaces or in fenced blocks, run from the map's folder.
  Only their tokens with a slash are checked as paths.
- **Generic patterns** such as `models/<model-name>/model.tex` are fine in backticks in
  the Rules. Outside backticks, `<...>` counts as a leftover placeholder.
- **One line per node**, at most two levels of nesting. Write in full sentences or
  compact clauses, never in fragments that only the author understands.

## 2. What to read for each node

| Node | Read | Take |
|---|---|---|
| model | `model.tex`: Overview, Ancestry, Equilibrium conditions, Variables, Parameters | identity, parent and relative, the modifications and their switches, equations by number, calibration, symbols |
| solution | manifest.json (from the scan); technical report §0, §2 (variables, parameters, shocks, conventions), §3.5 (dynamics), §6 (code map), §10 (limits), §12 (open issues); handoff "Names and units" | methods, status, accuracy, determinacy and validated ranges, code names and units, the pipeline |
| mechanisms | manifest.json (questions, findings, open issues); technical report §0, §1 (scope), §2 (names), §12 (code map), §13–§14 (open issues, decision log) | the answers with their numbers, the method, the pipeline, open issues, default decisions |
| DAGs | the scan's list of blocks | the concept index: which block holds which equation |
| results/ (solve-dsge) | each task's README.md heading | one line per recent task |
| resource | README, first page or abstract, file names (from the scan) | what it is, and its edge to a model |
| user's CLAUDE.md content | all of it | what not to repeat; conflicts to ask about |

Section numbers above follow the dsge templates. Use the numbers the scan shows for this
project.

## 3. Each section of the template

- **Header paragraph**: keep it as the template has it. It tells the agent how to use
  the map and how to read the paths. Replace only the date.
- **Project**: two to four lines. The research purpose is worth more than a list of
  tools.
- **Graph**: the overview for the user and the agent. One node per model and per
  resource, edges in words ("parent of", "source of the calibration", "data for").
  Stage statuses go in one chain per model. No paths for stages here: they come in the
  model's section.
- **Model**: who decides what, the equations by number and name (so "equation (7)" means
  something without opening model.tex), the switches that turn each modification off,
  the calibration, and the names. The names line is the most valuable line in the map:
  it connects the user's words (real rate, hand-to-mouth consumption) to the code's
  (`r`, `CH`).
- **Solution**: method, status, accuracy and validity in two lines. Then the pipeline as
  a chain of files, each with its role in two to four words. Write the chain the way a
  solve runs, not alphabetically.
- **Mechanisms**: one line per question, with the answer and its main numbers. These
  lines answer the most common questions without a read. Then the method in one line and
  the pipeline.
- **Concepts across stages**: one row per economic concept that appears in more than
  one stage. Good rows connect an equation to its residual or function in the solver,
  and to its block and channel in the mechanisms. Five to ten rows; skip concepts that
  live in one stage only.
- **Where to look**: rows are kinds of questions, not files. Write each row as the
  question an agent will have ("why a shock moves an outcome"), and point to the most
  specific section. Cover at least:
  - assumptions;
  - parameters and ranges;
  - how to run things;
  - names and units;
  - how the solver works, and where to change it;
  - accuracy;
  - each mechanism topic;
  - decisions taken.
- **State**: status and freshness per stage, the open issues with their source, and
  the decisions taken by default. Keep it current: it is the section that goes stale
  first.
- **Resources**: everything outside `models/` that the scan lists, one line each.
  Group many files of one kind ("12 papers in `added-resources/`, listed in its
  README") rather than listing them.
- **Commands**: the check command of each solver, the regeneration commands, and the
  environment they need. Copy them from the handoffs and technical reports, where they
  were tested, rather than writing new ones.
- **Rules**: the rules an agent breaks if nobody tells it. Which files are generated
  and must not be edited, what is the source of truth, which skill changes what. Rules
  in the user's own part of CLAUDE.md stay there; do not copy them.

Good and bad lines:
- Bad: "`equations.py`: equations." Good: "`equations.py` ((1)–(11) once; sympy
  Jacobians)".
- Bad: "See the technical report for results." Good: "Q2, technology: output +0.297 % on
  impact, only because policy cuts the real rate; at a fixed real rate it would fall
  0.700 % (§5.2, §6)".
- Bad: a directory tree of `solution/code/`. Good: the pipeline chain, with the code map
  cited for the rest (`solution/technical-report.md` §6).

## 4. Resources outside the dsge layout

- **Papers** (often in `added-resources/`, where setup-dsge looks for references): title,
  authors, year, and the edge to a model ("parent of tank-habits", "calibration source").
- **Data**: what it measures, its frequency and period, its source, and which stage uses
  it.
- **Notes and drafts**: what each is for, in one line. A paper draft that cites results
  is an edge to the mechanisms.
- **Other code**: what it does, and how to run it if a handoff or README says so.
- **Large folders**: one line with a count and a pointer to the README or index inside.
- Skip what the scan ignores: caches, environments, version control.

## 5. Several models

With more models than fit in 180 lines, move each model's section into its own map:
- `models/<model-name>/CLAUDE.md` holds the model's section: Model, Solution, Mechanisms,
  Concepts, Where to look and State. Its paths are relative to the model's folder. Write
  it with `write DRAFT --file models/<model-name>/CLAUDE.md`.
- The root map keeps Project, Graph, Resources, Commands and Rules. Each model gets a
  node of two to four lines there: identity, stage statuses, its headline result, and
  "map: `models/<model-name>/CLAUDE.md`".
- Edges between models belong in the root Graph: one model extends another, two models
  share a calibration.

## 6. A worked example

From the map of the example project of the dsge plugin (TANK-H, a two-agent New
Keynesian model with habits). The full map is 126 lines and about 2,000 tokens.

```markdown
### Solution (`solution/`; § = `solution/technical-report.md`)
- First-order perturbation (QZ) around a closed-form steady state; both verified and
  default; a solve takes about 5 ms. QZ vs sequence space 2.8e-17; analytical vs
  finite-difference Jacobians 1.4e-10 (§8).
- Determinate for φπ > 0.993; jointly high λ and h are indeterminate (λ < 0.344 at
  h = 0.5; §3.5). Validated ranges, one parameter at a time: §2.4.
- Pipeline (`solution/code/tank_habits/`): `calibration.py` (defaults, χ) →
  `steady_state.py` → `equations.py` ((1)–(11) once; sympy Jacobians) → `first_order.py`
  (QZ in `dsge_toolkit.py`) → `solution.py` (irf, simulate, moments, state_space,
  transition). Command line: `__main__.py`.

### Concepts across stages
| Concept | `model.tex` | Solver (`solution/code/tank_habits/`) | Mechanisms: block (`behavioral_model.py`); channel (`shock_analysis.py`) |
|---|---|---|---|
| Hand-to-mouth consumption | (2) | `equations.py` | `hand_to_mouth`; `htm_direct`, `htm_income` (Keynesian cross) |
| Taylor rule, real rate | (9) | `equations.py` | `policy`, `fisher`; `shock_rate`, `policy_inflation`, `policy_output`, `fisher` |

### Where to look
| To answer | Read |
|---|---|
| parameter values, targets, validated ranges | `solution/technical-report.md` §2.4 |
| why a shock moves output (decompositions) | `mechanisms/technical-report.md` §5 |
```

## 7. Testing the map

- **Answerability (step 6)**. Ten questions, spread over the nodes, each answered from
  the map plus at most one cited section. Keep the questions and the reads in your
  notes; when a question fails, the fix is a route or a sharper line, not more text.
- **A fresh agent** is the real test, if the user wants one. Give an agent with no other
  context the map and the same questions, and compare answers and reads with an agent
  that has no map. The map should give the same or better answers, with fewer reads.
