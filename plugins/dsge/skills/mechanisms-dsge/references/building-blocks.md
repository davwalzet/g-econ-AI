# Analytical building blocks

Read in step 5. A catalog of partial-equilibrium blocks that recur in DSGE models: what
each agent takes as given, its first-order decision rule, the sufficient statistics and
named channels, and the limits that switch it off. Notation: hats are log deviations
from the steady state (rates are level deviations). σ is the inverse elasticity of
intertemporal substitution, φ the inverse Frisch elasticity, and β the discount factor.

For every block of the behavioral DAG:

1. Derive its response in closed form where you can: a log-linear decision rule, or its
   Jacobian.
2. Check the closed form against the toolkit's Jacobian (`model.jacobians(ss, T)` or
   `block_jacobian`). The two must agree to 1e-6 relative.
3. State the sufficient statistic: the few numbers that govern the response, and the
   parameters behind them.
4. Note the limits that act as switches for the ancestry ladder (counterfactuals.md,
   section 5).

Then look for small general-equilibrium closed forms (iid shocks, a three-equation
reduction, flexible-price limits). They test the numerics and give the reports their
intuition. Contents: 1. Households: consumption and saving · 2. Hand-to-mouth and
two-agent households · 3. Heterogeneous households · 4. Labor supply · 5. Firms:
technology and factor demands · 6. Price setting · 7. Wage setting · 8. Investment ·
9. Monetary policy · 10. Fiscal policy · 11. Financial frictions · 12. Open economy

## 1. Households: consumption and saving

- **Takes as given**: paths of the real rate r, of income y and transfers, and its
  initial assets.
- **Euler equation**: ĉ_t = E_t ĉ_{t+1} − σ^{-1} r_t. Solved forward with consumption
  returning to steady state, ĉ_t = −σ^{-1} Σ_{k≥0} r_{t+k}, an upper-triangular Jacobian
  with surprise part −σ^{-1}I.
- **Decision rule**, with the budget constraint, zero steady-state assets and
  β(1 + r) = 1: ĉ_t = ĉ_0 + σ^{-1} Σ_{k<t} r_k, with
  ĉ_0 = (1 − β) Σ_t β^t (y_t − σ^{-1} Σ_{k<t} r_k), the sum running over the infinite
  horizon. It has a unit root: use it for accounting, not for solving. Truncated at T,
  keep every input at its steady state beyond T rather than setting assets to zero at T
  (behavioral-dag.md, section 4).
- **Intertemporal MPCs**: M_{t,s} = ∂ĉ_t/∂y_s = (1 − β)β^s for every t. The household
  spreads any income change evenly over time.
- **Channels**: intertemporal substitution (σ^{-1}); the income effect of rates on
  non-zero assets; the permanent-income response to income.
- **Known result**: Kaplan, Moll and Violante (2018) find the direct effect at constant
  income to be above 95% of the consumption response to monetary policy. The toolkit's
  NK example gives 98% on impact with shock persistence 0.5.

## 2. Hand-to-mouth and two-agent households

- **Hand-to-mouth**: c^H_t = y^H_t + transfers. The MPC is one in every period, and
  consumption does not respond to rates.
- **Two-agent models** (Bilbiie 2008, 2020): let λ be the hand-to-mouth share and χ the
  elasticity of their income to aggregate income. Then aggregate consumption obeys
  ĉ_t = E_t ĉ_{t+1} − σ^{-1} (1 − λ)/(1 − λχ) r_t, and the response to rates is amplified
  if and only if χ > 1. The intertemporal MPCs are M = λχ I + (1 − λχ) M^{RA} in the
  simplest case.
- **Switch**: λ = 0.

## 3. Heterogeneous households

- Take their Jacobians from the solver as `Given` blocks.
- **Sufficient statistics**:
  - Intertemporal MPCs (Auclert, Rognlie and Straub 2024): their first column and decay
    govern the intertemporal Keynesian cross.
  - Auclert's (2019) exposures. To first order, for a transitory change,
    dc_i = MPC_i (dY_i + URE_i dR/R − NNP_i dP/P) − EIS_i (1 − MPC_i) c_i dR/R.
    URE is the unhedged interest-rate exposure (maturing assets minus liabilities plus
    income minus consumption), and NNP the net nominal position.
  - Aggregating gives the earnings-heterogeneity, Fisher, interest-rate-exposure and
    substitution channels.
- **Switch**: the representative household; usually recalibrate.

## 4. Labor supply

- **Separable preferences**: w_t = χ c_t^σ n_t^φ, so n̂ = φ^{-1}(ŵ − σĉ). The Frisch
  elasticity 1/φ is the substitution effect, and −σ/φ through consumption is the wealth
  effect.
- **GHH preferences** (Greenwood, Hercowitz and Huffman 1988): w = χ n^φ, so n̂ = φ^{-1}ŵ,
  with no wealth effect. Jaimovich and Rebelo (2009) preferences scale the wealth effect
  continuously.
- With sticky wages, hours are demand-determined: see section 7.
- **Channel names**: intratemporal substitution; the wealth effect on labor supply.

## 5. Firms: technology and factor demands

- **Technology**: Y = Z K^α N^{1−α}. Factor prices are w = mc (1 − α) Y/N and
  r^k = mc α Y/K. Marginal cost is m̂c = (1 − α)ŵ + α r̂^k − ẑ.
- **Flexible prices**: a constant markup, m̂c = 0. With sticky prices, mc moves, and the
  markup 1/mc is countercyclical after demand shocks.
- **Constant returns**: factor demands pin down ratios, not scale. Take quantities as
  unknowns and let the firm block map them to prices (inverse demands).

## 6. Price setting

- **Calvo** (1983): π_t = β E_t π_{t+1} + κ m̂c_t, with
  κ = (1 − θ)(1 − βθ)/θ · Θ, where θ is the probability of not resetting. Θ = 1 under
  constant returns, and Θ = (1 − α)/(1 − α + αε) with decreasing returns (Galí 2015,
  ch. 3).
- **Decision rule**: π_t = κ Σ_k β^k m̂c_{t+k}. Its Jacobian is κβ^{s−t} for s ≥ t, with
  surprise part κI; forward-looking inflation is anticipation.
- **Rotemberg** (1982) quadratic adjustment costs give the same curve at first order.
- **Indexation** (Christiano, Eichenbaum and Evans 2005) adds a backward-looking term in
  π_{t−1}: a hump and a propagation channel.
- **Switches**: replace the block by flexible prices (m̂c = 0; θ → 0 sends κ to
  infinity) or fixed prices (θ → 1).

## 7. Wage setting

- **Wage Phillips curve** (Erceg, Henderson and Levin 2000):
  π^w_t = β E_t π^w_{t+1} + κ_w (m̂rs_t − ŵ_t), with
  κ_w = (1 − θ_w)(1 − βθ_w)/(θ_w(1 + ε_w φ)). The real wage evolves as
  ŵ_t = ŵ_{t−1} + π^w_t − π_t.
- **Channels**: sticky wages make the real wage and hours respond to demand, and they
  absorb part of the marginal-cost movement.
- **Switch**: w = mrs times a constant markup.

## 8. Investment

- **Accumulation**: K_t = (1 − δ)K_{t−1} + I_t.
- **Adjustment costs** (φ_I/2)(I/K − δ)²K: q_t = 1 + φ_I (I_t/K_{t−1} − δ). The
  investment rate rises with q with elasticity 1/φ_I, and q is the present value of the
  marginal product of capital net of depreciation.
- **Hayashi** (1982): under constant returns and linearly homogeneous costs, marginal q
  equals average q.
- **Costs on changes in investment** (Christiano, Eichenbaum and Evans 2005) make I
  depend on I_{t−1}: hump-shaped investment.
- **Channels**: the q (asset price) channel; the accelerator.
- **Switch**: a frictionless investment block with q = 1. A small φ_I is not the limit.

## 9. Monetary policy

- **Taylor rule** (Taylor 1993): i_t = φπ π_t + φy ŷ_t + m_t, plus the Fisher equation
  r_t = i_t − E_t π_{t+1}.
- **Channels**: the real-rate channel of the shock; the endogenous policy response,
  which leans against the shock and dampens it; expected inflation.
- **Selection is not a channel.** The Taylor principle (φπ > 1, more precisely
  κ(φπ − 1) + (1 − β)φy > 0 in the three-equation model) selects the equilibrium; it is
  not a transmission channel (Cochrane 2011).
- **The determinate counterfactual** for "no endogenous response" is a real-rate rule
  r_t = m_t, not a peg.
- **Forward guidance** is an anticipated path of m.

## 10. Fiscal policy

- **Ricardian equivalence** (Barro 1974): with lump-sum taxes and a representative
  household, the timing of taxes does not matter.
- **Neoclassical multiplier**: government spending raises hours through the wealth
  effect on labor supply, and dY/dG < 1.
- **With hand-to-mouth or heterogeneous households**, tax timing matters through the
  intertemporal MPCs. Deficit-financed spending has larger and more persistent effects
  (Auclert, Rognlie and Straub 2024).
- **Switch**: balanced budget, or the representative household.

## 11. Financial frictions

- **Financial accelerator** (Bernanke, Gertler and Gilchrist 1999): the external finance
  premium rises with leverage, E_t r^k_{t+1} − r_t = ν (q̂_t + k̂_t − n̂_t), and net worth
  n accumulates from realized returns.
  - **Loop**: asset price → net worth → premium → investment → asset price.
  - **Switch**: ν = 0.
- **Collateral constraints** (Kiyotaki and Moore 1997): borrowing limited by the value of
  collateral creates a dynamic multiplier between asset prices and borrowing.
- **Bank capital** (Gertler and Karadi 2011): an incentive constraint ties lending to
  bank net worth.

## 12. Open economy

- **Uncovered interest parity**: i_t − i*_t = E_t Δe_{t+1} (+ a risk premium).
- **Expenditure switching**: home demand shares respond to the terms of trade with the
  trade elasticity.
- **Pass-through**: producer- versus local-currency pricing.
- **Small open NK model** (Galí and Monacelli 2005): openness scales the slope of the
  Phillips curve and the effect of rates on demand.
- **Channels**: the exchange-rate channel of monetary policy; expenditure switching; the
  terms of trade.
- **Switch**: openness → 0.
