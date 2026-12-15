---
name: dev-solve-dsge
description: Builds, runs and documents the solution of a DSGE model that setup-dsge has specified in models/MODEL-NAME/model.tex. Settles which solution the user needs (steady state, perfect-foresight transitions, first-order or higher-order perturbation, global), derives what is tractable analytically, draws the model's computational DAG, implements numerical methods alongside any method the user proposes and compares them, and delivers a solver codebase, an exhaustive technical report for AI agents, a compiled LaTeX report for humans and a handoff for solve-dsge. Use when the user asks to solve, calibrate, linearize or perturb a DSGE model, compute its steady state, solve it globally, choose, change or compare solution methods, or extend or fix an existing solver; also when a specified model has no solver yet. If no model.tex exists, use setup-dsge first; if a solver exists and the user only wants outputs from it (IRFs, simulations, moments, plots, inputs for estimation), use solve-dsge.
---

# Developing the solution of a DSGE model

This plugin takes a DSGE model through four stages: setting it up, solving it, studying it
and estimating it. This skill covers the second stage. It builds everything needed to
solve one model, runs it, verifies it, and documents it for people and for other agents.
It starts from `models/<model-name>/model.tex`, which setup-dsge wrote, and it is done
when the solve-dsge skill, run by a smaller model, can use the solver without help.

## What this skill delivers

Everything goes into `models/<model-name>/solution/`:

| Pillar | Path | Written for | Purpose |
|---|---|---|---|
| Codebase | `code/` | anyone running the model | Solves the model for given parameters and exogenous inputs, through a fixed interface, the solver contract |
| Technical report | `technical-report.md` | an agent with empty context | Makes its reader an expert on the solution: every derivation, decision, algorithm, file, test and number. Later agents will modify and extend the solver from it, so after the code it is the most important output |
| Human report | `report/report.tex`, compiled to `report.pdf` | economists | The analytical results, the DAG, the algorithm, and benchmarks against first order with accuracy measures |
| Handoff | `handoff.md` | the smaller model running solve-dsge | Short: how to run the solver reliably, names and units, guardrails |

Alongside them: `manifest.json` (machine-readable status, read first by every later run),
`model-snapshot.tex` (the model.tex the solution was built from), `dag/` and `results/`.
[references/outputs.md](references/outputs.md) fixes the layout, the solver contract and
the conventions. All four pillars exist for every solution; their length scales with the
brief, so a steady-state-only solution has short ones.

## Principles

- **The specification is the source of truth.** Solve the model in model.tex, not a
  variant. If it is wrong, incomplete or ambiguous, say so and propose a fix. Change
  model.tex only with the user's agreement, in setup-dsge's template, because every
  later stage reads it.
- **Analytical before numerical.** Derive in closed form whatever is tractable:
  optimality conditions, steady state, calibration, determinacy conditions, special-case
  solutions. Each closed form removes an unknown, a tolerance and a failure mode from the
  numerics, and becomes a test for them. Verify every derivation, symbolically or by
  residuals, before code relies on it.
- **Climb the ladder one rung at a time.** Steady state, then first order, then the
  target. Each rung is the benchmark, initial guess and test for the next. Whenever the
  target is above the steady state, build the first-order solution too, even if the user
  asked only for a global solution: it is well understood, almost always available (in
  the sequence space if not in the state space), and it is the benchmark every nonlinear
  result is compared with.
- **One source of truth in the code.** Code each equilibrium condition once, labelled
  with its equation number in model.tex, and derive everything else from it: residual
  checks, Jacobians, the residuals the nonlinear methods drive to zero. Copies of
  equations drift apart.
- **Numbers, not adjectives.** Every claim about accuracy or agreement in a report is a
  number produced by code in the codebase.
- **Write as you go.** The run is long and the context will be compacted; files survive,
  memory does not. Write derivations and decisions into the technical report as you make
  them, and update manifest.json after each step.
- **Ask at decision points, work autonomously between them.** The user decides the
  solution concept, the calibration and the methods. Ask a few questions at a time and
  propose a default for each, as setup-dsge does; don't ask again about what the user's
  request already settles. Don't ask permission for routine engineering.

## Workflow

Steps 3 to 5 end at checkpoints with the user. Keep a todo list of the steps. Run commands
from the project root; `<skill-dir>` stands for this skill's directory, so the bundled
scripts are at `<skill-dir>/scripts/`.

### 1. Find and read the model

- Find the model folder under `models/`. If the request does not make clear which model
  is meant and there are several, ask. If the model the user means has no `model.tex`,
  say so and use the setup-dsge skill first; come back here once the specification is
  confirmed.
- Read model.tex completely, every section, before anything else. Its timing
  conventions, assumptions and parameter table matter as much as its equilibrium
  conditions.
- Audit it for solvability and list every problem:
  - as many equilibrium conditions as endogenous variables, each condition numbered;
  - the stock-timing convention used consistently, predetermined variables identified;
  - every shock process fully specified (persistence, volatility, distribution);
  - stationarity: trend growth or unit roots need a stationary version first (step 4);
  - every parameter has a meaning, and a value or a calibration target (settled in step 3);
  - ambiguities: sign and units of shocks, whether a constraint always binds, timing of
    policy rules.

  Raise specification problems together, each with a proposed fix (first principle).

### 2. Check for existing solution resources

Run `python3 <skill-dir>/scripts/solution_status.py models/<model-name> --diff` (standard
library only). It reports what `solution/` holds, what the manifest records, which deliverables
exist, and whether model.tex changed since the solution was built.

- **No solution yet**: go to step 3.
- **Current solution**: read manifest.json and the technical report fully before anything
  else; they were written for this moment. Tell the user what exists (concepts, methods,
  accuracy, open issues) and ask what they want now: a higher rung, another method, a
  fix, a recalibration. Extend the existing infrastructure. Rebuild only if the user
  wants that, and never delete working code or reports without their go-ahead.
- **Stale solution** (model.tex changed): summarize the diff in economic terms, say which
  parts of the solution it affects (analytics, code, tests, reports), and propose an
  update plan.
- **Interrupted run** (status `in-progress`): check the files behind `steps_done`, then
  resume after the last finished step.

Whenever you update an existing solution, keep all four pillars consistent with the new
state: they describe the current solution, and the history goes into the decision log and
the changelog.

### 3. Settle the solution concept (checkpoint)

Read [references/solution-concepts.md](references/solution-concepts.md). The ladder:

| Rung | Solution | Answers | Misses |
|---|---|---|---|
| 0 | Deterministic steady state(s) | long-run levels, comparative statics, calibration | dynamics |
| 1 | Perfect-foresight transitions | large one-time or announced changes, transitions between steady states | risk |
| 2 | First-order perturbation | impulse responses and moments for small shocks, determinacy, likelihood via the Kalman filter | risk effects, welfare, asymmetries |
| 3 | Higher-order perturbation, pruned | risk premia, precautionary effects, welfare rankings, volatility shocks | large shocks, kinks |
| 4 | Global | strong nonlinearity, occasionally binding constraints with precautionary effects, large shocks, state dependence | nothing, but cost grows fast with the number of states |

1. Ask what the solution is for: the questions, the outputs (impulse responses, moments,
   welfare, simulations, likelihood), the shocks and their size, and the later stages
   (estimation needs fast, robust solves). Users rarely think in rungs; locate the need
   from the purpose.
2. Propose the lowest rung that answers it: what the rung below would miss, what the rung
   above would add, and at what cost. For occasionally binding constraints, say whether a
   piecewise-linear treatment suffices or a global one is needed.
3. Settle the practical scope with defaults: which parameters and exogenous inputs must
   be changeable, and over which ranges; values for parameters model.tex leaves open
   (literature values or steady-state targets, with sources); the language (default:
   Python with numpy and scipy); accuracy and speed targets.

Record the result as the solution brief in manifest.json and in the technical report's
scope section, and have the user confirm it before step 4.

### 4. Derive analytically and draw the DAG (checkpoint)

Read [references/analytics-and-dag.md](references/analytics-and-dag.md). In this order,
as far as it is tractable:

1. Re-derive the equilibrium conditions from the agents' problems in model.tex and
   compare them with the listed ones; a mismatch is a specification issue.
2. Make the model stationary if it has trends.
3. Steady state: in closed form if possible; otherwise reduced to as few unknowns as
   possible, ideally one solved by bracketing. Establish existence, and uniqueness or all
   steady states.
4. Calibration: invert the steady state, so that targets pin down the internally
   calibrated parameters.
5. Dynamics: determinacy conditions where derivable; special cases with closed-form
   solutions, which become tests; for small models, the linearized system.
6. Verify each result (sympy, or residuals at random parameter draws) and write the
   derivation into the technical report.
7. Draw the computational DAG, as in the sequence-space literature: blocks that map
   inputs to outputs, the unknowns the solver guesses, the targets it drives to zero, the
   exogenous inputs. Write it as a JSON spec in `solution/dag/`, then validate and render
   it with `<skill-dir>/scripts/dag.py`; it must pass. Draw one for the dynamics, and one for the
   steady state unless that is in closed form.

Checkpoint: show the user the closed-form results, what is left for numerics (the DAG's
unknowns and targets), the DAG, and any specification issues, together with step 5's
proposal when there is one.

### 5. Choose the numerical methods (checkpoint)

If everything in the brief is in closed form, there is nothing to choose: go to step 6,
where the code evaluates the closed forms.

Otherwise read [references/methods.md](references/methods.md) and choose a method for each
numerical task: steady state, first order, the target rung. For anything beyond the
catalog (unusual constraints, many states, recent methods) search the literature and read
the primary sources you rely on.

1. Propose your method: why it fits this model (number of states, smoothness,
   constraints, speed), the alternatives you considered and why you did not pick them, the
   expected accuracy and cost, and references.
2. Ask whether the user has a method they want to use or compare. If they do, ask them to
   put a reference in `added-resources/` (a paper, notes, code, or any example that shows
   the method in broad strokes) or to upload one. Read it fully, then restate the method
   in your own words, including the numerical choices it leaves open, and have the user
   confirm.
3. Implement the user's method alongside yours, and compare the two in step 7. If they
   are the same method, implement it once. If you think the user's method does not fit
   the model, explain why with specifics; if they still want it, implement it and let the
   comparison show the difference.

Record each choice, the alternatives and the reasons in the decision log.

### 6. Build the codebase

Read [references/outputs.md](references/outputs.md): it fixes the layout, the solver
contract and the conventions that solve-dsge relies on.

- **Environment**: reuse the project's environment if it has one; otherwise create a
  virtual environment and pin dependencies. Ask before installing anything system-wide,
  such as a TeX distribution.
- **Order**: build in this order, and test each piece before the next relies on it:
  1. parameters and calibration (the brief, step 4's inversions);
  2. the equilibrium conditions, once, as DAG blocks;
  3. the steady state, with its residual check;
  4. the first-order solution: copy `<skill-dir>/scripts/dsge_toolkit.py` into the
     package (QZ solution with Blanchard-Kahn diagnostics, sequence-space impulse
     responses as a cross-check, perfect-foresight paths, error types; its self-test must
     pass there). Assemble its residual function from the DAG blocks
     (analytics-and-dag.md, section 7). Take Jacobians analytically (sympy) or by
     automatic differentiation; use finite differences only to cross-check them;
  5. the target method, and the user's method if any, sharing equations, calibration
     and output format;
  6. the solver contract: the Python API and the `check` command;
  7. the tests: the fast checks of the verification ladder, run by `check`.
- **Debug on coarse settings, then refine.** Run long computations in the background and
  log them.

### 7. Verify, benchmark and compare

Read [references/accuracy-and-comparison.md](references/accuracy-and-comparison.md).
Produce every number and figure with scripts in the codebase: numbers in
`solution/results/`, figures in `solution/report/figures/`.

- Verify each rung: steady-state residuals; Blanchard-Kahn diagnostics; first order
  cross-checked between the state-space and sequence-space solutions; special cases
  against their closed forms.
- Measure the accuracy of every nonlinear solution: Euler-equation errors on the domain
  and along simulations, and sensitivity to the numerical settings.
- Benchmark the target against first order: impulse responses for small and large shocks
  of both signs, policy functions, moments, deterministic vs stochastic steady state.
- Compare the user's method with yours on the same calibration, shocks and accuracy
  measures, plus run time and robustness. Decide which becomes the default, and why.

Fix a failed check before writing anything up. If it cannot be fixed, say so plainly in
the reports and to the user. Never loosen a test to make it pass.

### 8. Write the reports, the handoff and the manifest

- **Technical report**, from
  [references/technical-report-template.md](references/technical-report-template.md).
  When it is complete, reread it as an agent with no context would: could you change the
  calibration, add a shock or swap the method from it alone? Fill every gap you find.
- **Human report**, from [references/report-template.tex](references/report-template.tex):
  analytical results, the DAG (`dag.py --tikz`), the algorithm, results,
  benchmarks, accuracy, comparison. Compile it (`latexmk -pdf report.tex`, or
  `tectonic report.tex`), fix every error and warning that affects the output, and look
  at the PDF before calling it done. If no TeX distribution is installed, ask the user
  whether to install one; until then, deliver the .tex and say that the PDF is missing.
- **Handoff**, from [references/handoff-template.md](references/handoff-template.md):
  short, and every command in it run exactly as written, since a smaller model will copy
  it verbatim.
- **Manifest and snapshot**: set manifest.json to its final state (status `complete`,
  solutions, defaults, the hash of model.tex from `solution_status.py --hash`) and copy
  model.tex to `model-snapshot.tex`.

### 9. Wrap up

Run the package's `check` and `solution_status.py` one last time. Then tell the
user, briefly: what was solved and how, the key accuracy numbers, the verdict of the
comparison, where each pillar is, the open issues, and that solve-dsge can now produce
outputs from the solver.

If the project's CLAUDE.md has a project map (between `<!-- project-map:start -->` and
`<!-- project-map:end -->`), refresh it with the build-master-md skill, since the
solution changed. If there is none, offer to build one.
