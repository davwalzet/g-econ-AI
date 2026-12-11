# Output layout, solver contract and conventions

Read in step 6, and whenever you change the layout or the interface. Contents: 1. Layout ·
2. Environment · 3. The solver contract · 4. Conventions · 5. manifest.json · 6. Tests
and the check command

## 1. Layout

```
models/<model-name>/
├── model.tex                    input from setup-dsge
└── solution/
    ├── manifest.json            status and pointers (section 5)
    ├── model-snapshot.tex       copy of the model.tex this solution was built from
    ├── technical-report.md      pillar 2
    ├── handoff.md               pillar 4
    ├── dag/                     DAG specs (*.json) and renderings (*.txt, *.mmd)
    ├── results/                 numbers behind the reports: accuracy.json, comparison.json, *.csv
    ├── report/                  pillar 3
    │   ├── report.tex
    │   ├── report.pdf
    │   └── figures/             *.pdf for LaTeX, *.png for Markdown, dag-*.tex
    └── code/                    pillar 1
        ├── pyproject.toml       package metadata, pinned dependencies
        ├── <package>/           model name with underscores, e.g. rbc_basic
        │   ├── __init__.py      exports the solver contract
        │   ├── __main__.py      command line: check, info, steady-state, irf, simulate
        │   ├── calibration.py   default parameters, targets and inversions, metadata
        │   ├── equations.py     equilibrium conditions once, labelled with model.tex numbers; DAG blocks
        │   ├── steady_state.py
        │   ├── dsge_toolkit.py  vendored from this skill's scripts/
        │   ├── first_order.py
        │   ├── <method>.py      one module per further method, e.g. global_time_iteration.py
        │   ├── solution.py      the Solution class every method returns
        │   └── accuracy.py
        ├── scripts/             run_benchmarks.py, make_figures.py, build_report.sh
        └── tests/               pytest
```

Add a `.gitignore` for build artifacts (`__pycache__`, LaTeX auxiliary files, virtual
environments). Keep `report.pdf`, figures and results: they are deliverables.

## 2. Environment

- Default: Python ≥ 3.10 with numpy, scipy, pandas, matplotlib and pytest, plus sympy if
  derivatives are symbolic. Pin versions in `pyproject.toml`.
- Reuse the project's environment if there is one (`.venv`, conda, uv). Otherwise propose
  a `.venv` at the project root. Install the package in editable mode
  (`pip install -e models/<model-name>/solution/code`) so `python -m <package>` works from
  anywhere.
- Ask before installing anything system-wide: a TeX distribution, Julia, Octave.
- In another language, keep the layout, the contract's verbs and the check command, and
  say in the handoff how to run them.

## 3. The solver contract

solve-dsge, run by a smaller model, and the later stages of the plugin use only this
interface. Keep its names and meanings exactly. Put model-specific extras beside it and
document them in the handoff.

```python
import <package> as m

m.default_params()                  # dict: parameter -> default value
m.metadata()                        # {"variables": {name: {description, units, ...}},
                                    #  "shocks": {name: {description, std}},
                                    #  "parameters": {name: {description, default,
                                    #                        range, validated}}}
                                    # range: admissible; validated: where accuracy was checked
m.steady_state(params=None)         # dict: variable -> steady-state level; params: overrides
m.available_methods()               # list of dynamic solution methods, the default first
                                    # (empty if the brief is the steady state only)
m.solve(params=None, method=None)   # -> Solution; method=None: the default method of the
                                    # brief's target concept

sol.irf(shock, horizon=40, size=1.0)
        # DataFrame: index t = 0..horizon-1, one column per variable, in output units.
        # size in standard deviations of the shock. Nonlinear methods: generalized
        # impulse response from the stochastic steady state unless initial= is given.
sol.simulate(periods, seed=0, burn_in=1000)   # DataFrame, output units
sol.moments()       # DataFrame: mean, std, first autocorrelation, correlation with
                    # output; theoretical where available, else from a simulation whose
                    # length and seed are recorded in sol.info
sol.info            # dict: method, settings, solve time, accuracy summary, warnings (list)
```

Optional, where the method supports it (the handoff says which):

```python
sol.transition(paths, horizon)  # response to given exogenous paths {name: array}; announced
                                # (anticipated) paths allowed; sequence space or perfect foresight
sol.policy(variable, **state)   # policy function at given state values (global methods)
sol.state_space()               # first order: dict(P, Q, names, shock_names, steady_state)
                                # for x_t = P x_{t-1} + Q eps_t
sol.accuracy()                  # accuracy measures (Euler errors, ...) at these parameters
```

Errors: raise the subclasses of `SolverError` defined in `dsge_toolkit`:
`SteadyStateError`, `IndeterminacyError`, `NoStableSolutionError`, `RankConditionError`,
`ConvergenceError`, each with a message that says what failed and what to try. Re-export
them from the package, so users can catch `<package>.SolverError`. Unknown parameter, variable or
shock names raise `ValueError` listing the valid names: a typo must never pass silently.
Never return a solution that failed a check without saying so: raise, or add the problem
to `sol.info["warnings"]`.

Command line, `python -m <package> COMMAND`:

```
check                                         environment, staleness, fast tests: PASS or FAIL
info                                          methods, variables, shocks, parameters, units
steady-state [--set NAME=VALUE ...] [--json]
irf --shock NAME [--horizon H] [--size S] [--method M] [--set NAME=VALUE ...] --out FILE.csv
simulate --periods N [--seed S] [--method M] [--set NAME=VALUE ...] --out FILE.csv
```

## 4. Conventions

- **Names**: code names transliterate model.tex's notation (β → `beta`, K_t → `K`); the
  technical report's variable table maps symbol, code name, meaning and units. Each
  equation in the code carries its model.tex number, e.g. `eq_04_euler`.
- **Timing**: say how the code dates stocks, e.g. `K` is end-of-period capital chosen at
  t, so production uses `K(-1)`.
- **Units of outputs**: variables that are always positive in % deviation from steady
  state, 100·log(x/x_ss); rates (interest, inflation) in percentage-point deviations,
  annualized if the model is quarterly. Say which for each variable in `metadata()`.
- **Shock sizes** in standard deviations.
- **Randomness**: numpy Generators with explicit seeds, so the same inputs give the same
  outputs.
- **Speed**: if estimation is planned, make the path from parameters to solution fast:
  lambdify symbolic expressions once, cache what does not depend on parameters, never
  re-derive inside a solve.

## 5. manifest.json

Keep it current after every step: later runs of this skill and solve-dsge read it first.

```json
{
  "model": "rbc-basic",
  "model_tex_sha256": "sha256 of the model.tex this solution was built from",
  "status": "complete",
  "updated": "2026-12-11",
  "brief": {
    "purpose": "precautionary saving under large TFP shocks",
    "target": "global",
    "inputs": "all parameters within validated ranges; TFP persistence and volatility",
    "outputs": "IRFs, simulations, moments, policy functions",
    "downstream": "study; no estimation planned",
    "accuracy_target": "Euler errors below 1e-4 on the ergodic set"
  },
  "language": "python",
  "package": {"path": "code", "import": "rbc_basic", "check": "python -m rbc_basic check"},
  "solutions": [
    {"concept": "steady_state", "method": "closed_form", "status": "verified", "default": true},
    {"concept": "first_order", "method": "first_order", "status": "verified", "default": true,
     "accuracy": {"stable_roots": "8 of 8", "qz_vs_sequence_space": 1e-15}},
    {"concept": "global", "method": "global_time_iteration", "status": "verified",
     "default": true, "proposed_by": "agent", "solve_seconds": 2.4,
     "accuracy": {"euler_log10_max": -5.9, "euler_log10_mean": -7.1}},
    {"concept": "global", "method": "global_vfi", "status": "verified", "default": false,
     "proposed_by": "user", "solve_seconds": 48.0,
     "accuracy": {"euler_log10_max": -4.8, "euler_log10_mean": -6.0}}
  ],
  "comparison": "time iteration is the default: more accurate at 1/20 of the time (technical report, section 9)",
  "documents": {"technical_report": "technical-report.md", "report": "report/report.pdf",
                "handoff": "handoff.md", "dag": ["dag/dynamic.json"]},
  "steps_done": ["read", "status", "brief", "analytics", "dag", "methods", "code",
                 "verification", "reports"],
  "open_issues": []
}
```

- `status`: `in-progress` until step 9, then `complete`.
- `solutions[].method`: for dynamic concepts, the name `m.solve(method=...)` accepts; for
  the steady state, how it is computed (`closed_form`, `brentq`, ...). `status` is
  `verified`, `implemented` (not yet verified) or `failed`. One default per concept; the
  default of the brief's target concept is what `m.solve()` uses.
- `steps_done` lets an interrupted run resume; `open_issues` lists what the next run or
  the user must know.
- `python3 <skill-dir>/scripts/solution_status.py models/<model-name> --hash` prints the
  hash of model.tex.

## 6. Tests and the check command

The pytest suite in `code/tests/` holds the checks of the verification ladder that run in
seconds. Long accuracy runs live in `code/scripts/run_benchmarks.py`, with results in
`solution/results/`. Include the vendored toolkit's self-test (`dsge_toolkit.selftest()`).

`python -m <package> check` must: verify that the dependencies import; compare the hash
of model.tex with the manifest and print STALE if they differ; run the fast tests; print
PASS or FAIL with the reason; exit non-zero on failure. Locate model.tex, manifest.json
and the tests relative to the package's own file (`Path(__file__)`), not the working
directory. solve-dsge runs `check` before every task, so keep it under about a minute.
