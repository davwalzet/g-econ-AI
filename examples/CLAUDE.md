<!-- project-map:start (written by the build-master-md skill; after editing by hand, run its stamp command) -->

# Project map: dsge plugin examples

This map is in context in every session. Answer from it when it is enough; otherwise open
the cited section, not the whole file. Cited files are the source of truth: if one
disagrees with the map, trust the file and say that the map is out of date (the
build-master-md skill refreshes it). Paths are relative to this folder; in a model's
section, to the model's folder. A bare file name is in the folder named before it on its
line or in its column's header, else unique in the model's folder. `§5.1` is a numbered
section of the file cited before it on the line, or of the file its heading names after
`§ =`; `§"Recipes"` is an unnumbered heading. As of 2026-12-15.

## Project
Worked example of the dsge plugin: one model, TANK-H, taken from its specification
(setup-dsge) to a solver (dev-solve-dsge) to a mechanism analysis (mechanisms-dsge).
Python ≥ 3.10; the solver is the package `tank_habits`.

## Graph
- **tank-habits** (`models/tank-habits/`): TANK-H, a quarterly two-agent New Keynesian
  model with external habits. Parent: the basic NK model of Galí (2015, ch. 3), Rotemberg
  form. Closest relative: Bilbiie (2008), hand-to-mouth households without habits.
  - specification → solution (complete; first order) → mechanisms (complete; Q1–Q3
    answered). Each stage records the hashes of what it was built from; all current.
- **`README.md`**: what the example is and how to reproduce it.

## tank-habits (`models/tank-habits/`)

### Model (`model.tex`)
- Ricardian households (share 1 − λ) trade bonds, own the firms and have external habits
  h·C₋₁; hand-to-mouth households (share λ) consume their labor income; a union sets the
  wage; Rotemberg pricing; Taylor rule. Shocks: technology A and monetary policy m.
- Equations, `model.tex` §5.2: (1) Ricardian Euler, (2) C^H = WN, (3) aggregation,
  (4) union wage, (5) production, (6) marginal cost, (7) Phillips curve, (8) Y = C,
  (9) Taylor rule, (10) technology, (11) monetary shock.
- Modifications from the parent, each with the switch that removes it: hand-to-mouth
  households (λ = 0), habits (h = 0).
- Calibration: β 0.99, φ 1, ε 6, ψ 58.25, λ 0.2, h 0.5, φπ 1.5, φy 0.125, ρa 0.9,
  σa 0.007, ρm 0.5, σm 0.0025; χ set so that N = 1 (1.6667).
- Names, code = symbol: `CR` = C^R, `CH` = C^H, `Pi` = Π (gross), `R`, `r` = R/Π₊₁ (ex-ante
  real rate; `rr` in the mechanisms code), `lam` = λ, `phi` = φ, shocks `eps_a`, `eps_m`.
  Units: quantities in % deviation from steady state; Π, R, r, m in annualized pp.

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

### Mechanisms (`mechanisms/`; § = `mechanisms/technical-report.md`)
- Q1, monetary tightening (+1 s.d., 100 bp): output −0.198 % on impact. The shock's own
  real-rate effect −0.217, hand-to-mouth Keynesian cross −0.132, policy's response to
  lower inflation +0.180, expected deflation −0.068. Habits add nothing on impact but
  −0.284 of the −0.711 cumulative response (§5.1).
- Q2, technology (+1 s.d., 0.7 %): output +0.297 % on impact, only because policy cuts
  the real rate; at a fixed real rate output would fall 0.700 % (§5.2, §6).
- Q3, relative to RANK (χ held fixed): monetary impact −0.198 vs −0.259 (Shapley:
  hand-to-mouth −0.064, habits +0.126); 20-quarter cumulative −0.711 vs −0.518;
  technology impact 0.297 vs 0.565, mostly habits (§7).
- Habits are the only internal propagation (root 0.444; §8). The findings hold over the
  validated ranges except at the knife edge s_H χ0 = 1 and a sign flip at φ = 5 (§10).
- Method: the model rebuilt as a DAG of 12 blocks with unknowns Y and Π
  (`mechanisms/dag/behavioral.json`), matching the solver to 6.6e-10; decompositions by
  origin and by channel; counterfactuals as modified models; Shapley values (§2, §11).
- Pipeline (`mechanisms/code/`): `behavioral_model.py` (blocks) → `analyses/` →
  `mechanisms/results/` (JSON, CSV) → `make_tables.py`, `make_figures.py` →
  `mechanisms/report/`. `run_all.py` runs it all.

### Concepts across stages
| Concept | `model.tex` | Solver (`solution/code/tank_habits/`) | Mechanisms: block (`behavioral_model.py`); channel (`shock_analysis.py`) |
|---|---|---|---|
| Ricardian Euler, habits | (1) | `equations.py`, residual euler_res | `ricardian`, rule `ricardian_rule`; `habit` |
| Hand-to-mouth consumption | (2) | `equations.py` | `hand_to_mouth`; `htm_direct`, `htm_income` (Keynesian cross) |
| Union wage | (4) | `equations.py` | `union` |
| Phillips curve | (7) | `equations.py`, residual nkpc_res | `pricing`, target nkpc |
| Taylor rule, real rate | (9) | `equations.py` | `policy`, `fisher`; `shock_rate`, `policy_inflation`, `policy_output`, `fisher` |
| Shocks | (10), (11) | `equations.py`, `calibration.py` | `SHOCKS` |
| Parent switches | `model.tex` §2 | `m.solve({"lam": 0, "h": 0})` | `SWITCHES`; `ladder.py` |

### Where to look
| To answer | Read |
|---|---|
| assumptions, timing, each agent's problem | `model.tex` §4, §9 |
| parameter values, targets, validated ranges | `solution/technical-report.md` §2.4 |
| IRFs, simulations, moments, state space: how to compute | `solution/handoff.md` §"Recipes" |
| names and units | `solution/handoff.md` §"Names and units"; `mechanisms/technical-report.md` §2 |
| expected values to check a run against | `solution/handoff.md` §"Expected results" |
| steady state, determinacy, closed forms | `solution/technical-report.md` §3.3, §3.5, §3.6 |
| how the solver works, where to change it | `solution/technical-report.md` §5, §6 |
| accuracy and verification | `solution/technical-report.md` §7, §8 |
| why a shock moves output (decompositions) | `mechanisms/technical-report.md` §5 |
| sufficient statistics (κ, multipliers, elasticities) | `mechanisms/technical-report.md` §4 |
| counterfactuals (channels cut) | `mechanisms/technical-report.md` §6 |
| what hand-to-mouth households and habits add | `mechanisms/technical-report.md` §7 |
| persistence, robustness, validation | `mechanisms/technical-report.md` §8, §10, §11 |
| analysis code; adding a question or a channel cut | `mechanisms/technical-report.md` §12 |
| decisions taken, and by whom | `solution/technical-report.md` §13; `mechanisms/technical-report.md` §14 |
| reports for human readers | `solution/report/report.pdf`, `mechanisms/report/report.pdf` |

### State
- All stages complete and current (2026-12-14); the solver has no open issues. Open in
  the mechanisms (`mechanisms/technical-report.md` §13): feedback rounds diverge, so
  decompositions are by origin; robustness is one parameter at a time plus a λ × h grid;
  the analysis is a test run by the agent that wrote the skills, with every checkpoint
  at its default.

## Commands
From this folder, in the environment where the solver is installed
(`pip install -e models/tank-habits/solution/code`):
```bash
python -m tank_habits check                            # PASS; STALE if model.tex changed
python models/tank-habits/mechanisms/code/run_all.py   # every number, table and figure (~3 min)
pytest models/tank-habits/mechanisms/code/tests
```

## Rules
- `models/<model-name>/model.tex` is the source of truth. Changing it makes the solution
  and the mechanisms stale: rerun dev-solve-dsge, then mechanisms-dsge.
- Use a solver through `models/<model-name>/solution/handoff.md` (solve-dsge); change it
  only with dev-solve-dsge.
- Never edit generated files: the mechanisms' results and the report's numbers.tex,
  tables and figures. Regenerate them with `run_all.py` (Commands), then recompile the
  PDF with `tectonic report.tex` in its folder.

<!-- project-map:sources
{
 "built": "2026-12-15",
 "sources": {
  "README.md": "ab4c54d8c77a",
  "models/tank-habits/": "21580ba60539",
  "models/tank-habits/mechanisms/": "6d2a1e45288d",
  "models/tank-habits/mechanisms/code/": "6a9ecbc789fb",
  "models/tank-habits/mechanisms/code/analyses/": "077245867e99",
  "models/tank-habits/mechanisms/code/analyses/ladder.py": "766849c46444",
  "models/tank-habits/mechanisms/code/analyses/shock_analysis.py": "cac08fe90aed",
  "models/tank-habits/mechanisms/code/behavioral_model.py": "b277d1f97682",
  "models/tank-habits/mechanisms/code/make_figures.py": "1a1a5d3d931c",
  "models/tank-habits/mechanisms/code/make_tables.py": "be8217a61864",
  "models/tank-habits/mechanisms/code/run_all.py": "d9d85c1f28d3",
  "models/tank-habits/mechanisms/code/tests/": "24e38ffa9355",
  "models/tank-habits/mechanisms/dag/behavioral.json": "099945b215b4",
  "models/tank-habits/mechanisms/report/": "49323f92d5f2",
  "models/tank-habits/mechanisms/report/report.pdf": "ddf29af290c4",
  "models/tank-habits/mechanisms/results/": "8840bfc8da35",
  "models/tank-habits/mechanisms/technical-report.md": "264a97158dda",
  "models/tank-habits/model.tex": "6564c3e7651a",
  "models/tank-habits/solution/": "8120b9f7ab74",
  "models/tank-habits/solution/code/": "b816613505ab",
  "models/tank-habits/solution/code/tank_habits/": "59eefa785b72",
  "models/tank-habits/solution/code/tank_habits/__main__.py": "7e260f805302",
  "models/tank-habits/solution/code/tank_habits/calibration.py": "8b336438305e",
  "models/tank-habits/solution/code/tank_habits/dsge_toolkit.py": "b5d7312c9f17",
  "models/tank-habits/solution/code/tank_habits/equations.py": "e9c26dceea07",
  "models/tank-habits/solution/code/tank_habits/first_order.py": "f02211afc09b",
  "models/tank-habits/solution/code/tank_habits/solution.py": "8c63d409e950",
  "models/tank-habits/solution/code/tank_habits/steady_state.py": "c8a9812e0a4c",
  "models/tank-habits/solution/handoff.md": "7a70b77f6083",
  "models/tank-habits/solution/report/report.pdf": "f3783671c61e",
  "models/tank-habits/solution/technical-report.md": "56f550366192"
 }
}
-->
<!-- project-map:end -->
