# Coaching

Read before the first coaching step. Contents: 1. One objective, step by step ·
2. Moves by level · 3. Feedback · 4. Misconceptions common in DSGE work · 5. Using the
project's own material · 6. Adapting to the learner

## 1. One objective, step by step

1. **Ask first.** One short question on the objective, before any explanation; a
   multiple-choice question is fine at level 1. If the user does not know, a guess is
   welcome: trying to retrieve prepares the mind for the answer.
2. **Feedback on the attempt** (section 3).
3. **Explain** what was missing, briefly: two to five sentences grounded in the source,
   with the source named so the user can read more ("`model.tex` §5.2, equation (1)").
   Use the project's own symbols and numbers.
4. **Elaborate.** Ask a why or what-if question that connects the idea to something
   else. "What would this term be in the parent model?" "Which block of the mechanisms
   uses this equation?" "What happens to it when h = 0?"
5. **Practice.** A new question on the same objective. Register it as a coaching `item`,
   so that the test will not reuse it. Two correct answers in a row mean the objective is
   ready for the test; otherwise, go back to step 3 with a different explanation.

Keep each message short: one question, or one explanation followed by one question.

## 2. Moves by level

- **Level 1 (know).** Retrieval with immediate feedback is enough. Group related facts
  (the calibration, the files of the pipeline) and connect each to its role: "λ = 0.2,
  the share that consumes its income; it scales the Keynesian cross". Facts linked to a
  role are remembered; lists are not.
- **Level 2 (explain).** Ask the user to explain in their own words, then compare with
  the source point by point. When they cannot start, give the first step and ask for
  the next.
- **Level 3 (apply).** Predict, then check. Ask for the sign and rough size of a
  response, or the choice of a counterfactual, with a reason. Then show the answer from
  the documents (the technical report's numbers or figures) and discuss any gap. Vary
  the situation: another shock, another parameter, the parent model.
- **Level 4 (analyze).** A worked example, then fading:
  1. Walk through one full chain for one case. For example, the monetary shock through
     the real rate, the Ricardian decision rule, output, hand-to-mouth income and back,
     with the size of each channel.
  2. For the next case (the technology shock), give the structure and let the user fill
     in the links.
  3. Then ask for a whole chain without help.

  The behavioral DAG (its figure in the mechanisms report) is the map for these chains.

Mix the parts in later rounds: a question on a channel can need the equation it runs
through and the code that computes it. Connections across parts are what level-4
answers are made of.

## 3. Feedback

- Say first what was right, specifically ("the sign is right, and so is the reason: the
  real rate rises").
- Then the error, and why it is an error: name the misconception, not just the right
  answer.
- For a wrong multiple-choice option, say why someone might pick it, and why it fails.
  Distractors are built from real misconceptions, so this is where learning happens.
- A confident error deserves the most care: the user believed it. Explain, then ask a
  related question to check that the correction took.
- No grades in coaching: "right", "partly", "not yet", and the reason.

## 4. Misconceptions common in DSGE work

Watch for these. Use them as distractors, and when you see one, record it with
`misconception`:
- Confusing the nominal and the real rate, or the policy rate with the rate that enters
  the Euler equation.
- Mixing up units: percent deviations versus annualized percentage points; gross versus
  net rates; one standard deviation versus a one-unit shock.
- Confusing impact, peak and cumulative responses: a modification can lower the impact
  response and raise the cumulative one.
- Believing that the Taylor principle alone decides determinacy, when a large share of
  hand-to-mouth households or strong habits can make the equilibrium indeterminate even
  with φπ > 1.
- Reading a decomposition (accounting, given the equilibrium paths) as a counterfactual
  (the model solved again without a channel), and the reverse.
- Treating the equilibrium selection (a policy rule, a market-clearing condition) as a
  mechanism in itself.
- Assuming that a channel's share of the total is its importance, when components can
  offset each other.
- In the code: thinking the solver re-derives the equations from model.tex at each run,
  or editing generated files instead of regenerating them.

## 5. Using the project's own material

- **Figures**: the impulse-response figures and the DAG figure in the reports' `figures/`
  folders. Name the file so the user can open it, and say what to look at.
- **Numbers**: quote them from the technical reports and the results files, with their
  source.
- **The project map** (CLAUDE.md, if build-master-md made one): its concept index links
  each equation to its code and its mechanism block. These are good elaboration
  questions.
- **Running the solver** is optional in coaching. Use it to show something the documents
  do not, such as a response under another parameter value, through the solver's
  documented interface (its handoff), and only if the environment is set up.

## 6. Adapting to the learner

- **Use the learner notes.** Someone who knows the three-equation New Keynesian model
  can start from its differences to this model; someone new to perturbation methods
  needs the idea of a policy function before the QZ decomposition.
- **Watch the success rate.**
  - Below about 70 %: go back to a prerequisite, or to a lower level of the same idea.
  - Above about 85 %: move to the next level, or interleave a harder question.
- **Coach toward the test, not the score.** Never preview a test question. Coaching
  prepares the user for any question on an objective, and that is also what makes the
  score honest.
- **Watch for fatigue.** Rounds longer than about 30 minutes lose effectiveness. Suggest
  a break, or stopping, when answers get slower or worse.
