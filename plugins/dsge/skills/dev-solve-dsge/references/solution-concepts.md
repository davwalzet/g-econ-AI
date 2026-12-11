# Choosing the solution concept

Read in step 3. Contents: 1. The ladder · 2. Locating the user's need · 3. Feasibility
and cost · 4. When first order is not available · 5. What lower rungs give higher ones ·
6. The solution brief

## 1. The ladder

The backbone is: deterministic steady state < first-order perturbation < global solution.
Two intermediate rungs often answer the question at a fraction of the cost of a global
solution, so offer them explicitly.

0. **Deterministic steady state(s).** All variables when shocks sit at their means and
   nothing changes. Answers long-run questions and comparative statics, and is what
   calibration targets. A model can have several: an active Taylor rule with a zero
   lower bound has a second, deflationary one (Benhabib, Schmitt-Grohé and Uribe 2001).
1. **Perfect-foresight transitions.** Exact nonlinear paths after an unexpected ("MIT")
   shock or an announced change, solved over a long horizon. Captures nonlinearity in
   the dynamics (large shocks, transitions between steady states, a constraint binding
   for a while along a known path), but not risk: agents act as if the future were certain.
2. **First-order perturbation.** Linear approximation around the steady state: impulse
   responses, second moments, variance decompositions, determinacy, and the state-space
   form the Kalman filter needs. Certainty equivalent: the variance of shocks does not
   affect decisions, and responses are symmetric and proportional to the shock.
3. **Higher-order perturbation.** Second order adds a constant risk correction
   (precautionary saving, average risk premia, the gap between deterministic and
   stochastic steady states) and is the minimum for welfare comparisons. Third order adds
   time-varying risk premia and the effects of volatility shocks. Simulate the pruned
   system (Kim, Kim, Schaumburg and Sims 2008; Andreasen, Fernández-Villaverde and
   Rubio-Ramírez 2018). Still local: unreliable for large shocks and kinks.
4. **Global solution.** Policy or value functions over a whole region of the state space.
   Needed for strong nonlinearity, occasionally binding constraints whose possible future
   incidence changes behavior today (precautionary saving near a borrowing limit, the
   deflationary bias near the zero lower bound), large shocks such as disasters, state
   dependence, and the global analysis of multiple equilibria. Cost rises steeply with
   the number of state variables.

Occasionally binding constraints cut across the ladder. Piecewise-linear methods (OccBin,
Guerrieri and Iacoviello 2015; DynareOBC, Holden 2023) handle them at close to first-order
cost but ignore the precautionary effect of the constraint possibly binding in the future;
a global solution captures it.

## 2. Locating the user's need

Ask what the solution is for, not which rung the user wants; then map the answer.

| The user wants to... | Minimum rung |
|---|---|
| compare long-run levels, do comparative statics, calibrate | 0 |
| study a large permanent change (a reform) or a transition between steady states | 1 |
| study an announced (anticipated) change | 1, or 2 with news shocks in the sequence space |
| get impulse responses and business-cycle moments for ordinary-sized shocks | 2 |
| estimate with a likelihood (Kalman filter), or by matching impulse responses or moments | 2 (speed matters) |
| analyze determinacy, e.g. the Taylor principle | 2 |
| rank policies by welfare | 3 (second order) or 4. First order gives spurious rankings (Kim and Kim 2003) unless a correct linear-quadratic approximation is used (Benigno and Woodford 2012) |
| explain average risk premia, precautionary saving, the stochastic steady state | 3 (second order) or 4 |
| study time-varying risk premia or volatility shocks | 3 (third order; Fernández-Villaverde, Guerrón-Quintana, Rubio-Ramírez and Uribe 2011) or 4 |
| study asymmetries, state dependence, large shocks, disasters | 4 (3 with care) |
| handle a constraint that binds only sometimes (zero lower bound, borrowing limit, irreversible investment, downward wage rigidity) | piecewise linear if its precautionary effects are second order for the question; 4 otherwise |
| estimate a nonlinear model | 3 or 4 with a particle filter, or moment-based estimation: say that this is expensive |

Features that push the answer up the ladder: strong curvature far from the steady state,
high volatility, kinks and non-differentiabilities, rare large shocks, endogenous default
or other discrete choices (which only global methods handle).

Put the proposal to the user in this shape: "For <purpose> you need <rung>, because
<reason>. <Lower rung> would miss <what>. <Higher rung> would add <what> at a cost of
<what>. I propose <rung>, with the first-order solution as its benchmark."

## 3. Feasibility and cost

Count the state variables: endogenous states plus exogenous states. Rough guides:

| Method | Practical size | Time per solve |
|---|---|---|
| First-order perturbation | hundreds of variables | milliseconds |
| Second- or third-order perturbation | tens to about a hundred variables | milliseconds to seconds |
| Perfect foresight (stacked Newton) | hundreds of variables, hundreds of periods | seconds |
| Global, tensor-product grids | up to 3–4 states | seconds to minutes |
| Global, Smolyak or sparse grids | up to roughly 10–20 states | minutes |
| Global, simulation-based or deep learning | tens to hundreds of states | minutes to hours |

If the brief includes estimation, every likelihood evaluation solves the model: a
first-order solve fits inside a Metropolis-Hastings loop, a global solve usually does
not. Say so when you propose.

## 4. When first order is not available

The first-order solution almost always exists, in the state space or in the sequence
space. The exceptions, and what to do:

- **No unique deterministic steady state**, e.g. unit roots, or an incomplete-markets
  small open economy whose steady-state bond holdings are indeterminate. Stationarity
  devices (Schmitt-Grohé and Uribe 2003: debt-elastic interest rate, endogenous discount
  factor, portfolio adjustment costs) change the model: propose one to the user and route
  the change through setup-dsge.
- **Steady state at a kink**: a constraint binding at the steady state with a zero
  multiplier, or a zero lower bound binding in steady state. Linearize within the regime
  that holds at the steady state and say so; the other regime needs a piecewise-linear or
  global method.
- **Indeterminacy or nonexistence at the calibration**: report the determinacy region;
  compute sunspot solutions (Lubik and Schorfheide 2003) only if the user wants them.
- **Portfolio choice**: steady-state portfolios are indeterminate at first order; use
  the approach of Devereux and Sutherland (2011) or Judd and Guu (2001).
- **Non-differentiable conditions at the steady state** (max, abs): smooth them only with
  the user's agreement.

In these cases say why first order is unavailable, record it in the decision log, and
propose the closest valid benchmark.

## 5. What lower rungs give higher ones

- The steady state is the point of approximation for perturbation, the terminal condition
  for transitions, and the center of a global solution's domain.
- The first-order solution supplies initial guesses for global policy functions, the
  domain (the ergodic set of a linear simulation, widened), the Newton Jacobian for
  perfect-foresight transitions, and the benchmark: as shocks shrink, every nonlinear
  solution must approach it. A disagreement there is a bug.
- It also tests the code of the equilibrium conditions early: a sign error usually shows
  up as a failed Blanchard-Kahn count or implausible impulse responses, long before it
  would be found in a global solution.

## 6. The solution brief

Record the outcome of step 3 in manifest.json (`brief`) and in the technical report's
scope section:

- purpose and questions; the target rung and why; what the rungs below would miss;
- inputs that may vary: parameters with the ranges over which the solution must work,
  shock processes, exogenous paths;
- outputs needed (impulse responses, moments, simulations, welfare, likelihood inputs);
- downstream use (study, estimation and by which method) and the speed it needs;
- language and environment;
- calibration: each parameter's value with its source, or the target it is chosen to hit;
- accuracy targets, e.g. Euler-equation errors below 1e-4 on the ergodic set (an error of
  $1 per $10,000 of consumption).
