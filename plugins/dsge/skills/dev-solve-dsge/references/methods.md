# Numerical methods

Read in step 5. Contents: 1. How to choose · 2. Steady state · 3. Perfect-foresight
transitions · 4. First order · 5. Higher-order perturbation · 6. Occasionally binding
constraints · 7. Global methods · 8. Expectations and shocks · 9. Libraries · 10. Beyond
this catalog · 11. Implementing a method from the user's reference

## 1. How to choose

Decide per task, from the model's features:

- the number of state variables (endogenous plus exogenous) and of shocks;
- smoothness: kinks, constraints, discrete choices, non-differentiable conditions;
- how far from the steady state the solution must be accurate (shock sizes, volatility);
- the speed needed per solve (estimation needs many solves);
- what must be produced: policy functions, impulse responses, simulated moments, a
  likelihood.

Prefer the simplest method that meets the brief's accuracy target, well-tested library
routines for standard components, and methods with published accuracy benchmarks on
similar models: Aruoba, Fernández-Villaverde and Rubio-Ramírez (2006) compare methods on
the growth model, Kollmann, Maliar, Malin and Pichler (2011) on multi-country models. The
survey of Fernández-Villaverde, Rubio-Ramírez and Schorfheide (2016, Handbook of
Macroeconomics vol. 2) is the general reference; Judd (1998), Heer and Maußner (2009) and
Miranda and Fackler (2002) are textbooks.

## 2. Steady state

| Situation | Method |
|---|---|
| closed form | evaluate it; nothing numerical |
| one unknown | bisection or Brent (`scipy.optimize.brentq`) on a bracket from the economics |
| several unknowns | Newton or Powell's hybrid method (`scipy.optimize.root`) with an analytical Jacobian, positive unknowns in logs, initial guess from a closed-form special case |
| fragile convergence | continuation in parameters from a special case with a known solution |
| possibly several steady states | scan the reduced equations on a wide grid, polish each root, report all |

Calibration targets enter as extra equations, with the internally calibrated parameters
as extra unknowns, unless they were inverted in closed form.

## 3. Perfect-foresight transitions

- **Stacked-time Newton**: unknown paths over T periods, the conditions at every t as one
  system with a sparse block-tridiagonal Jacobian (Juillard 1996, the algorithm behind
  Dynare's perfect-foresight solver; the same idea as Newton's method in the sequence
  space, Auclert, Bardóczy, Rognlie and Straub 2021). `dsge_toolkit.perfect_foresight`
  implements full Newton and quasi-Newton (steady-state Jacobian, fast for moderate
  shocks), with a line search and homotopy in the shock size.
- **Terminal condition**: the initial or new steady state at T. Choose T so that results
  do not move when T grows by half.
- **Large shocks**: full Newton with homotopy in the shock size.
- **Stochastic simulations without risk effects**: extended path (Fair and Taylor 1983).

## 4. First order

**State space (QZ).** Blanchard and Kahn (1980); Klein (2000); Sims (2002); the
matrix-quadratic form of Uhlig (1999); what Dynare does is described in Villemot (2011).
Delivers x_t = P x_{t-1} + Q ε_t, hence impulse responses, simulations, theoretical
moments (a Lyapunov equation), the state-space form for the Kalman filter, and initial
guesses for global methods. Counting stable roots (the Blanchard-Kahn conditions) detects
indeterminacy and nonexistence. `dsge_toolkit.solve_first_order` implements it from the
Jacobians of f(y_{t-1}, y_t, y_{t+1}, ε_t).

**Sequence space.** Auclert, Bardóczy, Rognlie and Straub (2021). Responses to whole
paths of shocks, X = G Z with G = −H_U⁻¹ H_Z from the DAG's Jacobians. Natural for
anticipated (news) shocks, for DAG-structured models and for heterogeneous-agent blocks;
the likelihood can be computed from the moving-average representation. A truncated
system can be invertible even when the model is indeterminate, so check determinacy with
the root count or the winding-number criterion (Auclert, Rognlie and Straub 2023,
superseded by Auclert, Majic, Rognlie and Straub 2025, "Determinacy and large-scale
solutions in the sequence space"). `dsge_toolkit.irf_sequence_space` solves the stacked
system without DAG reduction, which is fast for representative-agent models.

**Recommendation.** For representative-agent models, use the QZ solution as the primary
one and the sequence-space responses as an independent check: they must agree to about
1e-10. With heterogeneous-agent blocks, use the sequence-space Jacobian method (the
`sequence-jacobian` package).

**Alternative.** Linear time iteration (Rendahl 2017, published in Economica in 2025 as
"A transparent approach to solving linear rational expectation models"): simple and fast
for large systems.

**Derivatives.** Analytical (sympy, lambdified to numpy) or automatic differentiation
(JAX); finite differences (`dsge_toolkit.jacobians_fd`) only as a cross-check, unless
nothing else is available, and then say so in the reports.

## 5. Higher-order perturbation

- Second order: Schmitt-Grohé and Uribe (2004); a formulation without tensors in Gomme
  and Klein (2011). Third order and the pruned state space with closed-form moments:
  Andreasen, Fernández-Villaverde and Rubio-Ramírez (2018). Pruning: Kim, Kim, Schaumburg
  and Sims (2008); theory in Lombardo and Uhlig (2018). Higher orders: Levintal (2017).
- Needs second and third derivatives: sympy or automatic differentiation.
- Always simulate the pruned system. Report the stochastic steady state and the ergodic
  mean next to the deterministic steady state.
- Welfare: add the value function as a variable, solve to second order (Schmitt-Grohé and
  Uribe 2007), and report consumption equivalents, conditional on a stated starting point
  or unconditional.
- Hybrids: Taylor projection (Levintal 2018); perturbation for rare disasters
  (Fernández-Villaverde and Levintal 2018).
- Cross-checks: Dynare (MATLAB or Octave) or MacroModelling.jl (Julia) compute
  perturbations to high order; use one if it is installed.

## 6. Occasionally binding constraints

| Method | Captures | Misses | References |
|---|---|---|---|
| Piecewise linear, guess and verify the regime sequence | the constraint along a path, at near first-order cost | precautionary effects of the constraint possibly binding later | Guerrieri and Iacoviello (2015), OccBin |
| Perfect foresight with complementarity conditions | exact nonlinear paths with the constraint | risk | Holden (2023), DynareOBC; or a Fischer-Burmeister function inside stacked Newton |
| Global, with multipliers or complementarity | everything | nothing, at a cost | Christiano and Fisher (2000); Fernández-Villaverde, Gordon, Guerrón-Quintana and Rubio-Ramírez (2015) for the zero lower bound |
| Global, endogenous grid with a borrowing limit | borrowing constraints, efficiently | | Carroll (2006); Mendoza and Villalvazo (2020), FiPIt |

Occasionally binding constraints can create multiple equilibria: check existence and
uniqueness (Holden 2023 gives conditions for perfect-foresight solutions).

## 7. Global methods

Approximate the policy (or value) functions on a domain of the state space so that the
equilibrium conditions hold at chosen points, or on average along simulations.

| Method | Best for | Notes | References |
|---|---|---|---|
| Value function iteration, with Howard improvement | non-smooth problems, discrete choices, default | robust, slow; interpolate between grid points | Judd (1998); Arellano (2008) for default |
| Time iteration on the Euler equation | smooth models with few states | converges reliably from the first-order guess | Coleman (1990) |
| Endogenous grid method | one endogenous state, invertible Euler equation, borrowing limits | no root finding, so fast | Carroll (2006) |
| Projection: Chebyshev polynomials and collocation | smooth models with 1–3 states | spectral accuracy with few nodes | Judd (1992) |
| Smolyak sparse grids | smooth models with roughly 3–20 states | anisotropic grids, adaptive domains | Krueger and Kubler (2004); Judd, Maliar, Maliar and Valero (2014) |
| Adaptive sparse grids | kinks in several dimensions | | Brumm and Scheidegger (2017) |
| Simulation-based (GSSA, parameterized expectations) | higher dimensions; accurate on the ergodic set only | needs numerically stable regressions | Judd, Maliar and Maliar (2011); den Haan and Marcet (1990) |
| Simultaneous transition and policy function iteration (GDSGE toolbox) | implicit laws of motion (wealth shares), incomplete markets, crises | MATLAB toolbox | Cao, Luo and Nie (2023) |
| Deep learning | many states, heterogeneity | tuning and accuracy control are the hard part | Maliar, Maliar and Winant (2021); Azinovic, Gaegauf and Scheidegger (2022) |

Choices to make, and to record with their values in the technical report:

- **Domain**: from the ergodic set of a long first-order simulation, widened (e.g. ±4
  standard deviations, and at least ±20% around the steady state for endogenous states);
  then check that nonlinear simulations stay inside it.
- **Initial guess**: the first-order policy functions.
- **What to approximate**: a function that is smooth (consumption, or the conditional
  expectation in the Euler equation, rather than a kinked variable), in logs or levels as
  its curvature suggests.
- **Convergence**: the sup-norm change of the policy between iterations below a
  tolerance (e.g. 1e-9, relative), with damping if iterations oscillate; and the
  residuals at the solution.
- **Refinement**: increase grid size or polynomial order until the reported statistics
  stop moving, and show that in the report.

## 8. Expectations and shocks

- Continuous shocks: Gauss-Hermite quadrature for one or two Gaussian shocks; monomial
  rules for several (Judd, Maliar and Maliar 2011).
- Markov chains for AR(1) processes: Rouwenhorst for persistent processes (Kopecky and
  Suen 2010); Tauchen (1986); Tauchen and Hussey (1991).
- State how each shock is approximated (e.g. a 7-state Rouwenhorst chain) and test the
  sensitivity of results to the number of nodes.

## 9. Libraries

- **Python**: numpy; scipy (`linalg.ordqz`, `optimize`, `sparse`, `interpolate`); sympy
  (derivatives and code generation); numba or JAX (speed, automatic differentiation);
  quantecon (Markov chains, quadrature); `sequence-jacobian` (sequence-space Jacobians,
  steady-state calibration, heterogeneous agents); `interpolation` (EconForge).
- **Julia**: MacroModelling.jl (perturbation to third order, symbolic steady states);
  SolveDSGE.jl (perturbation and projection).
- **MATLAB or Octave**: Dynare (perturbation to high order, perfect foresight, OccBin
  since version 5); GDSGE (global).

Use libraries for standard components and write the model-specific code yourself. A
toolbox in another language, if installed, is a cross-check, not the implementation: the
codebase stays in the language of the brief.

## 10. Beyond this catalog

Search the literature (web search, then the primary sources) when the model has a feature
this catalog does not cover, for example regime switching (Foerster, Rubio-Ramírez,
Waggoner and Zha 2016), recursive preferences, learning, endogenous default, heterogeneous
agents with aggregate risk (Krusell and Smith 1998; Reiter 2009; Auclert et al. 2021), or
continuous time; when the state dimension is beyond the table in solution-concepts.md; or
when the user asks for recent methods. Prefer peer-reviewed, widely used methods with
public replication code, and read the source you implement rather than a summary of it.

## 11. Implementing a method from the user's reference

Identify the components of the algorithm: the approximating family, the grid or
simulation, the residual it drives to zero, the update, the stopping rule. List what the
reference leaves open and choose those settings yourself, stating them when you restate
the method to the user. Implement it as its own module that shares the equations,
calibration, steady state and output interface with the other methods, and test it with
the same checks. If the reference includes code, read it fully and use it to cross-check
your implementation on a case where both apply.
