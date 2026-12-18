# NK-CPL: solver handoff

How to use the solver of `models/nk-costpush-learning`. It does not explain how the solver
works: for that, read `technical-report.md` (cited by section below).

## The model in brief

A quarterly New Keynesian model with habits, sticky prices and sticky wages. The cost-push
shock is the sum of a persistent part (`eps_P`) and a transitory part (`eps_T`). Agents
see only the sum and learn the parts with a Kalman filter ("learning", the default).
`full_info = 1` gives the benchmark in which agents see both parts. Other shocks:
demand `eps_b` and monetary policy `eps_m`.

## Solutions available

| Method (API name) | Concept | Default | Solve time | Accuracy | Use it for |
|---|---|---|---|---|---|
| `first_order` | first-order perturbation (exact for the learning) | yes | 1.4 ms (0.25 s on the first call) | QZ vs sequence space 3.5e-16 | IRFs, moments, simulations, estimation |

## Setup and check

Run from the `examples/` folder:

```bash
source .venv/bin/activate
python -m nk_costpush_learning check
```

`check` must print PASS. If it prints FAIL or STALE, stop: the solver needs dev-solve-dsge.

## Names and units

Variables (outputs of `irf`, `simulate`, `moments`):

| Name | Meaning | Output units |
|---|---|---|
| `Y`, `C`, `N` | output, consumption, hours | % deviation from steady state |
| `w`, `MC`, `Lam` | real wage, real marginal cost, marginal utility | % deviation from steady state |
| `Pi`, `Piw`, `R` | price inflation, wage inflation, nominal rate | annualized percentage points |
| `r` | real rate as agents perceive it, R − E_t Pi(t+1) | annualized pp |
| `u` | observed cost-push shock | annualized pp (inflation units) |
| `uP_hat`, `uT_hat` | agents' beliefs about the persistent and transitory parts | annualized pp |
| `uP`, `uT` | true persistent and transitory parts | annualized pp |
| `belief_error` | uP − uP_hat | annualized pp |
| `Epi1`, `Epi4` | agents' expected inflation next quarter / over the next 4 quarters | annualized pp |
| `fe_pi` | inflation forecast error, Pi(t) − E_{t−1} Pi(t) | annualized pp |
| `z`, `m` | demand shock, monetary shock | %, annualized pp |

Shocks (sizes in the API are in standard deviations):

| Name | Meaning | Std. dev. |
|---|---|---|
| `eps_P` | persistent cost-push innovation (unobserved) | 0.0412 pp quarterly inflation |
| `eps_T` | transitory cost-push shock (unobserved) | 0.1233 pp quarterly inflation |
| `eps_b` | demand (discount-factor) innovation | 0.24 % |
| `eps_m` | monetary policy innovation | 0.24 pp quarterly rate |

Parameters you may change (list all with `python -m nk_costpush_learning info`).
Sigmas are in percent / pp of quarterly rates, as in model.tex.

| Name | Meaning | Default | Validated range |
|---|---|---|---|
| `full_info` | 0 = learning, 1 = full information | 0 | {0, 1} |
| `beta`, `h`, `phi` | discount factor, habit, inverse Frisch elasticity | 0.995, 0.7, 1.0 | defaults only |
| `eps_p`, `eps_w`, `xi_p`, `xi_w` | elasticities (> 1), Calvo probabilities | 11, 11, 2/3, 0.75 | defaults only |
| `iota_p`, `iota_w` | indexation | 0, 0 | defaults only |
| `rho_R`, `phi_pi`, `phi_y` | Taylor rule | 0.85, 1.5, 0.125 | defaults only |
| `rho_P`, `sigma_P`, `sigma_T` | cost-push components | 0.89, 0.04123, 0.12327 | defaults only |
| `rho_b`, `sigma_b`, `rho_m`, `sigma_m` | demand and monetary shocks | 0.9, 0.24, 0.0, 0.24 | defaults only |

The validated range is the defaults only: when the user changes a parameter other than
`full_info`, say that accuracy was checked only at the defaults. Random draws away from
them passed every check (technical report §8).

## Recipes

```python
import nk_costpush_learning as m

ss = m.steady_state()                                # steady state, levels
print(m.derived_params())                            # Kalman gain k, kappa_p, ...

sol = m.solve()                                      # learning (default)
full = m.solve({"full_info": 1})                     # full-information benchmark
irf = sol.irf("eps_P", horizon=40)                   # DataFrame, output units, 1 std. dev.
irf_full = full.irf("eps_P", horizon=40)
sim = sol.simulate(1000, seed=0)                     # DataFrame
mom = sol.moments()                                  # mean, std, autocorr1, corr_Y
vd = sol.variance_decomposition()                    # shares of eps_P, eps_T, eps_b, eps_m
print(sol.info["warnings"])                          # must be checked and reported

ss_space = sol.state_space()   # estimation: X_t = P X_{t-1} + Q eps_t; outputs = L X_t (+ L_lag X_{t-1} for fe_pi only)
path = sol.transition({"eps_P": [1, 1, 1]}, horizon=40)   # sequence of surprises (never anticipated)
seen = sol.perceived_irf("a", horizon=40)            # what agents expect after a 1-s.d. surprise in u
```

To compare learning with full information, always use the same shock, size and horizon in
both, and plot learning in one color and full information in another.

Command line, for quick results without Python:

```bash
python -m nk_costpush_learning irf --shock eps_P --horizon 40 --out irf.csv
python -m nk_costpush_learning irf --shock eps_P --horizon 40 --set full_info=1 --out irf_full.csv
```

## Expected results (sanity anchors)

- Default steady state: Y = C = N = 1, w = MC = 0.90909, Lam = 3.3333, R = 1.005025.
- Kalman gain k = 0.2247; on impact `uP_hat` = 0.2247 × `u`.
- `eps_P`, 1 s.d.: `u` = 0.165 on impact; `Pi` = 0.152 (learning) vs 0.291 (full info);
  output trough −0.050 % (quarter 5) vs −0.071 % (quarter 4).
- `eps_T`, 1 s.d.: `u` = 0.493 on impact and 0 afterwards; `Pi` = 0.453 (learning) vs 0.333
  (full info); `fe_pi` is negative from quarter 1 on under learning.
- `eps_m`, 1 s.d.: `R` = +0.907 annualized pp on impact; `Y` = −0.308 %; the same under
  both information regimes.
- Under full information `belief_error` is 0 and `fe_pi` is 0 after impact.
- Responses are within 5% of their peak by quarter 40.

If your results differ at default parameters, you are probably using a wrong name, sign,
size or unit: recheck before reporting.

## Errors and what to do

| Error or warning | Meaning | What to do |
|---|---|---|
| `SteadyStateError` | no steady state at these parameters | report it |
| `IndeterminacyError` | no unique stable solution (e.g. `phi_pi` < 0.955) | report it; it is a property of the model there, not a bug |
| `NoStableSolutionError`, `RankConditionError` | no stable solution / ill-posed | report it |
| `ValueError` with a list of valid names | a name is wrong | use a name from the list |
| `ValueError` "outside its admissible range" | e.g. `eps_p` ≤ 1, `full_info` not 0 or 1 | ask the user for a valid value |

## Limits: hand back to dev-solve-dsge when

- the task needs a variable, shock, parameter, equation or method not listed here (e.g. a
  forecast-based Taylor rule, learning about the demand shock, second order or welfare,
  a time-varying Kalman gain, anticipated shocks);
- `check` fails or reports STALE;
- results contradict the expected results above at default parameters.

More detail: model and calibration (technical report §2), learning and determinacy (§3.5),
methods (§5), accuracy (§8), validity limits (§10).
