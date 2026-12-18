# Writing the article

Read sections 1 to 3 in steps 2 and 3, sections 4 to 6 in step 4, and section 7 in step 5.
Contents: 1. The reader · 2. Reading the project · 3. What goes beyond standard knowledge ·
4. Section by section · 5. Numbers, pointers and figures · 6. Style · 7. The cold-reader
test

## 1. The reader

The default reader is an economist who knows the model class at graduate level (for a
New Keynesian model: Calvo pricing, the Taylor principle, impulse responses, first-order
perturbation). They have not worked on the project, have just been handed it, and have
little time. They want answers to three questions, in this order:

1. **What is the model?** Its parent, what it adds, and the few equations and numbers
   that drive the results.
2. **How is it solved?** The solution concept and method, how accurate the solution is,
   where it is valid, and how to run it.
3. **What does it reveal that they did not already know?** The mechanisms that the
   textbook parent does not deliver, with their sizes and their limits.

They read in layers, and each layer must stand on its own:
- **The abstract, in one minute**, answers all three questions.
- **The introduction, in five minutes**, adds the findings, each with its number and why
  it goes beyond the textbook.
- **The whole article, in 15 to 20 minutes**, adds the model's equations, the solution,
  and the chain of decisions and evidence behind each insight.

The article has a second job: when the reader needs a detail, it sends them to the right
file and section in one step. So the reader does not need, in the article, derivations,
verification details, the layout of the code, every question the analysis answered, or
the history of decisions. They are in the files, and the article points to them.

If the user names another reader (a supervisor, a referee, a policy audience, a student),
keep the three questions and adapt the rest:
- the depth of section 3: a policy audience needs one sentence on the solution, and a
  student needs the solution concept explained;
- the vocabulary;
- what counts as standard knowledge: a policy audience's benchmark is the policy debate's
  intuition, not the textbook parent.

## 2. Reading the project

Read in this order. Take what the right-hand column says, and leave the rest in the
files. The section numbers follow the templates of dev-solve-dsge and mechanisms-dsge;
the inventory prints the actual ones.

| Source | Take |
|---|---|
| The project map, in the CLAUDE.md of the project or the model, if there is one | the overview, the headline numbers, and the routing table, which is the start of the article's map of details |
| `mechanisms/manifest.json` and `mechanisms/technical-report.md` §0 | the questions, the findings (your candidate insights), the hypotheses tested, the open issues |
| `model.tex`: Overview, Ancestry | the purpose; the parent, the closest relative and the modifications, each with its source |
| `model.tex`: the log-linear equilibrium conditions, the parameter table | the equations the mechanisms run through; the parameters behind the sufficient statistics |
| `solution/technical-report.md` §0, §1, §3, §8, §10, §12 | the solution brief; what is special about the solution (an exact result, a closed form, an added state); the accuracy numbers; the validated ranges; the open issues |
| `solution/handoff.md`: "Setup and check", "Recipes" | the commands to run the solver, verbatim |
| `mechanisms/technical-report.md` §2, §4 | how mechanisms are measured; the closed forms and sufficient statistics |
| `mechanisms/technical-report.md` §5 to §7, §10, §13 | for each candidate insight: the decomposition, counterfactual or ladder result behind it, its robustness and its caveats |
| `mechanisms/report/report.tex` | how the analysis already phrases each finding for economists, and which `\val` key each of its sentences uses |
| The figures (the inventory lists them with their captions) | which figure shows which insight |
| `mechanisms/results/*.json`, `mechanisms/report/numbers.tex` | the number behind each claim you will make, and its definition |

Keep notes in a scratch file as you read, one line per candidate insight: the claim, its
number, its source (file and section, or a numbers.tex key), and its class (section 3).

## 3. What goes beyond standard knowledge

**The benchmark.** Standard knowledge is what the reader would predict from the parent
model, the textbook model that model.tex's Ancestry section names, plus the textbook
intuition about each modification. The mechanism analysis measured exactly this. The
ancestry ladder and the Shapley values compare the model with its parent. The hypotheses
the user stated usually express the standard intuition.

**Classify every finding** in the manifest and the technical report's §0:

| Class | Meaning | Where it goes in the article |
|---|---|---|
| textbook | the parent already delivers it; the analysis confirms it | one clause in the opening paragraph of section 4, so the reader knows it was checked |
| sharpened | a known channel, but its size or composition changes how one should think about it | an insight if the size changes a conclusion (a channel called second-order carries most of the effect); otherwise a sentence |
| beyond | the parent misses it or gets it wrong | the core of section 4 |

**Signals that a finding goes beyond the textbook**, and where to find them:
- **A hypothesis rejected or qualified** (the manifest's hypotheses, the technical
  report's §0). The user's hypothesis is usually the standard intuition, so its
  rejection is news.
- **A sign reversal**: a counterfactual that flips the sign of an effect, or a response
  whose sign differs from the parent's (counterfactuals, §6; ladder, §7).
- **Offsetting channels**: a net effect that is the small difference of two large ones,
  or a channel above 100% of the total (decompositions, §5). Report the gross channels,
  not only the net: they are the mechanism.
- **A channel the textbook calls secondary that carries most of the effect**, or the
  reverse.
- **What a modification adds** (ladder and Shapley values, §7), especially an
  interaction: modifications whose joint effect differs from the sum of their separate
  effects.
- **A closed form that explains a number in one line** (sufficient statistics, §4). It
  makes the insight portable: the reader can apply it to their own calibration.
- **A structural fact**: a modification that adds no feedback loop, an exact
  proportionality, a channel that is exactly zero (§3, §8).
- **A threshold**: a parameter value at which a finding changes sign or size
  (robustness, §10).

**Rank the candidates** by four criteria, in this order:
1. surprise relative to the parent;
2. size, as a share of the response;
3. robustness: whether it holds over the grid, and if not, at what threshold it stops;
4. whether one chain of decisions explains it.

Pick two to four. A few insights explained well serve this reader better than a list.
The rest get one line in the introduction at most, and stay in the technical report.

**Honesty.**
- "Beyond the textbook" means beyond the parent and its textbook treatment. It does not
  mean new to the literature: the analysis never compared the model with the
  literature. Never write "novel", "the first to show" or "the literature has missed".
  If the sources say that the closest relative has a similar result, say so too.
- Say whether each number is accounting (equilibrium paths held fixed) or a
  counterfactual (the model solved again without the channel). An accounting share is
  not what would happen without the channel.
- When the robustness analysis shows that a finding depends on parameters, say so, with
  the threshold.

## 4. Section by section

The budgets are in words and add up to about 2,500 words, five to eight pages with the
figures.

**Abstract** (120 to 180 words). One sentence for the model (its class, its parent and
what it adds), one for the solution (concept, method, accuracy), then one or two for each
insight, with its number. No citations and no pointers.

**How to read this** (two sentences, before section 1): the reading time, the map in the
last section, and the folder that paths are relative to.

**1. Introduction** (300 to 450).
1. The question the model was built to answer, and why its parent cannot answer it.
2. The findings, one item each: the claim in bold, its number, and "Beyond the textbook:"
   followed by what the parent would predict. The items match section 4's subsections,
   in the same order.
3. One sentence on how the evidence was produced.

**2. The model** (400 to 600).
- The parent in one sentence, with its source.
- The agents and markets in one paragraph, naming only what the mechanisms use.
- The table of modifications: what each changes and the parameter value that switches it
  off. Take them from model.tex's Ancestry section and the switches in
  mechanisms/manifest.json.
- The two to four equations the mechanisms run through, numbered as in model.tex. Write
  them as decision rules, the form in which the behavioral DAG reads them, not as
  residuals.
- The sufficient statistics: the few numbers that govern the results, with the
  parameters behind them (technical report §4; numbers.tex keys `bb.*` and `param.*`).
  The full calibration stays in the files.
- Optionally, the behavioral DAG figure, if it is legible at the page's width.

**3. How the model is solved** (250 to 400).
- The solution concept, and why it suffices for the questions asked.
- The method, and anything that makes this model special to solve: an exact result, a
  state that is added, a closed form.
- Two or three accuracy numbers.
- Where the solution is valid, and where it was not checked.
- How to run it: the commands from the handoff's "Setup and check", verbatim, and one
  recipe if it helps.

This is the only section, besides the map of details, where code names appear.

**4. What the model reveals** (1,000 to 1,400).

It opens with one paragraph on how mechanisms are measured here, for a reader who has
not seen the analysis (technical report §2), and one clause on what the analysis
confirms that is textbook. Then one subsection per insight, 250 to 400 words each:
1. The title states the claim in full ("Expected real wages offset most of the learning
   effect"), not a topic ("Wages").
2. The textbook expectation: what the parent predicts.
3. What the model shows instead, with its number.
4. The chain of decisions that produces it, agent by agent: who chooses what, given
   what, and what that changes for the next agent. Use economic names.
5. The evidence: which decomposition or counterfactual shows it, labeled accounting or
   counterfactual, with its number.
6. Where it holds: the robustness result and any threshold.
7. The pointer, then at most one figure.

**5. Caveats and next steps** (150 to 250).
- The caveats: the open issues and limitations of both stages, such as the order of the
  solution, the validated ranges and any provisional calibration.
- The natural next steps, each with the skill that does it: solve-dsge for new outputs
  from the solver, mechanisms-dsge for a new question, dev-solve-dsge for a new solution
  method, setup-dsge for a change to the model.

**6. Where the details are**. A table with six to twelve rows. Each row is a question a
newcomer will ask, with the file and section that answers it. Start from the project
map's routing table if there is one.

**References**. Only works that the project's documents cite: at least the parent and
the closest relative, as model.tex cites them, plus the sources of any method or result
the article names. Never add a reference from memory.

## 5. Numbers, pointers and figures

**Numbers.**
- **Prefer `\val{key}`.** mechanisms-dsge generated these numbers, and they update
  when the article is recompiled after the analysis is rerun.
  - To find a key, grep numbers.tex, e.g. `grep 'q1\.learning\.Pi' numbers.tex`.
  - The mechanisms report.tex shows which key it uses in which sentence, so it is the
    quickest way to the right key for a claim.
  - Variants with the suffixes `.abs`, `.share` and `.pct` give the absolute value, the
    share and the percentage.
- **Otherwise use `\quoted{value}{source}`.**
  - Write the value as the source writes it, rounded at most.
  - Cite the most specific source: a results file, or a section of a technical report.
  - Keep units outside: `\quoted{84}{mechanisms/technical-report.md §5.1}\,\%`.
- **Never compute a number the sources lack**: no new ratios, differences, sums, shares
  or unit conversions.
  - Words such as "about half" or "nearly triples" may describe two numbers that are
    both quoted.
  - If the article needs a number that no stage computed, write around it. Record it
    as a gap in the manifest, with the skill that would produce it: mechanisms-dsge for
    a decomposition or counterfactual, solve-dsge for an output of the solver.
- **State the context at first use in a paragraph**: units, shock and size, horizon and
  regime ("a one-standard-deviation persistent cost-push shock raises inflation by 0.152
  annualized percentage points on impact").
- **When two sources disagree**, prefer the generated file (results/, numbers.tex) over
  prose, tell the user, and record it in the manifest. Never resolve it silently.

**Pointers.**
- End every section and subsection with `\detailsin{path}{section}`, at the end of its
  last paragraph (no blank line before it, so that no page break separates the two);
  a figure comes after the pointer. Point to the most specific section that holds the
  detail.
- Two or three pointers per section at most. The map in the last section collects the
  rest.
- Cite numbered sections by number and unnumbered headings by title, as the inventory
  prints them.

**Figures.**
- Reuse the stages' figures, by relative path:
  `\includegraphics[width=\textwidth]{../mechanisms/report/figures/q1-channels.pdf}`.
  Never regenerate, crop or redraw one.
- If no existing figure shows what an insight needs, use a sentence with its numbers or
  a small table instead, and record in the gaps that a figure would help (mechanisms-dsge
  makes it).
- Write each caption for the article: what to look at, and what it shows. The stage
  report's caption is a starting point.
- At most four figures, and at most one per insight. Besides the map, at most two small
  tables of six rows or fewer, built from `\val` numbers.

## 6. Style

- Start each paragraph with its claim; the rest of the paragraph supports it.
- Use economic names, not code names: "the persistent cost-push shock", not `eps_P`.
  Code names appear only in section 3's commands and in the map.
- Keep model.tex's notation, and define each symbol at first use.
- Write one idea per sentence, in short paragraphs, in the active voice, and in the
  present tense for what the model does.
- Use numbers, not adjectives. Words such as "halves" and "dominates" appear only next to
  the numbers that justify them.
- No filler: no "interestingly", "it is worth noting" or "importantly".
- Summarize and point; never restate a technical report.

## 7. The cold-reader test

When the check passes, reread the PDF as the reader of section 1, with no memory of the
project:
1. From the abstract alone: can you say what the model is, how it is solved, and its
   main mechanism with its number?
2. From the abstract and the introduction: can you state each insight, and why the
   textbook parent would not deliver it?
3. For each insight: can you follow the chain of decisions without opening the technical
   report? Is it clear whether each number is accounting or a counterfactual?
4. Take three questions a newcomer would ask next, such as how to compute the response
   to another shock, where an equation is coded, and whether a finding survives another
   calibration. Does the article send you to the right file and section in one step?
5. Is there a paragraph you would skip? Cut it.

Fix what fails, then run the check again.
