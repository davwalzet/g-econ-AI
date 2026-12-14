# Analytical derivations and the computational DAG

Read in step 4. Contents: 1. Verify the equilibrium conditions · 2. Make the model
stationary · 3. Steady state · 4. Calibration · 5. Dynamics · 6. Verify every derivation ·
7. The computational DAG · 8. Writing it up and the checkpoint

The order matters: each closed form you find removes an unknown from everything after it.

## 1. Verify the equilibrium conditions

Re-derive each agent's optimality conditions from the problem stated in model.tex
(Lagrangian or Bellman equation), then market clearing and aggregation, and compare them
term by term with model.tex's numbered conditions. Errors that recur:

- timing of stocks: K_t or K_{t-1} in production; end- or beginning-of-period money and bonds;
- what is known at t and where the expectation sits; gross vs net rates; real vs nominal;
- aggregation under nominal rigidities: price dispersion (Calvo) drops out at first order
  around a zero-inflation steady state, but not at higher orders or with trend inflation;
- constraints assumed to bind: a cash-in-advance constraint binds only if the nominal rate
  is positive; check the sign of each multiplier in the steady state;
- transversality and no-Ponzi conditions, which select the stable solution;
- variables that no equation determines, or determines twice.

Report differences as specification issues (SKILL.md, first principle).

## 2. Make the model stationary

With trend growth, divide each trending variable by the trend it grows with (by labor-
augmenting technology A_t for real quantities, by the price level for nominal ones),
substitute, and simplify. The trend's growth rate then appears in the stationary
conditions: with CRRA utility and gross trend growth γ the Euler equation discounts by
β γ^(-σ). Stochastic trends work the same way, with the growth-rate shock as an exogenous
state. Keep a table: original variable, stationary variable, transformation. Solve the
stationary system and convert results back where users want levels or growth rates.

## 3. Steady state

- Drop time subscripts, set shocks to their means, replace expectations by the values.
- Solve in the order the economics suggests, ratios first. In a growth model: the Euler
  equation gives the rental rate (r = 1/β − 1 + δ); the firm's condition gives the
  capital-labor ratio; then output, wage and consumption per hour; last, hours from the
  labor-supply condition. This order often gives a closed form, or one equation in one
  unknown.
- If there is no closed form, reduce to the fewest unknowns by substituting every
  variable that can be computed explicitly from them. One unknown with a bracket from the
  economics (hours in (0, 1), a price in (0, ∞)) is solved reliably by bisection or
  Brent's method. Several unknowns: Newton or a hybrid method with an analytical
  Jacobian, positive unknowns in logs, an initial guess from a special case with a closed
  form, and continuation (move a parameter from that special case to its value in steps)
  if convergence is fragile.
- Existence and multiplicity: prove existence and uniqueness when you can (e.g. a
  monotone reduced equation); otherwise scan the reduced equations over a wide grid for
  sign changes and report every root. With several steady states, describe each, check
  local determinacy around each, and agree with the user which one the dynamics are
  computed around.
- State the parameter restrictions under which the steady state exists and is interior
  (e.g. hours below the time endowment, a positive multiplier on a binding constraint).

## 4. Calibration

Split the parameters into externally calibrated ones (set from the literature or data,
with a source) and internally calibrated ones (chosen so that the steady state hits
targets: β from the real interest rate, δ from the investment-capital ratio, the weight
on leisure from average hours). Invert the steady-state relations so that each internally
calibrated parameter is a function of its target, in closed form whenever possible. The
steady-state code then runs in two modes: parameters to steady state, and targets to
parameters and steady state. If inversion needs numerics, the steady-state DAG shows
which targets pin down which parameters.

## 5. Dynamics

- **Linearization.** In logs for variables that are always positive (responses are then
  % deviations); in levels for variables that can be zero or negative (net exports, net
  foreign assets, inflation and interest rates, usually reported in percentage points).
  For small models (up to about ten equations) derive the linearized system by hand for
  the reports and check it against the numerical Jacobians.
- **Determinacy.** Derive closed-form conditions where possible: in the three-equation NK
  model the Taylor principle κ(φ_π − 1) + (1 − β)φ_y > 0 (Bullard and Mitra 2002; Galí
  2015, ch. 3). Otherwise map the determinacy region numerically over the key parameters,
  as a figure for the human report.
- **Special cases with closed forms** make the best tests the code can have: log utility
  with full depreciation (Brock and Mirman 1972: K_t = αβ Z_t K_{t-1}^α), the
  three-equation NK model with AR(1) shocks (undetermined coefficients), flexible-price
  limits of sticky-price models, linear-quadratic cases, and the zero-volatility limit of
  a global solution. List the ones the model nests, with the parameter values that
  produce them.
- **Signs of key responses** that follow analytically (e.g. output rises on impact after
  a positive technology shock) become sanity anchors in the handoff.

## 6. Verify every derivation

Before code relies on a result, verify it:

- symbolically with sympy: substitute the closed-form steady state into the
  steady-state conditions and simplify to zero; differentiate the conditions and compare
  with the linearized system you derived; or
- numerically: draw 20 or more parameter vectors from plausible ranges and require
  residuals below 1e-10 (relative where variables are large); compare analytical
  Jacobians with central finite differences (agreement to about 1e-6, relative).

Keep these checks as tests in the codebase, and record in the technical report how each
derivation was verified.

## 7. The computational DAG

The DAG represents the model the way the sequence-space literature does (Auclert,
Bardóczy, Rognlie and Straub 2021):

- **exogenous inputs** Z: shocks and exogenous paths;
- **unknowns** U: what the solver guesses;
- **blocks**: functions that compute outputs from inputs (whole sequences in the
  sequence space, values at a point of the state space in a global solution); leads and
  lags of inputs are allowed inside a block;
- **targets** H: block outputs that are zero in equilibrium, as many as unknowns. Solving
  the model means solving H(U, Z) = 0.

How to build it:

1. Start from the equilibrium conditions. Choose unknowns such that every other variable
   can be computed explicitly from them, block by block; the conditions left over are the
   targets.
2. Prefer few unknowns: each is a dimension of the numerical problem. Natural choices are
   the endogenous states plus the few prices or quantities that close the model (capital
   and hours in an RBC model; output, inflation and the real wage in an NK model). Each
   analytical substitution from the steps above removes one.
3. Group equations into blocks by agent or market (households, firms, policy, market
   clearing), so the DAG reads like the paper and the code reads like the DAG. A block
   must not take its own output as input, even shifted: compute an expression that needs
   C_{t+1} in a block downstream of the one that computes C_t, and let a block that
   accumulates a stock (K_t from K_{t-1} and I_t) take only the flow as input.
4. Check it: no cycles, every input resolved, as many unknowns as targets.
   `<skill-dir>/scripts/dag.py` checks all three. With `--structure` it also checks that
   the system is not structurally singular, and shows its causal ordering (below).

The same blocks serve several DAGs; draw the ones the solution uses:

- **steady state**: unknowns are steady-state values and any internally calibrated
  parameters; targets are the remaining conditions and calibration targets. Not needed
  when the steady state is in closed form.
- **dynamics**: unknowns are paths. First order uses the Jacobians of H with respect to U
  and Z (G = −H_U⁻¹ H_Z); perfect-foresight transitions apply Newton's method to H.
- **global**: at each point of the state space the unknowns are the values of the
  approximated policy functions and the targets are Euler-equation (or Bellman)
  residuals. Draw it when it differs from the dynamic DAG.

Spec format, in `solution/dag/<name>.json` (the full description is in the docstring of
`<skill-dir>/scripts/dag.py`):

```json
{
  "title": "RBC: dynamics",
  "exogenous": ["Z"],
  "unknowns": ["K", "L"],
  "targets": ["euler", "goods_mkt"],
  "blocks": [
    {"name": "firm", "inputs": ["K(-1)", "L", "Z"], "outputs": ["Y", "r", "w"], "note": "eqs. (5)-(7)"},
    {"name": "labor_supply", "inputs": ["w", "L"], "outputs": ["C"], "note": "eq. (2)"},
    {"name": "euler", "inputs": ["C", "C(+1)", "r(+1)"], "outputs": ["euler"], "note": "eq. (1)"},
    {"name": "goods_market", "inputs": ["Y", "C", "K", "K(-1)"], "outputs": ["goods_mkt"], "note": "eq. (8)"}
  ]
}
```

Validate and render (Python 3, standard library):

```bash
python3 <skill-dir>/scripts/dag.py solution/dag/dynamic.json \
  --text solution/dag/dynamic.txt --mermaid solution/dag/dynamic.mmd \
  --tikz solution/report/figures/dag-dynamic.tex
```

Add `--structure` for the causal ordering (Simon 1953). Exit status 1 means the system
is structurally singular: no assignment of conditions to unknowns exists for any
parameter values, so fix the DAG. Otherwise it lists blocks of variables that can be
solved one after another; solving the early ones first and separately shrinks the
numerical problem. Incidence is block-level, so coarse blocks hide this structure. An RBC
steady state written in levels, with one firm block, leaves five of its six variables in
one simultaneous block. Written in the capital-labor ratio k, with the rental rate and the wage in
separate blocks, it is solved in sequence: the Euler equation gives r, then k, then w,
leaving two equations in L and C.

Put the text summary and the Mermaid diagram in the technical report, and `\input` the
TikZ file in the human report. `--plot file.png` draws it with matplotlib for a quick
look; run it with the Python of the model's environment. Without matplotlib, dag.py
writes every other output, says the drawing is missing and exits 1. If the automatic layout of a large DAG is cluttered, draw a simplified version for
the human report (minor blocks grouped) and keep the full one in the technical report.

In the code, write one function per block, named as in the spec. The steady-state solver,
the residual function and the global solver call them in the DAG's order, so the drawn DAG
is the code's call graph; a test can check that spec and code agree.

The toolkit's first-order and perfect-foresight solvers need the model as one residual
function f(y_{t-1}, y_t, y_{t+1}, ε_t). Assemble it from the blocks: y stacks the
unknowns, the block outputs that are not targets, and the exogenous states. The residuals
are (i) for each such block output, its value in y minus what its block computes from y,
(ii) for each target, what its block computes, and (iii) the law of motion of each
exogenous state, driven by ε. The counts match because there are as many targets as
unknowns. Add auxiliary variables for leads or lags of more than one period.

## 8. Writing it up and the checkpoint

Write every derivation step by step into the technical report as you make it, not only
the results, with how it was verified. The human report gets the results and the key
steps. Then present to the user: the closed forms, what is left for numerics (the DAG's
unknowns and targets), the DAG, and any specification issues found.
