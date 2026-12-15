# Examples

Worked examples of the dsge plugin. This folder is laid out like the projects the skills
work in: each model lives in `models/<model-name>/`. Run the commands below from this
folder.

## TANK-H: a two-agent New Keynesian model with external habits

`models/tank-habits/` went through the whole pipeline:

| Stage | Skill | Output |
|---|---|---|
| Specification | setup-dsge | `model.tex` |
| Solution | dev-solve-dsge | `solution/`: the solver package (`solution/code`), the technical report, the handoff for solve-dsge and the report (`report/report.pdf`) |
| Mechanisms | mechanisms-dsge | `mechanisms/`: the behavioral DAG, the analysis code and results, the technical report and the report (`report/report.pdf`) |
| Project map | build-master-md | `CLAUDE.md` in this folder: the map of the project that an agent reads in every session (about 2,000 tokens) |

Start with the report on the mechanisms, `models/tank-habits/mechanisms/report/report.pdf`,
or for the numbers at a glance with section 0 of
`models/tank-habits/mechanisms/technical-report.md`. Both answer the three questions of
the analysis:
- how a monetary tightening reaches output;
- how a technology shock reaches output;
- what hand-to-mouth households and habits add to the representative-agent parent.

The example comes from an end-to-end test of the skills on 2026-12-14, which took each
skill's default at every checkpoint; the decision logs of the technical reports list
them. The agent that wrote the skills also ran them. So the example shows what the
skills produce, not how an agent new to them follows their instructions.

### Reproduce

```bash
python -m venv .venv && source .venv/bin/activate     # Python >= 3.10
pip install -e models/tank-habits/solution/code        # the solver, with pinned dependencies
python -m tank_habits check                            # must print PASS
python models/tank-habits/mechanisms/code/run_all.py   # every number, table and figure, about 3 minutes
pytest models/tank-habits/mechanisms/code/tests
```

The two PDF reports were compiled with Tectonic 0.17.0. `run_all.py` regenerates the
numbers, tables and figures of the mechanisms report but not the PDF: rebuild it with
`tectonic report.tex` (or `latexmk -pdf report.tex`) in
`models/tank-habits/mechanisms/report/`, and the same in
`models/tank-habits/solution/report/` for the solution report.
