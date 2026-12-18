<!-- project-map:start (written by the build-master-md skill; after editing by hand, run its stamp command) -->

# Project map: dsge plugin examples

This map is in context in every session. Answer from it when it is enough; otherwise open
the cited section, not the whole file. Cited files are the source of truth: if one
disagrees with the map, trust the file and say that the map is out of date (the
build-master-md skill refreshes it). Paths are relative to this folder. Each model has its
own map, `models/<model-name>/CLAUDE.md`, which loads when you work in that folder; read
it for anything about that model. As of 2026-12-18.

## Project
Worked examples of the dsge plugin, each model taken through the plugin's stages:
specification (setup-dsge) → solver (dev-solve-dsge) → mechanism analysis
(mechanisms-dsge). Python ≥ 3.10, one environment for all models (.venv in this folder).

## Graph
- **tank-habits** (`models/tank-habits/`): TANK-H, a quarterly two-agent NK model with
  external habits (parent Galí 2015 ch. 3; closest relative Bilbiie 2008). Specification
  → solution (complete; first order) → mechanisms (complete; Q1–Q3 answered); all
  current. Headline: a 100 bp monetary tightening lowers output 0.198 % on impact.
  Map: `models/tank-habits/CLAUDE.md`.
- **nk-costpush-learning** (`models/nk-costpush-learning/`): NK-CPL, a quarterly
  medium-scale NK model (habits, sticky prices and wages) in which agents learn the
  persistent and transitory parts of cost-push shocks with a Kalman filter (parent
  Erceg-Henderson-Levin 2000; closest relative IMF WP/24/260). Specification → solution
  (complete; first order, learning and full information) → mechanisms (complete; Q1–Q4
  answered); all current. Headline: learning halves inflation's impact response to a
  persistent cost-push shock (0.152 vs 0.291 pp), through firms' expected cost push,
  84% offset by expected real wages. Map: `models/nk-costpush-learning/CLAUDE.md`.
- The two models share no code or calibration; both vendor the same dsge_toolkit
  module from dev-solve-dsge.
- **`README.md`**: what the examples are and how to reproduce TANK-H.

## Commands
From this folder, after `python -m venv .venv && source .venv/bin/activate` and
`pip install -e models/tank-habits/solution/code -e models/nk-costpush-learning/solution/code`:
```bash
python -m tank_habits check                            # PASS; STALE if model.tex changed
python -m nk_costpush_learning check                   # PASS; STALE if model.tex changed
python models/tank-habits/mechanisms/code/run_all.py   # TANK-H mechanisms: every number, table and figure (~3 min)
python models/nk-costpush-learning/solution/code/scripts/run_benchmarks.py   # NK-CPL numbers (~5 s)
python models/nk-costpush-learning/solution/code/scripts/make_figures.py     # NK-CPL figures (~5 s)
python models/nk-costpush-learning/mechanisms/code/run_all.py   # NK-CPL mechanisms (~2 min; --skip-robustness ~30 s)
```

## Rules
- `models/<model-name>/model.tex` is the source of truth. Changing it makes the solution
  and the mechanisms stale: rerun dev-solve-dsge, then mechanisms-dsge.
- Use a solver through `models/<model-name>/solution/handoff.md` (solve-dsge); change it
  only with dev-solve-dsge.
- Never edit generated files: the solutions' and mechanisms' results folders, the reports'
  numbers.tex, tables and figures. Regenerate them with the scripts above, then recompile
  the PDF with `tectonic report.tex` in its folder.

<!-- project-map:sources
{
 "built": "2026-12-18",
 "sources": {
  ".venv/bin/activate": "fb3a3505a373",
  "README.md": "ab4c54d8c77a",
  "models/nk-costpush-learning/": "4654ff1847cf",
  "models/nk-costpush-learning/CLAUDE.md": "51362e859a3c",
  "models/nk-costpush-learning/mechanisms/code/run_all.py": "b5ec0fae737c",
  "models/nk-costpush-learning/solution/code/": "ea1ede673dae",
  "models/nk-costpush-learning/solution/code/scripts/make_figures.py": "090c0d04da0a",
  "models/nk-costpush-learning/solution/code/scripts/run_benchmarks.py": "8fa528155b24",
  "models/tank-habits/": "4654ff1847cf",
  "models/tank-habits/CLAUDE.md": "0c2f082193bd",
  "models/tank-habits/mechanisms/code/run_all.py": "d9d85c1f28d3",
  "models/tank-habits/solution/code/": "b816613505ab"
 }
}
-->
<!-- project-map:end -->
