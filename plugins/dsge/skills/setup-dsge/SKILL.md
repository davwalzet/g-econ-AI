---
name: setup-dsge
description: Sets up dynamic stochastic general equilibrium (DSGE) models (e.g. RBC, New Keynesian, medium-scale models such as Smets-Wouters, small open economy, financial frictions) and writes the specification as a LaTeX document, the first step before a model is solved, studied or estimated. Use when the user asks to specify, write down or formulate a DSGE model, including one taken from a paper or other reference they provide. Also use when a task needs a fully specified DSGE model (e.g. before solving, simulating or estimating it) and no specification file for that model exists yet.
---

# Setting up DSGE models

This plugin takes a DSGE model through four stages: setting it up, solving it,
studying it and estimating it. This skill covers the first stage. Every later stage
works from the specification it writes, so the specification must state every
assumption and every piece of notation.

Set up a model through an interview with the user. Keep asking until the model's
ancestry is settled (it may have none) and the precise modifications from its parent
are settled (or, with no parent, the full setup). Only then write the model down, as a
LaTeX document at `models/<model-name>/model.tex`. The dev-solve-dsge skill takes this
file as input.

`<model-name>` is short, lowercase and hyphenated, e.g. `rbc-basic` or `nk-three-equation`.

## References from the user

The user may give a reference of their own and refer to it, e.g. "the model from that paper".
It can be uploaded or attached, named by a path, link or citation, or added to the
`added-resources/` folder in the project root.

- **Find it**: if it is not clear which file or paper is meant, look in `added-resources/`
  and ask the user if there is more than one candidate.
- **Read it** before proposing anything. Work from its text, not from memory of the paper.
  If you cannot find or open it, tell the user and ask for it.
- **Pin down the model**: if the reference contains several models or variants, ask which one
  is meant, and whether the user wants it as it is or with changes.
- **Use it in the workflow**: the referenced model is what the user's model starts from.
  Cite it as the closest relative (step 3), and still identify its parent. In the interview,
  do not ask again about what the reference already settles; ask only about the user's
  changes and about anything the reference leaves open or ambiguous. Keep its notation
  unless the user wants otherwise.

## Workflow

1. **Check for an existing specification** in `models/<model-name>/model.tex`. If one exists, update it rather than starting over. If not clear, but there is a potential candidate, ask the user whether they have the model `models/<model-name>/model.tex` in mind.
2. **Capture the idea**: ask what the model is for and its key features, just enough to search the literature for relatives. If the user gave a reference, take these from it and ask only what it does not tell you.
3. **Propose the ancestry**: find the parent and the closest relative of the model in the literature, from your own knowledge and with a web search where it helps (recent, niche or uncertain cases).
   - The parent is the established model the user's model extends.
   - The closest relative is the published model that needs the fewest modifications to become the user's model. It may be the parent itself, a sibling, a descendant or a model from another line of work. For example, for a New Keynesian model with sticky wages the parent is the basic NK model, e.g. Galí (2015, ch. 3), but the closest relative is an NK model that already has sticky wages, e.g. Erceg, Henderson and Levin (2000).
   - Name each by a citable source (authors, year, and chapter or section where useful) so the user can check it.

   Put the result to the user as a starting point: "this looks like a variant of `<parent>`, closely related to `<closest relative>`", or that no published model seems to be a plausible parent or relative. The user may correct it. This is a working hypothesis, not yet the final confirmation.
4. **Interview the user about the model** until no open questions remain. Ask a few questions at a time, and propose a default for each so the user can just accept it.
   - **With a parent**: settle the precise modifications from the parent: what is added, removed or changed in agents, preferences, technology, constraints, frictions, shocks, markets, policy and timing. Use the closest relative's features as suggestions.
   - **Without a parent**: settle the full setup: time and horizon, agents, information and timing, preferences, technology, constraints, markets, shocks, policy and the equilibrium concept.

   Keep a running list of what is settled and what is still open. If the settled features point to a better parent or closest relative, propose the change.
5. **Confirm everything at once**: show the user the parent and the closest relative with their sources (or that there are none), and the complete list of modifications (or the full setup). Ask them to confirm it all. If they change anything, return to step 4.
6. **Write the model down** from [references/model-template.tex](references/model-template.tex), only once step 5 is confirmed. Describe the model in the usual style of a macroeconomics paper: environment, each agent's problem, equilibrium definition and conditions, and tables of variables and parameters. Make every assumption and every piece of notation clear. State the ancestry: the parent and the modifications from it, and the closest relative, each with its source, or that the model has none.
7. **Update the project map**: if the project's CLAUDE.md has a project map (between `<!-- project-map:start -->` and `<!-- project-map:end -->`), refresh it with the build-master-md skill so that it covers the new or changed model. If there is none, offer to build one.
