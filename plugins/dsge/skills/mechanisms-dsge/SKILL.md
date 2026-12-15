---
name: mechanisms-dsge
description: Studies the economic mechanisms of a DSGE model that setup-dsge has specified and dev-solve-dsge has solved. Describes the model as a behavioral DAG of agents' decision rules, reads off its causal structure and feedback loops, derives each building block analytically, decomposes impulse responses exactly into direct effects, general-equilibrium channels and anticipation effects, runs counterfactuals that cut channels or replace blocks, and measures what each modification adds relative to the parent model. Delivers reproducible analysis code, a technical report for AI agents and a LaTeX report for economists. Use when the user asks why a DSGE model behaves as it does, which channel drives a response, how a shock is transmitted, how to decompose an impulse response, what a friction or extension adds, or how the model differs from its parent, even without the word mechanism. If the model has no solver yet, use dev-solve-dsge first; if the user only wants outputs from the solver, use solve-dsge.
---

# Studying the mechanisms of a DSGE model

This plugin takes a DSGE model through four stages: setting it up, solving it, studying it
and estimating it. This skill covers the third: it finds out why the model behaves as it
does. It starts from `models/<model-name>/model.tex`, which setup-dsge wrote, and the
solver in `models/<model-name>/solution/`, which dev-solve-dsge built. It is done when a
reader of its reports knows which mechanisms drive the model's responses, how large each
one is, and what each modification adds to the parent model, with every claim backed by a
number that the code reproduces.

## What a mechanism is

Holding expectations fixed, a model says what determines what: each agent chooses given
the paths of prices, income and policy it expects, future paths included. A mechanism is a
chain of such choices: a set of causal pathways through which an impulse changes an
outcome. Four rules make this precise, and everything the skill computes follows from
them:

1. **Blocks are decisions.** Each block of the behavioral DAG is a decision rule (one
   agent's choice as a function of everything it takes as given), a technology or
   identity, or a policy rule.
2. **Equilibrium closes loops.** Market clearing and consistency conditions add no causal
   edges. Each determines a variable that agents take as given, such as a price or income,
   from what the agents jointly do, and so closes a feedback loop.
3. **Selection is not a mechanism.** Transversality, the choice of the stable root and the
   determinacy role of the Taylor principle pick the equilibrium; they transmit nothing
   (Cochrane 2011). A policy rule's reaction to the economy is a block like any other, so
   the policy channel is part of the mechanism.
4. **Size is relative.** A mechanism's size is the part of a response (to an impulse, of
   an outcome, at a horizon) that travels along it. At first order, every response splits
   exactly into a direct effect and one general-equilibrium channel for each variable that
   agents take as given and equilibrium determines. What the model's mechanisms add is
   measured against its parent, the model named in the Ancestry section of model.tex, by
   switching the modifications off.

The split depends on what the blocks take as given, which is why the behavioral DAG needs
care. A household written as an Euler equation, with its own future consumption as an
input, books part of its own response to interest rates as a general-equilibrium effect
([references/behavioral-dag.md](references/behavioral-dag.md), section 2). The solver's
computational DAG is arranged for computing, not for this, so the skill builds its own.

## What this skill delivers

Everything goes into `models/<model-name>/mechanisms/`:

| Deliverable | Path | Written for | Purpose |
|---|---|---|---|
| Human report | `report/report.tex`, compiled to `report.pdf` | economists | Explains the mechanisms: the model as a graph of decisions, the building blocks, the decompositions, the counterfactuals, what the modifications add |
| Technical report | `technical-report.md` | an agent with empty context | Makes its reader an expert on the analysis: every definition, choice, number, file and test. Later agents answer new questions and extend the analysis from it |
| Analysis code | `code/` | anyone rerunning or extending it | The behavioral model and one module per analysis; `run_all.py` regenerates every number, table and figure |

Alongside them: `manifest.json` (machine-readable status and questions, read first by
every later run), `dag/` (the behavioral DAG, its causal structure and its loops) and
`results/` (every number, with its definition). The solver is read and run, never
modified. [references/outputs.md](references/outputs.md) fixes the layout and the
conventions. The length of the reports scales with the questions: one narrow question
gives short ones.

## Principles

- **The model and its solution are the source of truth.** Explain the model in model.tex,
  as the solver solves it. The behavioral DAG is a second description of the same model,
  and it must reproduce the solver's responses before anything is computed from it. If you
  find a problem in the specification or the solver, tell the user and fix it in the stage
  it belongs to (setup-dsge, dev-solve-dsge), never by changing the analysis to fit.
- **Analytical before numerical.** Derive each block's decision rule and the few
  statistics that govern it in closed form where tractable. Closed forms give the reports
  their intuition and test the numerics.
- **Exact accounting, honest counterfactuals.** Every decomposition adds up exactly at
  first order; check its error. For every number, say whether it is accounting (the
  equilibrium paths held fixed) or a counterfactual (the model solved again without the
  channel), and what is held fixed. Report a counterfactual only after checking that its
  model is well posed: an indeterminate model still returns clean-looking numbers.
- **Numbers, not adjectives.** Every claim in a report is a number that code in `code/`
  wrote into `results/`.
- **Write as you go.** The run is long and the context will be compacted; files survive,
  memory does not. Write results and decisions into the technical report as you go, and
  update manifest.json after each step.
- **Ask at decision points, work autonomously between them.** The user decides the
  questions, the reference model and the calibration policy of comparisons with it.
  Propose a default for each, and don't ask again about what the request already settles.
  Don't ask permission for routine engineering.

## Tools

- `<skill-dir>/scripts/mechanisms_toolkit.py` (numpy; scipy optional): first-order
  analysis on the behavioral DAG. Vendor it into `code/`; `python mechanisms_toolkit.py`
  runs its self-test.

  | Question | Functions | Read |
  |---|---|---|
  | Equilibrium response; direct effect and channels | `ge_solve`, `decompose` | decompositions.md, sections 1–2 |
  | What an agent's choice responds to; surprise and anticipation | `input_accounting`, `no_anticipation`, `block_jacobian` | decompositions.md, sections 3–4 |
  | Round-by-round feedback | `feedback_rounds` | decompositions.md, section 5 |
  | Where persistence comes from | `describe`, `modal_analysis` | decompositions.md, section 6 |
  | What if a channel were absent | `ge_solve(modify=...)`, `Model.replace`, `Model.with_params` | counterfactuals.md, sections 3–4 |
  | Is a model well posed | `horizon_check` | counterfactuals.md, section 2 |
  | What each modification adds | `shapley` | counterfactuals.md, sections 5–6 |

- `<skill-dir>/../dev-solve-dsge/scripts/dag.py` (dev-solve-dsge's; both skills ship in
  the dsge plugin): validates and renders the behavioral DAG, and computes its causal
  structure (`--structure`) and feedback loops (`--loops`). Vendor it into `code/` too.
- `<skill-dir>/scripts/mechanisms_status.py` (standard library): what an analysis holds,
  whether it is current, and a static check of the report's LaTeX, the one check
  available when no TeX is installed.

## Workflow

Steps 3 and 5 end at checkpoints with the user. Keep a todo list of the steps. Run
commands from the project root; `<skill-dir>` stands for this skill's directory.

### 1. Read the model and its solution

- Find the model folder under `models/`. If the request does not make clear which model
  is meant and there are several, ask. Without a `model.tex`, use setup-dsge first;
  without a solver in `solution/`, use dev-solve-dsge first. Come back once they exist.
- Read model.tex completely. The Ancestry section (parent, closest relative,
  modifications) defines the reference of step 3; the timing conventions and the
  parameter table matter for step 4.
- Read the solution's `technical-report.md` (its analytical results, computational DAG,
  names and units), `handoff.md` (how to run the solver) and `manifest.json`.
- Run the solver's check (`python -m <package> check`, as the handoff says). If it fails,
  or if the solution is stale because model.tex changed since it was built, stop and tell
  the user: dev-solve-dsge must bring the solution up to date first, since every number
  here comes from it.
- The analysis needs the solver's first-order solution. A solution that is steady state
  only cannot answer questions about dynamics: propose extending it with dev-solve-dsge.

### 2. Check for an existing analysis

Run `python3 <skill-dir>/scripts/mechanisms_status.py models/<model-name>`. It reports
what `mechanisms/` holds, what its manifest records, which deliverables exist, and whether
model.tex or the solution changed since the analysis.

- **No analysis yet**: go to step 3.
- **Current analysis**: read manifest.json and the technical report fully before anything
  else; they were written for this moment. Tell the user what exists (questions answered,
  findings, open issues) and ask what they want now: a new question, a counterfactual, a
  robustness check, a fix. Extend the existing code: a new question is a new analysis
  module. Never delete working code or reports without the user's go-ahead.
- **Stale analysis** (model.tex or the solution changed): rerun `code/run_all.py`, compare
  the new numbers with the reported ones, and tell the user which findings changed. If the
  model's equations changed, update the behavioral DAG first; its consistency check
  (step 4) shows where.
- **Interrupted run** (status `in-progress`): check the files behind `steps_done`, then
  resume after the last finished step.

Whenever you update an analysis, keep the code, both reports and the manifest consistent
with the new state: they describe the current analysis, and the history goes into the
decision log and the changelog.

### 3. Settle the questions (checkpoint)

A mechanism's size is relative to a question: an impulse, an outcome and a horizon. Settle
them first, since they decide everything that follows. Propose defaults derived from the
model, and ask only about what the request leaves open:

- **Impulses**: the model's shocks, one standard deviation each, or changes in policy or
  parameters, entered as exogenous paths; permanent ones need a long horizon
  ([references/decompositions.md](references/decompositions.md), section 8). Default:
  every shock.
- **Outcomes**: default, the aggregates model.tex emphasizes (output, consumption,
  inflation, and the variables its modifications are about).
- **Horizons and summaries**: default, impact, peak and the 20-quarter cumulative
  response.
- **Reference**: default, the parent from the Ancestry section, with the question "what
  does each modification add, relative to the parent?". If model.tex names no parent,
  propose the closest textbook model and confirm it.
- **Order**: first order by default. Go beyond it only when the question is about state
  dependence, asymmetry, shock size, risk or an occasionally binding constraint, and the
  solution supports it ([references/counterfactuals.md](references/counterfactuals.md),
  section 8).
- **Hypotheses**: any channel the user suspects or wants to test ("is it the income
  channel?").

When the user asks one narrow question, answer that one; add the default set only if they
want a full analysis. Record the questions in manifest.json and in section 1 of the
technical report, and have the user confirm them.

### 4. Build the behavioral DAG

Read [references/behavioral-dag.md](references/behavioral-dag.md), and
[references/outputs.md](references/outputs.md) before writing the first file.

1. Create `mechanisms/` with the layout of outputs.md. Vendor the toolkit and dag.py into
   `code/`, and run the toolkit's self-test there; it must pass.
2. Write `dag/behavioral.json`: one block per decision, each written as a decision rule
   and citing its equations in model.tex; the unknowns that agents take as given; the
   targets as F − u; and the pairing of each target with the unknown it determines.
3. Run dag.py on it (behavioral-dag.md, section 5): it must pass. Read the causal structure
   and the feedback loops, and name each loop in economic terms.
4. Code the blocks once, in `code/behavioral_model.py`.
5. Check the behavioral DAG against the solver (behavioral-dag.md, section 7): the steady
   state, and the first-order responses to every shock to within 1e-6 relative. Write the
   numbers to `results/consistency.json`. A mismatch means one of the two is wrong: find
   the error, and never adjust either to match the other without finding it.

### 5. Derive the building blocks (checkpoint)

Read [references/building-blocks.md](references/building-blocks.md). For each block:

1. Derive its decision rule or Jacobian in closed form where tractable.
2. Check the closed form against the toolkit's Jacobian (to 1e-6 relative).
3. State its sufficient statistics: the few numbers that govern its response, the
   parameters behind them, and their values here.
4. Note the limits that switch it off, for the ladder of step 7.

Then look for small general-equilibrium closed forms (limits, special cases); they become
tests and intuition. Write all of it into section 4 of the technical report.

Checkpoint: show the user the behavioral DAG (its text rendering, or the figure), its
structure and loops in words, and the closed forms. Propose, each with a default:

- the channels to quantify for each question, named in economic terms;
- the counterfactuals: which channels to cut, which blocks to replace;
- the ancestry ladder: how each modification is switched off, how the parent is
  recovered, and the calibration policy. Other parameters are either held fixed or
  recalibrated to the same targets. Default: held fixed, and both if a switch moves the
  steady state materially (counterfactuals.md, section 5).

### 6. Decompose the responses

Read [references/decompositions.md](references/decompositions.md). For each question,
write an analysis module in `code/analyses/` that writes its numbers to `results/`:

- the equilibrium response and its decomposition by origin: the direct effect and one
  channel per unknown;
- for the key decision rules, the decomposition by input, split into the surprise and
  anticipation parts. For a representative household, use the decision rule on the
  equilibrium paths (behavioral-dag.md, section 4);
- the rounds of feedback, where they converge and help the story;
- impulse against propagation: the responses next to the shock's, a one-period shock, and
  the modes of the solver's transition matrix.

Check that every decomposition adds up (error below 1e-8 relative), and say which
decomposition each number comes from.

### 7. Counterfactuals and the ancestry ladder

Read [references/counterfactuals.md](references/counterfactuals.md).

- Run the counterfactuals of step 5, and check each distinct model with `horizon_check`.
  Report none that is ill-posed: choose a well-posed version of the question instead,
  such as a rule that holds the real rate on the shock's path rather than a peg.
- Build the ladder: a switch per modification, and a test that all switches off recover
  the parent, its steady state and its known results.
- Report the sequential ladder in model.tex's order, for intuition, and the Shapley
  values, which do not depend on the order, with the interactions where they are large.
- Beyond first order, if step 3 settled that: counterfactuals.md, section 8.

### 8. Validate and test robustness

- Make `code/run_all.py` run everything from scratch, and the tests in `code/tests/` cover
  the toolkit's self-test, the consistency with the solver, the add-up of the headline
  decompositions and the well-posedness of the baseline (outputs.md, section 2). Run
  both.
- Test each finding over the parameter ranges the solver validated
  (counterfactuals.md, section 9): one parameter at a time first, jointly when many
  matter. Recheck every counterfactual's well-posedness at every point. Record where a
  finding does not apply: a modification switched off, or a share of a total that is
  mostly cancellation. Say which findings hold everywhere and which depend on parameters,
  with the thresholds, explained in closed form where you can.

Fix a failed check before writing anything up. If it cannot be fixed, say so plainly in
the reports and to the user. Never loosen a test to make it pass.

### 9. Write the reports and the manifest

- **Technical report**, from
  [references/technical-report-template.md](references/technical-report-template.md),
  started in step 3 and completed now. When it is complete, reread it as an agent with no
  context would: could you answer a new question from it alone, such as another shock, a
  channel cut or a new switch? Fill every gap you find.
- **Human report**, from [references/report-template.tex](references/report-template.tex).
  Its numbers, tables and figures are generated from `results/` (outputs.md, section 3),
  so write the prose around them. Run `mechanisms_status.py` first. Its static check
  catches what generated LaTeX gets wrong most often:
  - a `\val` key missing from numbers.tex;
  - a value in numbers.tex set in `$...$`, which stops the compile where `\val` is cited
    in an equation (write `\ensuremath{...}`);
  - an unescaped `_` or `^` from a label in results/;
  - a table row with too many cells;
  - a `\resizebox` around a table that contains a paragraph.

  Then compile it (`latexmk -pdf report.tex`, or `tectonic report.tex`), fix every error
  and warning that affects the output, and look at the PDF before calling it done. If no
  TeX distribution is installed, ask the user whether to install one. Until then, deliver
  the .tex that passes the static check, and say that the PDF is missing.
- **Manifest**: set manifest.json to its final state (status `complete`, questions,
  findings, open issues, and the hashes from `mechanisms_status.py --hash`).

### 10. Wrap up

Run `code/run_all.py` and `mechanisms_status.py` one last time. Then tell the user,
briefly: the mechanisms behind each answer, each with its number; what the modifications
add relative to the parent; where each deliverable is; and the open issues.

If the project's CLAUDE.md has a project map (between `<!-- project-map:start -->` and
`<!-- project-map:end -->`), refresh it with the build-master-md skill, since the
analysis changed. If there is none, offer to build one.
