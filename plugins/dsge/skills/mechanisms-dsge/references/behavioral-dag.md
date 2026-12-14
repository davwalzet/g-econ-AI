# The behavioral DAG

Read in step 4. Contents: 1. Why a second DAG · 2. Blocks · 3. Unknowns, targets and the
pairing · 4. Representative households: solve with the Euler equation, account with the
decision rule · 5. Writing it · 6. Causal structure and feedback loops · 7. Consistency
with the solver · 8. Pitfalls

## 1. Why a second DAG

The solver's computational DAG (`solution/dag/`) is arranged for computation: few
unknowns, and any algebraic arrangement that solves well, such as the Euler equation as a
residual with `C(+1)` as an input. A mechanism is a causal statement: the impulse changes
what some agent takes as given, the agent changes its choices, the choices change what
other agents take as given. It can be read off only a graph whose blocks are agents'
decisions. The behavioral DAG is that graph:

- **Blocks** are decision rules (an agent's choices as functions of everything it takes
  as given, whole expected paths included), technology and identities (production,
  accumulation, budget identities, aggregation), and policy rules (reaction functions).
- **Unknowns** are the variables agents take as given and equilibrium determines: prices,
  aggregate quantities such as income, policy variables set by a rule that is a target.
- **Targets** are the equilibrium conditions: market clearing, and the consistency of
  what agents take as given with what they jointly do. Each is paired with the unknown it
  determines.

Equilibrium conditions add no edges; they close feedback loops. Selection conditions
(transversality, the choice of the stable root, the determinacy role of the Taylor
principle; Cochrane 2011) are not blocks: the solver has applied them, and they select
an equilibrium rather than transmit an impulse. A policy rule's reaction to the economy is
a block like any other: the policy channel is part of the mechanism.

The two DAGs describe the same model. The behavioral one must reproduce the solver's
first-order responses (section 7) before anything is computed from it.

## 2. Blocks

**Write decisions over whole paths, not as one-period Euler equations.** A household
block `xd = x(+1) - r/σ` takes the household's own future consumption as given, so every
decomposition books the household's own response to future interest rates as a
general-equilibrium channel "via expected output". Solved forward given the
interest-rate path (a sequence block), the same Euler equation becomes a decision rule,
and the household's direct effect is its whole response to the rate path. In the three-equation NK model with a monetary shock
(σ = 1, β = 0.99, κ = 0.1, φπ = 1.5, φx = 0.125, shock persistence 0.5; computed with
the toolkit), the impact response of demand is the same either way but splits as follows:

| Household block | Total | Direct | General-equilibrium channels |
|---|---|---|---|
| Euler equation, `x(+1)` as an input | −0.304 | −0.250 | via x −0.114, via π +0.060 |
| Euler equation solved forward given the path of r | −0.304 | −0.500 | via x +0.196 (policy feedback) |

Only the second matches the definition of a mechanism: the direct effect of the shock is
what households do given the rate path it creates, and the feedback through output,
inflation and the policy rule then dampens it. Keep the Euler form only where the
question is the textbook reading `x_t = E_t x_{t+1} − σ^{-1}(i_t − E_t π_{t+1})`, and say
so in the reports. Section 4 covers the one case where the decision rule cannot be used
for solving.

Further rules:

- **What an agent takes as given**: prices, policy variables, aggregate quantities such
  as income and transfers, its own predetermined states, and the expected paths of all of
  these. Not its own future choices, and not other agents' choices it does not observe as
  prices.
- **One decision per block, with exactly its inputs.** dag.py and the toolkit treat every
  output of a block as depending on every input of the block. A coarse block merges
  causal blocks and invents channels: in a flexible-price model, a firm block that outputs
  both Y (from N) and w (= Z/μ, which does not depend on N) makes w look endogenous to
  hours. Split it.
- **Block kinds** (toolkit): `simple` for pointwise relations with time shifts
  (technology, identities, policy rules, static first-order conditions); `sequence` for
  decision rules over whole paths (an agent's forward- or backward-looking problem solved
  given the paths it takes as given); `Given` for Jacobians computed elsewhere, such as a
  heterogeneous-agent household from an SSJ solver (`hh.jacobian(ss, inputs=[...], T=T)`).
- **Exogenous inputs** are the paths of the exogenous processes (z_t), not innovations.
- **Parameters** come from the solver's calibration (`m.default_params()`); never retype
  values.
- **Names** follow the solver's where the variables coincide; keep a mapping in
  `behavioral_model.py` where they do not.

## 3. Unknowns, targets and the pairing

- **Unknowns**: for each market or consistency condition, the price or quantity that
  agents take as given and that the condition pins down. Which one is a statement about
  the model's closure: in a model with nominal rigidities, goods-market clearing
  determines output (demand-determined); in a frictionless model, the real interest rate
  clears the goods market. Take it from the model's economics, and from model.tex where
  it says so.
- **Targets**: write each in a block of its own as F − u, u entering only as the
  normalization (`goods = demand − Y`; `nkpc = pi_setters − pi`). The feedback rounds of
  decompositions.md need this form, and dag.py warns when a target's block does not take
  its paired unknown.
- **The pairing** (`"equilibrium": {"goods": "Y", "nkpc": "pi"}`) changes neither the
  total responses nor the decomposition by unknown. It defines the feedback rounds and the
  loops. `--structure` checks it: each condition should lie in the causal block of its
  unknown. A crossing pairing means the condition determines something else first. In the
  flexible-price NK model, the Euler equation determines the real rate, and inflation
  follows from the Taylor rule and the Fisher equation; loops through "Euler ⇒ π" are not
  feedback.

## 4. Representative households: solve with the Euler equation, account with the decision rule

A representative household with β(1 + r) = 1 consumes a permanent income change one for
one. Its decision rule (Euler equation plus budget constraint, solved for consumption
given the paths of r and income) therefore has a unit root, and an equilibrium built on
it does not pin down the level of output: the intertemporal Keynesian cross is singular
(Auclert, Rognlie and Straub 2024). The toolkit shows it: H_U has a condition number near
10^17 and `horizon_check` reports the system ill-posed. The same holds for the Ricardian
household of a two-agent model. Heterogeneous-agent households, hand-to-mouth households
and firms' pricing or investment rules do not have this problem.

For such agents, keep two blocks:

1. **To solve**, the Euler equation solved forward given the real-rate path: the sequence
   block of section 2, with consumption at its steady state at T as the terminal
   condition. It is well posed and reproduces the solver.
2. **To account**, the decision rule with the budget constraint (the consumption
   function), as a separate sequence block: Euler equation and budget constraint, solved
   for consumption given r, income and transfers. Compute its Jacobians with
   `block_jacobian`, and evaluate it on the equilibrium paths with
   `input_accounting(res, "household", jac=..., total=res.paths["C"])`.

   Close its budget constraint over the infinite horizon, with every input at its steady
   state after T, so that consumption stays at its value at T. Do not close it with
   zero assets at T: that divides income by the finite annuity factor and scales the
   income component by 1/(1 − β^T), 5% at β = 0.99 and T = 300. It still adds up on the
   equilibrium paths, so no check catches it. The toolkit's self-test example `pih`
   shows the closure.

The decision rule reproduces the equilibrium consumption path exactly, because that path
satisfies the household's Euler equation and budget constraint. So the split by input,
the interest-rate effect at constant income versus the effect of income and transfers,
adds up exactly. This is the direct/indirect decomposition of Kaplan, Moll and Violante
(2018). In the NK example above it gives 98% direct and 2% via income on impact, their
representative-agent result.

## 5. Writing it

Write the spec as `mechanisms/dag/behavioral.json`, in dag.py's format plus
`equilibrium`. Give each block a `note` that cites its equations in model.tex in a few
words ("eq. (4)", "eq. (1) solved forward"). Notes are drawn inside the boxes of every
rendering, and long ones make the figures unreadable; explanations belong in the
technical report. Validate, analyze and render the DAG from the project root, where
`<skill-dir>` is this skill's directory and `M` is `models/<model-name>/mechanisms`. Use
the Python of the solver's environment, which has matplotlib for `--plot`:

```
python <skill-dir>/../dev-solve-dsge/scripts/dag.py $M/dag/behavioral.json \
    --text $M/dag/behavioral.txt --mermaid $M/dag/behavioral.mmd \
    --structure $M/dag/structure.txt --loops $M/dag/loops.txt \
    --tikz $M/report/figures/dag-behavioral.tex --plot $M/report/figures/dag-behavioral.pdf
```

It must pass. Exit status 1 with a valid DAG means one of two things, and the output says
which:
- `--structure` found the system structurally singular: some condition can only pin
  down a variable another condition already pins down. Fix the DAG.
- `--plot` could not draw, usually because matplotlib is missing. The other outputs are
  written anyway. Rerun with the solver's Python.

In `code/behavioral_model.py`, write one function per block, with the equation numbers in
a comment:

```python
@simple
def policy(x, p):                     # model.tex eq. (9): Taylor rule
    return {"i": p["phi_pi"] * x["pi"] + p["phi_y"] * x["y"] + x["eps_m"]}

@sequence
def pricing(paths, p):                # eqs. (6)-(7): Calvo reset prices, solved forward
    mc, out, acc = paths["mc"], np.zeros(len(paths["mc"])), 0.0
    for t in range(len(mc) - 1, -1, -1):
        acc = p["kappa"] * mc[t] + p["beta"] * acc
        out[t] = acc
    return {"pi": out}
```

Simple blocks receive their inputs keyed as written in the spec (`"x(+1)"`) and must work
on scalars. Sequence blocks receive each input's whole path keyed by its name, and list
inputs without shifts in the spec. A sequence block whose output is not constant for
constant inputs at a non-zero steady state (finite-horizon sums) needs
`@sequence(steady_state=...)`.

## 6. Causal structure and feedback loops

`--structure` gives Simon's (1953) causal ordering: the Dulmage–Mendelsohn decomposition
of equations and variables into blocks that can be solved one after another. Variables
are whole paths, so this holds at every horizon and for all parameter values.

- A **recursive** block is determined by earlier blocks alone, as the real block of a
  flexible-price model is determined without any nominal variable (the classical
  dichotomy).
- A **simultaneous** block is genuine general equilibrium: its variables determine each
  other.
- The **order** says what can move what. Nothing in a later block feeds back into an
  earlier one.

Compare it with the parent's behavioral DAG. A modification that merges blocks creates a
link: sticky prices put inflation and the real block into one simultaneous block, which
is monetary non-neutrality in graph form.

`--loops` lists every feedback loop through the equilibrium conditions, shortest first,
for example `Y --> household -[C]-> goods_market =[goods = 0]=> Y`, the Keynesian
multiplier. Loops say what can matter; the decompositions say what does. Name every loop
that carries a sizable part of a response, and use those names in both reports.

Save both outputs in `dag/`. Report them in the technical report verbatim, and in the
human report in words, with the DAG figure.

## 7. Consistency with the solver

Before any decomposition:

1. **Steady state.** Evaluate the behavioral model at the solver's steady state
   (`m.steady_state(params)`, mapped to the DAG's names, or `model.solve_steady_state`
   started from it). Every target must be within 1e-10 of zero, relative to the size of
   its terms, and every variable the two share must be equal.
2. **Dynamics.** For every shock, feed the exogenous path the solver implies: the
   exogenous variable's own impulse response from `sol.irf`, or σρ^t from the process.
   Compare every shared variable with the solver's first-order impulse response. The
   largest relative difference must be below 1e-6; finite-difference Jacobians are
   accurate to about 1e-8. Compare a variable that does not respond to the shock in
   absolute terms, such as technology after a monetary shock (the solver's path below
   1e-12 in absolute value). Measured against the solver's rounding noise,
   `max_rel_diff` is about 1. Convert units first: the solver reports positive variables
   in % deviations (100·dx/x_ss at first order) and rates in annualized percentage
   points.
3. **Horizon.** Use at least T = 300 for quarterly models with persistent shocks, and
   run `horizon_check` once on the baseline.

A mismatch means that the behavioral DAG is wrong (a missing input, a timing, a unit, a
sign) or that the solver is. Find out which before going on, and never adjust one to
match the other without finding the error. Write the numbers to
`results/consistency.json` and into both reports.

## 8. Pitfalls

- An agent's own future choice as an input (section 2).
- A decision rule with a unit root used to solve the equilibrium (section 4).
- Coarse blocks with spurious inputs, which merge causal blocks.
- A pairing that crosses causal blocks.
- A forgotten input: every variable an agent's decision depends on must be an input of
  its block, including expected paths. A missing one silently removes a channel, and the
  consistency check (section 7) is what catches it.
- Units and timing that differ from the solver's: stock dating (`K(-1)` in production),
  rates per quarter or annualized, levels or logs.
