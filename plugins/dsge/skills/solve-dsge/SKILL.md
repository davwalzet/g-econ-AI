---
name: solve-dsge
description: Uses the solver that dev-solve-dsge built for a DSGE model to produce results - impulse responses, simulations, moments, steady states under other parameter values, policy functions, plots and tables, and inputs for estimation such as state-space matrices or simulated data. Use whenever the user wants numbers, figures or experiments from a DSGE model in models/ that already has a solution/handoff.md, e.g. "plot the IRFs to a TFP shock", "simulate 500 quarters", "what happens to inflation if beta is 0.98", "give me the state-space form for my Kalman filter". If the model has no solver yet, or the task needs a new solution method, new equations or changes to the solver code, use dev-solve-dsge instead; if the model is not specified yet, use setup-dsge.
---

# Using a DSGE solver

This skill uses an existing solver; it does not build or change one. The dev-solve-dsge
skill built the solver and wrote a guide for you: `models/<model-name>/solution/handoff.md`.
Your job is to be a reliable user: run the solver as the handoff documents it, check what
it returns, save results so they can be reproduced, and stop when a task goes beyond
what the handoff covers.

## Workflow

1. **Find the model and its handoff.** Look for `models/*/solution/handoff.md`. If the
   user's model has none, stop and tell the user that the model needs a solver first
   (the dev-solve-dsge skill). If several models fit the request, ask which one.
2. **Read the handoff completely** before running anything. It gives the environment, the
   commands, the names and units of variables, shocks and parameters, the expected
   results, and the solver's limits. For questions about how the model or the solver
   works, read the sections of `technical-report.md` the handoff points to, and say that
   your answer comes from there.
3. **Set up and run the check**, with the commands in the handoff's "Setup and check"
   section: activate the environment, then `python -m <package> check`. If it prints FAIL
   or STALE, stop and tell the user what it printed. Do not try to repair the solver.
4. **Map the request onto the handoff's recipes.** Use names exactly as the handoff lists
   them. If the request mentions a variable, shock, parameter or method that is not
   listed, ask the user what they mean instead of guessing; if it is really missing, the
   task needs dev-solve-dsge.
5. **Write a script, then run it.** Put each task in its own folder
   `models/<model-name>/results/<YYYY-MM-DD>-<short-task-name>/` containing:
   - `run.py`: the script that produces every output (fixed seeds);
   - the outputs: CSV for numbers, PDF and PNG for figures;
   - `README.md`: the request, the method, the parameter values that differ from the
     defaults, the files, and any warnings.
   Running `run.py` again must reproduce every output.
6. **Check the results** (next section) before you report them.
7. **Report**: the answer in plain words (the main numbers, or what the figure shows),
   with units, the method and any changed parameters, the file paths, and every warning.

## Checking results

- No NaN or infinite values anywhere.
- At default parameters, the steady state and impulse responses match the handoff's
  "Expected results". If they don't, the usual causes are a wrong name, sign, size or
  unit: recheck those before anything else.
- Impulse responses return toward zero by the end of the horizon; simulations do not
  explode.
- Read `sol.info["warnings"]` (and the command line's warnings) after every solve, and
  pass every warning on to the user.
- Parameters outside the handoff's validated ranges: the solver may still run, but its
  accuracy was not checked there. Say so in the report.

## Rules

- Use the solver only through the interface the handoff documents. Do not edit anything
  under `solution/`: code, reports, handoff or manifest.
- Use the default method unless the user asks for another method listed in the handoff.
  When comparing methods, use the same parameters, shocks and horizon for each.
- Change only the parameters the user asked to change, and record their values.
- If the solver raises an error, report it with its message. Do not loosen tolerances,
  change numerical settings or edit the code to make it pass. Errors such as
  `IndeterminacyError` or `SteadyStateError` describe the model at those parameters;
  they are results, not bugs.
- In loops over parameter values or estimation draws, catch `SolverError` for each value,
  record the failure (in estimation, treat it as a rejected draw, e.g. a log-likelihood
  of minus infinity) and continue; list the failures in the report.
- Always state units (e.g. "% deviation from steady state", "annualized percentage
  points") and shock sizes (in standard deviations unless the handoff says otherwise).

## Figures

- Impulse responses: one panel per variable, horizon on the x axis in model periods
  (quarters or years, as the handoff says), units on the y axis, a zero line, a title
  naming the shock and its size. When comparing methods or parameter values, use one
  color per method or value, consistently, and dash the first-order solution.
- Save every figure as PDF and PNG, and the plotted numbers as CSV next to it.
- If the dataviz skill is available, read it before drawing the first chart.

## When to hand back to dev-solve-dsge

Stop and tell the user that the task needs the dev-solve-dsge skill, saying what you found
and what is missing, when:

- the model has no handoff, or `check` fails or reports STALE;
- the task needs a variable, shock, parameter, equation or solution method the handoff
  does not list, or a change to the model;
- results contradict the handoff's expected results at default parameters after you
  rechecked names, signs, sizes and units;
- the solver fails at default parameters, or at parameters inside the validated ranges.
