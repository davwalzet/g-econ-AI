# TANK-H: solver handoff

How to use the solver of `models/tank-habits`. It does not explain how the solver works:
for that, read `technical-report.md` (cited by section below).

## The model in brief

A quarterly two-agent New Keynesian model: Ricardian households with external habits,
hand-to-mouth households, a union wage, Rotemberg pricing and a Taylor rule. Shocks:
technology (`eps_a`) and monetary policy (`eps_m`).

## Solutions available

| Method (API name) | Concept | Default | Solve time | Accuracy | Use it for |
|---|---|---|---|---|---|
| `first_order` | first-order perturbation | yes | about 5 ms | exact to first order | IRFs, moments, simulations, state space |

## Setup and check

```bash
source .venv/bin/activate   # the environment where models/tank-habits/solution/code is installed
python -m tank_habits check
```

`check` must print PASS. If it prints FAIL or STALE, stop: the solver needs dev-solve-dsge.

## Names and units

Variables: `CR`, `CH`, `C`, `Y`, `N`, `W`, `MC`, `A` in % deviation from steady state;
`Pi`, `R`, `m` and the derived ex-ante real rate `r` in annualized percentage points.
Meanings: `python -m tank_habits info`.

Shocks:

| Name | Meaning | Std. dev. |
|---|---|---|
| `eps_a` | technology innovation | 0.007 |
| `eps_m` | monetary policy innovation | 0.0025 (1 pp annualized) |

Parameters you may change (all in `m.default_params()`): `beta`, `phi`, `chi` (None =
calibrated so that N = 1; a number holds it fixed), `epsilon`, `psi`, `lam`, `h`,
`phi_pi`, `phi_y`, `rho_a`, `sigma_a`, `rho_m`, `sigma_m`. Validated ranges:
`m.metadata()["parameters"]`; outside them, warn the user.

## Recipes

```python
import tank_habits as m

ss = m.steady_state()                               # levels
sol = m.solve()                                     # first order
irf = sol.irf("eps_m", horizon=40)                  # DataFrame, output units, 1 s.d.
sim = sol.simulate(1000, seed=0)
mom = sol.moments()
ssp = sol.state_space()                             # P, Q, names (code units: log deviations)
news = sol.transition({"eps_m": [0, 0, 0, 1.0]}, horizon=200)   # announced at t = 0
rank = m.solve({"lam": 0.0, "h": 0.0})              # the parent model
print(sol.info["warnings"])
```

```bash
python -m tank_habits irf --shock eps_m --horizon 40 --out irf.csv
```

## Expected results (sanity anchors)

- Steady state: Y = C = N = 1, W = MC = 0.8333, C^R = 1.0417, C^H = 0.8333, R = 1.0101.
- `eps_m`: Y −0.198 %, C^H −0.790 %, Pi −0.482 pp, R +0.178 pp, r +0.459 pp on impact.
- `eps_a`: Y +0.297 % on impact, peak 0.419 % at t = 2; N −0.403 %; Pi −1.048 pp.

## Errors and what to do

| Error or warning | Meaning | What to do |
|---|---|---|
| `IndeterminacyError` | no unique stable solution (phi_pi below about 1, or high lam with high h) | report it; it is a property of the model |
| `SteadyStateError` | no steady state | report it |
| `ValueError` with a list of valid names | a name is wrong | use a name from the list |

## Limits: hand back to dev-solve-dsge when

- the task needs a variable, shock, equation or method not listed here, or beyond first
  order;
- `check` fails or reports STALE.

More detail: model and calibration (technical report §2), methods (§5), accuracy (§8),
validity limits (§10).
