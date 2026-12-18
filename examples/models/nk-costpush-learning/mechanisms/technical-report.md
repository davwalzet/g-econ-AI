# NK-CPL: technical report on the mechanisms

> For agents and developers extending the mechanism analysis. Read it fully before
> changing anything. Model: `models/nk-costpush-learning/model.tex` (sha256
> `63914ac53dd2`). Solution: `models/nk-costpush-learning/solution/` (technical report,
> handoff; manifest sha256 `52f9c4935f0f`). Code: `code/` (rerun everything with
> `python models/nk-costpush-learning/mechanisms/code/run_all.py` from the examples
> folder). Human report: `report/report.pdf`. Status: `manifest.json`. Last updated:
> 2026-12-18.

## 0. Status at a glance

All numbers are responses to one standard deviation of the shock at t = 0, first order:
inflation Π in annualized percentage points (pp), output Y in % deviation, "cumulative
inflation" is the price level after 8 quarters in % (Σ_{t<8} Π_t / 4), "cumulative
output" is Σ_{t<20} Y_t.

| Question | Status | Answer in one line, with its number | Details |
|---|---|---|---|
| Q1: persistent cost-push shock ε^P → Π, Y, R, r, E_tπ | answered | Learning halves inflation on impact (0.152 vs 0.291 pp) because firms expect far less future cost-push (−0.989 pp, accounting); expected real wages offset 84% of that (+0.829), so the net expected-marginal-cost effect (−0.160) is 115% of the learning effect (−0.139). Output loses less (−0.443 vs −0.545) because policy tightens less | §5.1 |
| Q2: transitory cost-push shock ε^T → same | answered | Learning raises inflation on impact (0.453 vs 0.333) and nearly triples the 20-quarter output loss (−0.138 vs −0.049): agents put k = 22.5% of the surprise on the persistent part, so firms expect cost-push +0.857 pp; expected real wages offset 84% again. The learning effects of ε^T and ε^P are exactly proportional (factor −0.867) | §5.2, §8 |
| Q3: what learning, habits, smoothing add relative to the parent (EHL 2000, full info, h = 0, ρ_R = 0) | answered | Shapley, ε^P, Π impact (parent 0.308 → model 0.152): learning −0.145, smoothing −0.011, habits 0.000. ε^P, cumulative output (−0.204 → −0.443): smoothing −0.362, learning +0.090, habits +0.034 | §7 |
| Q4: the policy channel | answered | Under a real-rate rule (no endogenous policy) the learning effect on impact inflation is 1.11× the baseline's (1.36× cumulative): the Taylor rule dampens it by 10% (27%). The whole learning effect on output runs through policy: output does not move after a cost-push shock under the real-rate rule | §6 |
| Hypothesis: learning works through firms' expected future marginal cost, policy and wages second-order | tested | Confirmed for expected marginal cost (115% of the effect on impact by accounting; making firms myopic about the cost-push reverses the sign of the effect, −0.44× baseline). Rejected for wages: expected real wages offset 84% of the expected cost-push gap, and firms myopic about wages would have a 6.2× larger learning effect. Policy is second-order for inflation (above) but first-order for output | §5.1, §6 |

Validation: behavioral DAG vs solver 2.4e-13 (max relative difference, 4 shocks × 2
information regimes, every output including expectations, beliefs and forecast errors);
16 ladder variants 1.7e-13; perceived news response 4.1e-14; every decomposition adds up
to 1.6e-14; closed forms (blocks, filter, flexible-wage reduction) to 1.3e-14; every
reported counterfactual well posed; the robustness grid (56 points) holds every finding
(§10).

Known limitations, one line each:
- First order only (as the solution); learning is exact at first order (common
  information: beliefs are extra states).
- The solver is validated at the defaults only (user's choice); §10's grid is exploratory.
- Rounds of feedback diverge (contraction 2.8), so the analysis does not use them (§8).

## 1. Scope

- **Impulses** (user-confirmed): the persistent cost-push innovation ε^P (Q1) and the
  transitory one ε^T (Q2), one standard deviation each at t = 0 (σ_P = 0.0412, σ_T =
  0.1233 in pp of quarterly inflation; 400σ = 0.165 and 0.493 annualized pp), under
  learning and under full information. The demand and monetary shocks ε^b, ε^m are
  checked against the solver but not decomposed (identical under both regimes:
  learning concerns only u).
- **Outcomes**: inflation Π, output Y, the nominal rate R, the perceived real rate
  r = R − E_tΠ_{t+1}, agents' expected inflation over four quarters E_tπ (solver
  output `Epi4`), the real wage w, and the learning effect (learning minus full
  information) of each.
- **Horizons and summaries**: impact, peak (largest absolute value within 20 quarters,
  with its quarter) and cumulative (price level after 8 quarters for Π; sum over 20
  quarters for Y and w; sum over 20 quarters / 4 for R and r).
- **Order**: first (the solution is first order).
- **Reference (Q3)**: the parent of model.tex §2, Erceg-Henderson-Levin (2000) as in
  Galí (2015, ch. 6), under full information. Players: learning (switch: full
  information), external habits (h = 0), interest-rate smoothing (ρ_R = 0). The other
  modifications do not move the cost-push responses at first order: the demand shock and
  the monetary shock are other impulses, indexation is at the parent's value (ι = 0),
  and the two-component cost-push is the impulse itself.
- **Calibration policy** (user's choice): held fixed. ψ, the only recalibrated
  parameter, does not enter the first-order dynamics (no κ depends on it), so held
  fixed and recalibrated give the same numbers; the solver always recalibrates ψ, and the
  ladder variants match it to 1.7e-13 (§3).
- **Q4** (user-added): the policy channel; **hypothesis** (user-confirmed default):
  learning works almost entirely through firms' expected future marginal costs, with
  policy and wages second-order.

## 2. Definitions and conventions

- **Mechanism**: a chain of decisions, each agent choosing given the paths it takes as
  given. At first order every response splits exactly into a direct effect (the
  unknowns held at the steady state) and one general-equilibrium channel per unknown
  (Y, Π, w). Each number is labeled accounting (equilibrium paths held fixed) or
  counterfactual (model re-solved).
- **Learning in the DAG.** The behavioral DAG is the agents' *perceived* model: each
  block solves its problem under perfect foresight of the paths it expects. Each
  quarter agents get news a_t = u_t − ρ û^P_{t−1} (the forecast innovation) and revise
  the expected path of u by a_t·(1, kρ, kρ², …) (from (K1)–(K2): û^P moves by k a_t,
  û^T by (1 − k) a_t). The realized response is Σ_s a_s Φ_{t−s}, where Φ is the
  perceived equilibrium response to one unit of news at 0 (`bm.respond`). This is exact
  at first order because a_s depends only on the true components and the filter,
  never on the economy, in the baseline and in every counterfactual. Under full
  information there is one piece of news (at 0) and the expected path is the true one.
  Every decomposition is computed on Φ and superposed. So a block's "anticipation" at t
  is its response to what agents expect at t, E_t x_{t+j} = Σ_{s≤t} a_s Φ_{t+j−s}
  (`bm.expectation`).
- **Decompositions reported**: by origin (`tk.decompose`); price setting by input
  (`pricing_rule`: inflation = current cost-push + expected cost-push + current real
  wage + expected real wages, the last two being κ_p Σ β^j E_t w_{t+j}); consumption by
  input (nominal rate, expected inflation in the real rate, habit stock); the policy
  rate by input (Π, Y, m); under learning, the first impression (news at 0 alone) and
  the revisions (news at t ≥ 1).
- **Units**: DAG blocks work in fractions (log deviations; quarterly rates).
  `bm.UNITS` gives the solver's units: 100× for quantities, 400× for rates and u
  (annualized pp). Shock sizes: one standard deviation. Horizon T = 300 (grid points
  with ρ_P > 0.955: T = ⌈log 10⁻⁶ / log ρ_P⌉, so that ρ_P^T < 10⁻⁶). Window shown: 20 quarters.
- **Names** (DAG = solver = model.tex): `Y` = Y = y; `C` = C = c; `N` = N = n;
  `w` = w = w; `mc` = MC = mc; `Lam` = Lam = λ; `Pi` = Pi = π; `Pi_f` (inflation set by
  firms' decision rule); `Piw` = Piw = π^w; `Piw_f` (wage inflation set by unions);
  `R` = R = r (nominal rate); `rr` = r (solver; perceived real rate) = r_t − E_tπ_{t+1};
  `u` = u; `z` = z; `m` = m; beliefs `uP_hat`, `uT_hat` = û^P, û^T; shocks `eps_P`,
  `eps_T`, `eps_b`, `eps_m`. Learning effect = learning − full information.

## 3. The behavioral DAG

Spec: `dag/behavioral.json` (`dag/behavioral-report.json`: the same DAG with short notes, used only for the figures; `structure.py` checks they agree). Rendering: `dag/behavioral.txt`, `dag/behavioral.mmd`,
figure `report/figures/dag-behavioral.{pdf,png,tex}`.

| Block | Agent or kind | Takes as given | Outputs | model.tex eqs | Code (behavioral_model.py) | Block type |
|---|---|---|---|---|---|---|
| household | households (consumption) | real rate rr, demand shock z, habit stock Y(−1) | C, Lam | (L1)–(L2) | `household()` | sequence (Euler solved forward: λ_t = Σ_k rr_{t+k}; C = hY₋₁ + (1−h)(z − λ)) |
| labor_demand | technology | Y | N | (L7) | `labor_demand()` | simple |
| union | unions (Calvo wages) | w, N, C, Y(−1), Π(−1) | Piw_f | (L5) | `union()` | sequence (forward sum: Π^w_t = −κ_w Σ β^k (w − mrs)_{t+k} + ι_wΠ₋₁) |
| marginal_cost | technology + wedge | w, u | mc | (L4) | `marginal_cost()` | simple |
| pricing | firms (Calvo prices) | mc, Π(−1) | Pi_f | (L3) | `pricing()` | sequence (Π_t = κ_p Σ β^k mc_{t+k} + ι_pΠ₋₁) |
| policy | central bank | Π, Y, m | R | (L9) | `policy()` | sequence (smoothing: backward sum in ρ_R) |
| fisher | identity | R, Π(+1) | rr | (L2) | `fisher()` | simple |
| wage_inflation | identity | w, w(−1), Π | Piw | (L6) | `wage_inflation()` | simple |
| goods_market | equilibrium: Y | C, Y | goods = C − Y | (L8) | `goods_market()` | target |
| phillips | equilibrium: Π | Pi_f, Π | nkpc = Π^f − Π | — | `phillips()` | target |
| wage_index | equilibrium: w | Piw_f, w(−1), Π, w | wage = w₋₁ + Π^{w,f} − Π − w | (L6) | `wage_index()` | target |

Accounting-only block: `pricing_rule(w, u, Π(−1))` (marginal_cost and pricing composed),
inputs `PRICING_RULE_INPUTS`.

- **Unknowns and pairing**: goods ⇒ Y (output is what demand determines), nkpc ⇒ Π
  (inflation is what firms set), wage ⇒ w (the real wage is what the wage index, given
  unions' wage inflation, implies). All three conditions are written F − u.
- **Difference from the solver's computational DAG** (`solution/dag/dynamic.json`,
  unknowns Y, Π, w): that DAG contains the learning blocks (filter, components) and the
  Euler equation as a residual with C(+1). Here the filter lives outside the DAG, in the
  expected exogenous path (`bm.impulse`). Each forward-looking condition is a decision
  rule solved forward, so expectations are anticipation, not general equilibrium.
- **Causal structure** (`dag/structure.txt`): C1, simultaneous, 10 equations,
  determines Y, Π, w, N, mc, R, Π^f, rr, C, Π^{w,f}; then Π^w and Λ recursively. The
  whole economy is one simultaneous block.
- **Feedback loops** (`dag/loops.txt`, `results/structure.json`), 13. Parent's loops:
  real-wage persistence (w₋₁ in the wage index); unions respond to the real wage; the
  policy response to output through the real rate; the **price–wage loop** (inflation
  erodes the real wage under sticky nominal wages, which lowers marginal cost and
  inflation); expected inflation lowers the real rate, raises consumption, MRS, wages,
  marginal cost and inflation; the policy response to inflation through consumption,
  MRS, wages, marginal cost; two Phillips-curve loops (hours → MRS → wages → inflation,
  then expected inflation or policy back to demand). Habits add 3 loops (Y(−1) in
  consumption and in the MRS). Indexation adds 2, inactive at the defaults (ι = 0).
  **Learning adds no block and no loop**: it changes the impulse agents perceive, not
  the propagation graph. Smoothing adds no loop (R₋₁ is a state inside the policy block).
- **Consistency with the solver** (`results/consistency.json`): steady-state targets
  0 (deviations). Dynamics: max relative difference 2.4e-13 over ε^P, ε^T, ε^b, ε^m ×
  {learning, full} and every solver output the DAG has: Y, C, N, w, MC, Lam, Π, Π^w, R,
  r, u, z, m, Epi1, Epi4, fe_pi, uP_hat, uT_hat. The perceived news response
  (ge_solve on (1, kρ, kρ², …) × σ_a) matches `Solution.perceived_irf("a")` to 4.1e-14.
  All 16 ladder variants (h = 0, ρ_R = 0, both, none × learning/full × ε^P/ε^T) match
  the solver to 1.7e-13. Baseline `horizon_check`: well posed, smin ratio 1.00.
- **Certainty equivalence** (solver): the perceived transition matrix P is identical
  under learning and full information (max |ΔP| = 0); only the loadings Q differ.
  Agents' decision rules are the same functions of beliefs; learning changes only the
  beliefs.

## 4. Analytical results

`results/building_blocks.json`. Each closed form is checked against the toolkit's
Jacobian (finite differences on the block code); the max relative difference over all
blocks is 7.4e-16.

| Block | Closed-form Jacobian (T × T) | Sufficient statistic (value) |
|---|---|---|
| pricing | ∂Π^f_t/∂mc_s = κ_p β^{s−t}, s ≥ t; surprise part κ_p I | κ_p = (1−ξ_p)(1−βξ_p)/ξ_p = 0.1683 |
| marginal_cost | ∂mc/∂u = I/κ_p, ∂mc/∂w = I | u enters Π with coefficient 1 |
| household | ∂C_t/∂rr_s = −(1−h) for s ≥ t; ∂C/∂z = (1−h)I; ∂C_t/∂Y_{t−1} = h | h = 0.7, EIS 1 |
| union | ∂Π^{w,f}_t/∂w_s = −κ_wβ^{s−t}; N: +κ_wφβ^{s−t}; C: +κ_w/(1−h)β^{s−t}; Y₋₁: −κ_wh/(1−h) | κ_w = 0.00705 (wages very sticky) |
| policy | ∂R_t/∂Π_s = (1−ρ_R)φπ ρ_R^{t−s}, t ≥ s; same with φ_y for Y; ρ_R^{t−s} for m | ρ_R = 0.85, φπ = 1.5, φ_y = 0.125 |

**The filter** (checked against the solver to 1.7e-15):
- k = 1 − μ/ρ = 0.2247 with μ = ρ(1 − k) = 0.69, the MA root of the Smets-Wouters
  ARMA(1,1) the components were matched to.
- News after ε^P: a_t = σ_P μ^t. After ε^T: a_0 = σ_T, a_t = −ρkσ_T μ^{t−1}.
- Belief error e_t = u^P_t − û^P_t: (1−k)σ_P μ^t after ε^P, −kσ_T μ^t after ε^T.
  Both decay at μ.
- Firms' anticipation of the cost push in inflation is Σ_{j≥1} β^j E_t u_{t+j} =
  βρ/(1−βρ) · û^P_t, with βρ/(1−βρ) = 7.74 (checked to 1.7e-15). Under full
  information û^P = u^P, so the learning effect through this term is
  −βρ/(1−βρ) · e_t exactly.
- Firms' direct response on impact per unit of u, at constant wages:
  - full information, persistent: Σβ^jρ^j = 1/(1−βρ) = 8.74;
  - full information, transitory: 1;
  - learning, either shock: 1 + kβρ/(1−βρ) = 2.74.

  This is the whole mechanism in one line. Learning moves the direct response to a
  persistent shock from 8.74 to 2.74, and to a transitory one from 1 to 2.74.
- **News mixture**: the perceived response to one unit of news is (1 − k) times the
  full-information response to a unit transitory shock plus k times the response to a
  unit persistent shock (linearity in the expected path; 1.3e-14).

**General-equilibrium closed form** (three-equation reduction: h = 0, ρ_R = 0, flexible
wages w = (1+φ)y, κ = κ_p(1+φ)). The DAG is built with `wage_index` replaced by
w = mrs. In this reduction:
- under learning, π_t = A_u u_t + A_P û^P_t and y_t = B_u u_t + B_P û^P_t;
- under full information, π_t = A_u u^T_t + Ψ u^P_t;
- A_u = 0.690, A_P = 0.322, Ψ = A_u + A_P = 1.012.

So the learning effect on inflation is exactly −A_P e_t (`results/propagation.json`,
2.5e-14). Every closed form matches the DAG to 5.3e-15 and is well posed.

## 5. Decompositions

Files: `results/q1_persistent.json`, `results/q2_transitory.json` (with `_paths.csv`,
40 quarters, every component under both regimes). Add-up errors: 1.6e-14 (Q1),
1.4e-14 (Q2), relative to the largest response. All numbers below are accounting.

### 5.1 Q1: the persistent cost-push shock ε^P

Totals (learning / full information / learning effect):

| Outcome | Impact | Peak (quarter) | Cumulative |
|---|---|---|---|
| Π (pp) | 0.152 / 0.291 / −0.139 | at impact | 0.120 / 0.153 / −0.033 (price level, %) |
| Y (%) | −0.011 / −0.022 / +0.010 | −0.050 (q5) / −0.071 (q4) | −0.443 / −0.545 / +0.102 |
| R (pp) | 0.033 / 0.064 | 0.061 (q3) / 0.093 (q2) | 0.107 / 0.131 |
| r perceived (pp) | +0.022 / −0.108 | 0.059 (q4) / −0.108 (q0) | 0.126 / 0.077 |
| E_tπ, 4 q (pp) | 0.003 / 0.084 | | |
| w (%) | −0.036 / −0.067 | −0.096 (q5) / −0.130 (q3) | −1.279 / −1.572 |

**By origin** (`decompose`). Inflation = direct + via w (via Y and via Π are exactly 0:
Y does not enter price setting, and indexation is off):
- learning: impact 0.452 direct, −0.300 via w;
- full information: impact 1.441 direct, −1.150 via w;
- cumulative: 1.229 / −1.109 (learning) and 1.986 / −1.832 (full).

The real wage moves through inflation (impact −0.040 learning, −0.080 full) and through
its own lag (cumulative −1.166 / −1.426), not through output (+0.001 / +0.002
cumulative). Output moves through Π, which is policy and expected inflation (impact
−0.016 / −0.040; cumulative −0.255 / −0.336), and through Y, which is habits and policy's
output response (−0.188 / −0.209).

**Inflation by input of price setting** (surprise and anticipation; pp):

| Component | Learning: impact | Full: impact | Effect: impact | Learning: cum. | Full: cum. | Effect: cum. |
|---|---|---|---|---|---|---|
| current cost-push | 0.165 | 0.165 | 0 | 0.227 | 0.227 | 0 |
| expected cost-push | 0.287 | 1.276 | −0.989 | 1.002 | 1.758 | −0.757 |
| current real wage | −0.025 | −0.045 | +0.021 | −0.109 | −0.151 | +0.042 |
| expected real wages | −0.275 | −1.105 | +0.829 | −1.000 | −1.681 | +0.681 |
| total | 0.152 | 0.291 | −0.139 | 0.120 | 0.153 | −0.033 |

The current cost-push is identical across regimes: u is observed, E_t u_t = u_t.

**Hypothesis test (accounting)**:
- Firms' expected marginal cost (expected cost-push plus expected real wages) carries
  −0.160 of the −0.139 learning effect on impact inflation, 115%. Cumulatively it is
  −0.075 of −0.033, 227%.
- Current marginal cost works the other way: +0.021 on impact, +0.042 cumulative.
- Within expected marginal cost, expected real wages offset 84% of the expected
  cost-push gap on impact and 90% cumulatively.

So the effect runs through expectations of marginal cost, as hypothesized, but not
"with wages second-order". Firms expect lower real wages because they expect higher
inflation to erode sticky nominal wages (κ_w = 0.007). This is the price–wage loop, and
it dampens the expected cost-push gap by a factor of about 6 (§6). Expected inflation
over four quarters splits the same way: 0.216 expected cost-push and −0.217 expected
real wages under learning; 0.962 and −0.920 under full information.

**Consumption by input** (cumulative over 20 quarters, % ; learning / full):
- nominal rate −0.016 / −0.057;
- expected inflation (Fisher) −0.115 / −0.103;
- habit stock −0.312 / −0.385.

Learning lowers the output loss mainly because the nominal rate rises less. Policy's
response to inflation peaks at 0.069 pp under learning and 0.102 under full
information. Under full information, expected inflation jumps (E_tπ +0.084), so the
perceived real rate falls on impact (−0.108). Under learning, expected inflation barely
moves (+0.003), and the real rate rises at once (+0.022).

**First impression vs revisions** (learning). On impact everything is the first
impression: agents put k = 22.5% of the 0.165 pp surprise on the persistent part.
Afterwards they are surprised again every quarter: a_1 = 0.114 pp, a_t = σ_Pμ^t > 0,
the serially correlated forecast errors of the solution report.
- Price level after 8 quarters: first impression 0.038, revisions 0.082 (69%).
- Cumulative output: first impression −0.135, revisions −0.307 (69%).

So most of learning's cumulative effect comes from the slow revision of beliefs toward
persistence. Learning thus lowers inflation early and adds a small tail (Π is above the
full-information path from quarter 3: figure `first-impression`).

### 5.2 Q2: the transitory cost-push shock ε^T

| Outcome | Impact (L / F / effect) | Peak (quarter) | Cumulative (L / F / effect) |
|---|---|---|---|
| Π (pp) | 0.453 / 0.333 / +0.120 | at impact | 0.042 / 0.013 / +0.029 |
| Y (%) | −0.034 / −0.025 / −0.009 | −0.046 (q1) / −0.029 (q1) | −0.138 / −0.049 / −0.089 |
| R (pp) | 0.099 / 0.073 | at impact | 0.032 / 0.011 |
| r perceived (pp) | 0.066 / 0.178 | at impact | 0.041 / 0.083 |
| E_tπ, 4 q (pp) | 0.009 / −0.062 | | |

Inflation by input on impact (L / F):
- current cost-push 0.493 / 0.493;
- expected cost-push 0.857 / 0;
- current real wage −0.073 / −0.055;
- expected real wages −0.824 / −0.105.

The learning effect on impact is +0.120. Expected marginal cost carries +0.138 of it
(115% again), and expected real wages offset 84% of the expected cost-push gap.

Consumption cumulatively (L / F):
- nominal rate +0.004 / +0.040;
- expected inflation −0.044 / −0.054;
- habit −0.099 / −0.035.

Learning makes policy tighten more, as R peaks at 0.099 vs 0.073 pp, and longer. Under
full information expected inflation falls (−0.062: the real wage must recover, so
inflation undershoots), while under learning it rises (+0.009).

First impression vs revisions:
- Price level: 0.113 vs −0.071.
- Output: −0.404 vs +0.266.

The first impression treats 22.5% of the shock as persistent. The revisions, negative
news a_t = −ρkσ_Tμ^{t−1}, undo it.

**Identical shares.** The shares in Q1 and Q2 are identical (115%, 84%, …). The learning
effect is the response to the belief error, which decays at μ for both shocks. So the
two learning effects are proportional at every horizon and in every variable, with
factor −kσ_T/((1−k)σ_P) = −0.867 (§8).

## 6. Counterfactuals

`results/counterfactuals.json` (paths in `counterfactuals_paths.csv`). Each model is
re-solved under learning and full information, agents' information unchanged.
Well-posedness: `horizon_check` on each distinct model. Numbers are for ε^P. For ε^T
every "relative" number is identical, by the proportionality of §8.

| Counterfactual | What changes | Well posed | Π impact L / F / effect (rel. to baseline) | Y cum. L / F / effect | Reading |
|---|---|---|---|---|---|
| baseline | — | yes (smin 1.00) | 0.152 / 0.291 / −0.139 (1) | −0.443 / −0.545 / +0.102 | |
| firms myopic about the cost-push | `pricing` → `pricing_rule`, modify (pricing, u): no_anticipation | yes | 0.094 / 0.033 / +0.061 (−0.44) | −0.091 / −0.062 / −0.028 | Without the expected cost-push the learning effect reverses sign: the expected cost-push channel is 1.44× the learning effect |
| firms myopic about real wages | (pricing, w): no_anticipation | yes | 0.392 / 1.254 / −0.863 (6.21) | −3.22 / −4.36 / +1.14 | The price–wage loop dampens the learning effect six-fold |
| real-rate rule | `policy` → R = Π(+1) + m | yes | 0.156 / 0.310 / −0.154 (1.11) | 0 / 0 / 0 | The Taylor rule dampens the learning effect on inflation by 10% on impact (27% over 8 quarters: 1.36×); without endogenous policy, output does not respond to cost-push shocks at all |
| no policy response to output | modify (policy, Y): cut | yes | 0.148 / 0.276 / −0.128 (0.92) | −0.709 / −0.901 / +0.192 | Learning effect on output doubles (2.02× impact, 1.89× cum.) |
| households ignore expected inflation | modify (fisher, Π): cut | yes | 0.153 / 0.294 / −0.141 (1.01) | −0.357 / −0.530 / +0.173 | The Fisher channel offsets about 40% of the learning effect on output (1.69× without it) |
| no policy response to inflation | modify (policy, Π): cut | **no** (smin ratio 2.3e3: indeterminate) | not reported | | |

## 7. The ancestry ladder

`results/ladder.json` (whole-path Shapley values in `ladder_paths.csv`).

- **Parent and switches**: the parent is full information (`impulse(info="full")`),
  h = 0 (`switches=("habits",)`) and ρ_R = 0 (`("smoothing",)`), with indexation at 0.
- **Recovering the parent**: all switches off reproduces the solver's parent
  (`solve({"full_info": 1, "h": 0, "rho_R": 0})`) to 1.7e-13 (§3). In the further
  flexible-wage limit it reproduces the three-equation closed form (§4). Every variant
  is well posed.
- **Calibration**: held fixed. ψ does not enter, so the steady state of the
  percentages does not move.

Sequential ladder in model.tex's order (habits, learning, smoothing) and Shapley values:

| Shock, statistic | Parent | +habits | +learning | +smoothing | φ habits | φ learning | φ smoothing | largest interaction |
|---|---|---|---|---|---|---|---|---|
| ε^P, Π impact | 0.308 | 0.308 | 0.156 | 0.152 | 0.000 | −0.145 | −0.011 | learning×smoothing +0.013 |
| ε^P, price level 8 q | 0.181 | 0.181 | 0.137 | 0.120 | −0.001 | −0.038 | −0.022 | +0.011 |
| ε^P, Y cumulative | −0.204 | −0.167 | −0.098 | −0.443 | +0.034 | +0.090 | −0.362 | learning×smoothing +0.022 |
| ε^T, Π impact | 0.336 | 0.336 | 0.467 | 0.453 | 0.000 | +0.126 | −0.008 | −0.011 |
| ε^T, price level 8 q | 0.014 | 0.014 | 0.052 | 0.042 | −0.001 | +0.033 | −0.005 | −0.009 |
| ε^T, Y cumulative | 0.038 | 0.037 | −0.023 | −0.138 | +0.006 | −0.078 | −0.104 | learning×smoothing −0.019 |

The JSON also holds Y peak. Its interactions are large (up to 0.053) because the peak
quarter moves across variants; prefer cumulative output.

Reading:
- Learning is the modification that matters for inflation: 93% of the change on impact
  for ε^P and 108% for ε^T.
- Smoothing is the modification that matters for cumulative output after ε^P. The
  smoothed rule raises rates later but for longer, more than doubling the output loss.
- Habits barely matter for cost-push inflation.
- The cost-push wedge is the parent's shock under full information. The parent's
  response to ε^P is 0.308 pp on impact.

## 8. Propagation

`results/propagation.json`.
- **Modes** of the solver's true-state transition matrix (eigenvalue, half-life in
  quarters, owners):

  | Mode | Eigenvalue | Half-life | Owned by |
  |---|---|---|---|
  | demand shock | 0.90 | 6.6 | z |
  | persistent component | 0.89 | 5.9 | u^P |
  | policy–consumption–wage cycle | 0.731 ± 0.108i | 2.3 | R, C, w |
  | beliefs | 0.69 | 1.9 | û^P |
  | price dispersion | 0.667 | 1.7 | Δ^p (zero at first order) |
  | real wage | 0.646 | 1.6 | w, C |

  Under full information û^P = u^P, and the 0.69 mode is replaced by a second 0.89. The
  only mode learning adds is μ = ρ(1 − k) = 0.69, the belief error. The endogenous modes
  are identical.
- **Learning effect = response to the belief error.** Because decision rules are the
  same (certainty equivalence), learning minus full information is the response to
  agents' misreading of u^P as u^T, e_t, which decays at μ for both shocks. Hence:
  - the learning effects of ε^T and ε^P are proportional at every t and in every
    variable, with factor −kσ_T/((1−k)σ_P) = −0.867 (checked to 8.6e-14,
    `propagation_learning_effect.csv`);
  - in the flexible-wage reduction, Δπ_t = −A_P e_t exactly (2.5e-14).
- **Feedback rounds** (`feedback_rounds` on the perceived news response, pairing
  goods⇒Y, nkpc⇒Π, wage⇒w) diverge. The round norms grow (4.7, 17.7, 17.1, 62.3, …;
  contraction 2.8 after 30 rounds). The price–wage loop moves w by the full change in
  inflation each round. The equilibrium is not the limit of the rounds, and the reports
  do not use them.

## 9. Beyond first order

Not applicable: the solution is first order (user's choice in dev-solve-dsge), and
under common information learning is exact at first order. The questions are not about
state dependence, sign or size.

## 10. Robustness

`results/robustness.json`, figure `robustness`. One parameter at a time, 7 points each
over the solver's accuracy-check draw ranges, for ρ_P, σ_T, ξ_p, ξ_w, h, φπ, ρ_R and φ:
56 points. This is exploratory: the user validated the solver at the defaults only. At
every point the DAG is rechecked against the solver (max 3.7e-7, at ρ_P = 0.98 with T = 684: truncation; elsewhere below 2e-14), and the real-rate
rule with `horizon_check` (T = 150).

| Finding | Holds | Notes |
|---|---|---|
| F1 learning lowers Π on impact after ε^P | 56/56 | |
| F2 learning raises Π on impact after ε^T | 56/56 | |
| F3 expected marginal cost carries ≥ 100% of the learning effect on impact Π | 56/56 | share ranges 1.02 (ξ_p = 0.85) to 1.81 (ξ_p = 0.40) |
| F4 expected real wages offset > 50% of the expected cost-push gap | 56/56 | offset ranges 0.59 (ρ_P = 0.5 and ξ_p = 0.85) to 0.95 (ρ_P = 0.98) |
| F5 learning lowers the 20-q output loss after ε^P, raises it after ε^T | 56/56 | |
| F6 the Taylor rule dampens the learning effect on impact Π | 56/56 | real-rate rule well posed at every point |

The size of the wage offset depends mainly on price stickiness ξ_p and persistence ρ_P.
More persistent shocks and more flexible prices raise expected inflation and so the
expected erosion of real wages. The share is invariant to σ_T: k changes from 0.07 to
0.83, but the shares are ratios of responses to the same belief-error path (§8).

## 11. Validation summary

| Check | Result | Where |
|---|---|---|
| Toolkit self-test | 29/29 pass | `code/tests/`, `python code/mechanisms_toolkit.py` |
| Behavioral DAG vs solver, steady state | targets exactly 0 (deviations) | `results/consistency.json` |
| Behavioral DAG vs solver, responses (8 shock/info pairs, 18 outputs) | 2.4e-13 | `results/consistency.json` |
| Perceived news response vs solver | 4.1e-14 | `results/consistency.json` |
| Ladder variants vs solver (16) | 1.7e-13 | `results/consistency.json` |
| Certainty equivalence (P identical) | 0 | `results/consistency.json` |
| Decompositions add up | 1.6e-14 | `results/q1_persistent.json`, `q2_transitory.json` |
| Analytical vs numerical (blocks, filter, mixture, flexible-wage GE) | 7.4e-16, 1.7e-15, 1.3e-14, 5.3e-15 | `results/building_blocks.json` |
| Learning-effect proportionality; −A_P e | 8.6e-14; 2.5e-14 | `results/propagation.json` |
| Counterfactuals well posed | 5 of 6; no-inflation-response ill-posed, not reported | `results/counterfactuals.json` |
| Robustness grid DAG vs solver | 3.7e-7 (ρ_P = 0.98, truncation at T = 684) | `results/robustness.json` |
| Tests | 20 pass (`pytest models/nk-costpush-learning/mechanisms/code/tests`) | `code/tests/test_mechanisms.py` |

## 12. Code map

Run from the examples folder, in its `.venv` (solver installed with
`pip install -e models/nk-costpush-learning/solution/code`; needs numpy, scipy,
matplotlib, pytest):

```bash
python models/nk-costpush-learning/mechanisms/code/run_all.py                    # everything (~5 min)
python models/nk-costpush-learning/mechanisms/code/run_all.py --skip-robustness  # ~1 min
pytest models/nk-costpush-learning/mechanisms/code/tests                         # 20 tests, ~1 min
```

| File | Purpose |
|---|---|
| `code/mechanisms_toolkit.py` | vendored, unmodified (mechanisms-dsge) |
| `code/dag.py` | vendored, unmodified (dev-solve-dsge) |
| `code/behavioral_model.py` | blocks; `build(params, switches)`; `steady_state(model)`; `impulse(shock, info, T, size, params)` → `Impulse` (news, expected path per unit of news, beliefs, true components); `news_sequence`; `respond(model, ss, imp, T, jac, modify)` (ge_solve on the news path, superposed; `.news_response` keeps the per-news result); `superpose`; `expectation(x, news, j)`; `news_accounting`; `pricing_rule` (accounting); `UNITS`, `SOLVER_NAME`, `LABELS`; `SWITCHES`, `PLAYERS`; `solver_solution(params, switches, info)` |
| `code/analyses/common.py` | `variant()` (cached model, ss, Jacobians), `respond(shock, info, switches, params, ...)`, summaries (`summary`, `at`, `cumulative`), `expected`, `epi4`, JSON/CSV writers, `require` |
| `code/analyses/consistency.py` | DAG vs solver (all shocks, both regimes, ladder variants, news response), certainty equivalence, baseline horizon check |
| `code/analyses/structure.py` | dag.py renderings, structure, loops named and attributed |
| `code/analyses/building_blocks.py` | closed forms of §4 |
| `code/analyses/shock_analysis.py` | Q1/Q2 engine: by origin, price setting / consumption / policy by input, first impression vs revisions, the hypothesis split |
| `code/analyses/q1_persistent.py`, `q2_transitory.py` | thin wrappers |
| `code/analyses/propagation.py` | modes, proportionality, −A_P e, feedback rounds |
| `code/analyses/counterfactuals.py` | §6 |
| `code/analyses/ladder.py` | §7 |
| `code/analyses/robustness.py` | §10 (≈ 5 min) |
| `code/make_figures.py`, `code/make_tables.py` | figures, `report/numbers.tex`, `report/tables/` from `results/` only |
| `code/run_all.py` | the single entry point |
| `code/tests/test_mechanisms.py` | 20 tests |

How to extend:
- **Another shock or size**: `bm.impulse(shock, info, T, size)`, then
  `bm.respond(...)`. Decompose with `tk.decompose(res, var)`. Account for a block with
  `bm.news_accounting(res, tk.input_accounting(res.news_response, ...))`. Never call
  `input_accounting` on the superposed result: Jacobians must act on the perceived
  paths.
- **A new question**: add `code/analyses/q5_<topic>.py` with `main()` returning check
  lines, add it to `ANALYSES` in `run_all.py`, add its figure to `make_figures.py` and
  its numbers to `make_tables.py`.
- **A channel cut**: `respond(..., modify={(block, input): "cut" | "no_anticipation"})`.
  To act on the cost-push separately, replace `pricing` with `bm.pricing_rule` first
  (`counterfactuals.pricing_by_input()`). Check every new model with `tk.horizon_check`.
- **A new switch**: add it to `SWITCHES`, verify the variant against the solver (as
  `consistency.py` does), and add it to `PLAYERS`.
- **Different information** (e.g. another filter or gain): change `impulse()`. The news
  sequence must be exogenous to the economy for the superposition to be exact.

## 13. Open issues and caveats

- The solver is validated at the defaults only. §10's grid is exploratory, though the
  DAG matches the solver at every point.
- The provisional calibration of φ, ε, ρ_b, σ_b, ρ_m, σ_m (solution manifest) does not
  affect the cost-push mechanisms except through φ, and φ is on the robustness grid.
- Price setting is in real-marginal-cost form. Its "expected real wages" term is mostly
  the expected price level eroding sticky nominal wages. A split of w into the nominal
  wage and the price level was tried and dropped: both levels shift permanently, so the
  pieces are about 20 times the total (mostly cancellation).
- Feedback rounds diverge (§8): no round-by-round story is reported.

## 14. Decision log

| Date | Decision | Alternatives | Reason | Decided by |
|---|---|---|---|---|
| 2026-12-18 | Questions Q1 (ε^P), Q2 (ε^T), Q3 (ladder vs EHL full info), Q4 (policy channel); hypothesis on expected marginal cost | narrower set | user's selection | user |
| 2026-12-18 | Calibration policy held fixed | recalibrated | ψ does not enter the dynamics; identical results | user (default) |
| 2026-12-18 | Learning handled by superposing the perceived response to each period's news | sticky-expectations Jacobians; beliefs as an exogenous DAG input | exact at first order under common information; keeps surprise/anticipation meaningful; no extra blocks | agent |
| 2026-12-18 | Blocks in log-linear form (L1)–(L9), decision rules solved forward | nonlinear blocks | the analysis is first order; (L) matches the solver's linearization to 1.1e-15 | agent |
| 2026-12-18 | Wage condition written w₋₁ + Π^{w,f} − Π − w (F − w form) | Π^{w,f} − Π^w | needed for the pairing and feedback rounds | agent |
| 2026-12-18 | "No policy response" = real-rate rule | cutting the Π response | the cut is indeterminate (smin ratio 2.3e3) | agent |
| 2026-12-18 | Robustness over the solver's accuracy draw ranges, labelled exploratory | none (defaults only) | the user validated only the defaults; the findings' robustness is informative | agent |
| 2026-12-18 | Price setting split w = nominal wage − price level dropped | keep | mostly cancellation | agent |

## 15. Changelog

| Date | Change |
|---|---|
| 2026-12-18 | First complete analysis: Q1–Q4 and the hypothesis answered. |

## 16. References

- Erceg, C. J., D. W. Henderson and A. T. Levin (2000), "Optimal monetary policy with
  staggered wage and price contracts", *Journal of Monetary Economics* 46(2), 281–313.
- Erceg, C. J. and A. T. Levin (2003), "Imperfect credibility and inflation
  persistence", *Journal of Monetary Economics* 50(4), 915–944.
- Galí, J. (2015), *Monetary Policy, Inflation, and the Business Cycle*, 2nd ed.,
  Princeton University Press, ch. 6.
- Smets, F. and R. Wouters (2007), "Shocks and frictions in US business cycles: a
  Bayesian DSGE approach", *American Economic Review* 97(3), 586–606.
- IMF Working Paper WP/24/260 (2024), "Monetary Policy and Inflation Scares".
- Auclert, A., B. Bardóczy, M. Rognlie and L. Straub (2021), "Using the sequence-space
  Jacobian to solve and estimate heterogeneous-agent models", *Econometrica* 89(5),
  2375–2408.
- Cochrane, J. H. (2011), "Determinacy and identification with Taylor rules", *Journal
  of Political Economy* 119(3), 565–615.
- Shapley, L. S. (1953), "A value for n-person games", in *Contributions to the Theory
  of Games II*, Princeton University Press, 307–317.
- McKay, A. and C. K. Wolf (2023), "What can time-series regressions tell us about
  policy counterfactuals?", *Econometrica* 91(5), 1695–1725.
