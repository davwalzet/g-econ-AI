<!--
Template for mechanisms/technical-report.md (mechanisms-dsge, step 9; start filling it in
at step 3).

The reader is an AI agent with an empty context, about to answer a new question about
the model's mechanisms, extend the analysis, or check a claim in the human report. After
reading this report alone, without the conversation that produced it, the reader must
understand the analysis as well as you do now, and be able to rerun and extend it. So:
- Be complete and explicit. Write every number with its units and definition, every
  modeling choice with its reason, every file and function by name. Write "via income,
  -0.15 % on impact (results/q1_monetary.json)", never "a sizable income channel".
- Describe the current state. History goes in the decision log and the changelog.
- Prefer tables and lists to prose wherever the content is a set of facts.
- Length follows content. There is no upper limit.
Replace every <...>, keep the section numbers (other documents cite them), write "None" or
"Not applicable: <reason>" rather than deleting a section, and remove these comments.
-->

# <Model name>: technical report on the mechanisms

> For agents and developers extending the mechanism analysis. Read it fully before
> changing anything. Model: `models/<model-name>/model.tex` (sha256 `<first 12
> characters>`). Solution: `models/<model-name>/solution/` (technical report, handoff;
> manifest sha256 `<first 12>`). Code: `code/` (rerun everything with `<run_all
> command>`). Human report: `report/report.pdf`. Status: `manifest.json`. Last updated:
> <date>.

## 0. Status at a glance

| Question | Status | Answer in one line, with its number | Details |
|---|---|---|---|
| <Q1: monetary shock → C, Y, π> | <answered> | <C falls 0.31 % on impact: the higher real rate alone, at constant income and inflation, gives −0.50 %; the general-equilibrium channels through income (+0.15) and inflation (+0.04) dampen it> | <section 5.1> |

Validation: <behavioral DAG vs solver: max relative difference 3e-9 over all shocks and
variables; every decomposition adds up to 1e-15; every counterfactual well posed>.
Known limitations, one line each: <...>

## 1. Scope

<The questions: impulses (shocks with sizes, parameter changes, policy changes),
outcomes, horizons and summaries (impact, peak, cumulative). Order (first, or which
nonlinear analyses). The parent model and the modifications, from model.tex's Ancestry
section. The calibration policy of the ladder. Say which items the user decided and which
were defaults the user accepted.>

## 2. Definitions and conventions

- Mechanism: <the definition used (SKILL.md), restated in one paragraph>.
- Decompositions reported: <by origin / by input / rounds; what "direct" means here>.
- Units: <variables in % deviations, rates in annualized percentage points>. Shock
  sizes: <...>. Horizon of the solves: T = <300>; windows shown: <20 quarters>.
- Names: <table mapping DAG names, solver names and model.tex symbols>.

## 3. The behavioral DAG

Spec: `dag/behavioral.json`. Rendering: `dag/behavioral.txt` (and the figure in the human
report).

| Block | Agent or kind | Takes as given | Outputs | model.tex eqs | Code (behavioral_model.py) | Block type |
|---|---|---|---|---|---|---|
| <household> | <Ricardian households> | <r path, income, transfers> | <C> | <(1)-(3)> | <household()> | <sequence> |

- Unknowns and the condition each is paired with, and why: <...>.
- How the DAG differs from the solver's computational DAG, and why: <...>.
- Causal structure (`dag/structure.txt`, verbatim): <...>. Reading: <...>.
- Feedback loops (`dag/loops.txt`, the ones that matter): <...>.
- Consistency with the solver: steady state <max target residual>; dynamics <max relative
  difference per shock>, at T = <...>; units conversion <...>.

## 4. Analytical results

<For each block: its closed-form decision rule or Jacobian, its sufficient statistics and
the parameters behind them, and the agreement with the toolkit's numerical Jacobian
(number). Small general-equilibrium closed forms and limits, each verified (number).>

## 5. Decompositions

<One subsection per question (5.1, 5.2, ...).>

### 5.1 <Q1: question>

- By origin (`decompose`): table with rows of outcomes, columns of total, direct and each
  channel, for each summary (impact, peak, cumulative), in output units. Add-up error:
  <...>.
- By input, for the key decision rules (`input_accounting`), with the surprise and
  anticipation parts: <...>.
- Feedback rounds, if reported: pairing, rounds on impact, remaining share, contraction:
  <...>.
- Interpretation: <the mechanism in words, each claim pointing to a number above>.
- Files: <results/q1_*.json, figures>.

## 6. Counterfactuals

| Counterfactual | What changes (modify / replace / params) | Well posed (horizon_check) | Result | Reading |
|---|---|---|---|---|
| <no endogenous policy response> | <policy block → real-rate rule> | <yes, smin ratio 1.7> | <C impact −0.52 instead of −0.31> | <the policy response dampens 40%> |

## 7. The ancestry ladder

- Parent: <...>. Switches, and the test that all switches off recover the parent: <...>.
- Calibration policy: <held fixed / recalibrated, and what moves in the steady state>.
- Sequential ladder (order of model.tex): <table>.
- Shapley values (order-free) and large interactions: <table>.
- Reading: <...>.

## 8. Propagation

<Impulse against propagation: the outcome's response next to the shock's (impact, peak
date, half-life); the response to a one-period shock; the modes of the solver's
state-space transition (eigenvalue, half-life, period, the states that own them).
Reading.>

## 9. Beyond first order

<Not applicable: first-order analysis only, because <reason>. Or: GIRFs by state, sign
and size; nonlinear counterfactuals; the risk channel; constraints.>

## 10. Robustness

<Each finding across the validated parameter ranges (one-at-a-time or Sobol), with the
horizon check and alternative pairings or DAG choices where they matter. Which findings
are robust and which depend on parameters, with the thresholds.>

## 11. Validation summary

| Check | Result | Where |
|---|---|---|
| Toolkit self-test | <all N checks pass> | `code/tests/` |
| Behavioral DAG vs solver, steady state | <max residual> | `results/consistency.json` |
| Behavioral DAG vs solver, responses | <max relative difference> | `results/consistency.json` |
| Decompositions add up | <max error> | `results/*.json` |
| Analytical vs numerical | <max difference per block> | section 4 |
| Counterfactuals well posed | <all / which not> | section 6 |

## 12. Code map

<Every file in code/ and what it does; the functions of behavioral_model.py; how to rerun
everything; how to add a question (a new analysis module, its results file, its figure),
a switch, a channel cut, or a block. Commands exactly as they run.>

## 13. Open issues and caveats

<What is unresolved, approximate or fragile, and what the next run should do.>

## 14. Decision log

| Date | Decision | Alternatives | Reason | Decided by |
|---|---|---|---|---|
| <...> | <household as a decision rule for accounting, Euler form for solving> | <Euler form only> | <...> | <agent, confirmed by user> |

## 15. Changelog

| Date | Change |
|---|---|
| <...> | <...> |

## 16. References

<Every paper the analysis relies on, with full citations.>
