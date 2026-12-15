# Testing and grading

Read before the first test. Contents: 1. Formats · 2. Writing questions · 3. Running a
test · 4. Grading · 5. Reporting

## 1. Formats

Three formats balance speed against evidence:

| Format | The user gives | Evidence | Use for |
|---|---|---|---|
| `mc` | a letter | weak: recognition, and a 1-in-4 chance to guess | level 1: facts, values, notation, where things are |
| `two-tier` | a letter and one sentence why | good: the reason shows whether the letter was understood | levels 2 and 3: interpretations and predictions |
| `explain` | a short open answer (three to six sentences) | strong | level 4, and levels 2 and 3 when a choice would give the answer away |

The script refuses a test question in a format that is too weak for its objective's
level. A correct letter marked "guess" counts as partial.

## 2. Writing questions

For every format:
- **One objective per question**, or a few closely linked ones in an open question with
  a rubric point for each.
- **Ground the key.** Open the source the objective cites and take the key from it:
  numbers as the documents give them, explanations as they argue them. If the source
  does not settle the answer, write another question.
- **A new situation for a retest.** Change the shock, the parameter, the outcome or the
  model (the parent), not just the wording. The script refuses near-copies of any
  earlier question.
- **Self-contained.** Give the question everything it needs (which shock, its size, the
  horizon), and nothing that gives the answer away.

**Multiple choice** (`mc`, and the first tier of `two-tier`):
- Four options, one clearly best.
- Distractors are real misconceptions or near misses: the parent's value, a sign error,
  the impact number given as the cumulative one, the nominal rate given as the real one.
  A distractor nobody would pick is wasted.
- The options are alike in length and form. No "all of the above" or "none of the
  above", no negations in the stem, no hints in the wording.
- Give the correct option's exact text as `answer`. The script shuffles the options.

**Two-tier**: the stem asks for a choice whose reason matters. "After a monetary
tightening, hand-to-mouth consumption falls by more than Ricardian consumption on
impact. Which explains it best? … Then say why in one sentence." The rubric names the
causal step a correct reason must contain ("their income falls with hours and the wage,
and they cannot borrow"). A reason is:
- `ok` if it has that step;
- `weak` if it gestures at it without the step;
- `wrong` if it is wrong or missing.

**Open** (`explain`):
- Scope the question so that three to six sentences answer it.
- Rubric: two to four points that a full answer must contain in substance, each tied to
  the source. Add what earns partial credit, and the errors to watch for.
- Example rubric for "Why does output rise after a positive technology shock, although
  at a fixed real rate it would fall?":
  1. lower marginal cost lowers inflation;
  2. the Taylor rule cuts the nominal rate by more than inflation falls, so the real
     rate falls;
  3. the lower real rate raises Ricardian consumption, and through the hand-to-mouth
     income channel, output;
  4. at a fixed real rate, fewer hours cut hand-to-mouth income and output falls
     (−0.700 %).

  Full: all four. Partial: the policy response (points 1 and 2) without the demand side,
  or the reverse.

The question file for `item`:

```json
{"mode": "test", "format": "two-tier", "objectives": ["tank-habits/mechanisms-03"],
 "question": "…", "options": ["…", "…", "…", "…"], "answer": "<exact text of the correct option>",
 "rubric": "A correct reason says …", "source": "models/tank-habits/mechanisms/technical-report.md §5.1"}
```

## 3. Running a test

- **Announce it.** "Test: 8 questions, from memory, no files, and please do not expand
  my tool calls until we are done. Give a confidence with each answer: sure, fairly
  sure, or guess."
- **Register each question before showing it** (`item`), and show what `item` printed.
- **Ask one question at a time**, or up to four multiple-choice questions at once.
- **No feedback, hints or reactions** until the last answer is in. Feedback after one
  question changes the answers to the next.
- **A request for help** turns the question into a skip: grade it `--skipped`, and coach
  it after the test.
- **Unclear answers.** If an answer is ambiguous, you may ask the user to restate it
  without new content ("which letter did you mean?"). Never ask "are you sure?", which is
  a hint.

## 4. Grading

- **Multiple choice:** `grade ID --choice X --confidence C`. The script compares the
  letter with the key.
- **Two-tier:** add `--reason ok|weak|wrong`, judged against the rubric alone.
- **Open:** `--result OBJ=full|partial|none` for each objective of the question.
  - `full`: every rubric point is there in substance (other words and notation are fine).
  - `partial`: the core idea is right, but a point is missing or wrong.
  - `none`: the core idea is missing or wrong.

  Extra correct material earns nothing; an extra wrong claim on the objective makes a
  full answer partial.
- **Save the record.** Store a short version of the answer (`--answer`) and your feedback
  (`--feedback`), so that a dispute can be settled later.
- **If the key was wrong** (the source says otherwise), use `rekey` with the reason, and
  tell the user. Never change a key to fit an answer.
- **When unsure between two grades**, give the lower one and say why. The next test can
  confirm the higher one.

## 5. Reporting

After `score --save`:

```
Scores, tank-habits (lasting mastery, 0-100)
  model        38 → 46   mastered 4, once 6, gaps 3, untested 9
  solution     12 → 21   ...
  mechanisms    5 → 11   ...
  overall      18 → 26
This round: 7 of 9 fully right. Confirmed (now mastered): model-03, model-05.
Missed: mechanisms-04 (sure: the impact and cumulative responses were confused).
Next round: mechanisms-04 first, then solution-06 and -07; model-02 is due to confirm.
```

Then the item-by-item feedback (the key, why, what was missing), and the question:
another round, or stop?
