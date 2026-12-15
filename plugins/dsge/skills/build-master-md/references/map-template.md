<!-- Template of the project map (build-master-md, step 4). Replace every <...> and delete
     what does not apply: a stage that does not exist yet, the Resources section of a
     project without other resources. Paths: relative to the map file's folder; in a
     model's section, relative to the model's folder. Target: 180 lines. Delete this
     comment. -->
# Project map: <project name>

This map is in context in every session. Answer from it when it is enough; otherwise open
the cited section, not the whole file. Cited files are the source of truth: if one
disagrees with the map, trust the file and say that the map is out of date (the
build-master-md skill refreshes it). Paths are relative to this folder; in a model's
section, to the model's folder. A bare file name is in the folder named before it on its
line or in its column's header, else unique in the model's folder. `§5.1` is a numbered
section of the file cited before it on the line, or of the file its heading names after
`§ =`; `§"Recipes"` is an unnumbered heading. As of <YYYY-MM-DD>.

## Project
<Two to four lines: what the project is for (its research question), its models, the
language and environment, and who works on what if the user said so.>

## Graph
- **<model-name>** (`models/<model-name>/`): <identity in one line: class, frequency, key
  features>. Parent: <citation>. Closest relative: <citation>.
  - specification → solution (<status>; <default method>) → mechanisms (<status>;
    <questions answered>). <Freshness: all current, or which stage is stale and why.>
- **<resource>** (`<path>`): <what it is> → <its edge: parent of the model, source of the
  calibration, data for the estimation>.

## <model-name> (`models/<model-name>/`)

### Model (`model.tex`)
- <Agents and their decisions, markets, policy, shocks: two or three lines.>
- Equations, `model.tex` §<n>: (1) <name>, (2) <name>, <...>.
- Modifications from the parent, each with the switch that removes it: <modification>
  (<switch>), <...>.
- Calibration: <symbol value, ...>; <parameters calibrated internally, with their targets>.
- Names, code = symbol: <`code` = symbol (meaning), ...>. Units: <...>.

### Solution (`solution/`; § = `solution/technical-report.md`)
- <Concept and method; status; default; solve time; accuracy numbers (§n).>
- <Validity: determinacy region, validated ranges (§n), known limits.>
- Pipeline (`solution/code/<package>/`): `<file>` (<role>) → `<file>` (<role>) → <...>.

### Mechanisms (`mechanisms/`; § = `mechanisms/technical-report.md`)
- <Q1 in words: the answer with its main numbers (§n).>
- <Q2 ...>
- <What the modifications add relative to the parent, with the Shapley values (§n).>
- <Propagation and robustness, one line each, with the exceptions (§n).>
- Method: <the behavioral DAG (`mechanisms/dag/behavioral.json`): number of blocks, the
  unknowns, consistency with the solver; the decompositions and counterfactuals (§n).>
- Pipeline (`mechanisms/code/`): `<file>` → `<folder>/` → `mechanisms/results/` → <...>;
  `run_all.py` runs it all.

### Results (`results/`)
- <solve-dsge task folders: how many, and the latest few with one line each. Each has a
  README.md with the request, method and files.>

### Concepts across stages
| Concept | `model.tex` | Solver (`solution/code/<package>/`) | Mechanisms: block (`<behavioral model file>`); channel |
|---|---|---|---|
| <economic concept> | (<eq. number>) | `<file>`, <function or residual> | `<block>`; `<channel>` |

### Where to look
| To answer | Read |
|---|---|
| assumptions, timing, each agent's problem | `model.tex` §<n> |
| parameter values, targets, validated ranges | `solution/technical-report.md` §<n> |
| how to compute impulse responses, simulations, moments | `solution/handoff.md` §"Recipes" |
| names and units | `solution/handoff.md` §"Names and units" |
| how the solver works, where to change it | `solution/technical-report.md` §<n> |
| accuracy and verification | `solution/technical-report.md` §<n> |
| why a shock moves an outcome (decompositions) | `mechanisms/technical-report.md` §<n> |
| what the modifications add | `mechanisms/technical-report.md` §<n> |
| decisions taken, and by whom | `solution/technical-report.md` §<n>; `mechanisms/technical-report.md` §<n> |
| <another kind of question this project gets> | <file> §<n> |

### State
- <Each stage's status and freshness, from the manifests; open issues with their source;
  decisions taken by default that the user may want to revisit.>

## Resources
- `<path>`: <what it is, in one line; its edge to a model or a stage>.

## Commands
From this folder, in <the environment, and how to create it>:
```bash
<check command>        # <what success prints>
<regenerate command>   # <what it produces; how long it takes>
```

## Rules
- `models/<model-name>/model.tex` is the source of truth. Changing it makes the solution
  and the mechanisms stale: rerun dev-solve-dsge, then mechanisms-dsge.
- Use a solver through `models/<model-name>/solution/handoff.md` (solve-dsge); change it
  only with dev-solve-dsge.
- Never edit generated files: <which>. Regenerate them with <command>.
- <Rules from the project's documents or from the user that an agent would otherwise
  break.>
