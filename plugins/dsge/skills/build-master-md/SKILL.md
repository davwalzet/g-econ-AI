---
name: build-master-md
description: Builds and maintains the project map, a compact, graph-organized section of the project's CLAUDE.md that an agent reads at the start of every session. It tells the agent what the project contains (each model's specification, solver and mechanism analysis, plus papers, data and other resources), the state of each part, how the parts connect, and which file and section answers which kind of question, so that questions about the model, the solution procedure or the mechanisms are answered accurately with few reads. Use when the user asks for a master md, project map, project overview, knowledge graph, index or CLAUDE.md for a research project, wants an agent or a collaborator oriented in the project, or asks to refresh the map; and after setup-dsge, dev-solve-dsge or mechanisms-dsge changed a project that has a map. For a plain software repository without models or research documents, /init fits better.
---

# Building the project map

The project map is the part of the project's `CLAUDE.md` between the markers
`<!-- project-map:start -->` and `<!-- project-map:end -->`. Claude Code puts CLAUDE.md
into every session, so the map is the one document an agent always has. It has two jobs:
let an agent answer any question about the project accurately while reading as little as
possible, and give the user an overview of the whole project.

Two facts shape everything below:
- **Every line costs tokens in every session.** A line earns its place if it answers a
  frequent question by itself, or sends the agent straight to the section that answers
  it. Everything else stays in the files the map cites.
- **The map is derived; the files are the truth.** The specification, technical
  reports, handoffs and manifests that the other dsge skills write hold the details and
  the status. The map summarizes and points. When the two disagree, the file wins and the
  map is out of date, so every fact in the map carries its source.

## The map as a graph

A project here has meta-logic (model → solution → mechanisms, plus resources) and
detailed logic inside each part (the blocks of the model, the files of an algorithm, the
channels of a mechanism). The map is a graph over both:
- **Project level**: one node per model and per resource (paper, dataset, notes), with
  their edges: a paper is a model's parent or source, a dataset is used by an estimation.
- **Model level**: the stages with their status, and the edges between them: the solution
  implements model.tex, the mechanism analysis rebuilds the model as a behavioral DAG and
  is checked against the solver, each stage records the hashes of what it was built from.
- **Inside a stage**: the concepts (agents' decisions, equations, methods, questions) and
  the files that hold them, with pipelines written as chains: `a.py` → `b.py` → `c.py`.
- **Across stages**: the concept index, one row per economic concept with where it lives
  in each stage (Taylor rule: model.tex (9), the solver's `equations.py`, the block
  `policy` and the channel `policy_inflation`). This is what lets an agent follow a
  question through the whole project without searching.

Plain markdown carries the graph: headings are nodes, nested bullets and `→` are edges,
tables hold the concept index and the routing. No diagram syntax: it costs tokens and
gives an agent nothing that the lines don't.

## What goes in, and what stays out

In the map: what is asked often, changes rarely, or is expensive to find.
- Each model's identity in one line: class, frequency, parent, modifications.
- The names: code name = symbol = meaning for the variables, shocks and parameters that
  questions use most, with units. Users ask in economic words, the code uses identifiers.
- The headline answer to each mechanism question, with its main numbers and section.
- Stage status, default methods, accuracy, validity limits, open issues, and decisions
  taken by default that the user may want to revisit.
- Routing: for each kind of question, the file and section that answers it.
- The commands that check and regenerate, and the rules an agent could easily break:
  which files are generated, what is the source of truth, which skill changes what.

Out of the map: directory trees, dependency lists, complete file lists (the technical
reports' code maps have them), derivations, tables of results, anything that changes with
every run. Cite them instead. Claude Code's own guidance cuts exactly this kind of
derivable content from CLAUDE.md; what the map adds is meaning and routing.

## Workflow

The script is `<skill-dir>/scripts/master_md.py` (standard-library Python). Run it from
the project root, the folder that contains `models/`.

1. **Check what exists**: `python3 <skill-dir>/scripts/master_md.py check`.
   - No map: build one (steps 2 to 7).
   - A map: update it (see Updating).
2. **Scan**: `master_md.py scan`. For each model it lists:
   - model.tex's sections;
   - each stage's manifest: status, methods, questions, findings, open issues, freshness;
   - the headings of each document, in the form the map cites them;
   - code files with their first docstring line, and the blocks of each DAG.
   Then it lists every other resource, and any CLAUDE.md content that must be kept. Plan
   the nodes and edges from it.
3. **Read the sources**, selectively: for each node, the passages that hold its summary.
   [references/map-guide.md](references/map-guide.md) section 2 lists them. Do not read
   whole papers or datasets. For a paper: its title, authors, year and abstract. Note what
   the user's own CLAUDE.md content says: the map does not repeat it, and if the two
   disagree, ask the user which is right.
4. **Draft** from [references/map-template.md](references/map-template.md), following the
   conventions in map-guide.md, section 1. Write the draft to a scratch file.
5. **Install**: `master_md.py write DRAFT`. This puts the draft between the markers:
   - an existing CLAUDE.md keeps its other content, and the map is appended to it;
   - a missing CLAUDE.md is created.
   It then records the hash of every cited source in an HTML comment. Claude Code strips
   block-level HTML comments before the file reaches the model, so the markers and hashes
   cost no context.
6. **Verify**. Each check catches something different:
   - `master_md.py check --refs` finds broken paths and section numbers, uncovered models
     and resources, leftover placeholders and size problems. Fix every one, then read the
     listed section titles to confirm that each reference points where you meant.
   - **Facts.** Compare every number and claim with its source.
   - **Answerability.** Write ten questions a user could ask, spread over the nodes:
     - a parameter's value;
     - where an equation is coded;
     - how to compute an impulse response;
     - why a result holds;
     - what a modification adds;
     - the status of a stage;
     - an open issue;
     - what a resource is.

     Answer each from the map plus at most one read of a section it cites. A question
     that needs a search, or a second read, shows a missing route or a vague line. Fix the
     map and run `write` again.
7. **Report** to the user:
   - where the map is, and its size in lines and tokens (from `check`);
   - the graph at a glance;
   - what you left out, and why;
   - anything stale or missing in the project itself, and which skill handles it.

## Size, and projects with several models

Target: up to 180 lines and about 3,000 tokens. `check` warns above that and fails above
250 lines. Claude Code recommends keeping CLAUDE.md under 200 lines, because longer files
cost context and are followed less reliably.

When the project outgrows this (usually at two or three models with mechanism analyses):
- **Each model gets its own map** in `models/<model-name>/CLAUDE.md`, written with the
  same template and `write DRAFT --file models/<model-name>/CLAUDE.md`. Claude Code loads
  it on its own as soon as the agent reads or edits a file in that folder.
- **The root map keeps** the project section, the graph, the resources, the commands and
  the rules, plus two to four lines per model that cite its map. The citation is for other
  agents and for the user.

## Updating

Refresh the map after a stage changes. The setup, dev-solve and mechanisms skills ask for
this when they finish.
- `check` lists stale sources with the lines that cite them, models and resources the map
  does not cover yet, and paths that no longer exist.
- Reread each changed source and update the lines that cite it, then run `write` again.
  If you edited CLAUDE.md directly, run `stamp` instead, once you have verified the lines.
- A folder counts as changed when its entries change, not its contents. Files are hashed
  one by one.
- A stage that is stale relative to model.tex is a fact the map states in its State
  section. Fixing it is the job of the stage's own skill.

## Rules

- Write only between the markers. The rest of CLAUDE.md belongs to the user and stays as
  it is, where it is.
- No secrets, absolute paths, user names or e-mail addresses in the map: it is committed
  and shared with the project.
- No `@` imports in the map. An import loads the whole file into every session, which is
  what the map exists to avoid. Cite files by path instead.
- The map's Rules section collects rules from the project's documents, the skills'
  conventions or the user, not from your own preferences.
- Do not change the project to fit the map, for example by renaming files or rewriting
  reports. Report what you found.
