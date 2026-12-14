# Counterfactuals and the ancestry ladder

Read in step 7. Contents: 1. Accounting versus counterfactual · 2. Well-posedness ·
3. Cutting a channel · 4. Replacing a block, policy counterfactuals · 5. The ancestry
ladder · 6. Shapley values · 7. Wedges · 8. Beyond first order · 9. Global sensitivity

## 1. Accounting versus counterfactual

The decompositions of decompositions.md hold the equilibrium paths fixed and ask how much
of a response travels along a channel. That is accounting. A counterfactual removes or
changes the channel and solves the equilibrium again, asking what the economy would do
without it. The two differ by the feedback the channel sets off, and both are worth
reporting. A channel can carry little of the response by accounting and still matter a
lot as a counterfactual, because without it a feedback loop runs differently. Say which
one each number is.

## 2. Well-posedness

A counterfactual model is a new model: it can be indeterminate, or have no bounded
solution, even when the baseline is fine. Shutting off the policy response to inflation
in an NK model makes it indeterminate. The truncated sequence-space solve then still
returns a clean-looking answer that does not depend on T, and that answer must not be
interpreted. So run `horizon_check(model, ss, shocks, T, modify=...)` once for every
distinct counterfactual model. It reports `ok`, and when the smallest singular value of
H_U falls as the horizon grows, the system is ill-posed (indeterminate, or with a unit
root).

When a counterfactual is ill-posed, do not report it. Choose a well-posed version of the
question instead. "No endogenous policy response" becomes a rule that holds the real
rate on the shock's path (r = r̄ + m), not an interest-rate peg.

## 3. Cutting a channel

`ge_solve(..., modify={(block, input): how})`, optionally with `(block, input, output)`
for one output, changes one edge's Jacobian and re-solves:

| how | The block's response to the input becomes | Question answered |
|---|---|---|
| `"cut"` | zero | What if the agent ignored this input? |
| `"no_anticipation"` | its surprise part J_na | What if the agent did not anticipate future values? |
| `"anticipation_only"` | J − J_na | What do expectations alone do? |
| a function J → J′ | anything | for example, a scaled response: `lambda J: 0.5 * J` |

A cut acts on all time shifts of an input at once. Typical cuts:
- the wealth effect on labor supply (consumption → labor supply);
- the income channel of hand-to-mouth households (income → their consumption);
- expected inflation in the Fisher equation;
- the policy response to output, with `horizon_check` after it;
- the net-worth effect on the external finance premium.

Name each cut in economic terms in the reports.

Cutting the paired unknown's own entry in its condition makes H_U singular, because
nothing then pins the unknown down; `ge_solve` raises `SingularError` with this hint.

## 4. Replacing a block, policy counterfactuals

`model.replace(name, fn, inputs=..., outputs=...)` swaps a block: another policy rule, a
parent's decision rule, a limit case. `model.with_params(**changes)` changes
parameters. Both return a new model; check it with `horizon_check`.

Policy counterfactuals:
- Replace the rule (strict inflation targeting, a real-rate rule, a different response
  coefficient) and compare the responses. The difference is the endogenous policy
  channel under the rule being replaced.
- McKay and Wolf (2023) show how to build such counterfactuals from the responses to
  policy shocks, which is what one does with empirical evidence. Inside the model, the
  block replacement is exact. Mention their method only when the user wants to connect
  the counterfactual to empirical policy shocks.

## 5. The ancestry ladder

model.tex's Ancestry section names the parent model and lists the modifications from it.
The default question of this skill, "what does each modification add, relative to the
parent?", is answered by switching modifications on and off.

**Switches.** For each modification, define how to switch it off, and test that the
parent is recovered with all switches off. Its steady state and its responses must match
the parent's known results, or a closed form (building-blocks.md). Common cases:

| Modification | Switch it off by | Caution |
|---|---|---|
| Calvo prices | a flexible-price pricing block (constant markup, mc = 1/μ) | θ → 0 sends κ to infinity; replace the block, do not take the limit |
| Calvo wages | the wage equal to the marginal rate of substitution (times a markup) | as above |
| Habits in consumption | h = 0 | |
| Investment adjustment costs | a frictionless investment block (q = 1) | a small cost is not the limit; replace the block |
| Variable capacity utilization | utilization fixed at 1 | |
| Hand-to-mouth share | λ = 0 | the steady state may change; see the calibration policy |
| GHH preferences | separable preferences in the labor-supply block | restores the wealth effect |
| Financial accelerator | premium elasticity to leverage = 0 | |
| Openness | home bias → 1, or the closed-economy blocks | |
| A modified policy rule | the parent's rule | |
| Heterogeneous households | the representative household | behavioral-dag.md, section 4 |

**Calibration policy.** Decide this with the user at the checkpoint, because it changes
what the numbers mean:
- *Held fixed*: other parameters stay as they are, so the comparison isolates the
  mechanism, but the steady state may move.
- *Recalibrated*: the switched-off model is re-targeted to the same moments (use the
  solver's calibration routines in `solution/code/<package>/calibration.py`), so the
  comparison asks what the modification changes in a model fitted to the same facts.

Default to held fixed. When a switch moves the steady state materially, report both.

**Sequential ladder and Shapley values.** Adding modifications one at a time, in
model.tex's order, gives an intuitive ladder: parent, parent + 1, parent + 1 + 2, and so
on. But each step's contribution depends on the order. Report the ladder for intuition,
and the Shapley values (section 6) as the order-free attribution. Use as values the
summaries the question cares about (the impact or cumulative response of each outcome),
or whole response paths.

## 6. Shapley values

`shapley(players, value)` computes exact Shapley values (Shapley 1953). `value(S)` is the
outcome with the players in S switched on: a number, or an array such as an impulse
response. The values add up: Σφ = v(all) − v(none). Each interaction is split equally
among its players. When a pairwise interaction v({a,b}) − v({a}) − v({b}) + v(∅) is
large, report it next to the φ's, because an equal split hides it.

- **Cost.** 2^n evaluations: at first order, about a fifth of a second each for a medium
  model, so up to about 10 players. Group players beyond that, for example by agent or
  by friction type.
- **Well-posedness.** Every subset must be well posed (section 2). If some subset is
  indeterminate, Shapley values are undefined. Group players so that every subset is well
  posed, or pair the offending switch with the policy change that restores determinacy,
  or report the sequential ladder for the orders that are well posed, and say why.
- **Players** can also be channels: cuts or modifications of edges, each on or off.

## 7. Wedges

When the parent is a prototype economy (a neoclassical growth model), business cycle
accounting (Chari, Kehoe and McGrattan 2007) maps the full model's responses into the
prototype's wedges: efficiency, labor, investment and government wedges. Compute the
wedges implied along the full model's responses from the prototype's equilibrium
conditions. For example, the labor wedge is the gap between the marginal rate of
substitution and the marginal product of labor, and under sticky prices it moves with the
markup. Feeding the wedges into the prototype reproduces the response, and switching them
on and off attributes it. This says how a modification shows up in the prototype's
terms. It complements the structural channels and does not replace them.

## 8. Beyond first order

When the solution is higher-order or global and the question is about state dependence,
asymmetry, shock size, risk or an occasionally binding constraint, the first-order
decompositions describe only the local mechanism. Then:

- **Generalized impulse responses** (Koop, Pesaran and Potter 1996) from the solver
  (`sol.irf(..., initial=...)`): at several states, for both signs and several sizes.
  Their difference from the first-order response is the nonlinear part; show it
  directly.
- **Counterfactuals with the nonlinear solver.** Switch modifications off with the
  solver's parameters (`m.solve(params, method)`) where it supports the switch. Use
  Shapley values with the nonlinear solve as the value function, keeping n small, since
  each evaluation is a global solve.
- **The risk channel.** Compare the stochastic steady state (the ergodic mean) with the
  deterministic one, and responses across volatility levels. Shrinking the shock variance
  toward zero switches risk off.
- **Constraints.** Compare responses with the constraint binding and slack (choose the
  initial states accordingly), and with the constraint removed.
- **Decompositions along a path.** A local decomposition around a point other than the
  steady state needs the behavioral DAG linearized there. The toolkit linearizes at
  whatever point you pass as `ss`, so this is possible, but say clearly that it is local
  to that point.

## 9. Global sensitivity

How robust is the size of a mechanism to parameters, and which parameters drive it?

- **One at a time first.** Vary each key parameter over the range the solver validated
  (`m.metadata()["parameters"][name]["validated"]`), recompute the decomposition, and
  plot the share of each channel against the parameter.
- **Jointly**, when many parameters matter:
  - Sobol (2001) variance-based indices of a mechanism's share (first-order and total
    indices);
  - Monte Carlo filtering (Ratto 2008) to find the regions of the parameter space where
    a channel dominates.

  At first order, thousands of solves take minutes. Draw from the validated ranges,
  drop ill-posed draws, and report what fraction was dropped.

Three rules make the results mean what they say:

- **Recheck every counterfactual at every point.** A counterfactual that is well posed
  at the defaults can be ill-posed elsewhere, and there it returns numbers that look
  plausible. In a two-agent NK model with habits, the real-rate rule was ill-posed at 4
  of 59 one-at-a-time points. Run `horizon_check` on the counterfactual model at each
  point, and evaluate a finding that relies on it only where it passes.
- **Say where each finding applies.** A finding about a modification does not apply
  where the modification is switched off, because its contribution is exactly zero
  there: record "not applicable", not "fails". The same holds for a finding about a
  share or a ranking of components where the total is mostly cancellation (its absolute
  value small next to the sum of the components' absolute values). There the shares
  carry no information.
- **Explain failures with thresholds.** When a finding fails at some points, look for
  the statistic that crosses a threshold there, and derive it in closed form if you
  can. In the example, technology lowered output at a fixed real rate except at
  φ = 5. The closed form y_0 = −s_H(1 + φ)a_0/(1 − s_H χ_0) showed the sign flips where
  s_H χ_0 > 1, and the counterfactual's backward root showed where it is ill-posed.
  Restate the finding with its condition and test the condition at every point. A
  finding with an explained condition says more than "robust except at …".
