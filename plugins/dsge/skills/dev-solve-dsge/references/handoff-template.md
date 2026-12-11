<!--
Template for solution/handoff.md (dev-solve-dsge, step 8).

The reader is a smaller model running the solve-dsge skill. It must use the solver
reliably, not understand it. So:
- Keep it under about 150 lines. Link to technical-report.md sections for anything deeper.
- Every command and code block must have been run exactly as written, from the project
  root, after activating the environment. The reader will copy them verbatim.
- Use exact names (API, variables, shocks, parameters) and always give units.
- Give numbers the reader can check its results against (section "Expected results").
Replace every <...> and remove these comments.
-->

# <Model name>: solver handoff

How to use the solver of `models/<model-name>`. It does not explain how the solver works:
for that, read `technical-report.md` (cited by section below).

## The model in brief

<Two or three sentences: what the model is, its shocks, its frequency (quarterly or
annual).>

## Solutions available

| Method (API name) | Concept | Default | Solve time | Accuracy | Use it for |
|---|---|---|---|---|---|
| `<first_order>` | <first-order perturbation> | <yes / no> | <5 ms> | <exact to first order> | <IRFs, moments, estimation> |

## Setup and check

```bash
<command that activates the environment, e.g. source .venv/bin/activate>
python -m <package> check
```

`check` must print PASS. If it prints FAIL or STALE, stop: the solver needs dev-solve-dsge.

## Names and units

Variables:

| Name | Meaning | Output units |
|---|---|---|
| `<Y>` | <output> | <% deviation from steady state> |

Shocks:

| Name | Meaning | Std. dev. |
|---|---|---|
| `<eps_z>` | <technology shock> | <0.007> |

Parameters you may change:

| Name | Meaning | Default | Validated range |
|---|---|---|---|
| `<beta>` | <discount factor> | <0.99> | <[0.97, 0.995]> |

Outside the validated range the solver may work, but its accuracy was not checked: warn
the user.

## Recipes

```python
import <package> as m

ss = m.steady_state()                                # steady state, levels
ss_alt = m.steady_state(params={"<beta>": <0.98>})   # with a parameter changed

sol = m.solve()                                      # default method
irf = sol.irf("<eps_z>", horizon=40)                 # DataFrame, output units, 1 std. dev.
sim = sol.simulate(1000, seed=0)                     # DataFrame
mom = sol.moments()                                  # DataFrame
print(sol.info["warnings"])                          # must be checked and reported
```

<Method-specific recipes, each run and checked, e.g.:>
<- comparing methods: sol_lin = m.solve(method="first_order") ...>
<- responses to an announced path: sol.transition({...}, horizon=...)>
<- policy functions: sol.policy("<c>", k=..., z=...)>
<- state space for estimation: sol.state_space()>

Command line, for quick results without Python:

```bash
python -m <package> irf --shock <eps_z> --horizon 40 --out irf.csv
```

## Expected results (sanity anchors)

- Default steady state: <Y = ..., C/Y = ..., ...>
- <Shock>: <variable> <rises> on impact by about <x> <units> under <method>; <...>
- Responses return to the steady state within about <N> periods.

If your results differ at default parameters, you are probably using a wrong name, sign,
size or unit: recheck before reporting.

## Errors and what to do

| Error or warning | Meaning | What to do |
|---|---|---|
| `SteadyStateError` | no steady state at these parameters | report it; try values inside the validated range only if the user agrees |
| `IndeterminacyError` / `NoStableSolutionError` | no unique stable solution at these parameters | report it; it is a property of the model there, not a bug |
| `ConvergenceError` | the nonlinear solver did not converge | report it; do not change solver settings |
| `ValueError` with a list of valid names | a name is wrong | use a name from the list |
| <model-specific> | | |

## Limits: hand back to dev-solve-dsge when

- the task needs a variable, shock, parameter, equation or method that is not listed here;
- `check` fails or reports STALE;
- results contradict the expected results above at default parameters;
- <model-specific limits, e.g. shocks larger than 4 standard deviations leave the
  domain of the global solution>.

More detail: model and calibration (technical report §2), methods (§5), accuracy (§8),
validity limits (§10).
