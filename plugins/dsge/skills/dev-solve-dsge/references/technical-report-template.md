<!--
Template for solution/technical-report.md (dev-solve-dsge, step 8; start filling it in at step 3).

The reader is an AI agent with an empty context, about to change, extend or debug the
solver. After reading this report alone, without the conversation that produced it, the
reader must understand the solution as well as you do now. So:
- Be complete and explicit: every derivation step, every numerical setting with its value
  and the reason for it, every file. Write "eq. (4) of model.tex", "code/rbc_basic/
  steady_state.py: solve_ss()", "1e-10", never "as discussed", "the usual way" or "small".
- Describe the current state. History goes in the decision log and the changelog.
- Prefer tables and lists to prose wherever the content is a set of facts.
- Length follows content: a large model gets a long report. There is no upper limit.
Replace every <...>, keep the section numbers (other documents cite them), write "None"
or "Not applicable: <reason>" rather than deleting a section, and remove these comments.
-->

# <Model name>: technical report on the solution

> For agents and developers working on the solver. Read it fully before changing code.
> Specification: `models/<model-name>/model.tex` (sha256 `<first 12 characters>`; the
> copy this solution was built from is `model-snapshot.tex`). Code: `code/`. Human
> report: `report/report.pdf`. Usage guide for solve-dsge: `handoff.md`. Status:
> `manifest.json`. Last updated: <date>.

## 0. Status at a glance

| Concept | Method (API name) | Status | Default | Accuracy | Solve time |
|---|---|---|---|---|---|
| <steady state> | <closed_form> | <verified> | <yes> | <max residual 1e-15> | <1 ms> |

Known limitations, one line each: <...>

## 1. Scope (the solution brief)

<Purpose and questions; target rung and why; what the rungs below would miss; inputs that
may vary (parameters with validated ranges, shock processes, exogenous paths); outputs;
downstream use and speed needs; language and environment; accuracy targets. Say which
items the user decided and which were defaults the user accepted.>

## 2. The model as solved

### 2.1 Economics in brief
<Ten lines at most: agents, frictions, shocks, ancestry (parent and closest relative, with
sources, as in model.tex).>

### 2.2 Equilibrium conditions as implemented
<Every condition in LaTeX, in model.tex's numbering, each with: the code location
(file:function), the form used in the code if it differs (logs, stationary variables,
rearranged), and the DAG block it belongs to.>

### 2.3 Variables

| Symbol | Code name | Meaning | Type | Predetermined | Code units / transform | Output units | Steady state (default) |
|---|---|---|---|---|---|---|---|
| <$K_t$> | <`K`> | <capital, end of period t> | <endogenous state> | <yes> | <log level> | <% dev. from ss> | <10.53> |

### 2.4 Parameters

| Symbol | Code name | Meaning | Default | Source or calibration target | External / internal | Admissible range | Validated range |
|---|---|---|---|---|---|---|---|
| <$\beta$> | <`beta`> | <discount factor> | <0.99> | <4% annual real rate> | <internal> | <(0, 1)> | <[0.97, 0.995]> |

### 2.5 Shocks

| Symbol | Code name | Process | Std. dev. | Variable it enters |
|---|---|---|---|---|

### 2.6 Conventions
<Timing (stock dating), what is known when, gross vs net rates, annualization, units of
outputs, sign conventions of shocks, ordering of variables in the code's vectors.>

### 2.7 Deviations from model.tex
<None, or each deviation with the reason and the user's agreement.>

## 3. Analytical results

### 3.1 Verification of the equilibrium conditions
<How the conditions were re-derived; discrepancies found and how they were resolved.>

### 3.2 Stationarization
<Transformations (table: original, stationary, transformation) and the stationary
system, or "Not applicable: no trends".>

### 3.3 Steady state
<Derivation step by step, ending in closed forms or in the reduced system: its unknowns,
equations, bracket or initial guess, and solver. Existence, uniqueness or all steady
states, and the parameter restrictions for an interior steady state.>

### 3.4 Calibration
<Each internally calibrated parameter as a function of its target (formula), and the
targets' values and sources.>

### 3.5 Dynamics
<Linearized system if derived; determinacy conditions; analytical signs of key
responses.>

### 3.6 Special cases with closed-form solutions
<Each case: parameter values, closed form, and the test that uses it.>

### 3.7 How each result was verified
| Result | Method (sympy / random draws / finite differences) | Test or script | Outcome |
|---|---|---|---|

## 4. Computational DAGs

<For each DAG (steady state, dynamics, global as applicable): purpose; exogenous inputs;
unknowns; targets; why these unknowns; spec file path. Then the text summary from
dag.py and the Mermaid diagram:>

```text
<output of dag.py --text>
```

```mermaid
<output of dag.py --mermaid>
```

<Mapping from blocks to code functions:>

| Block | Code function | Equations |
|---|---|---|

## 5. Algorithms

<One subsection per method actually implemented (steady state, first order, target
method, user's method), each with:>

### 5.<n> <Method name> (`<API name>`)
- **Idea and equations solved**: <the residual equations, the approximating family>
- **Algorithm**: <numbered pseudo-code precise enough to reimplement>
- **Numerical settings**:

  | Setting | Value | Reason |
  |---|---|---|
  | <grid for k> | <15 Chebyshev nodes on [0.8 k_ss, 1.2 k_ss]> | <covers ergodic set ± margin> |

- **Initial guess and convergence criterion**: <...>
- **Complexity and run time**: <...>
- **Failure modes and remedies**: <seen or expected, with what to do>
- **References**: <...>

## 6. Code map

### 6.1 Files
<Tree of code/ with one line per file.>

### 6.2 How a solve runs
<Call chain of m.solve(...) for each method: function by function, with what is cached.>

### 6.3 The solver contract as implemented
<Exact signatures of the API and CLI, extras beyond the standard contract, errors raised
and when.>

### 6.4 How to change things
- **Change the calibration**: <file, function, what else to rerun>
- **Add or change a parameter**: <...>
- **Add a shock**: <...>
- **Add an equation or variable**: <every place that must change, including the DAG spec, tests and reports>
- **Add a solution method**: <the interface to implement, where to register it, which tests to add>
- **Regenerate figures, results and the report**: <commands>

## 7. Verification

| Test | What it checks | Tolerance | Status |
|---|---|---|---|

How to run: <`python -m <package> check`; `pytest code/tests`; long runs in `scripts/`>.

## 8. Accuracy and benchmarks

<Numbers with file paths of figures (report/figures/...) and data (results/...):
steady-state residuals; Blanchard-Kahn roots; first-order cross-check; Euler-equation
errors (max and mean, grid and ergodic set); refinement study; benchmark against first
order (impulse responses, policy functions, moments, deterministic vs stochastic steady
state); run times.>

## 9. Method comparison

<Only if two methods were implemented; otherwise "Not applicable: <reason>". Setup;
accuracy-cost results table; robustness; verdict and the default chosen, with reasons.>

## 10. Validity and limits

<Parameter regions where the solution was verified; where it fails (indeterminacy, no
steady state, non-convergence) with the error raised; numerical caveats; what was not
verified.>

## 11. Reproduction

<Environment (Python and package versions), commands to rebuild everything from scratch
(environment, tests, benchmarks, figures, report), and how long each takes.>

## 12. Open issues and next steps

<...>

## 13. Decision log

| Date | Decision | Alternatives considered | Reason | Decided by |
|---|---|---|---|---|
| <2026-12-11> | <target rung: global> | <first order; second order> | <precautionary saving is the question> | <user> |

## 14. Changelog

| Date | Change | Sections affected |
|---|---|---|

## 15. References

<Full citations for every paper and method used.>
