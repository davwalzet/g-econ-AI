# Verification, accuracy and comparison

Read in step 7 (and in step 6, to write the tests). Contents: 1. Verification ladder ·
2. Accuracy measures · 3. Benchmarking against first order · 4. Comparing two methods ·
5. Figures and tables · 6. Reporting honestly

## 1. Verification ladder

Write these as tests in the codebase, in this order; each check assumes the ones above it
pass. Tolerances are defaults: tighten or justify looser ones in the technical report.

| Level | Check | Pass if |
|---|---|---|
| Calibration | the steady state reproduces every calibration target | error < 1e-10 |
| Steady state | max residual of all steady-state conditions (relative for large variables) | < 1e-10 |
| | closed form vs numerical solver, where both exist, at random parameter draws | < 1e-10 |
| Derivatives | analytical or automatic-differentiation Jacobians vs central finite differences | ~1e-6 relative |
| First order | Blanchard-Kahn: number of stable roots equals n; report the moduli near 1 | exact count |
| | matrix-quadratic residual max\|C P² + B P + A\| | < 1e-10 |
| | state-space vs sequence-space impulse responses | < 1e-8 |
| | responses return to zero; impact signs match the analytical anchors | by inspection, as a test |
| | closed-form special cases | < 1e-8 |
| | theoretical vs simulated moments (long simulation) | within sampling error |
| Perfect foresight | max residual along the path; unchanged when T grows by half | < 1e-8 |
| | small-shock limit: (path − steady state)/size approaches the first-order response, with an error that shrinks in proportion to the size | shrinks ~10x per 10x smaller shock |
| Higher order | approaches first order as shocks shrink; pruned simulations stay bounded | |
| Global | iteration converged; Euler-equation errors (§2) meet the brief's target; statistics stable under grid or order refinement; simulations stay in the domain; slopes of the policy functions at the steady state approach the first-order coefficients as volatility shrinks | |

## 2. Accuracy measures

**Euler-equation errors** (Judd 1992; Aruoba, Fernández-Villaverde and Rubio-Ramírez
2006). A unit-free error of the intertemporal condition at a state x: the consumption
that would satisfy the Euler equation exactly, given the approximate policy next period,
relative to the approximate consumption,

    EE(x) = 1 − (u')⁻¹( β E[ u'(c(x')) R(x') | x ] ) / c(x).

Report log10 |EE|: −3 is an error of $1 per $1,000 of consumption, −5 of $1 per $100,000.
Give the maximum and the mean (i) on a fine grid over the domain and (ii) along a long
simulation (the ergodic set), and plot log10 |EE| against the main state variable. For
other forward-looking conditions (e.g. a Phillips curve), report the residual in units of
the variable the condition determines.

**den Haan-Marcet statistic** (den Haan and Marcet 1994): test whether Euler residuals
along simulations are orthogonal to instruments; across many simulations, the share of
rejections at 5% should be close to 5%.

**Convergence and refinement**: the final change between iterations; how moments,
impulse responses and Euler errors move when grid size, polynomial order, quadrature
nodes or the horizon T increase.

**Domain coverage**: the share of simulated periods outside the approximation domain
(zero, or negligible and reported).

**Cost**: solve time at default settings, iterations, memory, and the time that matters
for downstream use (e.g. one solve inside an estimation loop).

For heterogeneous-agent models with an approximate aggregate law of motion, use den Haan
(2010).

## 3. Benchmarking against first order

The centerpiece of the human report for any solution beyond first order: show where and
by how much the target solution differs from first order.

- **Impulse responses**: for each shock, target solution vs first order, for a
  one-standard-deviation shock of each sign (asymmetry) and a large shock, e.g. three
  standard deviations (nonlinearity). For nonlinear solutions use generalized impulse
  responses (Koop, Pesaran and Potter 1996): the average difference between simulations
  with and without the shock, over future shocks, starting from the stochastic steady
  state or the ergodic mean. Add responses from different starting states (e.g. low vs
  high capital) to show state dependence.
- **Policy functions**: the target solution vs the linear rule over the domain, with the
  ergodic distribution marked (histogram or density), so the reader sees where the
  differences matter.
- **Moments**: means, standard deviations, autocorrelations and correlations with output
  under each solution; the deterministic steady state vs the stochastic steady state
  (Coeurdacier, Rey and Winant 2011) vs the ergodic mean.
- **Accuracy**: Euler-equation errors of the first-order and the target solution at the
  same points: this shows what the extra effort buys.
- **Perfect-foresight targets**: nonlinear transitions vs first-order responses for
  increasing shock sizes.

## 4. Comparing two methods (yours and the user's)

- Same equations, calibration, shocks and output format. Evaluate accuracy at the same
  grid points and along the same simulated shocks (common random numbers).
- Tune each method fairly: run each at several settings (grid size, order, nodes) and
  compare accuracy against run time, an accuracy-cost frontier, rather than one arbitrary
  setting per method.
- Report: accuracy (Euler errors); agreement between the two (largest difference of
  policy functions on the ergodic set, differences of impulse responses and moments);
  cost (time to reach a given accuracy, and how it scales); robustness (convergence from
  different initial guesses, failure rate over a grid of parameter values); and the
  effort to extend each (qualitative).
- Verdict: which method becomes the default for which use, and why. Record it in
  manifest.json (`"default": true`) and in both reports. The other method stays available
  in the code.

## 5. Figures and tables

- Produce every figure with a script in the codebase (e.g. `scripts/make_figures.py`):
  PDF for the LaTeX report, PNG for Markdown, and the plotted numbers as CSV in
  `solution/results/`, so an agent can read the numbers without the picture.
- Impulse-response figures: one panel per variable, horizon in model periods on the x
  axis, units on the y axis (% deviation from steady state, or percentage points for
  rates, annualized if the model is quarterly: say which), a zero line, first order
  dashed, the same color for a method in every figure.
- Tables with numbers at sensible precision; accuracy in log10.
- If the dataviz skill is available, read it before drawing the first chart.

## 6. Reporting honestly

Report failed checks, regions of poor accuracy, parameter values where the solver fails,
and anything not verified, with numbers. A documented limitation is useful to the next
agent; an undocumented one is a trap. Never loosen a test to make it pass: fix the cause,
or report the failure.
