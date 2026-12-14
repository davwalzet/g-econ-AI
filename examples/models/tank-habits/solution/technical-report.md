# TANK-H: technical report on the solution

> For agents and developers working on the solver. Read it fully before changing code.
> Specification: `models/tank-habits/model.tex` (sha256 `6564c3e7651a`; the copy this
> solution was built from is `model-snapshot.tex`). Code: `code/`. Human report:
> `report/report.pdf` (source `report/report.tex`; compiled with Tectonic 0.17.0). Usage
> guide for solve-dsge: `handoff.md`. Status: `manifest.json`. Last updated: 2026-12-14.

## 0. Status at a glance

| Concept | Method (API name) | Status | Default | Accuracy | Solve time |
|---|---|---|---|---|---|
| Steady state | `closed_form` | verified | yes | max residual 2.2e-16 | < 1 ms |
| First order | `first_order` | verified | yes | QZ vs sequence space 2.8e-17; analytical vs FD Jacobians 1.4e-10 | about 5 ms (first call in a process about 0.1 s: sympy compilation) |

Known limitations: first order only; jointly high λ and h make the equilibrium
indeterminate (section 10).

## 1. Scope (the solution brief)

- Purpose: study the transmission of monetary policy and technology shocks with small
  shocks; the downstream user is mechanisms-dsge. Defaults accepted for the end-to-end
  test (no user interview).
- Target rung: first-order perturbation (rung 2). The steady state alone (rung 0) misses
  dynamics; higher orders (rung 3) add risk effects that the questions do not need.
- Inputs: every parameter, within validated ranges (2.4); the shock processes.
- Outputs: impulse responses, simulations, theoretical moments, the state-space form,
  responses to announced innovation paths (`transition`).
- Language and environment: Python 3.14 with numpy, scipy, sympy, pandas, matplotlib,
  pytest (pinned in `code/pyproject.toml`).
- Accuracy targets: steady-state residual below 1e-12; QZ and sequence-space impulse
  responses agree to 1e-10.

## 2. The model as solved

### 2.1 Economics in brief
A New Keynesian model with Ricardian households (share 1 − λ, external habit h) and
hand-to-mouth households (share λ, consume labor income), a union that sets the wage at
the average marginal rate of substitution, Rotemberg pricing, and a Taylor rule. Shocks:
technology (AR(1)) and monetary policy (AR(1)). Parent: Galí (2015, ch. 3); closest
relative: Bilbiie (2008).

### 2.2 Equilibrium conditions as implemented
All eleven conditions are in `code/tank_habits/equations.py: residuals_symbolic()`, in
model.tex's order, as residuals in the code variables (logs of positive variables, m in
levels). Forms used:

| model.tex | Residual in the code | Computational DAG block |
|---|---|---|
| (1) Euler | βR(C^R − hC_{−1})/((C^R_{+1} − hC)Π_{+1}) − 1 | euler |
| (2) hand-to-mouth | log C^H − log W − log N | hand_to_mouth |
| (3) aggregation | C − (1−λ)C^R − λC^H (levels) | aggregation |
| (4) union | log W − log χ − φ log N − log(C − hC_{−1}) | union |
| (5) production | log Y − log A − log N | production |
| (6) marginal cost | log MC − log W + log A | marginal_cost |
| (7) Phillips curve | (Π−1)Π − (ε/ψ)(MC − (ε−1)/ε) − β(Y_{+1}/Y)(Π_{+1}−1)Π_{+1} | phillips |
| (8) goods market | log Y − log C | goods_market |
| (9) Taylor rule | log R + log β − φπ log Π − φy(log Y − log Ȳ) − m | policy |
| (10), (11) shocks | log A − ρ_a log A_{−1} − σ_a ε^a; m − ρ_m m_{−1} − σ_m ε^m | exogenous |

### 2.3 Variables

| Symbol | Code name | Meaning | Type | Predetermined | Code units | Output units | Steady state (default) |
|---|---|---|---|---|---|---|---|
| C^R | `CR` | Ricardian consumption | control | no | log | % dev. | 1.041667 |
| C^H | `CH` | hand-to-mouth consumption | control | no | log | % dev. | 0.833333 |
| C | `C` | aggregate consumption | state (C_{t−1}) | yes, through the habit | log | % dev. | 1 |
| Y | `Y` | output | control | no | log | % dev. | 1 |
| N | `N` | hours | control | no | log | % dev. | 1 |
| W | `W` | real wage | control | no | log | % dev. | 0.833333 |
| MC | `MC` | real marginal cost | control | no | log | % dev. | 0.833333 |
| Π | `Pi` | gross inflation | control | no | log | annualized pp (400 × log dev.) | 1 |
| R | `R` | gross nominal rate | control | no | log | annualized pp | 1.010101 |
| A | `A` | technology | exogenous state | yes | log | % dev. | 1 |
| m | `m` | policy shock | exogenous state | yes | level | annualized pp (400 × m) | 0 |
| r | `r` | ex-ante real rate (derived: R − E_tΠ_{t+1}) | derived | — | — | annualized pp | — |

### 2.4 Parameters

| Symbol | Code name | Meaning | Default | Source or target | External / internal | Admissible range | Validated range |
|---|---|---|---|---|---|---|---|
| β | `beta` | discount factor | 0.99 | 4% annual real rate | external | (0, 1) | [0.98, 0.995] |
| φ | `phi` | inverse Frisch elasticity | 1 | standard | external | > 0 | [0.2, 5] |
| χ | `chi` | weight of hours | None → MC/(1 − h) = 1.6667 | N = 1 | internal unless given | > 0 | — |
| ε | `epsilon` | elasticity of substitution | 6 | 20% markup | external | > 1 | [3, 11] |
| ψ | `psi` | Rotemberg cost | 58.25 | (ε−1)/ψ = Calvo slope with θ = 0.75 | external | > 0 | [10, 200] |
| λ | `lam` | hand-to-mouth share | 0.2 | Bilbiie (2008) range | external | [0, 1) | [0, 0.3] |
| h | `h` | external habit | 0.5 | moderate habit | external | [0, 1) | [0, 0.7] |
| φπ | `phi_pi` | Taylor: inflation | 1.5 | Taylor (1993) | external | any | [1.1, 3] |
| φy | `phi_y` | Taylor: output | 0.125 | 0.5 annualized | external | ≥ 0 | [0, 0.5] |
| ρ_a, σ_a | `rho_a`, `sigma_a` | technology | 0.9, 0.007 | standard | external | | [0, 0.99], [0, 0.05] |
| ρ_m, σ_m | `rho_m`, `sigma_m` | policy shock | 0.5, 0.0025 | Galí (2015, ch. 3) | external | | [0, 0.9], [0, 0.01] |

Validated ranges are one parameter at a time, others at defaults. Jointly, high λ and
high h are indeterminate (section 10).

### 2.5 Shocks

| Symbol | Code name | Process | Std. dev. | Variable it enters |
|---|---|---|---|---|
| ε^a | `eps_a` | log A_t = ρ_a log A_{t−1} + σ_a ε^a_t | σ_a = 0.007 | A |
| ε^m | `eps_m` | m_t = ρ_m m_{t−1} + σ_m ε^m_t | σ_m = 0.0025 (1 pp annualized) | Taylor rule |

### 2.6 Conventions
C_{t−1} is last period's aggregate consumption (the habit stock). Gross rates; R_t is
known at t and pays in t + 1. Output units: 100 × log deviation for quantities; 400 × log
deviation for Π, R and m (annualized percentage points); r = 400(log R_t − E_t log
Π_{t+1}) − 400 log R_ss. Shock sizes in standard deviations. Variable order in the code
vectors: CR, CH, C, Y, N, W, MC, Pi, R, A, m.

### 2.7 Deviations from model.tex
None.

## 3. Analytical results

### 3.1 Verification of the equilibrium conditions
Conditions re-derived from the problems in model.tex: the Euler equation from the
Ricardian Lagrangian; the union's average MRS aggregates exactly because utility is
logarithmic and the habit stock is common; the Rotemberg first-order condition with
owners discounting at β gives (7). No discrepancies.

### 3.2 Stationarization
Not applicable: no trends.

### 3.3 Steady state
At Π = 1: (7) gives MC = (ε−1)/ε; (6) with A = 1 gives W = MC; (9) gives R = 1/β; (8),
(5): C = Y = N; (4): W = χ(1−h)N^{1+φ}, so N = [MC/(χ(1−h))]^{1/(1+φ)}; (2): C^H = MC·N;
(3): C^R = N(1 − λMC)/(1 − λ). Unique; interior for h < 1, λ < 1. Code:
`steady_state.py: steady_state_levels()`.

### 3.4 Calibration
χ = MC/(1 − h) gives N = 1 (`calibration.py: resolve()`), unless χ is passed explicitly.
Percent responses do not depend on χ: χ only scales the steady-state quantities
(test `test_percent_responses_do_not_depend_on_chi`).

### 3.5 Dynamics
Determinacy (numerical, bisection on the QZ root count): φπ > 0.99272 at the defaults,
the same bound as the three-equation formula κ_y(φπ − 1) + (1 − β)φy > 0; λ < 0.4 when
h = 0, exactly where λ·MC·(2 + φ) = 1 (hand-to-mouth income elasticity 2 + φ times their
consumption share: Bilbiie's inverted aggregate-demand logic); λ < 0.3444 at h = 0.5; h <
0.7891 at λ = 0.2.

### 3.6 Special cases with closed-form solutions
λ = 0, h = 0: the three-equation model. For the policy shock, y_t = −(1 − βρ_m)Λ m_t and
π_t = −κ_y Λ m_t with κ_y = (ε−1)(1+φ)/ψ and Λ = 1/[(1−βρ_m)(1 − ρ_m + φy) + κ_y(φπ −
ρ_m)] (Galí 2015, ch. 3). Test: `test_rank_special_case_matches_gali_closed_form`
(agreement 1e-12).

### 3.7 How each result was verified

| Result | Method | Test or script | Outcome |
|---|---|---|---|
| Steady state | residuals at defaults and four other calibrations | `test_steady_state_residual` | < 1e-12 |
| Jacobians | analytical (sympy) vs central finite differences | `test_jacobians_analytical_vs_finite_differences` | 1.4e-10 |
| RANK closed form | closed form vs solver | `test_rank_special_case_matches_gali_closed_form` | 1e-12 |
| χ invariance | held fixed vs recalibrated | `test_percent_responses_do_not_depend_on_chi` | 1e-10 |

## 4. Computational DAGs

Dynamics: exogenous A, m; unknowns C^R, Π, Y; targets euler_res (1), nkpc_res (7),
agg_res (3). Spec: `dag/dynamic.json`; text: `dag/dynamic.txt`; Mermaid:
`dag/dynamic.mmd`; causal structure: `dag/structure.txt` (one simultaneous block of 9
equations). The code evaluates the eleven conditions directly as residuals
(`equations.py`); the DAG documents their structure. Block to equation:
production (5), goods_market (8), union (4), marginal_cost (6), hand_to_mouth (2),
policy (9), euler (1), phillips (7), aggregation (3).

## 5. Algorithms

### 5.1 Steady state (`closed_form`)
Section 3.3.

### 5.2 First-order perturbation (`first_order`)
- **Idea**: linearize f(y_{t−1}, y_t, E_t y_{t+1}, ε_t) = 0 at the steady state and solve
  A x_{t−1} + B x_t + C E_t x_{t+1} + D ε_t = 0 for x_t = P x_{t−1} + Q ε_t.
- **Algorithm**: (1) resolve parameters and χ; (2) closed-form steady state; (3)
  evaluate the sympy-compiled Jacobians (compiled once per process); (4) QZ of the
  companion pencil with Blanchard–Kahn counting (`dsge_toolkit.solve_first_order`).
- **Settings**: qz_criterium 1 + 1e-6 (roots counted as stable below it).
- **Failure modes**: `IndeterminacyError` (passive policy; λ or h too high),
  `NoStableSolutionError`.
- **References**: Klein (2000); Sims (2002).

## 6. Code map

### 6.1 Files
```
code/tank_habits/__init__.py      solver contract (default_params, metadata, steady_state,
                                  available_methods, solve, calibrated_params)
code/tank_habits/__main__.py      CLI: check, info, steady-state, irf, simulate
code/tank_habits/calibration.py   defaults, metadata, chi calibration (resolve)
code/tank_habits/equations.py     conditions (1)-(11) once; compiled Jacobians
code/tank_habits/steady_state.py  closed-form steady state
code/tank_habits/first_order.py   the first_order method
code/tank_habits/solution.py      Solution: irf, simulate, moments, state_space, transition
code/tank_habits/accuracy.py      verification measures
code/tank_habits/dsge_toolkit.py  vendored, unmodified
code/scripts/run_benchmarks.py    results/accuracy.json, irf_*.csv, moments.csv
code/scripts/make_figures.py      report/figures/irf-*.{pdf,png}
code/tests/test_solver.py         14 fast tests (run by check)
```

### 6.2 How a solve runs
`m.solve(params)` → `first_order.solve` → `calibration.resolve` (defaults, validation,
χ) → `steady_state_levels` → `equations.jacobians` (cached compiled sympy functions) →
`dsge_toolkit.solve_first_order` → `Solution`.

### 6.3 The solver contract as implemented
Standard contract. Extras: `calibrated_params(params)`; `sol.transition(paths, horizon)`
for innovation paths in standard deviations (anticipated entries allowed);
`sol.state_space()` also returns `units` and `output_scale`; the derived output `r`.

### 6.4 How to change things
- Calibration: `calibration.py: DEFAULTS`; rerun `scripts/run_benchmarks.py` and
  `make_figures.py`.
- Add an equation or variable: `steady_state.py: VARIABLES` and `steady_state_levels`,
  `equations.py` (residual, label), `solution.py` (units, descriptions), the DAG spec,
  tests, both reports.
- Add a shock: `equations.py: SHOCKS` and the residual of its process, `calibration.py`,
  `solution.py` docs, `__init__.metadata`.

## 7. Verification

| Test | What it checks | Tolerance | Status |
|---|---|---|---|
| test_toolkit_selftest | vendored toolkit | its own | pass |
| test_steady_state_residual (5 cases) | closed form | 1e-12 | pass |
| test_jacobians_analytical_vs_finite_differences | sympy Jacobians | 1e-7 | pass |
| test_blanchard_kahn_and_sequence_space_cross_check | determinacy, QZ vs stacked system | 1e-10 | pass |
| test_rank_special_case_matches_gali_closed_form | special case | 1e-12 | pass |
| test_units_and_shock_sizes | units, r | 1e-12 | pass |
| test_percent_responses_do_not_depend_on_chi | calibration of χ | 1e-10 | pass |
| test_transition_equals_irf_for_a_surprise | sequence-space API | 1e-10 | pass |
| test_moments_and_simulation | moments vs simulation | 25% | pass |
| test_errors | names, indeterminacy | — | pass |

How to run: `python -m tank_habits check` (about 3 s).

## 8. Accuracy and benchmarks

`results/accuracy.json`: at the defaults, steady-state residual 2.2e-16, analytical vs
finite-difference Jacobians 1.4e-10, QZ vs sequence space 2.8e-17, matrix-quadratic
residual 9.2e-16, largest stable root 0.9 (technology). Over 50 random draws from the
validated ranges (all parameters jointly), 44 solve with the same accuracy (worst: 7.3e-10
for the Jacobians) and 6 are indeterminate, all with high λ and h.

## 9. Method comparison
Not applicable: one method.

## 10. Validity and limits
Verified in the validated ranges one at a time. Determinacy fails jointly for high λ and
h (section 3.5); `IndeterminacyError` is raised. First order: no risk effects, no
asymmetries.

## 11. Reproduction
```
python -m venv .venv && source .venv/bin/activate   # Python >= 3.10
pip install -e models/tank-habits/solution/code
python -m tank_habits check
python models/tank-habits/solution/code/scripts/run_benchmarks.py
python models/tank-habits/solution/code/scripts/make_figures.py
```
Each takes a few seconds.

## 12. Open issues and next steps
None open.

## 13. Decision log

| Date | Decision | Alternatives considered | Reason | Decided by |
|---|---|---|---|---|
| 2026-12-14 | target rung: first order | second order | small-shock mechanisms | default accepted (test run) |
| 2026-12-14 | analytical Jacobians (sympy) | finite differences | accuracy; FD as cross-check | agent |
| 2026-12-14 | χ calibrated unless given | always calibrated | the mechanism ladder needs "held fixed" | agent |

## 14. Changelog

| Date | Change | Sections affected |
|---|---|---|
| 2026-12-14 | first version | all |
| 2026-12-14 | Report compiled (Tectonic 0.17.0). In the report: section 5 explains the method before the algorithm; floats stay in their section; the DAG figure is redrawn by the updated `dag.py`, which routes edges around the nodes. No result changed. | header, 12 |

## 15. References
Bilbiie, F. O. (2008), JET 140(1), 162–196. Galí, J. (2015), Monetary Policy, Inflation,
and the Business Cycle, 2nd ed. Klein, P. (2000), JEDC 24(10), 1405–1423. Sims, C. A.
(2002), Computational Economics 20(1–2), 1–20.
