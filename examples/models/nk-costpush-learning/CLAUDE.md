<!-- project-map:start (written by the build-master-md skill; after editing by hand, run its stamp command) -->

# Project map: nk-costpush-learning

This map loads when you work in this folder; the root map (CLAUDE.md of the examples
folder) has the project graph, commands and rules. Answer from it when it is enough; otherwise open the cited
section, not the whole file. Cited files are the source of truth: if one disagrees with
the map, trust the file and say that the map is out of date (the build-master-md skill
refreshes it). Paths are relative to this model's folder. A bare file name is in the
folder named before it on its line or in its column's header, else unique in this folder.
`§5.1` is a numbered section of the file cited before it on the line, or of the file its
heading names after `§ =`; `§"Recipes"` is an unnumbered heading. As of 2026-12-18.

## nk-costpush-learning

### Model (`model.tex`)
- NK-CPL: quarterly medium-scale NK model without capital: households with external habits
  h·C₋₁ set Calvo wages, firms set Calvo prices (Y = N), Taylor rule with smoothing.
  Shocks: cost-push u = u^P + u^T (persistent AR(1) + i.i.d.), demand z, monetary m.
- Learning (`model.tex` §4.5, §5.1): all agents see u but not u^P, u^T; stationary Kalman
  filter, gain k = 1 − μ/ρ = 0.2247. Under common information beliefs are just extra
  states, so first order is exact for the learning.
- Equations, `model.tex` §5.2: (N1) marginal utility, (N2) Euler, (N3)–(N6) price setting
  and price index, (N7)–(N10) wage setting and wage index, (N11) wage inflation,
  (N12) MC = Φw with log Φ = u/κ_p, (N13)–(N14) production and price dispersion,
  (N15) Y = C, (N16) Taylor rule; filter (K1)–(K2); shocks (X1)–(X5). Log-linear
  (L1)–(L9) in `model.tex` §5.3.
- Modifications from the parent (Erceg-Henderson-Levin 2000 / Galí 2015 ch. 6, full
  information), with switches: learning (`full_info = 1`), habits (h = 0), two-component
  cost-push (σ_P = σ_T = 0), demand shock (σ_b = 0), smoothing (ρ_R = 0), indexation
  (ι_p, ι_w, default 0). Closest relative: IMF WP/24/260 (2024, "Inflation Scares").
- Calibration: β 0.995, h 0.7, φ 1, ε_p = ε_w 11, ξ_p 2/3, ξ_w 0.75, ρ_R 0.85, φπ 1.5,
  φy 0.125, ρ_P 0.89, σ_P 0.0412, σ_T 0.1233 (matched to the Smets-Wouters 2007 markup
  ARMA(1,1)), ρ_b 0.9, σ_b 0.24, ρ_m 0, σ_m 0.24; ψ set so that N = 1.
- Names, code = symbol: `Pi` = Π, `Piw` = Π^w, `Lam` = Λ, `u` = u, `uP_hat`/`uT_hat` =
  beliefs û^P/û^T, `uP`/`uT` = true components, `Epi1`/`Epi4` = agents' expected
  inflation, `fe_pi` = forecast error, `r` = perceived real rate; shocks `eps_P`, `eps_T`,
  `eps_b`, `eps_m`. Units: quantities % dev.; Π, R, u, beliefs annualized pp.

### Solution (`solution/`; § = `solution/technical-report.md`)
- First order (QZ) on the agents' perceived model, then the true components appended
  (§5.2–§5.3); closed-form steady state; both verified and default; 1.4 ms per solve.
  QZ vs sequence space 3.5e-16, sympy vs hand-derived linearization 1.1e-15 (§8).
- Determinate for φπ ≥ 0.955 (§3.5). Validated at the defaults only (user's choice);
  50 random draws pass every check (§8, §10).
- Pipeline (`solution/code/nk_costpush_learning/`): `calibration.py` (defaults, Kalman
  gain) → `steady_state.py` → `equations.py` (conditions once; sympy Jacobians;
  `loadings()` switches the information) → `first_order.py` (QZ, true state space) →
  `solution.py` (irf, simulate, moments, state_space). `linear.py` and `accuracy.py`
  verify.
- Results (§8): a 1-s.d. persistent shock raises inflation 0.152 pp on impact under
  learning vs 0.291 under full information; a transitory one 0.453 vs 0.333. Agents put
  22.5% of any surprise on the persistent part; conditional forecast errors are serially
  correlated, unconditional ones are not.

### Mechanisms (`mechanisms/`; § = `mechanisms/technical-report.md`)
- Behavioral DAG (`mechanisms/dag/behavioral.json`), the agents' perceived model in
  log-linear decision rules: household, union, pricing, policy; unknowns Y, Π, w (§3).
  Learning lives outside the DAG: each quarter's news a_t revises the expected cost-push
  path by a_t(1, kρ, kρ², …), and realized responses superpose the perceived response
  to each news (`behavioral_model.respond`, §2). Matches the solver to 2.4e-13.
- Certainty equivalence: decision rules are identical under learning and full
  information; learning adds no loop and one mode, the belief error at μ = ρ(1−k) =
  0.69. The learning effects of ε^T and ε^P are proportional, factor −0.867 (§8).
- Q1 (§5.1): learning halves impact inflation after ε^P (0.152 vs 0.291 pp). Firms'
  expected cost push is lower by 0.989 pp; expected real wages offset 84% of that
  (price–wage loop, sticky nominal wages). Expected marginal cost carries 115% of the
  effect.
- Q2 (§5.2): learning raises impact inflation after ε^T (0.453 vs 0.333) and nearly
  triples the 20-quarter output loss (−0.138 vs −0.049).
- Q3 (§7): Shapley values relative to the parent (EHL, full information, h = 0,
  ρ_R = 0). For ε^P impact inflation, learning gives −0.145 of −0.156. For cumulative
  output, smoothing gives −0.362.
- Q4 (§6): under a real-rate rule the learning effect on inflation is 1.11× (1.36× over
  8 q), and output does not respond. Firms myopic about the cost push reverse the effect
  (−0.44×); firms myopic about wages make it 6.2× larger.
- Pipeline (`mechanisms/code/`): `behavioral_model.py` → `analyses/*.py` → `mechanisms/results/`
  → `make_figures.py`, `make_tables.py` → `mechanisms/report/`; entry point `run_all.py`.

### Concepts across stages
| Concept | `model.tex` | Solver (`solution/code/nk_costpush_learning/`) | Mechanisms (`mechanisms/code/`) |
|---|---|---|---|
| Kalman filter, beliefs | (K1)–(K2) | `calibration.py` kalman_gain; `equations.py` loadings; `first_order.py` true_state_space | `behavioral_model.py` impulse, news_sequence, respond |
| Cost-push wedge | (N12), (X1)–(X5) | `equations.py`, row N12_marginal_cost | block `marginal_cost`; channels expected / current cost-push |
| Price Phillips curve | (N3)–(N6), (L3) | `equations.py`, rows N03–N06; `linear.py` | block `pricing`; accounting rule `pricing_rule` |
| Wage Phillips curve | (N7)–(N10), (L5) | `equations.py`, rows N07–N10 | block `union`; condition `wage_index` ⇒ w |
| Euler, habits | (N1)–(N2) | `equations.py`, rows N01–N02 | block `household`; switch `habits` |
| Taylor rule | (N16) | `equations.py`, row N16_taylor_rule | block `policy`; switch `smoothing`; real-rate rule counterfactual |
| Full-information switch | Ancestry, Environment | `m.solve({"full_info": 1})` | `impulse(info="full")`; ladder player `learning` |

### Where to look
| To answer | Read |
|---|---|
| assumptions, timing, information, each agent's problem | `model.tex` §3, §4, §9 |
| the filter, why learning is exact at first order | `solution/technical-report.md` §3.5 |
| parameter values, targets, validated ranges | `solution/technical-report.md` §2.4 |
| IRFs, simulations, moments, state space: how to compute | `solution/handoff.md` §"Recipes" |
| names and units | `solution/handoff.md` §"Names and units" |
| expected values to check a run against | `solution/handoff.md` §"Expected results" |
| how the solver works, where to change it | `solution/technical-report.md` §5, §6 |
| accuracy and verification | `solution/technical-report.md` §7, §8 |
| decisions taken, and by whom | `solution/technical-report.md` §13 |
| report for human readers | `solution/report/report.pdf` |
| why learning changes the responses; channels, numbers | `mechanisms/technical-report.md` §0, §5 |
| counterfactuals, policy channel | `mechanisms/technical-report.md` §6 |
| what each modification adds (ladder, Shapley) | `mechanisms/technical-report.md` §7 |
| how to decompose a new shock or add a question | `mechanisms/technical-report.md` §12 |
| mechanisms report for economists | `mechanisms/report/report.pdf` |

### State
- Specification, solution and mechanisms complete and current (2026-12-18).
  Open (`solution/manifest.json`, `mechanisms/manifest.json`): validated at the defaults
  only (the mechanisms' robustness grid is exploratory; all findings hold at 56 points);
  provisional calibration of φ, ε_p, ε_w, ρ_b, σ_b, ρ_m, σ_m, under which the monetary
  shock explains 96% of output variance; feedback rounds diverge, so none are reported.

<!-- project-map:sources
{
 "built": "2026-12-18",
 "sources": {
  "models/nk-costpush-learning/mechanisms/": "6d2a1e45288d",
  "models/nk-costpush-learning/mechanisms/code/": "6a9ecbc789fb",
  "models/nk-costpush-learning/mechanisms/code/behavioral_model.py": "19a28bf7dd7b",
  "models/nk-costpush-learning/mechanisms/code/make_figures.py": "5d09ba7e2ee9",
  "models/nk-costpush-learning/mechanisms/code/make_tables.py": "c6436f40e82a",
  "models/nk-costpush-learning/mechanisms/code/run_all.py": "b5ec0fae737c",
  "models/nk-costpush-learning/mechanisms/dag/behavioral.json": "9342fea7df3e",
  "models/nk-costpush-learning/mechanisms/manifest.json": "5225956c8760",
  "models/nk-costpush-learning/mechanisms/report/": "49323f92d5f2",
  "models/nk-costpush-learning/mechanisms/report/report.pdf": "789ca6890d22",
  "models/nk-costpush-learning/mechanisms/results/": "d91b2376985a",
  "models/nk-costpush-learning/mechanisms/technical-report.md": "ece29c3bc9f9",
  "models/nk-costpush-learning/model.tex": "63914ac53dd2",
  "models/nk-costpush-learning/solution/": "8120b9f7ab74",
  "models/nk-costpush-learning/solution/code/nk_costpush_learning/": "f7ea5b7eda5d",
  "models/nk-costpush-learning/solution/code/nk_costpush_learning/accuracy.py": "6f61c5658dff",
  "models/nk-costpush-learning/solution/code/nk_costpush_learning/calibration.py": "d409aba4fcaf",
  "models/nk-costpush-learning/solution/code/nk_costpush_learning/equations.py": "0f52f9c9b775",
  "models/nk-costpush-learning/solution/code/nk_costpush_learning/first_order.py": "882eb1764b2c",
  "models/nk-costpush-learning/solution/code/nk_costpush_learning/linear.py": "c352bcc2ec7d",
  "models/nk-costpush-learning/solution/code/nk_costpush_learning/solution.py": "a0ec447f73c5",
  "models/nk-costpush-learning/solution/code/nk_costpush_learning/steady_state.py": "17b2507b9bc8",
  "models/nk-costpush-learning/solution/handoff.md": "54b1b9833abe",
  "models/nk-costpush-learning/solution/manifest.json": "52f9c4935f0f",
  "models/nk-costpush-learning/solution/report/report.pdf": "f1c978817f9e",
  "models/nk-costpush-learning/solution/technical-report.md": "87f627c40cd0"
 }
}
-->
<!-- project-map:end -->
