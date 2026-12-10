---
name: setup-model
description: Sets up, or builds dynamic macroeconomic models (e.g. RBC, New Keynesian, OLG, heterogeneous-agent) before they are solved or studied, and writes the specification as a LaTeX document. Use when the user asks to specify, write down or formulate a dynamic macro model. Also use when a task needs a fully specified model (e.g. before solving or simulating it) and no specification file for that model exists yet.
---

# Setting up dynamic macro models

Set up a model through an interview with the user. Keep asking until the model's
ancestry is settled (it may have none) and the precise modifications from its parent
are settled (or, with no parent, the full setup). Only then write the model down, as a
LaTeX document at `models/<model-name>/model.tex`. The solve-model skill takes this
file as input.

The ancestry tree in [references/model-ancestry.md](references/model-ancestry.md) is
read-only: this skill never adds to it or changes it.

`<model-name>` is short, lowercase and hyphenated, e.g. `rbc-basic` or `nk-three-equation`.

## Workflow

1. **Check for an existing specification** in `models/<model-name>/model.tex`. If one exists, update it rather than starting over.
2. **Locate the closest relative** of the model in the ancestry tree. The closest relative is the model that needs the fewest modifications to become the user's model. It may be a parent, a sibling, a descendant or a model on another branch, not only the parent. For example, a New Keynesian model with sticky wages is closer to an existing sticky-wage NK variant than to the basic NK model it descends from (RBC → New Keynesian → ...). Record both the closest relative and the model's parent: the next steps use both. If no model in the tree is a plausible parent or relative, record that instead.
3. **Confirm the ancestry with the user**, with one of two questions:
   - **Relatives found**: ask whether they agree that they are building a variant of `<parent>` that is closely related to `<closest relative>`.
   - **No relatives found**: ask whether they agree that the model has no parent or close relative in the ancestry tree.

   If they disagree, revise the answer to step 2 and ask again. Go on once the ancestry is settled; if there is none, continue to step 4 without relatives.
4. **Interview the user about the model** until no open questions remain. Ask a few questions at a time, and propose a default for each so the user can just accept it.
   - **With a parent**: settle the precise modifications from the parent: what is added, removed or changed in agents, preferences, technology, constraints, frictions, shocks, markets, policy and timing. Use the closest relative's modifications as suggestions.
   - **Without a parent**: settle the full setup: time and horizon, agents, information and timing, preferences, technology, constraints, markets, shocks, policy and the equilibrium concept.

   Keep a running list of what is settled and what is still open. When nothing is open, show the user the complete list and ask them to confirm it.
5. **Write the model down** from [references/model-template.tex](references/model-template.tex), only once step 4 leaves no open questions. Describe the model in the usual style of a macroeconomics paper: environment, each agent's problem, equilibrium definition and conditions, and tables of variables and parameters. Make every assumption and every piece of notation clear. State the ancestry: the parent and its modifications, and the closest relative, or that the model has none.
