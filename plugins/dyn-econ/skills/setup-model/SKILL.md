---
name: setup-model
description: Sets up dynamic macroeconomic models (e.g. RBC, New Keynesian, OLG, heterogeneous-agent) before they are solved or studied, and writes the specification as a LaTeX document. Use when the user asks to specify, write down or formulate a dynamic macro model. Also use when a task needs a fully specified model (e.g. before solving or simulating it) and no specification file for that model exists yet.
---

# Setting up dynamic macro models

Turn a model description into a complete, consistent specification, written as a
LaTeX document at `models/<model-name>/model.tex`. The
solve-model skill takes this file as input.

`<model-name>` is short, lowercase and hyphenated, e.g. `rbc-basic` or `nk-three-equation`.

## Workflow

1. **Check for an existing specification** in `models/<model-name>/model.tex`. If one exists, update it rather than starting over.
2. **Clarify open choices** with the user instead of assuming: timing convention, functional forms, shock processes, market structure. Name any default you pick.
3. **Environment**: agents, timing, information, markets, shocks.
4. **Problems**: objectives and constraints of each agent, as recursive problems where natural.
5. **Equilibrium**: definition, first-order conditions, market clearing, laws of motion.
6. **Variables and parameters**: tables of endogenous, exogenous and state variables, and of parameters with their meaning.
7. **Write the document** from [references/model-template.tex](references/model-template.tex), keeping its section headings unchanged so the solving skill can find each part. Then compile it with `pdflatex` if it is installed, to check it builds.
8. **Summarise for the user**: equation count against unknowns, and any assumptions they should confirm.
