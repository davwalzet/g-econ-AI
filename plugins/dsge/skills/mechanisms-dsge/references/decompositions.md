# First-order decompositions

Read in step 6. Contents: 1. Setup · 2. By origin: direct effect and general-equilibrium
channels · 3. By input: what an agent responds to · 4. Surprise and anticipation ·
5. Feedback rounds · 6. Impulse and propagation · 7. Summaries, units, horizons ·
8. Pitfalls

Every decomposition here is exact at first order: the pieces add up to the total up to
rounding. The toolkit reports the error of each sum. Check it, and treat anything above
1e-8 relative as a bug.

## 1. Setup

The behavioral DAG maps exogenous paths Z and unknown paths U to targets H(U, Z). Each
block has Jacobians J^{o,i} (T × T matrices, ∂o_t/∂i_s at the steady state). Composing
them through the DAG gives H_U and H_Z, and the equilibrium response is

    dU = −H_U^{-1} H_Z dZ.

`res = ge_solve(model, ss, shocks, T)` computes it and keeps three views of every
variable: `res.paths` (total), `res.direct` (the response with all unknowns held at the
steady state) and `res.via[u]` (the response to the equilibrium path of u alone). Shocks
are exogenous paths: `{"eps_m": lambda t: 0.0025 * 0.5 ** t}`, where t is the array
0, ..., T − 1. A function that returns a constant is a permanent change (section 8); an
array shorter than T is padded with zeros.

## 2. By origin: direct effect and general-equilibrium channels

`decompose(res, var)` splits a response as

    dY = G^{Y,Z} dZ + Σ_u G^{Y,u} dU_u,

where G^{Y,·} propagates through the DAG with the other unknowns held fixed.

- **Direct effect**, G^{Y,Z} dZ: what the impulse does if nothing agents take as given
  moves, except what the impulse itself moves through the blocks. This is the
  partial-equilibrium answer.
- **Channel u**, G^{Y,u} dU_u: what the equilibrium movement of u (income, a price,
  inflation) contributes. These are the general-equilibrium effects, one per variable
  that agents take as given.

The split needs no ordering and no counterfactual. For an unknown u, paired with
condition t, `decompose` uses the condition written as u = F(U, Z):
du = F_Z dZ + Σ_u' F_u' du'. The channel of u itself is then its effect through F, such
as expected future output in demand.

This is the decomposition of Kaplan, Moll and Violante (2018) and Auclert (2019) when
the unknowns are the right ones. That is the reason behind the block rules in
behavioral-dag.md: what counts as "direct" depends on what the blocks take as given.

## 3. By input: what an agent responds to

`input_accounting(res, block)` splits one block's output by its immediate inputs, at the
equilibrium paths:

    do = Σ_i J^{o,i} di.

For a household's consumption rule this gives the response to the interest-rate path
(at constant income) and the response to income and transfers: the KMV split. Auclert's
(2019) redistribution channels refine it at the household level. For a decision rule
that cannot be used to solve the equilibrium (a representative household, see
behavioral-dag.md section 4), pass its Jacobians from `block_jacobian` with `jac=` and
the path it must reproduce with `total=`.

The two splits answer different questions. By origin (section 2) traces where a
movement starts. By input attributes one block's output to its immediate inputs, each of
which mixes direct and general-equilibrium movements: consumption "via r" includes both
the shock's own effect on the rate and the policy response to inflation. Report the one
the question asks for, and say which it is.

## 4. Surprise and anticipation

Agents respond to expected future inputs. `no_anticipation(J)` builds the Jacobian of an
agent who learns each period's change only when it happens:

    J_na[t, s] = J[t − s, 0]  for t ≥ s,  0 otherwise,

which is the lower-triangular Toeplitz matrix made from the first column of J. The first
column is the response to a change at date 0, announced at date 0. By time invariance
(the block is linearized around a steady state), J[t − s, 0] is the response at t to a
change at s learned at s. So J_na di is the response if every change were a surprise
when it occurs, and (J − J_na) di is the anticipation effect: the response to knowing
the path in advance. `input_accounting` reports both parts for every input.

Examples:

- Euler equation solved forward, c_t = −σ Σ_{k≥0} r_{t+k}: J_na = −σI (only today's
  rate); everything about future rates is anticipation.
- Calvo pricing, π_t = κ Σ_k β^k mc_{t+k}: J_na = κI; the forward-looking part of
  inflation is anticipation.
- Backward-looking blocks (capital accumulation, habit stocks): J is already
  lower-triangular Toeplitz, so the anticipation part is zero.
- An input with a lead in a simple block (`x(+1)`) is anticipation only.

The split assumes time invariance, which fails near the end of the horizon. Use paths
that have died out well before T.

As a counterfactual, `modify={(block, input): "no_anticipation"}` re-solves the
equilibrium with that block myopic about the input. It answers "how much of the response
exists because agents anticipate", with all feedback. Check it with `horizon_check`:
myopia can make an equilibrium indeterminate.

## 5. Feedback rounds

With each target written as F − u = 0 for its paired unknown u, the equilibrium is a
fixed point U = G(U, Z), with G_U = I + P^{-1}H_U and G_Z = P^{-1}H_Z (P applies the
pairing), and

    dU = Σ_{k≥0} G_U^k G_Z dZ.

Round 0 moves each unknown by the direct impulse to its own condition, which is the
partial-equilibrium response of its market. Round k is the feedback of round k − 1
through the DAG. In the static Keynesian cross the rounds are mpc^k ΔG. In dynamic models
they are the rounds of the intertemporal Keynesian cross (Auclert, Rognlie and Straub
2024), with intertemporal MPCs in place of the MPC. `feedback_rounds(res, K,
variables=[...])` returns the rounds for the unknowns and for the variables you name.

- **Convergence.** Judge it by `remaining_share` (the norm of what K rounds leave out,
  relative to the total) and by `contraction` (the size of the last round over the one
  before), not by the spectral radius of the truncated G_U. For forward-looking blocks,
  the eigenvalues of the truncated matrix say little: in the NK example of
  behavioral-dag.md, the radius is 1.14 with the one-period Euler equation as the
  household block, yet the rounds converge. It is 0.27 with the Euler equation solved
  forward, where they shrink by about 0.65 a round. If the rounds do not converge, the
  round-by-round story does not apply: report the decomposition by origin instead.
  Strong policy feedback is enough to make them diverge, even in small models. In a
  two-agent NK model with habits and a standard Taylor rule, each round was 1.07 times
  the previous one after a monetary shock, and 1.74 times after a technology shock.
- **Dependence on the pairing.** Rounds depend on which condition determines which
  unknown, and on the F − u normalization. State both. Alternating signs across rounds
  mean dampening feedback (policy leaning against the wind); same signs mean
  amplification.

## 6. Impulse and propagation

Frisch (1933) separates the impulse (the shock process) from the propagation (the
model's internal dynamics). Cogley and Nason (1995) showed that the baseline real
business cycle model adds little propagation: output inherits the dynamics of
productivity. Ask the same question of the model:

- **Compare shapes.** Put `describe()` of an outcome's response next to that of the
  exogenous path (impact, peak date, half-life). A hump or a longer half-life than the
  shock's is internal propagation.
- **Use a one-period shock.** Give the model an iid version of the shock (a one-period
  exogenous path). Whatever persists is propagation.
- **Modal analysis.** Where the solver offers its state-space transition
  (`sol.state_space()`, x_t = P x_{t−1} + Q ε_t), run `modal_analysis(P, names)` on it.
  It returns each mode's eigenvalue, half-life and period, and its participation factors
  (Pérez-Arriaga, Verghese and Schweppe 1982): which state variables own the mode. Slow modes owned by
  exogenous states are impulse; slow modes owned by endogenous states (capital, debt,
  habit stocks, lagged prices) are propagation. Name the state behind the persistence of
  each response.

## 7. Summaries, units, horizons

- **Summaries.** Choose them by the question: impact (t = 0), peak and its date,
  cumulative sum (discounted where the question is about present values), half-life.
  `describe(path)` computes them. Tables report every component in output units, and
  shares only next to the levels.
- **Units.** Use the solver's: % deviations for positive variables, annualized
  percentage points for rates. Size shocks in the solver's convention (standard
  deviations) unless the question fixes another size (a 25 basis point cut).
- **Horizon.** Choose T of at least several times the half-life of the slowest response
  (300 quarters is the usual default), and check it with `horizon_check`. Plot and
  tabulate a shorter window (20 to 40 quarters) that the question cares about.

## 8. Pitfalls

- **Shares of a small total explode.** When components offset, a channel can be 300% of
  a total near zero. Report levels and say that the components offset.
- **Accounting is not a counterfactual.** These decompositions hold the equilibrium paths
  fixed. "What if the channel were absent" re-solves the equilibrium without it
  (counterfactuals.md), and the two answers differ by the feedback the channel triggers.
- **First order only.** For large shocks, or when the solution is nonlinear, these splits
  describe the local mechanism. counterfactuals.md, section 8, covers what to do beyond
  it.
- **Permanent changes.** The solve ends every path at T, as if the economy were back at
  the initial steady state from then on. For a permanent change, the total response of a
  determinate model is still right long before T, but its components are not: a
  forward-looking block's direct response misses the part of the change beyond T, about
  β^T of it, and a channel absorbs the difference. In the NK model of behavioral-dag.md
  with a permanent cost-push term, the direct effect on inflation on impact is 95% of its
  true size at T = 300 (β^T = 0.05) and right at T = 1000, while the total is the same at
  both. Raise T until β^T is negligible; `horizon_check` compares the components across
  horizons and flags a T that is too short.
- **Finite differences.** Verify the Jacobians of key blocks against their closed forms
  (building-blocks.md) before trusting small channels.
