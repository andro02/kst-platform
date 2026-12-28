# Integrating heterogeneous KST packages: approach and findings

The project task asks to *investigate how heterogeneous packages for knowledge
space theory can be combined into one integrated whole* that lets users work
with the packages' functions and analyse data without programming in each
package. This document answers that question for the platform as built: what
makes the packages hard to combine, how the platform combines them, how we
checked that the combination is correct, and what we learned.

Individual decisions, with dates, are in [`decisions.md`](decisions.md); how to
add a package is in [`tools/README.md`](../tools/README.md).

## 1. The packages

| Package | Language | Version used | What the platform uses | Analyses |
|---|---|---|---|---|
| [kst](https://cran.r-project.org/package=kst) | R | 0.5.6 | knowledge spaces, surmise relations, fit measures, deterministic assessment | `kst.space`, `kst.relation`, `kst.validate`, `kst.assess` |
| [DAKS](https://cran.r-project.org/package=DAKS) | R | 2.1.3 | inductive item tree analysis (IITA), relation ↔ states | `daks.iita`, `daks.space`, `daks.relation` |
| [pks](https://cran.r-project.org/package=pks) | R | 0.8.0 | item tree analysis (ITA), basic local independence model (BLIM), probabilistic assessment | `pks.ita`, `pks.blim`, `pks.assess` |
| [learning_spaces](https://github.com/milansegedinac/kst) | Python | 0.2.0 (pinned commit) | IITA and relation → states (a Python port of DAKS) | `learning_spaces.iita`, `learning_spaces.space` |

Together they cover the four questions a user asks of response data, and for
each question there are at least two packages to choose from:

| Question (step) | Analyses |
|---|---|
| Which items are prerequisites of which? (derive a structure) | `daks.iita`, `learning_spaces.iita`, `pks.ita` |
| Which knowledge states follow from that? (build a structure) | `kst.space`, `daks.space`, `learning_spaces.space`; back to a relation: `kst.relation`, `daks.relation` |
| Does the structure fit the data? (check fit) | `kst.validate`, `pks.blim` |
| Which state is each student in, and what can they learn next? (assess) | `kst.assess`, `pks.assess` |

## 2. Why the packages do not simply fit together

The packages implement the same theory, but they were written independently
and make different assumptions. Everything in this table was found by running
them, not from their documentation.

| Aspect | kst | DAKS | pks | learning_spaces |
|---|---|---|---|---|
| How it is called | R functions on objects from the `sets` and `relations` packages | R functions on `sets` of tuples and matrices | R functions on 0/1 matrices | Python functions on pandas data frames |
| How items are identified | by name (sets of item names) | by **column index** | by **column position** | by **column index, from 0** |
| A prerequisite relation is | a `relation` object, **reflexive** | a set of index tuples | (only implied by a structure) | index tuples |
| A knowledge structure is | a set of sets | a 0/1 matrix | a 0/1 matrix, items matched **by position** | a 0/1 array |
| What it assumes about a relation | reflexive and transitively closed | transitively closed (for `imp2state`) | – | transitively closed (for `imp2state`) |
| When the assumption is broken | **wrong states, no error** | **wrong states, no error** | **meaningless fit, no error** (columns in another order) | **wrong states, no error** |
| When the input is invalid | R error | R error | R error | **`sys.exit()`**: ends the whole process |
| Where to get it | CRAN | CRAN | CRAN; `predict.blim` only from 0.7-0 | not on PyPI; GitHub only |

Three kinds of difference follow from this:

1. **Representation.** The same relation is a `relation` object in kst, a set
   of index tuples in DAKS and learning_spaces, and only a matrix of states in
   pks. Passing one package's result to another needs a conversion, and with
   *n* packages there are up to *n*(*n* − 1) such conversions.
2. **Silent assumptions.** The most important finding: four of the
   integration problems produced **plausible but wrong results without any
   error**. For example, giving `DAKS::imp2state` only the direct links of
   a → b → c yields the state {b, c}, which is not a state of that relation;
   giving `pks::blim` responses whose columns are in a different order than
   the structure's yields a fit for the wrong items. A user would not notice.
3. **Failure behaviour and availability.** A Python package that exits the
   process would stop a web server; a feature that exists only in newer
   versions makes results depend on what is installed.

## 3. How the platform combines them

### 3.1 One shared form, one adapter per package function

Packages never talk to each other. Each package function has exactly one
adapter that translates the platform's shared form into what the package
needs, calls the package, and translates the result back:

```
                     shared form (JSON)
   responses ─┐   {items, matrix}, {items, pairs}, {items, states}   ┌─ results
              ▼                                                       ▲
     ┌────────────────┬────────────────┬────────────────┬───────────────────┐
     │ adapter        │ adapter        │ adapter        │ adapter           │
     │ tools/kst      │ tools/daks     │ tools/pks      │ learning_spaces   │
     └───────┬────────┴───────┬────────┴───────┬────────┴─────────┬─────────┘
             ▼                ▼                ▼                  ▼
            kst              DAKS             pks          learning_spaces
```

With *n* packages this needs *n* translations instead of *n*(*n* − 1), and
adding a package touches nothing that exists. The shared form fixes the
conventions every adapter must meet:

- **Items are named**, never numbered; adapters map indices and positions to
  names and back.
- **A pair (a, b) means *a is a prerequisite of b*.** The direction was
  checked on simulated data for every package (DAKS and kst use the same one),
  and it is also the direction of the group's knowledge graph.
- **Relations carry no reflexive pairs** and say whether they are a transitive
  closure or as given (`relation_form`). An adapter that needs the closure or
  reflexive pairs (kst, DAKS and learning_spaces `imp2state`) adds them itself,
  whatever it receives.
- **States are 0/1 rows in the order of `items`**, sorted the same way by
  every adapter, so results of different packages can be compared directly.
- **Every structure and data file has a content hash** computed the same way
  everywhere, also in the knowledge graph, so the same data is recognised
  wherever it appears.

The adapters are small: the ten R adapters have 11–30 lines of code each,
plus 69 lines of shared helpers (`tools/common.R`); the knowledge of a package's
quirks lives in its adapter's header comment and code, and nowhere else.

### 3.2 A process boundary with a fixed envelope

Every adapter is a script, started as `<command> <input.json> <output.json>`, in
whatever language its package needs. It always writes the same envelope:
`status`, then `result` or `error`, and `environment` (versions of the language
and the packages). Console output is never read, and a package that ends its
process (`sys.exit()`) ends only its own script.

Each package is in a container of its own, which describes its adapters and
runs them over HTTP (section 7). Starting R for every analysis costs little: on
the PISA example (340 students, 5 items) `daks.iita` takes about half a second,
and HTTP adds about 20 ms.

### 3.3 One description of every function

Each analysis is described once (in its tool's `tool.json`: package, function, what it does,
input kinds, output kind, and each `Parameter` with type, default, allowed
values and meaning). Everything else is generated from that description:

- the catalogue the user chooses from, grouped by question, with the package
  and function named, so the user picks every package and function before
  running;
- parameter checking before anything runs (a wrong value never reaches R);
- the HTTP API's descriptions and the JSON Schema for MCP tools;
- the forms in the web interface.

Parameters shared by several packages (IITA `version`) have the same description
in each, which a test checks, so the choice looks the same whichever package is
picked.

### 3.4 Kinds of data as types between steps

Every analysis declares which kinds of data it takes and gives (responses,
prerequisite relation, knowledge structure, fit measures, BLIM fit,
assessment). A pipeline is checked as a whole before it runs: an analysis is
offered next only if each of its inputs can come from the data or from an
earlier step's output of the right kind. This is what lets a user combine
packages freely, for example DAKS's IITA, then kst's space, then pks's BLIM,
without being able to build a combination that cannot run.

### 3.5 Provenance for every result

Every result records the analysis, package, function, parameters, the hashes
of its inputs, the R or Python version and the version of every package used,
and when it ran. This is what the knowledge graph imports, and it makes a
result reproducible and comparable across packages.

## 4. How we checked that the combination is correct

Because the main risk is a plausible wrong result, correctness is checked by
**making packages check each other**, on data where the answer is known
(`tests/`, about 350 tests in total):

| Check | Result |
|---|---|
| The three space builders (`kst.space`, `daks.space`, `learning_spaces.space`) on a chain with an isolated item, a cycle and an empty relation | identical states, in the same order |
| IITA in DAKS and in learning_spaces, all three versions | identical pairs, diff values, error rate and selected candidate |
| Round trip relation → space → relation, through every combination of builders and back-converters, on relations exported from the knowledge graph | the original relation in all 12 combinations |
| Structures exported from the knowledge graph read by the platform | the same content hash the graph computed |
| `pks.blim`, `pks.assess` and `kst.validate` with the response columns shuffled | the same result as in the original order |
| Simulated data from a known structure (a → b → c, d independent) | IITA and ITA recover it; the true structure fits better than a reversed one |
| `kst.assess` (deterministic) and `pks.assess` (BLIM) on the example data | the same state for 198 of 200 students; both differences are explained below |
| Fringes from each package | equal to the definition (states one item away) |

## 5. What we learned

1. **Silent wrong results are the main risk, not errors.** Every package
   reports errors clearly when it detects them; the dangerous cases are the
   ones it does not detect. An integration layer has to know each package's
   unstated assumptions and enforce them in the adapter (closing relations,
   adding reflexive pairs, ordering columns by name).
2. **Identify items by name at the boundary.** Indices (DAKS), positions (pks)
   and 0-based indices (learning_spaces) each caused or could cause a mismatch.
   Converting to names immediately at the adapter removes the whole class of
   errors.
3. **One shared form scales; pairwise conversion does not.** Adding
   learning_spaces, a different language with different conventions, needed
   two adapters; adding `pks.ita`, a new method, one description and one R
   script. No existing analysis was changed for either.
4. **The same method in two packages should give the same answer, and that is
   the best test.** Disagreement between DAKS and its Python port, or between
   three space builders, would immediately reveal an adapter error.
5. **Different methods for the same question are what users actually need.**
   IITA (DAKS) and ITA (pks) on the PISA data give 9 and 5 links (all of ITA's
   among IITA's); deterministic and probabilistic assessment differ exactly on
   response patterns that are not states (e.g. {b, d}: kst assumes a careless
   error and gives {a, b, d}, the BLIM finds a lucky guess likelier and gives
   {d}). The platform makes such comparisons possible because all methods
   return the same form.
6. **Package versions are part of the result.** `predict.blim` exists only
   from pks 0.7-0, so every tool installs packages from a dated CRAN
   snapshot and every result records the versions it used.
7. **Not every function of a package is usable.** learning_spaces 0.2.0 has a
   `state2imp` that only returns `{}`; it is not offered, and a test notices
   when it is implemented.
8. **A model can be correct and still uninformative.** On small tests a BLIM
   can be saturated (as many parameters as free response patterns), so its
   likelihood is the same for any structure; the interface explains how to read
   fit measures, and `kst.validate` is preferable for comparing structures on
   few items.
9. **A clear error can still be a wrong one.** DAKS's IITA and its Python port
   refuse some small, orderly classes with "each item must be solved at least
   once" although every item was solved; the real reason is an item without
   counterexamples. An adapter has to translate errors too, not only results.

10. **Two packages with the same method can differ a thousandfold in speed.** On 536
    students IITA in DAKS takes 5 s for 8 items, 27 s for 10, 2 minutes for 12 and
    does not finish within 9 minutes for 20; its Python port gives the same relation
    for 20 items in 2 s. `kvalidate`'s distance agreement goes through every subset of the
    items. The adapters know these limits: they refuse, or leave the measure out, and
    say what to use instead.

## 6. Limits and next steps

- Only **dichotomous** responses (0/1) are supported, as in all four packages'
  core functions.
- Analyses run **synchronously** in the web request; they take about a second
  on the example data. Long analyses would need a task queue.
- Packages are called through their **public functions** only; where a
  package lacks a function (learning_spaces `state2imp`), the platform offers
  another package's instead of re-implementing it.

## 7. A related framework, and packages in their own containers

CDM (DINA and DINO, cognitive diagnosis models) tested whether the scheme
reaches beyond KST. It asks a different question of the same responses: not
which items a student can solve, but which **competencies** are behind them. It
needed a new kind of data (the Q-matrix) and a new kind of result (skill
profiles). No existing analysis was changed.

It also tested another way to integrate. At first all packages shared the
platform's image. The adapters already exchanged one JSON for another through a
script, so the same script can run behind HTTP in a container of its own, a
**tool**. A tool answers two requests, *describe yourself* and *run*, and from
the description the platform builds the entry in the catalogue, the form, checks
of parameters and pipelines, the API and the MCP tool. CDM was the first; then
the other four packages moved the same way, with identical results in all 52
runs compared, and the platform's image has no R any more.

| | In the platform's image | In a container of its own |
|---|---|---|
| Who can add it | whoever changes this repository | anyone; the platform needs an address |
| Versions of R, Python, packages | shared by all | its own |
| When it breaks | can break the image | only its analyses are missing, and the page says why |
| Cost | one large image | one more container per package; the first build is slower |

What we learned from it:

- **The description is the integration.** Once every analysis was described
  once, as data, it no longer mattered where its code runs.
- **What stays shared is the meaning of data.** A tool can bring any method,
  but not a new kind of data: the platform has to know what it means, how to
  check it and how to show it. That is the real limit, not the language.
- **Results from outside need a check at the border.** The platform refuses a
  result without the fields its kind needs, instead of failing on a page.
- **An estimate can look like knowledge.** For many students DINA gives a
  probability near 50 % for some competency. That is not a half-mastered
  skill: their responses say nothing about it. The page says "unsure" rather
  than yes or no.
