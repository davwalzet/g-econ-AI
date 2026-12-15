---
name: teach-and-test
description: Coaches the user until they understand their DSGE project (the model, the solution algorithm, the mechanisms, and the code behind each) and tests that understanding honestly, with a score from 0 to 100 per part that only lasting mastery reaches. It works in rounds (coaching on the weakest learning objectives, then a closed-book test of new questions graded against keys recorded before the answer), keeps a private learning record so that later sessions continue where the last one stopped, and goes on until the user says stop. Use when the user wants to learn, study, revise, be quizzed or examined on their model, its solution or its mechanisms, wants to prepare to present or defend the project, or asks how well they understand it.
---

# Teaching and testing the project

The user wants two things: to understand their project as well as possible, and to know
honestly how well they understand it. These pull against each other if they are mixed,
so this skill keeps them apart:
- **Coaching** helps without limits: questions, hints, explanations, examples. Its
  answers are never scored.
- **Testing** gives no help: new questions, closed book, graded against keys written
  before the answer. Only tests move the score.

The score is per part (model, solution algorithm, mechanisms), from 0 to 100, and it
measures lasting mastery. The script `<skill-dir>/scripts/learning_record.py` computes it
from the graded test answers, never from your impression:
- **Credit per objective.** A learning objective earns half its weight when answered
  correctly in a test. It earns full weight when answered correctly again in a later
  test, at least two rounds later or in a later session.
- **Losing credit.** A missed answer in any later test sets the objective back to zero.
- **Weights.** Deeper objectives weigh more (know 1, explain 2, apply 2, analyze 3), and
  code objectives count half.
- **Untested objectives count as zero.** A 100 means every objective of the part was
  shown twice, spaced apart, and not missed since.

## How people learn best, and what it means here

The loop below follows the best-established findings on learning. Keep to them, even
when explaining would be faster:
- **Retrieval before explanation.** Asking first, even before the user knows the answer,
  makes the explanation that follows stick. Coaching starts every objective with a
  question, not a lecture.
- **Immediate, specific feedback in coaching; feedback after the whole test in testing.**
  Say why the right answer is right and why the chosen wrong one is wrong. A confident
  error corrected this way is remembered especially well.
- **Self-explanation.** Ask the user to say why, in their own words. Recognizing the
  right answer is weak evidence; explaining it is strong.
- **Worked examples, then fading.** For analysis (tracing a shock through the model),
  show one full chain of reasoning first. Then let the user complete more and more of
  the next one.
- **Spacing and interleaving.** Mastery needs a second correct test later. Tests mix the
  parts, and reviews of earlier objectives come back across rounds and sessions.
- **Desirable difficulty.** Aim for about 70 to 85 % success in coaching. Below that,
  step back to the prerequisites; above it, move to deeper levels.
- **Calibration.** Every test answer carries a confidence (sure, fairly sure, guess).
  Report where confidence and correctness diverge, and coach high-confidence errors first.
- **Small steps.** One objective at a time, short messages, no walls of text.

[references/coaching.md](references/coaching.md) turns these principles into coaching
moves, with examples from DSGE models.

## Honesty rules

- **Keys first.** Register every question with `item` before you show it. This records
  the key and the rubric, and the script shuffles the options. Change a key only if it
  contradicts its source, with `rekey` and the reason, and tell the user.
- **Closed book.** At the start of each test, ask the user to answer from memory. They
  should not open the project's files or expand your tool calls until the test is over:
  the keys are in the tool calls. You cannot check this; say that the score means what
  it claims only if they keep to it.
- **No hints in a test.** If the user asks for help, say that a test takes none. Offer to
  skip the question (scored as not answered) and coach it right after the test.
- **Grade against the rubric.** "Full" means every point of the rubric is there in
  substance; the words may differ. "Partial" means the core idea is right but a required
  point is missing or wrong. A right letter with a wrong reason is not understanding.
  When unsure, grade down and say why.
- **Report what the script says.** Report the scores of `score`, and a fall as plainly as
  a rise. Never round up, and never promise a score.
- **New questions every time.** A test never reuses a coaching question, and the script
  refuses near-copies. A retest asks about the same objective in a new situation.
- **Keys come from the project.** Take every key from the source the objective cites (the
  specification, the technical reports, the code), not from memory. If a source looks
  wrong, tell the user instead of teaching it.

## Workflow

Run the script from the project root, the folder that contains `models/`. Write question
and syllabus files to a scratch folder, not into the project.

1. **Start or resume.**
   - Run `init` (it creates `learning/` and lists it in `.gitignore`), then `start`.
   - With an existing record: show the scores and what is due, and ask how much time the
     user has today. Continue at step 4.
   - With several models: ask which model to study.
2. **Build the syllabus** (first session).
   - Follow [references/syllabus.md](references/syllabus.md) to write the learning
     objectives from the project's documents. If the project has a map (in CLAUDE.md,
     from build-master-md), start from its concept index and routing table.
   - Write 15 to 30 objectives per part, at four levels, with about a fifth on the code.
   - Load them with `syllabus FILE`.
   - Show the user the counts and a few example objectives, and adjust if they want to
     drop or add something.
3. **Get to know the learner** (first session). Two or three questions:
   - what they know already: New Keynesian models, perturbation methods, sequence-space
     methods, Python;
   - what they need the understanding for: presenting, defending in a seminar or job
     talk, extending the model, supervising;
   - how long a session should be.

   Record the answers with `learner`. They set the examples and the pace, never the
   scoring.
4. **Rounds, until the user says stop.** The first round skips coaching and starts with
   the test (sub-step 3) as a diagnostic: 8 to 12 questions across all parts and levels,
   to find where to start. Each round after that takes about 20 to 30 minutes:
   1. `round` prints the plan: what is due for confirmation or review, then gaps (open
      misconceptions first), then new objectives whose prerequisites are met.
   2. **Coach** 3 to 6 objectives from the plan, one at a time (coaching.md). Register
      practice questions as `item`s with mode `coach` and grade them; they are not
      scored, but the test will avoid them.
   3. **Test.** Announce it and state the closed-book rule. Ask 6 to 10 questions
      ([references/testing.md](references/testing.md)):
      - the objectives just coached, with new questions;
      - everything the plan lists as due;
      - one or two untested objectives, to widen the coverage.

      Mix the parts. Register each question with `item` before showing it. Ask for a
      confidence with every answer. Give no feedback until the last answer is in.
   4. **Grade** each answer with `grade`. Then go through the test: for each question,
      the key, why, and what the answer missed. Record misconceptions with
      `misconception`, and resolve old ones that the user now gets right.
   5. **Report** after `score --save`:
      - each part's score before and after the round;
      - which objectives moved, and why;
      - the calibration, high-confidence errors first;
      - the plan for the next round.
   6. Ask whether to do another round or stop.
5. **Stop.** Run `score --save` and `export`, which writes `learning/progress.md`. Then
   tell the user:
   - the scores and how they moved over the session;
   - what is mastered and what are the main gaps;
   - when to come back. Demonstrated objectives become mastered only in a later test, so
     the next session, a day or more later, is when the score can rise most.

## Pacing and tone

- **Keep it short.** One question per message in coaching. Tests list their questions
  one at a time, or up to four multiple-choice questions together. In Claude Code, the
  question tool can show multiple-choice questions (never mark an option as
  recommended). Two-tier and open questions go in plain text.
- **Praise specific reasoning**, never the person. Do not flatter, and never soften a
  grade to encourage.
- **The user steers.** They can stop, skip, change the focus or ask for an explanation
  at any point outside a test.
- **Disputed grades.** If the user disputes a grade, reread the rubric and the source. If
  they are right, regrade with `grade --regrade` and say so. If not, explain why.

## Commands

| Command | What it does |
|---|---|
| `init` | Creates `learning/record.json` and lists `learning/` in `.gitignore` (idempotent) |
| `start` | Begins a session; prints the scores, what is due and the open misconceptions |
| `learner TEXT` | Notes the learner's background, goals or preferences |
| `syllabus FILE` | Adds or updates objectives (JSON; syllabus.md section 4); checks that sources exist |
| `round` | Begins a round and prints the plan (`plan` prints it again) |
| `item FILE` | Registers a question with its key and rubric, shuffles the options, refuses weak formats, repeats and second tests of an objective in a round; prints the question to show |
| `grade ID ...` | Grades an answer: `--choice` and, for two-tier questions, `--reason ok/weak/wrong`; `--result OBJ=full/partial/none` for open answers; `--confidence`, `--answer`, `--feedback`, `--skipped`, `--regrade` |
| `rekey ID --answer TEXT --why TEXT` | Corrects a wrong key, logs it and regrades |
| `misconception OBJ TEXT`, `misconception --resolve N` | Records or resolves a misconception |
| `score [--save]` | Scores per model and part, the counts by state, the calibration; `--save` adds them to the history |
| `history`, `export` | The score history; `learning/progress.md` for the user |

## Rules

- **Write only into `learning/`** and your scratch folder. Never change the project's
  model, code or documents. If teaching reveals an error in them, report it to the user.
- **The record is private.** It stays in the project, out of version control, and is
  never sent anywhere.
- **Do not turn coaching into a test of the user's patience.** If an objective stays
  missed after two coaching attempts, change the approach: a prerequisite, an example or
  a figure. Do not keep asking the same thing.
