# Output layout, code and conventions

Read in step 4, before writing the first file, and again in step 9. Contents: 1. Layout ·
2. Code · 3. Results, figures and tables · 4. manifest.json

## 1. Layout

```
models/<model-name>/
├── model.tex                      from setup-dsge
├── solution/                      from dev-solve-dsge; read and run here, never modified
└── mechanisms/
    ├── manifest.json              status, questions, pointers (section 4)
    ├── technical-report.md        the handoff for AI agents
    ├── dag/                       behavioral.json (and variants), behavioral.txt, .mmd,
    │                              structure.txt, loops.txt
    ├── results/                   the numbers behind the reports: *.json, *.csv
    ├── report/
    │   ├── report.tex             the report for economists
    │   ├── report.pdf
    │   ├── numbers.tex            generated: every number the text cites (\val{key})
    │   ├── tables/                generated: the tables' tabular environments
    │   └── figures/               generated: *.pdf for LaTeX, *.png for Markdown,
    │                              dag-behavioral.tex
    └── code/
        ├── mechanisms_toolkit.py  vendored from <skill-dir>/scripts/, unmodified
        ├── dag.py                 vendored from <skill-dir>/../dev-solve-dsge/scripts/, unmodified
        ├── behavioral_model.py    block functions, build(), steady state, name and unit maps
        ├── analyses/              one module per analysis: consistency.py, structure.py,
        │                          q1_<topic>.py, ..., ladder.py, propagation.py, robustness.py
        ├── make_figures.py        every figure in report/figures/, from results/ only
        ├── make_tables.py         report/tables/ and report/numbers.tex, from results/ only
        ├── run_all.py             the single entry point: analyses, then figures and tables
        └── tests/                 pytest
```

Add a `.gitignore` for build artifacts (`__pycache__`, LaTeX auxiliary files). Keep
`report.pdf`, the generated figures, tables and `numbers.tex`, and `results/`: they are
deliverables.

## 2. Code

- **Environment.** Use the solver's environment, where the solver package is installed
  (`pip install -e models/<model-name>/solution/code`). The analyses need numpy,
  matplotlib and pytest, plus scipy if used. Ask before installing anything new
  system-wide.
- **One source of truth.** Parameters and the steady state come from the solver
  (`m.default_params()`, `m.steady_state(params)`). Each block is coded once, in
  `behavioral_model.py`. Every number in the reports is written by an analysis into
  `results/`:
  - the LaTeX report takes its numbers from `numbers.tex` and its tables from `tables/`,
    which `make_tables.py` writes from `results/`, and its figures from `make_figures.py`;
  - the technical report copies numbers from `results/` and names the file each comes
    from.

  So a rerun after a change in the model or the solver updates every figure, table and
  number in the LaTeX report; only the prose needs rereading.
- **behavioral_model.py** exposes:
  - `build(params=None, switches=())`, which returns a `Model`, with each switch of the
    ancestry ladder (counterfactuals.md, section 5) as a function that returns a modified
    model;
  - `steady_state(model)`, which maps the solver's steady state onto the DAG's names and
    checks the targets;
  - `exogenous_path(shock, T, size)`, which turns a solver shock into the exogenous path
    the DAG takes;
  - `UNITS`, which converts DAG deviations into the solver's output units.
- **Analyses** are modules with a `main()` that writes `results/<name>.json` (and CSV
  files for paths) and raises if a check fails. Add a module for every new question; the
  technical report's code map lists them. `structure.py` runs the vendored dag.py on the
  spec (the command in behavioral-dag.md, section 5), so the DAG's renderings, structure
  and loops are regenerated with everything else.
- **run_all.py** runs every analysis in order, then `make_figures.py` and
  `make_tables.py`. It prints one line per check with its number, and exits non-zero on
  any failure. A later agent reruns everything with
  `python models/<model-name>/mechanisms/code/run_all.py` and gets the same numbers.
- **Tests** (pytest, under a minute): the toolkit's self-test; the consistency of the
  behavioral DAG with the solver (section 7 of behavioral-dag.md); the add-up of the
  headline decompositions; a horizon check of the baseline.
- **Conventions.**
  - Paths are relative to each file (`Path(__file__)`), not the working directory.
  - Seeds are explicit for anything random (Sobol or Monte Carlo draws).
  - The vendored files stay unmodified. If one needs a change, make it, say so in the
    technical report, and tell the user, so the skill's copy can be updated.

## 3. Results, figures and tables

**Results.** Write JSON with the definitions next to the numbers, so a reader needs
nothing else:

```json
{
  "question": "Q1", "impulse": "eps_m, one standard deviation (25 bp annualized)",
  "outcome": "C", "units": "% deviation from steady state", "T": 300,
  "decomposition": "by origin (decompose)",
  "summary": {
    "impact":     {"total": -0.31, "direct": -0.50, "via": {"Y": 0.15, "pi": 0.04}},
    "cumulative": {"horizon": 20, "total": -1.9, "direct": -2.6, "via": {"Y": 0.6, "pi": 0.1}}
  },
  "checks": {"sum_error": 2e-16, "horizon_check": "well posed"},
  "paths": "q1_C_by_origin.csv"
}
```

**Figures.**
- **Decomposition**: stacked bars per period, positive and negative parts stacked
  separately. Draw the total as a black line, and a zero line.
- **Channel names and colors**: name channels in economic terms in legends ("income",
  "real rate", "expected inflation"), not code names. Give each channel the same color in
  every figure; use a colorblind-safe palette (Okabe–Ito).
- **Ladder and Shapley values**: horizontal bars, one per modification, with the total
  and the parent's value marked.
- **Rounds**: one line per round, or bars of each round's size on impact.
- **Axes**: the y axis carries units. The x axis shows quarters (or the model's period)
  over the window the question cares about, typically 20 to 40 periods, even though the
  solve uses T = 300.
- **Formats**: save PDF for LaTeX and PNG for Markdown. The DAG figure comes from
  `dag.py --tikz` (LaTeX) and `--plot` (PDF or PNG).

**Numbers and tables** for the LaTeX report (`make_tables.py`):
- `report/numbers.tex` has one line per number the text cites, such as
  `\setval{q1.C.impact.total}{\ensuremath{-0.31}}`. The report cites it as
  `\val{q1.C.impact.total}`; a key that is missing prints ?? and a warning when
  compiling. Keys are `<question>.<variable>.<summary>.<component>`, plus `param.<name>`
  and `check.<name>`. Format each value as the sentence uses it: rounded, with its sign
  in math mode. Write the math mode as `\ensuremath{...}`, never `$...$`: the report also
  cites values inside equations, where a `$` ends math mode and stops the compile. Add
  a key with the suffix `.abs` or `.share` for an absolute value or a share of the total
  when the sentence needs one (`q1.C.impact.total.abs`, `q1.C.impact.direct.share`).
- `report/tables/<name>.tex` holds a complete `tabular` with booktabs rules, and nothing
  after it. The report wraps it in a `table` with its own caption, and may scale a wide
  one with `\resizebox`, which fails on anything after the tabular such as `\par`. Put a
  table's note in its caption (from a `note.<name>` key when it is generated).
  - Set every number in a cell in math mode (`\ensuremath{-0.31}`): outside it, the
    minus sign prints as a hyphen.
  - Give a column of text `>{\raggedright\arraybackslash}p{<width>}` (package `array`).
    Justified text in a narrow column leaves wide gaps between words.
  - Before scaling a table that is too wide, shorten its row labels or set it in
    `\small`; scaling also shrinks the text.
- Text that comes from results/ (labels, finding statements) is plain text: escape
  `\ & % # _ ^ ~ $` before writing it into numbers.tex or a table, and set symbols in
  math mode after escaping, not before. Better, keep a LaTeX version of each statement
  in `make_tables.py` next to its key. `mechanisms_status.py` checks the result
  statically (SKILL.md, step 9).
- Round consistently: two or three significant digits in the text, more in the tables.
  Format by significant digits, not fixed decimals, so that a small nonzero component
  (−0.0042) never prints as 0.00. Numerical noise is the exception: a component that is
  zero in theory and below the solver's accuracy prints as a plain zero at the usual
  precision (0.000), not as 0.000000 or −0.000.
  Rounded components need not add up to the rounded total; never adjust one to force
  it, and say in the table's note that components are rounded.

## 4. manifest.json

Keep it current after every step: later runs of this skill read it first.

```json
{
  "model": "nk-tank",
  "model_tex_sha256": "sha256 of model.tex at the time of the analysis",
  "solution_manifest_sha256": "sha256 of solution/manifest.json at the time of the analysis",
  "status": "complete",
  "updated": "2026-12-14",
  "order": "first",
  "questions": [
    {"id": "Q1", "impulse": "monetary policy shock eps_m (1 s.d.)", "outcomes": ["C", "Y", "pi"],
     "horizon": "impact, peak, 20-quarter cumulative", "status": "answered",
     "where": "results/q1_monetary.json; technical report section 5.1"},
    {"id": "Q2", "impulse": "what hand-to-mouth households add, relative to RANK",
     "outcomes": ["C", "Y"], "horizon": "impact, cumulative", "status": "answered",
     "where": "results/ladder.json; technical report section 7"}
  ],
  "parent": {"name": "RANK, Galí (2015, ch. 3)",
             "switches": {"hand_to_mouth": "lambda = 0", "sticky_wages": "wage = mrs block"},
             "calibration_policy": "held fixed"},
  "behavioral_dag": {"spec": "dag/behavioral.json", "unknowns": ["Y", "pi", "w"],
                     "consistency_max_rel_diff": 3e-9, "T": 300},
  "package": {"path": "code", "run_all": "python models/nk-tank/mechanisms/code/run_all.py",
              "tests": "pytest models/nk-tank/mechanisms/code/tests"},
  "documents": {"technical_report": "technical-report.md", "report": "report/report.pdf"},
  "findings": ["One sentence per main finding, with its number"],
  "steps_done": ["read", "status", "questions", "dag", "analytics", "decompositions",
                 "counterfactuals", "validation", "reports"],
  "open_issues": []
}
```

- `status` is `in-progress` until step 10, then `complete`. `questions[].status` is
  `open`, `answered` or `dropped` (with the reason in the technical report).
- `order` is `first`, or `nonlinear` when counterfactuals.md section 8 was used.
- `python3 <skill-dir>/scripts/mechanisms_status.py models/<model-name> --hash` prints
  both hashes.
- `steps_done` lets an interrupted run resume; `open_issues` lists what the next run or
  the user must know.
