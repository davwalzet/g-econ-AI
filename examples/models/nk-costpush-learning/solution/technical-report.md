# NK-CPL: technical report on the solution

> For agents and developers working on the solver. Read it fully before changing code.
> Specification: `models/nk-costpush-learning/model.tex` (sha256 `63914ac53dd2`; the
> copy this solution was built from is `model-snapshot.tex`). Code: `code/`. Human
> report: `report/report.pdf`. Usage guide for solve-dsge: `handoff.md`. Status:
> `manifest.json`. Last updated: 2026-12-18.

## 0. Status at a glance

| Concept | Method (API name) | Status | Default | Accuracy | Solve time |
|---|---|---|---|---|---|
| Steady state | `closed_form` | verified | yes | max residual 3.6e-15 (21 parameter draws) | < 0.1 ms |
| First-order perturbation, learning and full information | `first_order` | verified | yes | 21 of 21 stable roots; QZ vs sequence space 3.5e-16; sympy vs hand-derived linear system 1.1e-15 | 1.4 ms (first call in a process: 0.25 s to compile the sympy Jacobians) |

Known limitations, one line each:
- First order only: no risk effects, no welfare, no zero lower bound.
- Validated at the default calibration only (solution brief). Random draws away from the defaults pass every check (section 8), but are not "validated" in the contract's sense.
- The Kalman filter is stationary (infinite history). Transitional learning with a time-varying gain is not implemented.
- Shocks are unanticipated by construction. `transition()` treats every innovation as a surprise at its date.

## 1. Scope (the solution brief)

All items were decided by the user at the step-3 checkpoint on 2026-12-18. Each was the
recommended default.

- **Purpose.** Study how inflation, output and policy respond to cost-push shocks when
  agents observe only the total cost-push shock and must learn its persistent and
  transitory components. Compare with full information.
- **Target rung: first-order perturbation.**
  - First order is exact for the learning part. Information is common, and the
    unobserved components are exogenous and linear-Gaussian, so the Kalman filter is
    exact and its beliefs are additional state variables (model.tex section 5.1).
  - The steady state alone would miss all dynamics.
  - Second order would add risk corrections and welfare. The user did not ask for
    these.
- **Inputs that may vary.** All parameters of `calibration.DEFAULTS`, including the
  switches `full_info`, `iota_p`, `iota_w` and `h`. Validated range: the defaults only
  (user's choice). Admissible ranges are in section 2.4.
- **Outputs.**
  - Impulse responses to the four true shocks.
  - Agents' beliefs, inflation expectations and forecast errors.
  - Simulations, theoretical moments and variance decompositions.
  - The state-space form for Kalman-filter estimation.
- **Downstream use.** Mechanism analysis (mechanisms-dsge), likelihood estimation
  (fast solves: 1.4 ms) and simulations.
- **Language and environment.** Python ≥ 3.10 with numpy, scipy, sympy, pandas,
  matplotlib and pytest. The environment is `examples/.venv`.
- **Accuracy targets.** Machine-precision agreement (below 1e-10) between QZ and the
  sequence space, between the sympy and hand-derived linearizations, with the closed
  forms, and with the filter superposition.

## 2. The model as solved

### 2.1 Economics in brief

A quarterly medium-scale New Keynesian model without capital.
- **Agents and frictions.** Households with external habits h·C_{t−1} and log utility;
  Calvo prices (ξ_p) and wages (ξ_w), with optional indexation ι_p and ι_w; Dixit-Stiglitz
  aggregators; production Y = N; a Taylor rule with smoothing.
- **Shocks.**
  - A cost-push wedge on marginal cost, u_t = u^P_t + u^T_t: a persistent AR(1)
    component plus an i.i.d. component, normalized to enter the price Phillips curve
    with coefficient one.
  - A discount-factor (demand) shock z_t and a monetary shock m_t, both observed.
- **Information.** All agents (households, firms, central bank) observe u_t but not
  its components, and learn them with a stationary Kalman filter. The switch
  `full_info = 1` makes the components observed.
- **Parent.** Erceg, Henderson and Levin (2000), in the form of Galí (2015, ch. 6),
  under full information.
- **Closest relative.** "Monetary Policy and Inflation Scares", IMF WP/24/260 (2024),
  attributed to Erceg, Lindé and Trabandt.

### 2.2 Equilibrium conditions as implemented

All conditions are in `code/nk_costpush_learning/equations.py: residuals_symbolic()`, in
model.tex numbering. Each residual is zero in equilibrium. Positive variables are coded in
logs: `x["v"]` is the log, `X["v"]` = exp(log) is the level; L = lag, F = lead. Labels and
DAG blocks are in `equations.EQUATIONS`.

| # | Condition (model.tex) | Code form | DAG block |
|---|---|---|---|
| N1 | Λ_t = Z_t/(C_t − hC_{t−1}) | `lam − z + log(C − h C_lag)` | households |
| N2 | Λ_t = βR_t E_t[Λ_{t+1}/Π_{t+1}] | `Lam − β R Lam_lead/Pi_lead` (levels) | euler |
| N3 | K^p_t = 𝓜_p Λ_t Y_t MC_t + βξ_p E_t[(Π_{t+1}/Π_t^{ι_p})^{ε_p} K^p_{t+1}] | levels | pricing |
| N4 | F^p_t = Λ_t Y_t + βξ_p E_t[(Π_{t+1}/Π_t^{ι_p})^{ε_p−1} F^p_{t+1}] | levels | pricing |
| N5 | p*_t = K^p_t/F^p_t | logs | pricing |
| N6 | 1 = (1−ξ_p)(p*_t)^{1−ε_p} + ξ_p(Π_{t−1}^{ι_p}/Π_t)^{1−ε_p} | levels | price_index (target) |
| N7 | K^w_t = 𝓜_w ψ Z_t N_t^{1+φ} + βξ_w E_t[(Π^w_{t+1}/Π_t^{ι_w})^{ε_w(1+φ)} K^w_{t+1}] | levels | wage_setting |
| N8 | F^w_t = Λ_t w_t N_t + βξ_w E_t[(Π^w_{t+1}/Π_t^{ι_w})^{ε_w−1} F^w_{t+1}] | levels | wage_setting |
| N9 | (w*_t)^{1+ε_wφ} = K^w_t/F^w_t | logs | wage_setting |
| N10 | 1 = (1−ξ_w)(w*_t)^{1−ε_w} + ξ_w(Π_{t−1}^{ι_w}/Π^w_t)^{1−ε_w} | levels | wage_index (target) |
| N11 | Π^w_t = (w_t/w_{t−1})Π_t | logs | wage_inflation |
| N12 | MC_t = Φ_t w_t, log Φ_t = u_t/κ_p | logs | marginal_cost |
| N13 | Y_tΔ^p_t = N_t | logs | production |
| N14 | Δ^p_t = (1−ξ_p)(p*_t)^{−ε_p} + ξ_p(Π_{t−1}^{ι_p}/Π_t)^{−ε_p}Δ^p_{t−1} | levels | price_dispersion |
| N15 | Y_t = C_t | logs | goods_market |
| N16 | R_t/R = (R_{t−1}/R)^{ρ_R}[Π_t^{φ_π}(Y_t/Y)^{φ_y}]^{1−ρ_R}e^{m_t} | logs | policy |
| K1/X1 | û^P_t = ρ_P û^P_{t−1} + L11 e1_t + L12 e2_t | levels | learning |
| K2/X2 | û^T_t = L21 e1_t + L22 e2_t | levels | learning |
| X5 | u_t = û^P_t + û^T_t | levels | learning |
| X3 | z_t = ρ_b z_{t−1} + σ_b ε^b_t | levels | exogenous |
| X4 | m_t = ρ_m m_{t−1} + σ_m ε^m_t | levels | exogenous |

**The perceived model** (agents' information). The code solves the model as the agents
see it.
- The cost-push states are the beliefs (û^P, û^T), driven by the perceived innovations
  (e1, e2) through the loadings `equations.loadings(p)`:
  - learning: L = [[kσ_a, 0], [(1−k)σ_a, 0]], with e1 = a_t/σ_a, where
    a_t = u_t − ρ_P û^P_{t−1} is the agents' forecast error of u. This is (K1)–(K2) in
    innovation form; e2 is unused (zero loading).
  - full information: L = [[σ_P, 0], [0, σ_T]], with e1 = ε^P and e2 = ε^T. The beliefs
    are then the true components (X1)–(X2).
- With learning, (K1) û^P_t = ρ_P û^P_{t−1} + k(u_t − ρ_P û^P_{t−1}) and (K2)
  û^T_t = u_t − û^P_t are equivalent to the innovation form, given (X5).

**True economy** (`first_order.true_state_space`).
- It appends the true components (uP, uT) as states.
- Under learning it substitutes
  e1_t = [ρ_P(uP_{t−1} − û^P_{t−1}) + σ_P ε^P_t + σ_T ε^T_t]/σ_a.
- This is exact: a_t = u_t − ρ_P û^P_{t−1} = ρ_P uP_{t−1} + σ_P ε^P_t + σ_T ε^T_t −
  ρ_P û^P_{t−1}.

### 2.3 Variables

Code vector order: `steady_state.VARIABLES` = C, Y, N, w, MC, Lam, Pi, Piw, R, pstar,
wstar, Kp, Fp, Kw, Fw, Dp, uP_hat, uT_hat, u, z, m. The true-economy state appends uP
and uT.

| Symbol | Code name | Meaning | Type | Predetermined | Code units | Output units | Steady state |
|---|---|---|---|---|---|---|---|
| C_t | `C` | consumption | endog. state (habit) | lag used | log | % dev. | 1 |
| Y_t | `Y` | output | control | no | log | % dev. | 1 |
| N_t | `N` | hours (packed labor) | control | no | log | % dev. | 1 |
| w_t | `w` | real wage | endog. state | lag used (N11) | log | % dev. | 1/𝓜_p = 0.90909 |
| MC_t | `MC` | real marginal cost incl. wedge | control | no | log | % dev. | 0.90909 |
| Λ_t | `Lam` | marginal utility of consumption | control | no | log | % dev. | 1/(1−h) = 3.3333 |
| Π_t | `Pi` | gross quarterly price inflation | endog. state if ι>0 | lag used | log | annualized pp (×400) | 1 |
| Π^w_t | `Piw` | gross quarterly wage inflation | control | no | log | annualized pp | 1 |
| R_t | `R` | gross quarterly nominal rate | endog. state | lag used | log | annualized pp | 1/β = 1.005025 |
| p*_t | `pstar` | relative reset price | control | no | log | not an output | 1 |
| w*_t | `wstar` | relative reset wage | control | no | log | not an output | 1 |
| K^p, F^p | `Kp`, `Fp` | pricing sums | control | no | log | not outputs | 9.90099 |
| K^w, F^w | `Kw`, `Fw` | wage sums | control | no | log | not outputs | 11.94208 |
| Δ^p_t | `Dp` | price dispersion | endog. state | lag used | log | not an output | 1 |
| û^P_t | `uP_hat` | belief about u^P | state | lag used | fraction of quarterly inflation | annualized pp (×400) | 0 |
| û^T_t | `uT_hat` | belief about u^T | control | no | fraction | annualized pp | 0 |
| u_t | `u` | observed cost-push shock | exog. | no | fraction | annualized pp | 0 |
| z_t | `z` | log discount-factor shock | exog. state | lag | fraction | % (×100) | 0 |
| m_t | `m` | monetary shock | exog. state | lag | fraction of quarterly rate | annualized pp | 0 |
| u^P_t, u^T_t | `uP`, `uT` | true components (true economy only) | exog. state | lag of uP | fraction | annualized pp | 0 |

Derived outputs (`solution.OUTPUT_SPECS`):
- `r` = 400(R_t − E^a_t π_{t+1}): the ex-ante real rate as the agents perceive it.
- `Epi1` = 400 E^a_t π_{t+1}, and `Epi4` = 100 Σ_{j=1..4} E^a_t π_{t+j}.
- `fe_pi` = 400(π_t − E^a_{t−1}π_t), and `belief_error` = 400(uP_t − û^P_t).

Here E^a_t x_{t+j} = P^j x_t uses the perceived law of motion (P from QZ). That is the
agents' rational forecast given their information.

### 2.4 Parameters

`code/nk_costpush_learning/calibration.py`. The units of every σ are those of model.tex
(percent; σ_P, σ_T and σ_m in pp of quarterly rates). `resolve()` adds `<sigma>_frac` =
σ/100 for the code. Validated range: the default only, for every parameter (brief).

| Symbol | Code name | Meaning | Default | Source / target | Ext./int. | Admissible |
|---|---|---|---|---|---|---|
| β | `beta` | discount factor | 0.995 | 2% annual real rate; IMF WP/24/260 | ext. | [0, 1) |
| h | `h` | external habit | 0.7 | IMF WP/24/260 | ext. | [0, 1) |
| φ | `phi` | inverse Frisch elasticity | 1.0 | provisional default accepted by user | ext. | [0, ∞) |
| ε_p | `eps_p` | goods elasticity | 11 | 10% net markup (accepted default) | ext. | (1, ∞) |
| ε_w | `eps_w` | labor elasticity | 11 | 10% net markup (accepted default) | ext. | (1, ∞) |
| ξ_p | `xi_p` | Calvo prices | 2/3 | IMF WP/24/260 | ext. | (0, 1) |
| ξ_w | `xi_w` | Calvo wages | 0.75 | IMF WP/24/260 | ext. | [0, 1); 0 = flexible wages |
| ι_p | `iota_p` | price indexation | 0 | switch (parent) | ext. | [0, 1] |
| ι_w | `iota_w` | wage indexation | 0 | switch (parent) | ext. | [0, 1] |
| ρ_R | `rho_R` | smoothing | 0.85 | IMF WP/24/260 | ext. | [0, 1) |
| φ_π | `phi_pi` | inflation response | 1.5 | standard | ext. | ℝ; determinate for ≥ 0.955 |
| φ_y | `phi_y` | output response (quarterly) | 0.125 | standard (0.5 annualized) | ext. | ℝ |
| ρ_P | `rho_P` | persistence of u^P | 0.89 | SW (2007) markup ARMA AR coefficient | ext. | [0, 1) |
| σ_P | `sigma_P` | s.d. of u^P innovation | 0.0412273 | SW ARMA (section 3.4) | int. (to SW ARMA) | [0, ∞) |
| σ_T | `sigma_T` | s.d. of u^T | 0.1232701 | SW ARMA (section 3.4) | int. (to SW ARMA) | [0, ∞) |
| ρ_b | `rho_b` | demand persistence | 0.9 | IMF WP/24/260; provisional | ext. | [0, 1) |
| σ_b | `sigma_b` | demand s.d. (%) | 0.24 | provisional (accepted) | ext. | [0, ∞) |
| ρ_m | `rho_m` | monetary persistence | 0 | provisional (accepted) | ext. | [0, 1) |
| σ_m | `sigma_m` | monetary s.d. (pp quarterly) | 0.24 | SW (2007) | ext. | [0, ∞) |
| — | `full_info` | 0 learning, 1 full information | 0 | switch | — | {0, 1} |

Derived parameters (`resolve()`, never set by users; `m.derived_params()`):

| Name | Formula | Default |
|---|---|---|
| ψ (`psi`) | 1/[𝓜_p𝓜_w(1−h)], so that N = 1 | 2.754821 |
| κ_p | (1−ξ_p)(1−βξ_p)/ξ_p | 0.168333 |
| κ_w | (1−ξ_w)(1−βξ_w)/[ξ_w(1+ε_wφ)] | 0.0070486 |
| x | prior variance of u^P / σ_T² (section 3.5) | 0.289855 |
| k | Kalman gain x/(1+x) | 0.2247191 |
| σ_a | s.d. of a_t: σ_T/√(1−k) (percent) | 0.14 |

### 2.5 Shocks (true innovations, API names)

| Symbol | Code name | Process | Std. dev. (model.tex units) | Enters |
|---|---|---|---|---|
| ε^P | `eps_P` | u^P_t = ρ_P u^P_{t−1} + σ_P ε^P_t | σ_P = 0.0412 pp quarterly inflation | N12 via u (unobserved) |
| ε^T | `eps_T` | u^T_t = σ_T ε^T_t | σ_T = 0.1233 pp | N12 via u (unobserved) |
| ε^b | `eps_b` | z_t = ρ_b z_{t−1} + σ_b ε^b_t | σ_b = 0.24 % | N1, N7 |
| ε^m | `eps_m` | m_t = ρ_m m_{t−1} + σ_m ε^m_t | σ_m = 0.24 pp quarterly rate | N16 |

Sign conventions: a positive ε^P or ε^T raises the cost-push wedge and inflation; a
positive ε^b raises the marginal utility of current consumption (a demand boost); a
positive ε^m raises the policy rate.

### 2.6 Conventions

- Timing: end-of-period stocks. The lags used are C_{t−1} (habit), w_{t−1} (N11),
  Π_{t−1} (indexation, N6, N10, N14), R_{t−1} (smoothing), Δ^p_{t−1}, û^P_{t−1}, z_{t−1},
  m_{t−1} and, in the true economy, u^P_{t−1}.
- Information: all shocks of t are realized at the start of t; beliefs update before
  decisions. Expectations in (N2)–(N8) are E[·|𝓘_t] of the agents.
- Rates are gross quarterly in the code; outputs give inflation and interest rates
  annualized (×400 of log deviations). The cost-push u and the beliefs are in the same
  annualized inflation units, so u = 0.4 means the Phillips curve shifts by 0.4
  annualized pp.
- Shock sizes in the API are in standard deviations of the true innovations.

### 2.7 Deviations from model.tex

None. The code solves (N1)–(N16), (X1)–(X5) and (K1)–(K2) as written. The innovation
form of (K1)–(K2) is algebraically equivalent (section 2.2).

## 3. Analytical results

### 3.1 Verification of the equilibrium conditions

I re-derived the conditions from the agents' problems in model.tex section 4.
- **Wage setting.** The FOC of the reset wage gives
  Σ(βξ_w)^k N_{t+k|t}[Λ_{t+k}W*Γ^w/P_{t+k} − 𝓜_w Z_{t+k}ψN_{t+k|t}^φ] = 0. Substituting
  N_{t+k|t} = (w*W_tΓ^w/W_{t+k})^{−ε_w}N_{t+k} and collecting powers of w* gives
  (w*)^{1+ε_wφ} = K^w/F^w with the recursions (N7)–(N8).
- **Price setting.** The reset price gives p* = K^p/F^p with (N3)–(N4). The stochastic
  discount factor β^kΛ_{t+k}/Λ_t includes Z through Λ.
- **Habit and Euler.** The external habit makes Λ_t = Z_t/(C_t − hC_{t−1}) (N1) and the
  Euler equation (N2).
- **Wedge.** It is rebated lump sum, so the resource constraint is Y = C (N15).

No discrepancies were found. The linearized system (L1)–(L9), derived by hand
(`linear.py`), agrees with the sympy linearization of (N1)–(N16) to 1.1e-15 at the
defaults and at 20 random draws (section 3.7).

### 3.2 Stationarization

Not applicable: no trends. Zero steady-state inflation.

### 3.3 Steady state

Closed form (`steady_state.steady_state_levels`):
- Shocks are zero, so Π = Π^w = 1, p* = w* = Δ^p = 1 (N6, N10, N14) and R = 1/β (N2).
- (N3)–(N5) give MC = 1/𝓜_p, and (N12) with Φ = 1 gives w = MC.
- (N7)–(N9) give w = 𝓜_wψN^φ(1−h)C, with C = Y = N (N13, N15).
- With ψ = 1/[𝓜_p𝓜_w(1−h)]: N^{1+φ} = 1, so N = 1. Then Λ = 1/(1−h),
  K^p = F^p = Λ/(1−βξ_p) and K^w = F^w = Λw/(1−βξ_w).

The steady state exists and is unique for 0 ≤ h < 1, ε_p > 1 and ε_w > 1.

### 3.4 Calibration

- **ψ** is internal, for the target N = 1: ψ = 1/[𝓜_p𝓜_w(1−h)].
- **(σ_P, σ_T)** are internal, matched to the Smets-Wouters (2007, Table 1B, posterior
  means) price-markup ARMA(1,1): ρ = 0.89, μ = 0.69, σ = 0.14
  (`calibration.components_from_arma`).
  - An AR(1) plus white noise has quasi-difference
    v_t = u_t − ρu_{t−1} = σ_Pε^P_t + σ_Tε^T_t − ρσ_Tε^T_{t−1}, which is an MA(1).
  - Matching var(v) and cov(v_t, v_{t−1}) to those of e_t − μe_{t−1} gives
    q ≡ σ_P²/σ_T² = ρ(1+μ²)/μ − (1+ρ²) = 0.111855 and
    σ_T² = σ²(1+μ²)/(q+1+ρ²).
  - So σ_T = 0.1232701, σ_P = 0.0412273 and σ_P/σ_T = 0.334.
  - The decomposition exists if and only if 0 < μ < ρ < 1.

### 3.5 Dynamics

**Kalman filter, closed form** (`calibration.kalman_gain`).
- Let Σ be the prior covariance of s_t = (u^P_t, u^T_t). Since u^T is i.i.d. and
  independent, only σ_T²x = Var(u^P_t|𝓘_{t−1}) matters.
- Observing u_t = u^P_t + u^T_t without noise gives the posterior variance of u^P_t:
  σ_T²x/(1+x).
- Propagating: x = ρ²x/(1+x) + q, that is, x² + (1−ρ²−q)x − q = 0, with the positive
  root x = ½[−(1−ρ²−q) + √((1−ρ²−q)² + 4q)].
- The gain is K = (k, 1−k)' with k = x/(1+x); the two gains sum to one because u is
  observed exactly.
- At the defaults, x = 0.289855 and k = 0.2247191.

**ARMA identity.** u_t has the innovation representation
u_t = ρu_{t−1} + a_t − μa_{t−1}, with E_t u_{t+1} = ρû^P_t, so:
- k = 1 − μ/ρ: (1 − 0.69/0.89) = 0.2247191;
- the s.d. of the forecast error a_t is σ_a = σ_T√(1+x) = σ_T/√(1−k), which equals the
  ARMA innovation s.d. of 0.14 exactly.

The learning agents' forecasts of u are therefore exactly the Wold forecasts of the
estimated SW process.

**Equilibrium under learning reduces to a full-information RE model in beliefs.**
- Expectations are conditional on the common information 𝓘_t.
- The perceived law of motion of (û^P, û^T) is driven by a_t, which is i.i.d. given
  𝓘_{t−1}.
- So QZ applied to the perceived model gives the correct agents' policy functions,
  x_t = Px_{t−1} + Qe_t.
- The true economy follows by substituting the true a_t (section 2.2). Endogenous
  variables are functions of 𝓘_t, so they carry no information beyond u.

**Determinacy.**
- Generalized eigenvalues at the defaults: 21 stable (moduli 0, ..., 0.6459, 0.6667
  (= ξ_p, price dispersion), 0.7386 (a complex pair), 0.89 (ρ_P), 0.9 (ρ_b)); the
  smallest unstable has modulus 1.0496.
- On a grid of step 0.0025, with the other parameters at their defaults, the
  equilibrium is determinate for φ_π ≥ 0.955 (`accuracy.determinacy_phi_pi`). The
  Taylor principle, in its long-run form with φ_y > 0, allows φ_π slightly below 1.
- `IndeterminacyError` is raised below; a test checks φ_π = 0.9.

**Analytical signs.**
- A positive cost-push shock raises inflation on impact (κ_p > 0).
- Under learning, the impact belief is û^P_0 = k·u_0.
- After an ε^T shock, u returns to 0 at t = 1, and the belief decays as
  û^P_t = ρ(1−k)û^P_{t−1}. Under learning, forecast errors after ε^T are therefore
  negative for t ≥ 1, and after ε^P positive for t ≥ 1 (the belief error
  uP − û^P > 0 decays at rate ρ(1−k) = 0.69).

### 3.6 Special cases with closed-form solutions

**Three-equation NK model** (`accuracy.three_equation_closed_form`, test
`test_three_equation_special_case_closed_form`).
- Settings: h = 0, ξ_w = 0 (flexible wages: w = mrs = (1+φ)y), ρ_R = 0, ι = 0.
- The system is π_t = βE_tπ_{t+1} + κy_t + u_t with κ = κ_p(1+φ),
  y_t = E_ty_{t+1} − (r_t − E_tπ_{t+1}), and r_t = φ_ππ_t + φ_yy_t.
- **Learning.** The states are (u_t, û^P_t), with E_tu_{t+1} = E_tû^P_{t+1} = ρû^P_t.
  Guess π = A_uu + A_Pû^P and y = B_uu + B_Pû^P.
  - A_u = 1/[1 + κφ_π/(1+φ_y)] and B_u = −φ_πA_u/(1+φ_y).
  - (A_P, B_P) solve [[1−βρ, −κ], [φ_π−ρ, 1−ρ+φ_y]](A_P, B_P)' = (βρA_u, ρ(A_u+B_u))'.
- **Full information.** π = Ψ_Pu^P + A_uu^T and y = Γ_Pu^P + B_uu^T, where (Ψ_P, Γ_P)
  solve the same matrix with right-hand side (1, 0)'.
- Agreement with the solver: 5.6e-16 (learning) and 9.4e-16 (full).

**Limits.**
- σ_T → 0 gives k → 1, and learning converges to full information. The gap shrinks
  like σ_T²: 9.6e-3, 1.1e-6 and 1.1e-10 at σ_T = 1e-2, 1e-4 and 1e-6
  (`accuracy.full_info_limit`).
- σ_P → 0 gives k → 0: the agents ignore the persistent component.

### 3.7 How each result was verified

| Result | Method | Test or script | Outcome |
|---|---|---|---|
| Steady state | residuals at defaults and 20 random draws | `test_steady_state_residuals_at_random_draws` | 3.6e-15 |
| Linearization | sympy Jacobians vs hand-derived (L1)–(L9), IRFs at 22 draws | `test_sympy_linearization_matches_hand_derived_system` | 1.1e-15 |
| Jacobians | sympy vs central finite differences | `test_jacobians_analytical_vs_finite_differences` | 3.0e-9 relative (5.3e-8 worst over 50 draws) |
| Kalman closed form | vs 5000 iterations of the matrix Riccati equation | `test_kalman_gain_closed_form_and_arma_link` | 0.0 |
| k = 1 − μ/ρ, σ_a = 0.14 | numerical identity | same | 5.6e-17, 2.8e-17 |
| True-economy augmentation | vs superposing perceived IRFs on scalar-filter innovations | `test_true_economy_equals_superposition_of_filter_innovations` | 3.3e-18 |
| Three-equation closed form | undetermined coefficients | `test_three_equation_special_case_closed_form` | 9.4e-16 |
| Rational forecast errors | theoretical corr(fe_pi_t, info_{t−1}) | `test_agents_forecast_errors_are_unpredictable_from_their_information` | 1.8e-15 |

## 4. Computational DAGs

**Dynamics** (`dag/dynamic.json`; renderings `dag/dynamic.txt`, `dag/dynamic.mmd`,
`report/figures/dag-dynamic.tex`; causal ordering `dag/structure.txt`).
- Exogenous inputs: the true components uP and uT, and z and m.
- Unknowns: Y, Π and w, the natural unknowns of an NK model with sticky wages.
- Targets: the Euler equation (N2), the price index or price Phillips curve (N6) and the
  wage index or wage Phillips curve (N10).
- The learning block maps (uP, uT) to the observed u and the beliefs. The pricing block
  takes û^P because agents' expected future marginal costs use E_tu_{t+n} = ρ_P^nû^P_t.
- No steady-state DAG: the steady state is in closed form.

Causal ordering (Simon 1953; `dag.py --structure`):
- the learning outputs u and û^P form recursive blocks C1 and C2, solved before the
  economy;
- C3 is one simultaneous block of 12 variables;
- û^T is recursive (C4) and used by no block.

So beliefs are exogenous to the economy: the common-information result, visible in the
structure.

```text
DAG: NK-CPL: dynamics (computational DAG)
Exogenous inputs (4): uP, uT, z, m
Unknowns (3): Y, Pi, w
Targets (3): euler_res, price_index_res, wage_index_res
Blocks in computation order:
  1. learning  [(X5), (K1)-(K2)]          in: uP, uT                      out: u, uP_hat, uT_hat
  2. goods_market  [(N15)]                in: Y                           out: C
  3. wage_inflation  [(N11)]              in: w, w(-1), Pi                out: Piw
  4. policy  [(N16)]                      in: Pi, Y, m                    out: R
  5. marginal_cost  [(N12)]               in: w, u                        out: MC
  6. households  [(N1)]                   in: C, C(-1), z                 out: Lam
  7. pricing  [(N3)-(N5)]                 in: Lam, Y, MC, Pi, uP_hat      out: pstar
  8. euler  [(N2)]                        in: Lam, Lam(+1), R, Pi(+1)     out: euler_res
  9. price_dispersion  [(N14)]            in: pstar, Pi                   out: Dp
  10. price_index  [(N6)]                 in: pstar, Pi, Pi(-1)           out: price_index_res
  11. production  [(N13)]                 in: Y, Dp                       out: N
  12. wage_setting  [(N7)-(N9)]           in: Lam, w, N, z, Piw, Pi       out: wstar
  13. wage_index  [(N10)]                 in: wstar, Piw, Pi(-1)          out: wage_index_res
Valid: acyclic, every input resolved, 3 unknowns = 3 targets.
```

```mermaid
flowchart LR
  uP([uP]) --> learning; uT([uT]) --> learning
  learning -->|u| marginal_cost; learning -->|uP_hat| pricing
  Y[[Y]] --> goods_market --> |C| households; z([z]) --> households
  w[[w]] --> marginal_cost -->|MC| pricing; households -->|Lam| pricing
  Pi[[Pi]] --> policy; Y --> policy; m([m]) --> policy -->|R| euler
  households -->|Lam| euler; Pi -->|"Pi(+1)"| euler --> T1{{euler_res = 0}}
  pricing -->|pstar| price_index --> T2{{price_index_res = 0}}
  pricing --> price_dispersion -->|Dp| production -->|N| wage_setting
  w --> wage_inflation -->|Piw| wage_setting --> |wstar| wage_index --> T3{{wage_index_res = 0}}
```

The full Mermaid graph generated by dag.py is in `dag/dynamic.mmd`.

| Block | Code (equations.py, residual rows) | Equations |
|---|---|---|
| learning | rows K1, K2, X5 (`loadings()`); true economy in `first_order.true_state_space` | (X5), (K1)–(K2) |
| goods_market | N15 | (N15) |
| households | N01 | (N1) |
| marginal_cost | N12 | (N12) |
| wage_inflation | N11 | (N11) |
| policy | N16 | (N16) |
| pricing | N03–N05 | (N3)–(N5) |
| price_dispersion | N14 | (N14) |
| production | N13 | (N13) |
| wage_setting | N07–N09 | (N7)–(N9) |
| euler | N02 | (N2) |
| price_index | N06 | (N6) |
| wage_index | N10 | (N10) |

The code assembles all residuals in one sympy vector (the toolkit's
f(y_lag, y, y_lead, ε) form) rather than one function per block. `equations.EQUATIONS`
records each row's block, so the DAG and the code correspond row by row.

## 5. Algorithms

### 5.1 Steady state (`closed_form`)

Section 3.3, `steady_state.steady_state_levels(p)`. It raises `SteadyStateError` if
h ∉ [0, 1) or if the wage condition fails by more than 1e-12. That would be a coding
error, since ψ is calibrated.

### 5.2 First order, perceived model (`first_order`)

- **Idea.** Linearize f(y_{t−1}, y_t, E_ty_{t+1}, e_t) = 0 at the steady state:
  Ax_{t−1} + Bx_t + CE_tx_{t+1} + De_t = 0. Solve x_t = Px_{t−1} + Qe_t by QZ.
- **Algorithm.**
  1. `resolve(params)`: defaults, checks, derived parameters, Kalman gain.
  2. `steady_state_levels`.
  3. `equations.jacobians`: evaluate the lambdified sympy Jacobians at the steady
     state. They are compiled once per process by `equations.compiled()` (lru_cache),
     in about 0.25 s.
  4. `dsge_toolkit.solve_first_order(A, B, C, D)`: ordered QZ of the companion pencil;
     Blanchard-Kahn count; rank condition; P = Z21Z11^{-1}; Q = −(B + CP)^{-1}D.
- **Settings.**

  | Setting | Value | Reason |
  |---|---|---|
  | qz_criterium | 1 + 1e-6 | toolkit default: separates unit-modulus roots |
  | cond_max | 1e10 | toolkit default: rank-condition tolerance |
  | Jacobians | analytical (sympy) | exact; finite differences only as a cross-check |

- **Run time.** 1.4 ms per solve after compilation (mean of 200).
- **Failure modes.** `IndeterminacyError` (e.g. φ_π < 0.955), `NoStableSolutionError`,
  `RankConditionError`. These are properties of the model at those parameters.
- **References.** Klein (2000); Sims (2002).

### 5.3 True economy (`first_order.true_state_space`)

With n = 21, X = (x, uP, uT) and ε = (ε^P, ε^T, ε^b, ε^m), and q1 = Q[:, 0]/σ_a (the
response to one unit of a_t):
- **Learning.**
  - PP[:n, :n] = P; PP[:n, uP] += ρ_P q1; PP[:n, uP_hat] −= ρ_P q1.
  - QQ[:n, ε^P] = σ_P q1; QQ[:n, ε^T] = σ_T q1; QQ[:n, (ε^b, ε^m)] = Q[:, 2:].
- **Full information.** QQ[:n] = Q, with e = ε.
- **Both cases.** PP[uP, uP] = ρ_P, QQ[uP, ε^P] = σ_P and QQ[uT, ε^T] = σ_T.

The true economy's stable roots are those of P plus ρ_P and 0. Under learning the
belief-error dynamics uP − û^P has root ρ_P(1−k) = 0.69, which lies inside P's block.

### 5.4 Outputs (`solution.Solution`)

- Outputs are out_t = L0X_t + L1X_{t−1}. Only `fe_pi` uses L1.
- IRFs, simulations and `transition` iterate X_t = PP X_{t−1} + QQ ε_t.
- Moments use the augmented state (X_t, X_{t−1}) and `scipy.linalg.solve_discrete_lyapunov`.
- Variance decompositions solve one Lyapunov equation per shock.
- Zero-variance outputs, such as `belief_error` under full information, report std 0
  with NaN autocorrelation and correlation.

## 6. Code map

### 6.1 Files

```
code/
├── pyproject.toml              pinned dependencies; package nk_costpush_learning
├── nk_costpush_learning/
│   ├── __init__.py             solver contract: default_params, derived_params, metadata, steady_state, available_methods, solve, errors
│   ├── __main__.py             CLI: check, info, steady-state, irf, simulate
│   ├── calibration.py          DEFAULTS, PARAMETERS (ranges, validated), resolve(), kalman_gain(), components_from_arma()
│   ├── steady_state.py         ENDOGENOUS/EXOGENOUS/VARIABLES order; closed-form steady state
│   ├── equations.py            (N1)-(N16), (K1)-(K2), (X3)-(X5) once in sympy; loadings(); Jacobians
│   ├── linear.py               hand-derived (L1)-(L9) as matrices (verification only)
│   ├── first_order.py          QZ on the perceived model; true_state_space(); solve()
│   ├── solution.py             Solution: irf, simulate, moments, variance_decomposition, state_space, transition, perceived_irf
│   ├── accuracy.py             verification ladder (section 7)
│   └── dsge_toolkit.py         vendored from dev-solve-dsge (QZ, sequence space, errors, self-test)
├── scripts/
│   ├── run_benchmarks.py       solution/results/: accuracy.json, results.json, irf_*.csv, moments_*.csv, variance_decomposition_*.csv, signal_to_noise.csv
│   └── make_figures.py         solution/report/figures/: irf-eps_P, irf-eps_T, signal-to-noise (.pdf/.png/.csv)
└── tests/test_solver.py        18 fast tests (about 4 s)
```

### 6.2 How a solve runs

`m.solve(params)` → `first_order.solve`:
1. `calibration.resolve`;
2. `steady_state.steady_state_levels`;
3. `equations.jacobians`, which calls `compiled()` (cached) and `param_vector`, the
   latter using `loadings` for the information regime;
4. `dsge_toolkit.solve_first_order`;
5. `true_state_space`;
6. `Solution(...)`, which builds the output maps.

Only the sympy compilation is cached; everything else is recomputed per call.

### 6.3 The solver contract as implemented

- `m.default_params()` → dict (model.tex units).
- `m.derived_params(params=None)` → ψ, κ_p, κ_w, k, x, σ_a, 𝓜_p, 𝓜_w.
- `m.metadata()` → variables (OUTPUTS with units), shocks (std in model.tex units),
  parameters.
- `m.steady_state(params=None)` → levels.
- `m.available_methods()` → `["first_order"]`.
- `m.solve(params=None, method=None)` → `Solution`.
- `sol.irf(shock, horizon=40, size=1.0)`, with shock in `eps_P`, `eps_T`, `eps_b`,
  `eps_m` and size in s.d.
- `sol.simulate(periods, seed=0, burn_in=1000)`, `sol.moments()`,
  `sol.variance_decomposition()`.
- `sol.state_space()` → dict with:
  - P and Q (true economy);
  - names and shock_names;
  - L and L_lag, the output maps, with output_names and output_units;
  - steady_state;
  - perceived (P, Q).
- `sol.transition(paths, horizon=None)`: unanticipated innovation paths.
- `sol.perceived_irf(shock="a", horizon=40, size=1.0)`: responses as the agents expect
  them at t = 0.
- `sol.info`: method, information, settings, solve_seconds, accuracy, kalman_gain,
  warnings, params.

Errors: `ValueError` for unknown names, out-of-range values or `full_info` ∉ {0, 1}, plus
the toolkit's `SolverError` subclasses.

CLI: `python -m nk_costpush_learning check | info | steady-state [--set N=V ...] [--json] |
irf --shock S [--horizon H] [--size X] [--set ...] --out F.csv | simulate --periods N
[--seed S] [--set ...] --out F.csv`. Use `--set full_info=1` for full information.

### 6.4 How to change things

- **Change the calibration.** Edit `calibration.DEFAULTS` (and `SW_PRICE_MARKUP` for the
  cost-push block). Then run the tests, `scripts/run_benchmarks.py` and
  `scripts/make_figures.py`, and update the expected values in
  `tests/test_solver.py::test_expected_results_at_defaults` and in `handoff.md`.
- **Add a parameter.** Add it to `DEFAULTS` and `PARAMETERS`. If it enters the
  equations, add it to `equations.PARAM_NAMES` and use it in `residuals_symbolic`; if it
  enters the linear model, also add it to `linear.linear_matrices`.
- **Add an observed shock.**
  1. Add an exogenous variable to `steady_state.EXOGENOUS`, with its law of motion in
     `residuals_symbolic`, and its innovation to `PERCEIVED_SHOCKS`.
  2. Extend `first_order.true_state_space` (QQ columns) and `solution.TRUE_SHOCKS`,
     `SHOCK_DESCRIPTIONS` and `SHOCK_STD`.
  3. Extend `linear.py` and the DAG spec.
- **Add another unobserved component**, e.g. learning about the demand shock.
  1. Generalize the filter: solve the matrix Riccati equation numerically (the code in
     `accuracy.kalman_checks` is a template).
  2. Write the perceived law of motion in innovation form, with loadings K·σ_a for each
     observed signal.
  3. Extend `true_state_space` with the true components and
     a_t = observation − H F ŝ_{t−1}.
- **Add an equation or variable.** Change `steady_state` (variables and steady state),
  `equations.residuals_symbolic` and `EQUATIONS`, `linear.py` (if it is in (L1)–(L9)),
  `dag/dynamic.json` (re-render with dag.py), `solution.OUTPUT_SPECS` if it is an output,
  the tests and sections 2.2–2.3 here.
- **Add a solution method.** Write a module with `solve(params) -> Solution` (or a
  subclass with the same methods), register it in `__init__._METHODS`, and add the
  comparisons to `accuracy.py` and tests.
- **Regenerate results, figures and the report.** From `examples/`:
  `python models/nk-costpush-learning/solution/code/scripts/run_benchmarks.py`, then
  `.../make_figures.py`, then `tectonic report.tex` in `solution/report/`.

## 7. Verification

| Test (`tests/test_solver.py`) | What it checks | Tolerance | Status |
|---|---|---|---|
| test_toolkit_selftest | vendored toolkit (11 checks) | its own | pass |
| test_steady_state_residuals_at_random_draws | closed form at 21 draws | 1e-12 | pass (3.6e-15) |
| test_jacobians_analytical_vs_finite_differences | sympy vs FD, two parameter sets | 1e-7 rel. | pass (3.0e-9) |
| test_blanchard_kahn_and_sequence_space[0, 1] | 21 stable roots, no warnings, QZ vs stacked system | 1e-10 | pass (3.5e-16) |
| test_sympy_linearization_matches_hand_derived_system | (N) vs (L), 12 draws | 1e-10 | pass (1.1e-15) |
| test_kalman_gain_closed_form_and_arma_link | gain vs Riccati, gains sum to 1, k = 1−μ/ρ, σ_a = 0.14 | 1e-12 | pass |
| test_true_economy_equals_superposition_of_filter_innovations[0, 1] | augmentation | 1e-12 | pass (3.3e-18) |
| test_three_equation_special_case_closed_form | closed form, both regimes | 1e-10 | pass (9.4e-16) |
| test_learning_converges_to_full_information_as_noise_vanishes | σ_T = 1e-6 | 1e-8 | pass (1.1e-10) |
| test_agents_forecast_errors_are_unpredictable_from_their_information | corr with lagged info | 1e-10 | pass (1.8e-15) |
| test_beliefs_on_impact | û^P_0 = k·u_0; u_1 = 0 after ε^T; no belief error under full info | 1e-12 | pass |
| test_expected_results_at_defaults | handoff anchors; finite; IRFs decay | 5e-4 | pass |
| test_contract_names_raise | unknown names, methods, `full_info` = 0.5, `eps_p` = 1 | — | pass |
| test_indeterminacy_is_raised_for_passive_policy | φ_π = 0.9 | — | pass |
| test_simulation_reproducible_and_moments_match | seeds; simulated vs theoretical std (200,000 periods) | 3% | pass |
| test_variance_decomposition_sums_to_one | shares | 1e-8 | pass |

How to run: `python -m nk_costpush_learning check` (PASS, about 5 s), or
`pytest models/nk-costpush-learning/solution/code/tests` from `examples/`.

## 8. Accuracy and benchmarks

All numbers are in `results/accuracy.json`.
- **Steady-state residual:** 3.6e-15.
- **Blanchard-Kahn:** 21 of 21 stable roots; matrix-quadratic residual 1.4e-12.
- **QZ vs sequence space (T = 300, horizon 40):** 3.5e-16 under learning and under
  full information.
- **Random draws:** 50 draws from `accuracy.DRAW_RANGES`, a joint draw of all
  parameters over wide ranges. None failed. The worst values were:
  - QZ vs sequence space 8.8e-12;
  - relative Jacobian error 5.3e-8;
  - augmentation 8.3e-17;
  - forecast-error correlation 1.4e-14.
- **Run time:** 1.4 ms per solve; 0.25 s for the first solve in a process.

Euler-equation errors and nonlinear benchmarks are not applicable: the target is first
order, and the learning is exact at first order.

Economic results at the defaults (`results/results.json`; figures
`report/figures/irf-eps_P.pdf`, `irf-eps_T.pdf`, `signal-to-noise.pdf`). Shocks are 1 s.d.;
inflation, rates and u are in annualized pp, output in %.

| | ε^P learning | ε^P full | ε^T learning | ε^T full |
|---|---|---|---|---|
| u on impact | 0.165 | 0.165 | 0.493 | 0.493 |
| belief û^P on impact | 0.037 | 0.165 | 0.111 | 0 |
| Π on impact | 0.152 | 0.291 | 0.453 | 0.333 |
| Π, cumulative 8 quarters (pp) | 0.120 | 0.153 | 0.042 | 0.013 |
| Y trough (quarter) | −0.050 (5) | −0.071 (4) | −0.046 (1) | −0.029 (1) |
| Y cumulative 20 quarters | −0.443 | −0.545 | −0.138 | −0.049 |
| R peak | 0.061 | 0.093 | 0.099 | 0.073 |
| E_tΠ over next 4 quarters, impact | 0.003 | 0.084 | 0.009 | −0.062 |
| Σ forecast errors after impact | +0.338 | 0 | −0.293 | 0 |

Moments, learning vs full information:
- std(Π) is 0.583 vs 0.574 and AR(1) of Π is 0.246 vs 0.343.
- std(E_tΠ_{t+1}) is 0.239 vs 0.340, and std(fe_pi) 0.532 vs 0.462.
- Variance share of Π from (ε^P, ε^T): learning (0.144, 0.644), full (0.387, 0.395).
- Output variance is 96% monetary under the provisional σ_m = 0.24 with ρ_m = 0.

Signal to noise (`results/signal_to_noise.csv`): k rises from 0.011 at σ_P/σ_T = 0.05 to
0.907 at 3.0. As k rises:
- the ratio of impact inflation under learning to full information rises from 0.39 to
  0.94 for ε^P;
- for ε^T it rises from 1.02 to 2.46. With more persistent-component variance, a
  transitory surprise is read as more persistent.

## 9. Method comparison

Not applicable: one method (QZ first order). The user declined a comparison method on
2026-12-18. The perceived-model solution is cross-checked against an independent
sequence-space solution, a hand-derived linear system, closed forms and a superposition
computation (section 7).

## 10. Validity and limits

- **Validated:** the default calibration, in both information regimes. Away from the
  defaults, 50 random joint draws and 22 draws for the linearization check passed every
  check, but they are not part of the validated range.
- **Failures.**
  - `IndeterminacyError` for φ_π < 0.955 at the defaults.
  - `ValueError` for ε_p ≤ 1 or ε_w ≤ 1 (𝓜 would be infinite or negative).
  - A ξ_p near 0 makes κ_p large and the wedge u/κ_p small. ξ_p = 0 is rejected.
- **Not verified:** higher-order accuracy (not computed), time-varying gains, and
  dispersed information.
- The full-information belief error has zero variance; its correlations are NaN by
  design.

## 11. Reproduction

Environment: Python 3.14.2, numpy 2.5.5, scipy 1.18.1, sympy 1.14.0, pandas 3.1.2,
matplotlib 3.11.2, pytest 9.2.0. From `examples/`:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e models/nk-costpush-learning/solution/code     # ~1 min
python -m nk_costpush_learning check                        # PASS, ~5 s
python models/nk-costpush-learning/solution/code/scripts/run_benchmarks.py   # ~5 s
python models/nk-costpush-learning/solution/code/scripts/make_figures.py     # ~5 s
cd models/nk-costpush-learning/solution/report && tectonic report.tex        # ~10 s
```

## 12. Open issues and next steps

- The provisional calibration (φ, ε_p, ε_w, ρ_b, σ_b, ρ_m, σ_m) is untouched; the
  monetary shock dominates output variance.
- Possible extensions:
  - a forecast-based Taylor rule (E_tπ_{t+4}), as in the closest relative;
  - a time-varying gain from a finite history;
  - learning about other shocks;
  - second order for welfare;
  - estimation with the provided state space.
- Next stage: mechanisms-dsge (decompose what learning adds: the misperception channel
  through expected marginal costs vs policy).

## 13. Decision log

| Date | Decision | Alternatives considered | Reason | Decided by |
|---|---|---|---|---|
| 2026-12-18 | Target rung: first order | first + second order; first + nonlinear paths | learning is exact at first order; questions are IRFs, moments, estimation | user |
| 2026-12-18 | Keep provisional calibration (φ = 1, ε = 11, ρ_b = 0.9, σ_b = 0.24, ρ_m = 0, σ_m = 0.24) | SW (2007) values | defaults accepted | user |
| 2026-12-18 | Validate at the defaults only | ranges for learning and policy parameters | user's choice | user |
| 2026-12-18 | Downstream: mechanisms, estimation, simulations | — | user's choice | user |
| 2026-12-18 | Solve the perceived model by QZ, then append the true components | stacking the true components and the filter into one QZ system | QZ assumes expectations conditional on the full state; it would let agents see u^P | agent |
| 2026-12-18 | Stationary, closed-form Kalman gain | time-varying gain | spec: infinite history | spec (user) |
| 2026-12-18 | Nonlinear conditions with sympy Jacobians; hand-derived linear model for verification only | linear model as the solver | one source of truth; keeps a path to higher order | agent |
| 2026-12-18 | Outputs annualized (×400) for inflation, rates and u | quarterly | plugin convention | agent |
| 2026-12-18 | No comparison method | user method | user declined | user |

## 14. Changelog

| Date | Change | Sections affected |
|---|---|---|
| 2026-12-18 | First solution: closed-form steady state, first order under learning and full information | all |

## 15. References

- Blanchard, O. and C. Kahn (1980). The solution of linear difference models under rational expectations. *Econometrica* 48(5).
- Erceg, C., D. Henderson and A. Levin (2000). Optimal monetary policy with staggered wage and price contracts. *Journal of Monetary Economics* 46(2).
- Erceg, C. and A. Levin (2003). Imperfect credibility and inflation persistence. *Journal of Monetary Economics* 50(4).
- "Monetary Policy and Inflation Scares", IMF Working Paper WP/24/260 (2024), attributed to C. Erceg, J. Lindé and M. Trabandt.
- Galí, J. (2015). *Monetary Policy, Inflation, and the Business Cycle*, 2nd ed., ch. 6. Princeton University Press.
- Hamilton, J. (1994). *Time Series Analysis*, ch. 13 (Kalman filter). Princeton University Press.
- Klein, P. (2000). Using the generalized Schur form to solve a multivariate linear rational expectations model. *Journal of Economic Dynamics and Control* 24(10).
- Sims, C. (2002). Solving linear rational expectations models. *Computational Economics* 20(1-2).
- Simon, H. (1953). Causal ordering and identifiability. In *Studies in Econometric Method*.
- Smets, F. and R. Wouters (2007). Shocks and frictions in US business cycles: a Bayesian DSGE approach. *American Economic Review* 97(3).
