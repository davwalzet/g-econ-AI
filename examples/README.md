# Examples

Worked examples of the dsge plugin. This folder is laid out like the projects the skills
work in: each model lives in `models/<model-name>/`. Run the commands below from this
folder.

## TANK-H: a two-agent New Keynesian model with external habits

`models/tank-habits/` went through the whole pipeline:

| Stage | Skill | Output |
|---|---|---|
| Specification | setup-dsge | `model.tex` |
| Solution | dev-solve-dsge | `solution/`: the solver package (`solution/code`), the technical report, the handoff for solve-dsge and the LaTeX report |
| Mechanisms | mechanisms-dsge | `mechanisms/`: the behavioral DAG, the analysis code and results, the technical report and the LaTeX report |

Start with `models/tank-habits/mechanisms/technical-report.md`. Its section 0 answers the
three questions of the analysis, with their numbers:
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

The PDF reports are not included: no TeX installation was available when the example was
made. Compile them with `latexmk -pdf report.tex` in `models/tank-habits/solution/report/`
and in `models/tank-habits/mechanisms/report/`.
