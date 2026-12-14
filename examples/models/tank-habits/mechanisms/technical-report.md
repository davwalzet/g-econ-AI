# TANK-H: technical report on the mechanisms

> For agents and developers extending the mechanism analysis. Read it fully before
> changing anything. Model: `models/tank-habits/model.tex` (sha256 `6564c3e7651a`).
> Solution: `models/tank-habits/solution/` (technical report, handoff; manifest sha256
> `85f822eb7d1b`). Code: `code/` (rerun everything with
> `python models/tank-habits/mechanisms/code/run_all.py` from the project root, in the
> environment where the solver package `tank_habits` is installed). Human report:
> `report/report.pdf` (source `report/report.tex`; compiled with Tectonic 0.17.0).
> Status: `manifest.json`. Last updated: 2026-12-14.

## 0. Status at a glance

| Question | Status | Answer in one line, with its number | Details |
|---|---|---|---|
| Q1: monetary shock (+1 s.d., 100 bp annualized) → Y, C^R, C^H, π, r | answered | Output falls 0.198 % on impact. The shock's own effect on the real rate gives −0.217 and the hand-to-mouth Keynesian cross −0.132. Policy's response to the fall in inflation offsets +0.180, while expected deflation in the real rate adds −0.068. Habits add no impact effect, but −0.284 of the −0.711 cumulative response | section 5.1 |
| Q2: technology shock (+1 s.d., 0.7 %) → Y, N, C^R, C^H, π | answered | Output rises 0.297 % on impact (peak 0.419 at quarter 2) only because policy cuts the real rate in response to lower inflation (+1.526 through policy's response to inflation, −0.904 through expected inflation). At a fixed real rate output would fall 0.700 %: fewer hours cut hand-to-mouth income | section 5.2 |
| Q3: what hand-to-mouth households and habits add, relative to the parent (RANK) | answered | Monetary shock, output on impact: −0.259 in RANK, −0.198 in TANK-H (Shapley: hand-to-mouth −0.064, habits +0.126, interaction +0.007). Over 20 quarters: −0.518 vs −0.711 (Shapley: hand-to-mouth −0.188, habits −0.005). The two interact: hand-to-mouth households add −0.135 to RANK but −0.241 when habits are present. Technology, impact: 0.565 vs 0.297, mostly habits (−0.255) | section 7 |

Validation:
- Behavioral DAG vs solver: max relative difference 6.6e-10 over both shocks and all 12 shared variables, at T = 300. Steady-state targets 0.
- Every decomposition adds up: by origin to 2.6e-10, the channel map to 2.1e-11, Shapley to 3e-17.
- Block Jacobians match their closed forms to 1.7e-8. Four general-equilibrium closed forms are reproduced to 3.6e-10 or better.
- All 7 counterfactuals are well posed at the baseline. The interest-rate peg is ill-posed and flagged.
- Toolkit self-test: 29/29. Tests: `code/tests` (9 pass).

Known limitations:
- First order only: no state dependence, and size and sign symmetric.
- Feedback rounds diverge (strong policy feedback), so decompositions are by origin, not by round.
- Robustness is one parameter at a time, plus a joint λ × h grid (solver only).

## 1. Scope

- **Impulses.**
  - Q1: monetary policy shock ε^m. One standard deviation σ_m = 0.0025, i.e. a 1 pp annualized innovation to m in the Taylor rule (9). Persistence ρ_m = 0.5.
  - Q2: technology shock ε^a. One standard deviation σ_a = 0.007, i.e. 0.7 % of A. Persistence ρ_a = 0.9.
  - Q3: the two modifications relative to the parent, both shocks.
- **Outcomes.**
  - Q1: Y (= C), C^R, C^H, π, r.
  - Q2: Y, N, C^R, C^H, π.
  - Q3: Y, C^R, π.
  - R, W and Ricardian income are also reported where they explain a channel.
- **Horizons and summaries.** Impact (quarter 0); peak (largest absolute value in quarters 0–19) and its quarter; cumulative (sum over quarters 0–19).
- **Order.** First order, in sequence space, around the deterministic steady state. No nonlinear analysis (section 9).
- **Parent.** The basic New Keynesian model of Galí (2015, ch. 3), in Rotemberg form (model.tex, Ancestry).
- **Modifications, in model.tex's order.**
  1. Hand-to-mouth households: a share λ consumes its labor income, and a union sets the wage. Switch: λ = 0.
  2. External habits in the Ricardian households' utility and the union's MRS. Switch: h = 0.
- **Ladder calibration policy.** χ is held at its baseline value (1.6667). The recalibrated policy (χ such that N = 1) was computed as a check (section 7).
- **Decided by.** This was an end-to-end test of the pipeline (setup-dsge → dev-solve-dsge → mechanisms-dsge), and the user asked to run it end to end. Every checkpoint took the skill's default, documented in the decision log (section 14): the questions, the parent and switches, the calibration policy, and the counterfactual list.

## 2. Definitions and conventions

- **Mechanism** (SKILL.md). An economic mechanism is a causal chain of agents' decisions, each taking the paths of the variables it does not choose as given (prices, income, aggregates, expectations of them), and linked by the equilibrium conditions that close the loops. Selection is not a mechanism: an equilibrium condition or a policy rule that picks an equilibrium is where loops close, not a channel. A channel's size is relative: to first order, the total response of an outcome is the direct effect plus one channel per unknown of the behavioral DAG, each one the path of an unknown times the Jacobian of the outcome's blocks with respect to it.
- **Decompositions reported.**
  - *By origin* (`decompose`): total = direct + via Y + via π. "Direct" is the response of a block output to the shock at constant paths of the unknowns Y and π. "Via u" is the outcome's Jacobian with respect to u times the equilibrium path of u.
  - *Channel map* (`shock_analysis.channel_map`): path-specific products of block Jacobians along each economically named route into aggregate consumption C.
  - *By input* (`input_accounting`): a block's output split by its inputs' paths. Each part is further split into surprise (the input's change at t = 0) and anticipation (changes at t > 0).
  - *Feedback rounds* (`feedback_rounds`): computed but not reported as a decomposition, because they diverge (section 5).
- **Units.**
  - Quantities (Y, C, C^R, C^H, N, W, MC, A, Ricardian income): % deviation from steady state, 100·dx/x_ss.
  - Gross rates (Π, R, rr, Π_f): annualized percentage points, 400·dx/x_ss.
  - m: annualized percentage points, 400·dm.
  - Function: `behavioral_model.UNITS`.
  - Solves at T = 300 quarters (larger where ρ is close to 1 in the robustness, `robustness.horizon_for`). Windows shown: 20 quarters.
- **Names.**

| DAG | Solver | model.tex | Meaning |
|---|---|---|---|
| Y | Y | Y_t | output (= C in equilibrium) |
| C | C | C_t | aggregate consumption |
| CR | CR | C^R_t | Ricardian consumption |
| CH | CH | C^H_t | hand-to-mouth consumption |
| N, W, MC | N, W, MC | N_t, W_t, MC_t | hours, real wage, real marginal cost |
| Pi | Pi | Π_t | gross inflation |
| R | R | R_t | gross nominal policy rate |
| rr | r | R_t / Π_{t+1} | gross ex-ante real rate (the price in eq. 1) |
| Pi_f | (none) | (Π_t − 1)Π_t solved forward from (7) | inflation implied by pricing, given MC and Y |
| IR | (none) | W_t N_t + (Y_t − W_t N_t)/(1 − λ) | Ricardian income (labor income and profits), accounting only |
| A, m | A, m | A_t, m_t | technology, monetary shock |

## 3. The behavioral DAG

Spec: `dag/behavioral.json`. Renderings:
- `dag/behavioral.txt` and `dag/behavioral.mmd`;
- `report/figures/dag-behavioral.{pdf,png,tex}`.

The parent's spec is `dag/behavioral-parent.json`.

| Block | Agent or kind | Takes as given | Outputs | model.tex eqs | Code (behavioral_model.py) | Block type |
|---|---|---|---|---|---|---|
| labor_demand | firms | Y, A | N | (5) | `labor_demand` | simple |
| union | union (wage setting) | N, Y, Y(−1) | W | (4) with C = Y | `union` | simple |
| marginal_cost | firms | W, A | MC | (6) | `marginal_cost` | simple |
| pricing | firms (Rotemberg) | MC, Y (all dates) | Π_f | (7) solved forward, g_T = 0 | `pricing` | sequence |
| policy | central bank | Π, Y, m | R | (9) | `policy` | simple |
| fisher | definition of the real rate | R, Π(+1) | rr | price in (1) | `fisher` | simple |
| ricardian | Ricardian households | rr (all dates), Y(−1) | C^R | (1) solved forward, X_T = X_ss | `ricardian` | sequence |
| hand_to_mouth | hand-to-mouth households | W, N | C^H | (2) | `hand_to_mouth` | simple |
| aggregation | accounting | C^R, C^H | C | (3) | `aggregation` | simple |
| ricardian_income | accounting (not in the equilibrium) | W, N, Y | IR | budget with B = 0 | `ricardian_income` | simple |
| goods_market | equilibrium condition | C, Y | goods = C − Y | (8) | `goods_market` | target |
| phillips | equilibrium condition | Π_f, Π | nkpc = Π_f − Π | (7) | `phillips` | target |
| ricardian_rule | Ricardian decision rule (accounting) | rr, IR, Y(−1), all dates | C^R | (1) and the budget | `ricardian_rule` | sequence (not in the model) |

- **Unknowns and pairings.**
  - Y is paired with the goods market (8). Every decision takes output as given, and the goods market is the condition that determines it.
  - Π is paired with `phillips`. Households and the central bank take the inflation path as given, and pricing implies an inflation path Π_f. Consistency Π_f = Π determines Π.
- **Differences from the solver's computational DAG** (`solution/dag/dynamic.json`: unknowns C^R, Π, Y; targets euler_res, nkpc_res, agg_res).
  - The Euler equation is solved forward inside the `ricardian` block. Ricardian consumption becomes a decision given the real-rate path and the habit stock, not an unknown.
  - The Phillips curve is solved forward inside `pricing`.
  - The real rate is a named variable (`fisher`), so the expected-inflation channel can be cut.
  - So the behavioral DAG has 2 unknowns, and each block is one agent's decision. The solver itself is a first-order state-space perturbation; it is matched in section 3 (consistency).
- **Ricardian forms.** Two forms of the Ricardian block are used:
  - the **Euler form** (`ricardian`, in the model): X_t = C^R_t − h C_{t−1}, X_{t+1} = β rr_t X_t, X_T = X_ss;
  - the **decision rule** (`ricardian_rule`, accounting only): the Euler equation and the budget constraint, with income IR and the habit h Y_{t−1} as inputs. Inputs are at the steady state beyond T. Closing it with b_T = 0 instead would inflate the income component by 1/(1 − β^T) = 5.1 % at T = 300.

  At the equilibrium paths both forms give the same C^R, to 2.4e-10 (Q1) and 2.6e-10 (Q2).
- **Causal structure** (`dag/structure.txt`, verbatim):

```
C1  simultaneous, 11 equations
      determines  Y, Pi, N, R, W, rr, MC, CH, CR, Pi_f, C
      equations   N (labor_demand); R (policy); W (union); rr (fisher); MC (marginal_cost); CH (hand_to_mouth); CR (ricardian); Pi_f (pricing); C (aggregation); nkpc = 0 (phillips); goods = 0 (goods_market)
      exogenous   A, m
C2  recursive
      determines  IR
      equations   IR (ricardian_income)
      after       C1
```

  Reading. Everything but Ricardian income is simultaneous, because the goods market and pricing feed back into every decision. The parent is one simultaneous block of 9 (`dag/structure-parent.txt`). Ricardian income is recursive: it is an accounting output nobody uses.
- **Feedback loops** (`dag/loops.txt`; named in `results/structure.json`). TANK-H has 11 loops, the parent 7. The 4 that the modifications add:
  1. **Habit:** output (aggregate consumption) raises next period's habit stock and so Ricardian consumption (Y → ricardian → C^R → C → goods).
  2. **Hand-to-mouth income through hours** (Keynesian cross): Y → labor_demand → N → hand_to_mouth.
  3. **Hand-to-mouth income through the wage, via consumption in the union's MRS:** Y → union → W → hand_to_mouth.
  4. **Hand-to-mouth income through the wage, via hours in the MRS:** Y → N → union → W → hand_to_mouth.

  The parent's loops that matter:
  - policy's response to output through the real rate;
  - the Phillips curve (Y → W → MC → Π_f → Π), followed by expected inflation in the real rate (Fisher) or by policy's response to inflation.

  Two loops run through pricing's Y(+1)/Y weight and are zero to first order around a zero-inflation steady state.
- **Consistency with the solver** (`results/consistency.json`):
  - Steady state: goods and nkpc targets exactly 0; shared variables identical.
  - Dynamics: max relative difference 6.6e-10 (ε^a) and 4.5e-10 (ε^m) over the 12 shared variables, at T = 300. The measure is max over t of |DAG − solver| / max over t of |solver|. A variable that does not respond is compared in absolute terms.
  - Units: the solver reports % and annualized pp; the DAG works in levels, converted by `UNITS`.
  - Condition number of H_U: 129.
  - `horizon_check` at T = 300 vs 450: smin ratio 1.0001, response change 9e-16.

## 4. Analytical results

**Sufficient statistics** (`results/building_blocks.json`, `building_blocks.sufficient_statistics`). Lowercase letters are % deviations; s_H = λ C^H/C is the hand-to-mouth consumption share.

| Statistic | Formula | Value |
|---|---|---|
| Phillips-curve slope κ | (ε − 1)/ψ | 0.0858 |
| Elasticity of C^R to the real-rate path | X/C^R = (C^R − hC)/C^R | 0.52 |
| Habit pass-through | hY/C^R | 0.48 |
| Hand-to-mouth income elasticity on impact, χ0 | 1 + φ + 1/(1 − h) | 4 |
| … to last period's output, χ1 | h/(1 − h) (negative sign) | 1 |
| … in the long run | 2 + φ | 3 |
| s_H | λ MC | 0.1667 |
| Keynesian-cross multiplier on impact | 1/(1 − s_H χ0) | 3 (2 with h = 0) |
| Marginal-cost elasticity to output on impact | φ + 1/(1 − h) | 3 |
| Ricardian income elasticity to output on impact | (1 − λ MC χ0)/(1 − λ MC) | 0.4 |
| Ricardian MPC out of a permanent income change, quarterly | 1 − β | 0.01 |

**Block Jacobians against their closed forms** (`building_blocks.closed_form_jacobians`). Every block and every input matches, including the decision rule. The largest relative difference is 1.7e-8 (ricardian_rule, ∂C^R/∂IR); all others are at most 1.4e-9. The closed forms, in levels:
- **labor_demand:** ∂N/∂Y = I/A.
- **union:** ∂W/∂N = φ(W/N) I and ∂W/∂Y = W/((1 − h)Y)·(I − hL), where L is the lag operator.
- **pricing:** ∂Π_f/∂MC = (ε/ψ) Σ_k β^k F^k, the forward sum, divided by dg/dΠ = 1 at Π = 1.
- **ricardian:** ∂C^R/∂rr = −X β Σ over t' ≥ t (upper triangular), and ∂C^R/∂Y = hL.
- **hand_to_mouth:** ∂C^H/∂W = N, ∂C^H/∂N = W.
- **ricardian_rule:** the present-value weights (1 − β)β^k on income net of the habit, plus the real-rate terms.

**General-equilibrium closed forms**, each against the DAG's solution:
- **Parent (RANK).** With i.i.d.-free AR(1) shocks, π and y solve the 2 × 2 Galí (2015, ch. 3) system. Max difference 3.6e-10.
- **TANK without habits (h = 0).** Bilbiie's (2008) aggregate Euler equation with effective σ_eff = (1 − s_H(2 + φ))/(1 − s_H) = 0.6: aggregate demand is 1/0.6 = 1.67 times as interest-sensitive as in RANK. Max difference 3.3e-10.
- **TANK-H impact identity.** (1 − s_H χ0) y_0 = (1 − s_H) c^R_0 − s_H(1 + φ) a_0, from (2)–(5) and (8) with the habit stock predetermined. Difference 8e-11 (ε^a) and 3.5e-11 (ε^m).
- **Real-rate rule** (counterfactual, section 6). At a fixed real rate the Euler form gives c^R_t = X + h Y_{t−1}, so

  (1 − s_H χ0) y_t = h[(1 − λ) − s_H/(1 − h)] y_{t−1} − s_H(1 + φ) a_t.

  Impact: y_0 = −s_H(1 + φ)a_0/(1 − s_H χ0) = −0.700 % at the defaults (computed −0.69999999567). Backward root 0.7. The counterfactual is ill-posed where s_H χ0 = 1 or the root is outside the unit circle (section 10).

## 5. Decompositions

The total response of each outcome is the direct effect plus one channel per unknown (Y, π). Each channel is the outcome's Jacobian with respect to the unknown times the unknown's equilibrium path. Feedback rounds (the unknowns' feedback iterated from the direct effect) diverge:
- Q1: contraction 1.07, 21 % of the response left after 40 rounds;
- Q2: contraction 1.74; the remainder explodes.

Policy's feedback on the real rate is too strong for a round-by-round reading, so the decompositions are by origin and by named channel.

### 5.1 Q1: monetary shock (+1 s.d.)

By origin (`results/q1_monetary.json`, `by_origin`). Impact and 20-quarter cumulative, in output units. Max add-up error 2.4e-10.

| Outcome | Impact: total | direct | via Y | via π | Peak (quarter) | Cumulative: total | direct | via Y | via π |
|---|---|---|---|---|---|---|---|---|---|
| Y (output = C), % | −0.198 | −0.217 | −0.093 | +0.112 | −0.198 (0) | −0.71 | −0.43 | −0.53 | +0.25 |
| C^R, % | −0.079 | −0.260 | +0.046 | +0.135 | −0.114 (1) | −0.43 | −0.52 | −0.21 | +0.31 |
| C^H, % | −0.790 | 0.000 | −0.790 | 0.000 | −0.790 (0) | −2.13 | 0.00 | −2.13 | 0.00 |
| π, pp annualized | −0.482 | 0.000 | −0.482 | 0.000 | −0.482 (0) | −1.11 | 0.00 | −1.11 | 0.00 |
| r, pp annualized | +0.459 | +1.000 | −0.099 | −0.442 | +0.459 (0) | +0.61 | +2.00 | −0.36 | −1.04 |
| R, pp annualized | +0.178 | +1.000 | −0.099 | −0.723 | +0.178 (0) | −0.02 | +2.00 | −0.36 | −1.66 |
| W, % | −0.593 | 0.000 | −0.593 | 0.000 | −0.593 (0) | −1.42 | 0.00 | −1.42 | 0.00 |

Channel map of aggregate consumption C (= Y) (`channels_C`; add-up 2.1e-11):

| Channel | Route | Impact | Cumulative |
|---|---|---|---|
| The shock's own effect on the real rate | m → R → rr → C^R | −0.217 | −0.43 |
| Policy's response to inflation | π → R → rr → C^R | +0.180 | +0.40 |
| Expected inflation in the real rate (Fisher) | π(+1) → rr → C^R | −0.068 | −0.15 |
| Policy's response to output | Y → R → rr → C^R | +0.039 | +0.11 |
| Habit stock | Y(−1) → C^R | 0.000 | −0.28 |
| Hand-to-mouth income from output (Keynesian cross) | Y → N, W → C^H | −0.132 | −0.36 |
| **Total** | | **−0.198** | **−0.71** |

Ricardian consumption by input (`ricardian`, % of C^R; surprise/anticipation in brackets on impact):

| Form | Input | Impact [surprise / anticipation] | At the trough (quarter 1) | Cumulative |
|---|---|---|---|---|
| Euler form | real rate | −0.0790 [−0.0597 / −0.0193] | −0.0193 | −0.085 |
| Euler form | habit stock | 0.0000 | −0.0948 | −0.341 |
| Decision rule | real rate | −0.0782 [−0.0591 / −0.0190] | −0.0184 | −0.068 |
| Decision rule | income (labor income and profits) | −0.0042 [−0.0008 / −0.0034] | −0.0042 | −0.084 |
| Decision rule | habit stock | +0.0033 [+0.0009 / +0.0024] | −0.0915 | −0.275 |

Other inputs on impact:
- **Ricardian income:** −0.079 %, made of labor income −0.632 and profits +0.553. The wage falls more than output, so markups rise.
- **Hand-to-mouth consumption by input:** −0.790, of which the wage −0.593 and hours −0.198.
- **Pricing by input:** marginal cost −0.482 pp, of which surprise −0.204 and anticipation −0.278. 58 % of the impact fall in inflation comes from expected future marginal costs.

Interpretation:
1. **The real rate.** The tightening raises the real rate 0.459 pp on impact. That is more than the 0.178 pp rise of the policy rate, because expected inflation falls.
2. **Ricardian consumption.** Ricardian households substitute intertemporally: real-rate input −0.078 of their −0.079 on impact. The income input is small on impact (−0.004), because they spread income changes over the future (MPC 1 − β = 0.01). Cumulatively it matters as much as the real rate (−0.084 vs −0.068).
3. **The Keynesian cross.** Lower demand cuts hours and the wage. The union's MRS has the wage fall 3 times as fast as output (φ + 1/(1 − h) = 3), so hand-to-mouth consumption falls 4 times as much as output (−0.790). This Keynesian cross is −0.132 of the −0.198 total on impact.
4. **Inflation feedback.** Lower marginal cost lowers inflation (−0.482 pp). Policy's response to it cushions demand (+0.180), but the expected deflation raises the real rate (−0.068), so the net via-π effect is +0.112.
5. **Habits.** The habit stock is predetermined, so it adds nothing on impact. Afterwards it pulls Ricardian consumption down (−0.095 at quarter 1, −0.28 cumulative in output units). That is why C^R's trough is at quarter 1 and the cumulative output response (−0.71) is 3.6 times the impact.

Files:
- `results/q1_monetary.json`;
- `results/q1_monetary_by_origin.csv`, `results/q1_monetary_channels_C.csv`, `results/q1_monetary_ricardian_rule.csv`;
- figures `report/figures/q1-channels.{pdf,png}` and `report/figures/ricardian-rule.{pdf,png}`.

### 5.2 Q2: technology shock (+1 s.d.)

By origin (`results/q2_technology.json`). Max add-up error 2.6e-10.

| Outcome | Impact: total | direct | via Y | via π | Peak (quarter) | Cumulative: total | direct | via Y | via π |
|---|---|---|---|---|---|---|---|---|---|
| Y (output = C), % | +0.297 | −0.233 | −0.092 | +0.622 | +0.419 (2) | +4.64 | −2.05 | +1.41 | +5.28 |
| N, % | −0.403 | −0.700 | +0.297 | 0.000 | −0.403 (0) | −1.51 | −6.15 | +4.64 | 0.00 |
| C^R, % | +0.399 | 0.000 | −0.348 | +0.747 | +0.474 (2) | +5.23 | 0.00 | −1.10 | +6.33 |
| C^H, % | −0.210 | −1.400 | +1.190 | 0.000 | −0.210 (0) | +1.69 | −12.30 | +13.99 | 0.00 |
| π, pp annualized | −1.048 | −4.410 | +3.362 | 0.000 | −1.048 (0) | −8.28 | −38.74 | +30.46 | 0.00 |
| R, pp annualized | −1.424 | 0.000 | +0.149 | −1.573 | −1.424 (0) | −10.10 | 0.00 | +2.32 | −12.42 |
| W, % | +0.192 | −0.700 | +0.892 | 0.000 | +0.289 (2) | +3.21 | −6.15 | +9.35 | 0.00 |

The real rate falls 0.541 pp on impact (`results/consistency.json`).

Channel map of C (= Y) (add-up 7.8e-12):

| Channel | Impact | At the peak (quarter 2) | Cumulative |
|---|---|---|---|
| Policy's response to inflation | +1.526 | +1.213 | +13.14 |
| Expected inflation in the real rate (Fisher) | −0.904 | −0.725 | −7.86 |
| Policy's response to output | −0.290 | −0.252 | −2.74 |
| Habit stock | 0.000 | +0.160 | +1.82 |
| The shock's direct effect on hand-to-mouth income (fewer hours at given output) | −0.233 | −0.189 | −2.05 |
| Hand-to-mouth income from output (Keynesian cross) | +0.198 | +0.212 | +2.33 |
| **Total** | **+0.297** | **+0.419** | **+4.64** |

Ricardian consumption by input, impact [surprise / anticipation]:
- **Euler form:** real rate +0.399 [+0.070 / +0.329].
- **Decision rule:**
  - real rate +0.367 [+0.070 / +0.298];
  - income +0.055 [+0.004 / +0.051];
  - habit −0.023 [−0.001 / −0.022].
- **Ricardian income on impact:** +0.399, made of labor income −0.168 and profits +0.567.

Hand-to-mouth consumption: −0.210, from the wage +0.192 and hours −0.403.

Pricing: −1.048 pp, from marginal cost; surprise −0.174, anticipation −0.874.

Interpretation:
1. **Inflation.** Higher productivity lowers marginal cost and, with it, inflation (−1.048 pp). 83 % of that comes from expected future marginal costs (ρ_a = 0.9).
2. **Policy.** The Taylor rule cuts the policy rate by more than expected inflation falls (R −1.424 pp, real rate −0.541 pp). Ricardian consumption rises (+0.399), almost all of it through the real-rate path (+0.367 in the decision rule), and 82 % of that through the anticipated path.
3. **Output rises only because policy cuts the real rate.**
   - At constant output, the shock cuts hours (−0.700 %) and hand-to-mouth income (−1.400 %), which lowers C by 0.233.
   - At a fixed real rate, output would fall 0.700 % (section 6). Policy's response to inflation (+1.526, net of Fisher +0.622) turns the shock into a demand expansion.
4. **Hand-to-mouth households lose on impact.** Their consumption falls 0.210 %: the hours lost outweigh the wage gain and the Keynesian cross (+0.198).
5. **Habits delay the response.** Output peaks at quarter 2 (+0.419), against quarter 0 in the parent (section 8).

Files:
- `results/q2_technology.json`;
- `results/q2_technology_by_origin.csv`, `results/q2_technology_channels_C.csv`, `results/q2_technology_ricardian_rule.csv`;
- figure `report/figures/q2-channels.{pdf,png}`.

## 6. Counterfactuals

Each counterfactual is a new model, built with `Model.modify` (cut, no anticipation, contemporaneous only) or `Model.replace`. Each is checked with `horizon_check` (T = 300 vs 450, smin ratio limit 2.25). Output, % (`results/counterfactuals.json`, `results/cf_*.csv`); the difference from the baseline is in brackets.

| Counterfactual | What changes | Well posed (smin ratio) | ε^m: impact | ε^m: cumulative | ε^a: impact | ε^a: cumulative | Reading |
|---|---|---|---|---|---|---|---|
| Baseline | (none) | yes (1.00) | −0.198 | −0.71 | +0.297 | +4.64 | |
| `no_htm_income` | hand_to_mouth ← W, N: cut | yes (1.00) | −0.132 (+0.065) | −0.41 (+0.30) | +0.346 (+0.048) | +4.71 (+0.07) | the hand-to-mouth income channel is a third of the monetary impact and 42 % of the cumulative |
| `no_habit_feedback` | ricardian ← Y: cut; union ← Y: contemporaneous only | yes (1.00) | −0.245 (−0.048) | −0.49 (+0.22) | +0.375 (+0.078) | +3.30 (−1.34) | the habit feedback dampens the impact response and adds persistence |
| `no_policy_output` | policy ← Y: cut (φ_y = 0) | yes (1.00) | −0.221 (−0.023) | −0.87 (−0.16) | +0.302 (+0.005) | +5.15 (+0.51) | policy's output response cushions a tenth of the monetary impact |
| `no_fisher` | fisher ← π: cut (households react to the nominal rate) | yes (1.00) | −0.155 (+0.042) | −0.54 (+0.17) | +0.352 (+0.055) | +5.36 (+0.72) | expected inflation in the real rate amplifies the monetary response by a quarter |
| `real_rate_rule` | policy → R = Π(+1)e^m/β (the real rate follows the shock) | yes (1.12) | −0.650 (−0.452) | −4.33 (−3.62) | −0.700 (−0.997) | −19.51 (−24.15) | the endogenous policy response cuts the monetary impact by 70 % and is what makes technology expansionary |
| `myopic_ricardian` | ricardian ← rr: no anticipation | yes (1.00) | −0.168 (+0.030) | −0.68 (+0.03) | +0.046 (−0.252) | +0.79 (−3.85) | 85 % of the technology impact goes through the anticipated real-rate path |
| `myopic_pricing` | pricing ← MC: no anticipation | yes (1.00) | −0.275 (−0.077) | −1.03 (−0.32) | +0.037 (−0.261) | +0.60 (−4.04) | anticipated marginal costs drive the disinflation that makes policy cut |
| `peg` (check) | policy → R = 1/β | **no**: H_U singular (ε^a); smallest singular value falls by a factor 0.056 (ε^m) | n/a | n/a | n/a | n/a | an interest-rate peg is indeterminate here: not interpreted |

Other outcomes under the real-rate rule:
- ε^m: C^R −0.260, C^H −2.600, π −2.893 pp, r +1.000 pp on impact.
- ε^a: C^R 0.000 on impact (cumulative −9.16), C^H −4.200, π −18.85 pp.

The fall in output under ε^a matches the closed form −s_H(1 + φ)a_0/(1 − s_H χ0) = −0.700 (section 4).

## 7. The ancestry ladder

- **Parent:** RANK (Galí 2015, ch. 3), Rotemberg form.
  - Switches: hand_to_mouth (λ = 0) and habits (h = 0), in `behavioral_model.SWITCHES`.
  - With both off, C = C^R exactly and N matches its closed form (`results/ladder.json`, `parent_checks`).
  - The parent's response matches Galí's closed form to 3.6e-10 (section 4).
  - All four variants are well posed (smin ratios 1.0000–1.0006).
- **Calibration policy:** held fixed (χ = 1.6667).
  - The steady state moves: in the parent N = Y = 0.707 and C^H would be 0.589 (it is 1 and 0.833 with χ recalibrated to 0.833).
  - The responses in % do not depend on the policy: max difference 1.7e-10 (ε^m) and 5.3e-9 (ε^a).
- **Sequential ladder** (model.tex's order; output, %):

| Variant | ε^m impact | ε^m cumulative | ε^a impact | ε^a cumulative | π on impact, ε^m (pp) |
|---|---|---|---|---|---|
| Parent (RANK) | −0.259 | −0.518 | +0.565 | +4.97 | −0.352 |
| + hand-to-mouth | −0.327 | −0.654 | +0.561 | +4.93 | −0.444 |
| + habits (TANK-H) | −0.198 | −0.711 | +0.297 | +4.64 | −0.482 |
| (habits alone) | −0.136 | −0.470 | +0.319 | +4.77 | −0.319 |

- **Shapley values** (order-free; add-up 3e-17), output, %:

| Shock, summary | Hand-to-mouth | Habits | Interaction v(both) − v(h) − v(λ) + v(none), already split equally inside the two Shapley values | Total change from RANK (= sum of the two Shapley values) |
|---|---|---|---|---|
| ε^m, impact | −0.064 | +0.126 | +0.007 | +0.062 |
| ε^m, cumulative | −0.188 | −0.005 | −0.106 | −0.193 |
| ε^a, impact | −0.013 | −0.255 | −0.017 | −0.268 |
| ε^a, cumulative | −0.088 | −0.241 | −0.092 | −0.328 |
| π, ε^m impact (pp) | −0.128 | −0.002 | −0.071 | −0.130 |

- **Reading.**
  - **Monetary shock, impact.** TANK-H's response is 24 % smaller than RANK's (−0.198 vs −0.259). Hand-to-mouth households amplify it (−0.064, the Keynesian cross with multiplier 2 at h = 0), and habits dampen it by more (+0.126): the habit stock cannot move on impact.
  - **Monetary shock, 20 quarters.** The cumulative response is 37 % larger (−0.711 vs −0.518), almost all of it from hand-to-mouth households (Shapley −0.188 of −0.193). They add −0.135 to RANK, but −0.241 when habits are present; the interaction, −0.106, is that difference. The habit in the Ricardian Euler equation and in the union's MRS makes the hand-to-mouth income loss persistent. Habits alone shrink the cumulative response (+0.048 added to RANK); with hand-to-mouth households present they amplify it (−0.057). Their Shapley value is −0.005.
  - **Technology.** Habits halve the impact response (−0.255). Hand-to-mouth households barely change output: the direct loss of hours and the larger disinflation, which makes policy cut more, offset each other.

Files: `results/ladder.json`, `results/ladder_{eps_m,eps_a}_Y.csv`; figures `report/figures/ladder-paths.{pdf,png}` and `report/figures/shapley.{pdf,png}`.

## 8. Propagation

Source: `results/propagation.json`, `results/propagation_*.csv`, figure `report/figures/propagation.{pdf,png}`. The cumulative figures in this section are over the whole horizon T, not 20 quarters.

- **Modes of the solver's state-space transition** (eigenvalue, half-life in quarters, owner):
  - 0.9, 6.6, A;
  - 0.5, 1.0, m;
  - 0.444, 0.85, the habit stock (C_{t−1}).

  The parent has only the two exogenous modes: it has no endogenous state.
- **Impulse against propagation** (persistent ε^m):
  - Output's half-life is 3 quarters, against 1 for the shock and 1 in the parent.
  - Technology: output peaks at quarter 2 in TANK-H (0.419) and at quarter 0 in the parent (0.565), which follows the shock.
- **One-period shocks** (the shock lasts one quarter):
  - Monetary: output in quarter 1 is 44 % of its impact response, and Ricardian consumption 94 %. In the parent and in TANK without habits, the response ends with the shock.
  - Technology, one-period: output *falls* on impact in TANK-H (−0.239 %) and in TANK without habits (−0.102), but rises in the parent (+0.130) and in RANK with habits (+0.067). A transitory productivity gain lowers inflation little, so policy cuts little, and the hours lost by the hand-to-mouth dominate.
- **Reading.** Habits are the only source of endogenous propagation (root 0.444). Hand-to-mouth households amplify but do not propagate: without habits, the response is proportional to the shock.

## 9. Beyond first order

Not applicable: first-order analysis only. The questions are about the transmission of small shocks around the steady state. The solution stage solved the model to first order only. The Rotemberg cost and the habits enter nonlinearly, but no question involves state dependence, large shocks or a constraint. A nonlinear analysis (counterfactuals.md, section 8) would need a nonlinear solver, which `solution/` does not provide.

## 10. Robustness

`results/robustness.json` (from `code/analyses/robustness.py`), figure `report/figures/robustness.{pdf,png}`.

**Design.**
- One parameter at a time over the range the solver validated (`solution` metadata), at 5 points plus the default; the others at their defaults.
- Parameters: λ, h, φ, ψ, ε, φ_π, φ_y, ρ_m, ρ_a, β. 59 points, none indeterminate.
- The horizon grows where ρ is close to 1 (ρ_a = 0.99 → T = 1653).
- At every point:
  - the real-rate-rule counterfactual is rechecked with `horizon_check`;
  - a finding about a modification is "not applicable" where the modification is switched off;
  - a finding about a share or a ranking is "not applicable" where its total is mostly cancellation.
- Joint grid: λ ∈ {0, 0.05, …, 0.4} × h ∈ {0, 0.1, …, 0.8}, with the solver only, beyond the validated ranges. It records determinacy, the impact responses of Y and C^R to ε^m, and s_H χ0.

| Finding | Holds over the validated ranges | Not applicable at |
|---|---|---|
| F1. The hand-to-mouth Keynesian cross amplifies the monetary impact response of output | everywhere | λ = 0 |
| F2. Policy's response to inflation dampens the monetary impact response of output | everywhere | (none) |
| F3. The real rate is the largest input of the Ricardian decision rule on impact (monetary shock) | everywhere it applies | λ = 0.3, where s_H χ0 = 1 forces c^R_0 = 0 (the inputs −0.0013, −0.0032, +0.0045 cancel) |
| F4. Under a fixed real rate, technology moves output by −s_H(1 + φ)a_0/(1 − s_H χ0); horizon_check flags exactly the points where s_H χ0 = 1 or the backward root is explosive | everywhere | λ = 0 |
| F5. Habits dampen the monetary impact response of output (Shapley) | everywhere | h = 0 |
| F6. Hand-to-mouth households amplify the 20-quarter cumulative monetary response (Shapley) | everywhere | λ = 0 |

- **F4 in numbers.**
  - The real-rate rule is ill-posed at λ = 0.3 (s_H χ0 = 1). It is also ill-posed at h = 0.7, φ = 2.6 and φ = 3.8, where the backward root is 1.54, 3.5 and −1.75.
  - Where it is well posed, the computed impact equals the closed form to 1e-6 or better: −0.117 at λ = 0.075, −1.050 at λ = 0.225, −0.467 at h = 0, and **+2.100 at φ = 5**.
  - At φ = 5, s_H χ0 = 1.33 > 1 and the backward root is −0.7. Bilbiie's (2008) inverted aggregate-demand logic, with χ0 including the habit term 1/(1 − h), flips the sign: technology *raises* output at a fixed real rate.
  - So the claim "technology is contractionary without a policy response" holds only for s_H χ0 < 1 (at the defaults, s_H χ0 = 0.667).
- **Joint grid** (λ × h, 81 points; `results/robustness.json`, `joint_finding`).
  - 67 points are determinate. At every one of them, a monetary tightening lowers output on impact.
  - Five determinate points have s_H χ0 > 1: (λ, h) = (0.25, 0.7), (0.3, 0.6), (0.35, 0.4), (0.4, 0.1), (0.4, 0.2), with s_H χ0 between 1.04 and 1.13. At these, Ricardian consumption *rises* on impact (+0.027 to +0.054 %), as the impact identity (1 − s_H χ0)y_0 = (1 − s_H)c^R_0 requires. The identity holds on the grid to 1.2e-16.
  - The 14 indeterminate points: h = 0.8 for λ ≥ 0.2; h ≥ 0.7 for λ ≥ 0.3; h ≥ 0.5 for λ = 0.35; h ≥ 0.3 for λ = 0.4.
  - The determinacy frontier is not the line s_H χ0 = 1: habits change the relevant elasticity over time (χ0 = 4 on impact, 3 in the long run).
- **Reading.** The signs of the channels (F1, F2, F5, F6) are robust over every validated range. The ranking of the decision rule's inputs (F3) fails only at the knife edge s_H χ0 = 1. The sign of the technology response without a policy response (F4) depends on s_H χ0 and is characterized exactly by the closed form.

## 11. Validation summary

| Check | Result | Where |
|---|---|---|
| Toolkit self-test | all 29 checks pass | `code/tests/test_mechanisms.py::test_toolkit_selftest` |
| Behavioral DAG vs solver, steady state | targets 0; shared variables identical | `results/consistency.json` |
| Behavioral DAG vs solver, responses | max relative difference 6.6e-10 | `results/consistency.json` |
| Horizon (T = 300 vs 450) | smin ratio 1.0001; response change 9e-16 | `results/consistency.json` |
| Decompositions add up | by origin 2.6e-10; channel map 2.1e-11; C^R inputs 5e-16; Shapley 3e-17 | `results/q1_monetary.json`, `results/q2_technology.json`, `results/ladder.json` |
| Euler form vs decision rule | 2.6e-10 | same |
| Analytical vs numerical, block Jacobians | max 1.7e-8 (all blocks, all inputs) | section 4, `results/building_blocks.json` |
| General-equilibrium closed forms | Galí 3.6e-10; Bilbiie 3.3e-10; impact identity 8e-11; real-rate rule 6e-9 at the defaults, 3.2e-7 at most over the 54 robustness points, with horizon_check agreeing with the closed form at all 59 | section 4, section 10 |
| Counterfactuals well posed | all 7 at the defaults; at every robustness point, rechecked; peg ill-posed (flagged) | sections 6 and 10 |
| Ladder: all switches off = parent | C = C^R exactly; N matches its formula; Galí's closed form | section 7 |
| Unit tests | `pytest models/tank-habits/mechanisms/code/tests` | `code/tests` |

## 12. Code map

| File | What it does |
|---|---|
| `code/behavioral_model.py` | The blocks (one function per block; comments give model.tex's equation), `BLOCKS`, the decision rule `ricardian_rule` and `RULE_INPUTS`, the ladder (`SWITCHES`, `SWITCH_ORDER`, `SWITCH_LABELS`, `BASELINE_CHI`, `solver_overrides`), `dag_params`, `build(params, switches, calibration)`, `steady_state(model)`, the shocks (`SHOCKS`, `exogenous_path`), the name maps (`SHARED`, `SOLVER_NAME`) and units (`UNITS`, `UNITS_TEXT`, `LABELS`) |
| `code/mechanisms_toolkit.py` | Vendored copy of the skill's toolkit: `Model`, `simple`/`sequence`/`Given`, `ge_solve`, `decompose`, `input_accounting`, `block_jacobian`, `feedback_rounds`, `horizon_check`, `shapley`, `modal_analysis`, `describe`, `max_rel_diff`, `write_csv`. Self-test: `python code/mechanisms_toolkit.py` |
| `code/dag.py` | Vendored DAG renderer and causal-structure tool (from dev-solve-dsge) |
| `code/analyses/common.py` | Paths, T = 300, WINDOW = 20, `CheckFailed`/`require`, cached `variant(switches, calibration, params, T)`, `solve`, `summary`, `write_json`, `write_csv` |
| `code/analyses/consistency.py` | DAG vs solver (steady state, both shocks), `horizon_check` → `results/consistency.json` |
| `code/analyses/structure.py` | Runs `dag.py` on both specs; names the loops; lists the loops the modifications add → `results/structure.json`, `dag/*.txt`, the DAG figure |
| `code/analyses/building_blocks.py` | `sufficient_statistics`, `closed_form_jacobians`, the general-equilibrium closed forms → `results/building_blocks.json` |
| `code/analyses/shock_analysis.py` | `CHANNELS`, `channel_map`, `analyze(shock, qid, outcomes, name)`: by origin, channels, Ricardian forms, income split, inputs of hand_to_mouth and pricing, rounds |
| `code/analyses/q1_monetary.py`, `q2_technology.py` | Q1 and Q2 → `results/q{1,2}_*.json` and CSVs |
| `code/analyses/propagation.py` | Persistent and one-period shocks; modes → `results/propagation.json` |
| `code/analyses/counterfactuals.py` | `real_rate_rule`, `peg`, `contemporaneous`, `COUNTERFACTUALS`, `ILL_POSED_CHECK` → `results/counterfactuals.json` |
| `code/analyses/ladder.py` | Variants, calibration policies, sequential ladder, Shapley → `results/ladder.json` |
| `code/analyses/robustness.py` | `point`, `FINDINGS` (statement, applies, test), joint grid, closed-form checks → `results/robustness.json` |
| `code/make_figures.py` | All figures (Okabe–Ito colors) → `report/figures/*.{pdf,png}` |
| `code/make_tables.py` | `report/numbers.tex` (`\setval{key}{\ensuremath{value}}`, read with `\val{key}`; each table's note as the key `note.<table>`) and `report/tables/*.tex` (the tabular only) |
| `code/run_all.py` | Runs the analyses in order, then figures and tables; `--skip-robustness` keeps the last robustness results; exits non-zero if a check fails |
| `code/tests/test_mechanisms.py` | Toolkit self-test, consistency (2), steady state, add-up (2), horizon check, Galí parent, calibration policy |

Commands, from the project root, with the solver's environment:

```
python models/tank-habits/mechanisms/code/run_all.py                    # about 3 minutes
python models/tank-habits/mechanisms/code/run_all.py --skip-robustness  # about 1 minute
pytest models/tank-habits/mechanisms/code/tests
python <skill-dir>/scripts/mechanisms_status.py models/tank-habits
```

How to extend:
- **Add a question.** Write `code/analyses/q4_<name>.py` with `main()` returning `[(label, value), ...]`, calling `shock_analysis.analyze(shock, "Q4", outcomes, name)` for a shock. Add it to `ANALYSES` in `run_all.py`, a figure in `make_figures.py`, keys in `make_tables.py`, and the question in `manifest.json`.
- **Add a switch.**
  1. Add `{name: {param: value}}` to `SWITCHES` and the name to `SWITCH_ORDER` (model.tex's order) and `SWITCH_LABELS`.
  2. If the switch changes the steady state, extend `solver_overrides`.
  3. `ladder.py` picks it up; check the parent's closed form again.
- **Add a channel cut.** Add an entry to `COUNTERFACTUALS` in `counterfactuals.py`:
  - `modify={(block, input): "cut" | "no_anticipation" | "contemporaneous" | matrix}`, or
  - `replace=(block, function, inputs)`.

  It is checked with `horizon_check` automatically. If a finding relies on it, add it to `robustness.point`, so it is rechecked at every point.
- **Add a block.**
  1. Write the function with `@simple` or `@sequence` in `behavioral_model.py` and add it to `BLOCKS`.
  2. Add the node to `dag/behavioral.json` (keep notes short: they are drawn).
  3. Add its closed-form Jacobian in `building_blocks.closed_form_jacobians`.
  4. Rerun: consistency must stay below 1e-6.

## 13. Open issues and caveats

- **Feedback rounds diverge** (contraction 1.07 and 1.74). Do not report a round-by-round decomposition.
- **The joint λ × h grid uses the solver only.** Findings F1–F6 were tested one parameter at a time; their joint behavior near the determinacy frontier is untested.
- **The robustness design is one-at-a-time,** not Sobol. Interactions between, for example, φ and λ are covered only through s_H χ0 in the closed forms.
- **First order only** (section 9).
- **Process.** This analysis was produced in an end-to-end test run by the same agent that wrote the skill, not by an agent with a fresh context.

## 14. Decision log

| Date | Decision | Alternatives | Reason | Decided by |
|---|---|---|---|---|
| 2026-12-14 | Questions Q1–Q3 (both shocks; the ladder relative to RANK); outcomes and summaries as in section 1 | other outcomes or impulses | the model's two shocks and its two modifications | defaults accepted (end-to-end run) |
| 2026-12-14 | Parent RANK (Galí 2015, ch. 3); switches λ = 0, h = 0; χ held fixed | recalibrated χ | model.tex's Ancestry; the responses do not depend on the choice (5.3e-9) | defaults accepted |
| 2026-12-14 | Ricardian households as a sequence block (Euler equation solved forward given the real rate); pricing solved forward; real rate as a named block | the solver's Euler residual with C^R as an unknown | blocks must be decisions; 2 unknowns (Y, π), each paired with the condition that determines it | agent |
| 2026-12-14 | Decision rule (Euler + budget) as an accounting block, closed with the steady state beyond T | b_T = 0 | b_T = 0 inflates the income component by 1/(1 − β^T) = 5.1 % at T = 300 | agent |
| 2026-12-14 | Decompositions by origin and by named channel, not by round | feedback rounds | rounds diverge (contraction 1.07, 1.74) | agent (rule of decompositions.md) |
| 2026-12-14 | Counterfactual list of section 6; "no endogenous policy" as a real-rate rule | interest-rate peg | the peg is ill-posed (indeterminate) | defaults accepted |
| 2026-12-14 | Robustness: one at a time over the validated ranges, plus a joint λ × h grid; counterfactuals rechecked at every point; findings restricted to where they apply | Sobol | 10 parameters, 2 modifications; one at a time is enough to find the thresholds, which closed forms then explain | agent |
| 2026-12-14 | F3 and F4 restated after robustness (F4 with its closed form and the sign condition s_H χ0 < 1) | report the "failures" | both failures were economics: a knife edge and a sign flip | agent |

## 15. Changelog

| Date | Change |
|---|---|
| 2026-12-14 | First complete analysis: Q1–Q3, counterfactuals, ladder, propagation, robustness, both reports. The vendored toolkit was updated during the run in three ways: `horizon_check` reports a singular H_U as ill-posed instead of raising; a declared input without effect has a zero Jacobian instead of a missing one; and the self-test's decision-rule example closes the budget with the steady state beyond T. The vendored `dag.py` escapes all TeX specials, and a failed `--plot` no longer stops the other outputs. |
| 2026-12-14 | Report compiled (Tectonic 0.17.0), with fixes where compiling showed problems. Values in `numbers.tex` are set in `\ensuremath{...}` instead of `$...$`: a value cited inside an equation had ended math mode and stopped the compile (the skill's `mechanisms_status.py` now flags `$...$`). Numbers in tables print true minus signs; numerical noise prints as 0.000. Table notes moved into the captions as `note.<table>` keys. No table exceeds the margins: shorter row labels in the decompositions, the channel and validation tables in `\small`, ragged-right text columns. Floats stay in their section (`placeins`). `code/dag.py` re-vendored from the skill: it routes edges around the nodes, and the DAG figure is redrawn. No result changed. The solution manifest's hash is re-recorded: that manifest changed only where it recorded the missing PDF. |

## 16. References

- Abel, A. B. (1990). Asset prices under habit formation and catching up with the Joneses. *American Economic Review* 80(2), 38–42.
- Auclert, A., Bardóczy, B., Rognlie, M. and Straub, L. (2021). Using the sequence-space Jacobian to solve and estimate heterogeneous-agent models. *Econometrica* 89(5), 2375–2408.
- Bilbiie, F. O. (2008). Limited asset markets participation, monetary policy and (inverted) aggregate demand logic. *Journal of Economic Theory* 140(1), 162–196.
- Galí, J. (2015). *Monetary Policy, Inflation, and the Business Cycle*, 2nd ed. Princeton University Press.
- Galí, J., López-Salido, J. D. and Vallés, J. (2007). Understanding the effects of government spending on consumption. *Journal of the European Economic Association* 5(1), 227–270.
- Kaplan, G., Moll, B. and Violante, G. L. (2018). Monetary policy according to HANK. *American Economic Review* 108(3), 697–743.
- Rotemberg, J. J. (1982). Sticky prices in the United States. *Journal of Political Economy* 90(6), 1187–1211.
- Shapley, L. S. (1953). A value for n-person games. In H. W. Kuhn and A. W. Tucker (eds.), *Contributions to the Theory of Games II*, 307–317. Princeton University Press.
- Simon, H. A. (1953). Causal ordering and identifiability. In W. C. Hood and T. C. Koopmans (eds.), *Studies in Econometric Method*, 49–74. Wiley.
