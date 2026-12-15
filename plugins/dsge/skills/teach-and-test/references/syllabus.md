# Building the syllabus

Read in step 2. Contents: 1. What an objective is · 2. Levels · 3. What each part
covers · 4. The file · 5. Checking the syllabus

## 1. What an objective is

A learning objective is one thing the user can show that they understand, stated as
something they can do: "Explain why hand-to-mouth households amplify the impact response
of output to a monetary tightening", not "hand-to-mouth households". Each objective has:
- one idea, so that a test answer is clearly right or wrong about it;
- a level (section 2), which sets its weight and which question formats can test it;
- a source: the file and section where its answer is, so that every key comes from the
  project and the user can read up after coaching;
- prerequisites, when one objective needs another: explaining the Keynesian cross needs
  knowing what hand-to-mouth households consume.

The syllabus defines what 100 means, so it must cover what the user needs to know about
the project, not trivia. A good test of an objective: would a referee, a coauthor or a
seminar audience expect the user to know it?

## 2. Levels

| Level | Verb | Shows | Example (TANK-H) | Test formats |
|---|---|---|---|---|
| 1 know | state, name, locate | recall of facts, notation, values, where things are | "State the calibrated share of hand-to-mouth households." "Name the file that holds the equilibrium conditions." | multiple choice, two-tier, open |
| 2 explain | explain, interpret | the meaning of an equation, assumption or step, in own words | "Explain how external habits change the Ricardian Euler equation." | two-tier, open |
| 3 apply | predict, choose, compute | using the model in a new situation | "Predict the sign of the impact response of output to a technology shock at a fixed real rate, and why." "Choose the counterfactual that isolates the income channel." | two-tier, open |
| 4 analyze | trace, decompose, compare, diagnose | connecting parts: a mechanism through blocks and channels with sizes, why a result changes, how two models differ | "Trace a monetary tightening to output through the model's channels, with the size of each on impact." | open |

Write about 40 % of the objectives at level 1, 30 % at level 2, 20 % at level 3 and 10 %
at level 4. Because the weights grow with the level, levels 2 to 4 then carry about three
quarters of the score, and levels 3 and 4 about two fifths: facts alone cannot get a part
far.

## 3. What each part covers

Take the content from the project's documents. Coverage checklist per part, with typical
sources in the dsge layout:

**Model** (`model.tex`; the solution's technical report §2):
- the purpose, and the ancestry: the parent, the closest relative, each modification and
  the switch that removes it;
- the environment and timing; each agent's problem and its first-order conditions;
- each equilibrium condition: what it says, whose decision or which market it is;
- the steady state and how the calibration pins it down; the parameters, their values,
  targets and roles;
- the shocks and their processes; the notation and units;
- code (level 1 to 2): where the equations, parameters and shocks are defined.

**Solution algorithm** (the solution's technical report and handoff):
- the solution concept and why it fits the questions;
- how the steady state is computed;
- the method, step by step: linearization or perturbation, the Jacobians, the
  generalized Schur (QZ) decomposition or the sequence-space solve, the stable and
  unstable roots;
- determinacy: the conditions, the region in parameter space, what fails outside it;
- verification and accuracy: what each check shows, and the numbers;
- validity limits: parameter ranges, first order only;
- code: the pipeline of files in the order a solve runs; the interface (`solve`, `irf`,
  `simulate`); how to run a check; where to change the calibration, add a shock or add
  an equation.

**Mechanisms** (the mechanisms' technical report):
- the definition of a mechanism used, and the behavioral DAG: blocks as decisions, the
  unknowns and the conditions that determine them;
- the building blocks: sufficient statistics (elasticities, multipliers) and their
  closed forms;
- each question's answer: the total response, its decomposition into channels with
  sizes, and the economics of each channel;
- the counterfactuals: what each removes, what it shows, which are ill-posed and why;
- what each modification adds relative to the parent (the ladder, Shapley values,
  interactions);
- propagation, robustness (which findings hold where), validation;
- code: the analysis pipeline, where a channel or a counterfactual is defined, how to
  rerun everything.

Code objectives: about a fifth of each part, mostly levels 1 and 2 (where something is,
what a file does, which command), with a few at level 3 (which file to change for a
given change). Mark them `"kind": "code"`.

Write 15 to 30 objectives per part. Fewer leaves gaps that a 100 would hide; more makes
the path to 100 too long to be motivating. Keep the order the user should learn in:
model before solution before mechanisms, and within a part, from the basics up.
Prerequisites can cross parts: a channel in the mechanisms needs the equation it runs
through.

## 4. The file

A JSON list. Ids are `<model-name>/<part>-<nn>`, for example `tank-habits/model-07`.
Sources are relative to the project root, with an optional section.

```json
[
  {"id": "tank-habits/model-01", "model": "tank-habits", "part": "model", "level": 1,
   "kind": "economics",
   "statement": "State the parent model and the two modifications, with the switch that removes each",
   "source": "models/tank-habits/model.tex §2", "requires": []},
  {"id": "tank-habits/mechanisms-05", "model": "tank-habits", "part": "mechanisms", "level": 4,
   "kind": "economics",
   "statement": "Trace a monetary tightening to output through its channels, with the size of each on impact",
   "source": "models/tank-habits/mechanisms/technical-report.md §5.1",
   "requires": ["tank-habits/model-04", "tank-habits/mechanisms-02"]},
  {"id": "tank-habits/solution-14", "model": "tank-habits", "part": "solution", "level": 1,
   "kind": "code",
   "statement": "Name the file that defines the equilibrium conditions and the one that solves for the policy function",
   "source": "models/tank-habits/solution/technical-report.md §6", "requires": []}
]
```

`syllabus FILE` adds new objectives and updates changed ones; the record keeps the old
version of a changed objective. Do not reuse an id for a different idea: test answers
attach to ids.

## 5. Checking the syllabus

Before loading it:
- Every objective has its answer in its source. Open the source and confirm it.
- Every key concept of the checklist is covered, and every headline result of the
  mechanisms has an objective at level 3 or 4.
- No two objectives test the same idea.
- Statements are specific enough to write three different questions for each: tests
  need a new question every time.

After loading it, show the user the counts per part and level and a few examples, and
ask whether something is missing or unimportant to them. The syllabus is theirs to
shape; the scoring rules are not.
