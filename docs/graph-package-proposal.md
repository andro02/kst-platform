# Proposal: package format for structures from the platform

**Status:** proposal for discussion, nothing is agreed.
**From:** Andrija (platform). **For:** Danilo (ingest, T4/T5).
**Date:** 2026-11-20

This proposes the JSON package the KST platform hands to the graph's ingest,
for the two structure types the platform produces. Everything here can change;
the goal is to have something concrete to agree on.

## Summary

- Two package types: `prerequisite_relation` and `knowledge_structure`.
- One JSON file per structure, with three blocks: `structure` (the content),
  `provenance` (how it was produced) and `package` (who handed it over, when).
- **The same format in both directions**: the graph exports structures in this
  format too (decision D12), so each side needs one reader and one writer.
- Response data never goes into the package, only a reference to it (SHA-256).
- The ingest, not the producer, computes transitive closures and assigns IRIs,
  so every source is treated the same way.

## Example: IITA result

Produced by running `daks.iita` on `examples/data/chain_example.csv`. Pairs, versions
and the hash prefix are real platform output; times and ids are illustrative.

```json
{
  "format_version": "0.1",
  "type": "prerequisite_relation",

  "structure": {
    "test": "T1",
    "level": "item",
    "items": ["a", "b", "c", "d"],
    "pairs": [["a", "b"], ["a", "c"], ["b", "c"]],
    "relation_form": "transitive_closure"
  },

  "provenance": {
    "activity": "data_derivation",
    "method": "IITA",
    "software": { "name": "DAKS", "version": "2.1.3", "function": "iita" },
    "runtime": { "language": "R", "version": "4.4.2" },
    "parameters": { "version": 2 },
    "used": [
      {
        "role": "responses",
        "kind": "response_dataset",
        "sha256": "d085d41d…",
        "n_respondents": 200,
        "n_items": 4
      }
    ],
    "started_at": "2026-11-20T18:00:04Z",
    "ended_at": "2026-11-20T18:00:05Z",
    "run_id": "platform-run-0001"
  },

  "package": {
    "producer": "kst-platform 0.1.0",
    "created_by": "Andrija",
    "created_at": "2026-11-20T18:00:06Z"
  }
}
```

## Example: knowledge space built from that relation

Produced by `kst.space`. Its input is the relation above, so `used` points to
it. Once the relation is in the graph, the reference is its IRI.

```json
{
  "format_version": "0.1",
  "type": "knowledge_structure",

  "structure": {
    "test": "T1",
    "items": ["a", "b", "c", "d"],
    "states": [
      [0, 0, 0, 0], [1, 0, 0, 0], [0, 0, 0, 1], [1, 1, 0, 0],
      [1, 0, 0, 1], [1, 1, 1, 0], [1, 1, 0, 1], [1, 1, 1, 1]
    ],
    "is_space": true
  },

  "provenance": {
    "activity": "transformation",
    "method": "knowledge space spanned by a prerequisite relation",
    "software": { "name": "kst", "version": "0.5.4", "function": "kspace" },
    "runtime": { "language": "R", "version": "4.4.2" },
    "parameters": {},
    "used": [
      {
        "role": "relation",
        "kind": "prerequisite_relation",
        "iri": "https://example.org/data/sr-iita-T1-r1"
      }
    ],
    "started_at": "2026-11-20T18:01:10Z",
    "ended_at": "2026-11-20T18:01:11Z",
    "run_id": "platform-run-0002"
  },

  "package": {
    "producer": "kst-platform 0.1.0",
    "created_by": "Andrija",
    "created_at": "2026-11-20T18:01:12Z"
  }
}
```

## Fields

### Top level

| Field | Required | Meaning |
|---|---|---|
| `format_version` | yes | version of this format, so the ingest can reject what it does not know |
| `type` | yes | `prerequisite_relation` or `knowledge_structure` (later `q_matrix` etc.) |
| `structure` | yes | the content, depends on `type` |
| `provenance` | yes | how the structure was produced |
| `package` | yes | who handed the package over and when (the import layer, kept separate from how the structure was produced) |

### `structure` for `prerequisite_relation`

| Field | Required | Meaning |
|---|---|---|
| `test` | yes | id of the test the items belong to |
| `level` | yes | `item` or `competency` |
| `items` | yes | **every** item, in a fixed order; isolated items appear here and in no pair |
| `pairs` | yes | `[a, b]` = *a is a prerequisite of b*: whoever masters b also masters a; may be empty |
| `relation_form` | yes | `as_given`, `transitive_closure` or `transitive_reduction` |

### `structure` for `knowledge_structure`

| Field | Required | Meaning |
|---|---|---|
| `test` | yes | id of the test |
| `items` | yes | every item, in a fixed order |
| `states` | yes | one 0/1 row per state, columns in the order of `items` |
| `is_space` | no | `true` if closed under union (a knowledge space), when the producer knows it |

### `provenance`

| Field | Required | Meaning |
|---|---|---|
| `activity` | yes | `data_derivation`, `transformation`, `expert_elicitation`, `llm_elicitation`, `query_procedure` |
| `method` | yes | e.g. `IITA`; the method in words |
| `software` | when software produced it | name, exact version, function |
| `runtime` | when software produced it | language and its version |
| `parameters` | yes (may be `{}`) | every parameter that affects the result, e.g. IITA `version` (1 = minimized corrected, 2 = corrected, 3 = original). Without it, two runs with different parameters look identical in the graph |
| `used` | yes (may be `[]`) | inputs: response datasets by `sha256`, structures by `iri` if they are in the graph, otherwise by `sha256` |
| `started_at`, `ended_at` | yes | UTC, ISO 8601 |
| `run_id` | no | the producer's own id for the run, so the platform can link back to its database |

### `package`

| Field | Required | Meaning |
|---|---|---|
| `producer` | yes | tool and version that wrote the package |
| `created_by` | yes | person |
| `created_at` | yes | UTC, ISO 8601 |

## Conventions

These were checked by running the packages, not assumed.

1. **Direction.** `[a, b]` means *a is a prerequisite of b*, the same as
   `ex:prerequisiteOf` in `examples/smoke.trig`. DAKS and kst use this direction
   too, so nothing is flipped anywhere.
2. **Items are a complete, ordered list.** Pairs alone lose isolated items.
   The order matters because `pks` matches columns by position: with the wrong
   order it returns a meaningless fit without an error.
3. **`relation_form` must be honest.** DAKS `imp2state` and kst `kstructure`
   silently give wrong states when a Hasse diagram is passed where a closure is
   expected. A closure that turns out not to be closed should be rejected.
4. **No reflexive pairs** (`[a, a]`). Packages that need them add them.
5. **Cycles are allowed** (`[a, b]` and `[b, a]`): a surmise relation is a
   quasi order, so two items can be equivalent.
6. **States contain the empty and the full state**, as the definition of a
   knowledge structure requires.

## What the ingest would do with it (suggestion)

1. Reject the package with a clear message if a rule above is broken, or if
   `format_version` / `type` is unknown.
2. Compute the transitive closure and store it as its own graph, since Virtuoso
   cannot compare two closures in one query (see `infra/README.md`). Doing this
   in the ingest treats expert, QUERY and platform structures the same way.
3. Assign the structure's IRI and return it, so the platform can store it next
   to the run (`run_id` → IRI).
4. Recognise a repeated import of the same run (same `run_id` and content) and
   not create a new version.

## Export from the graph

Same format. The graph fills in what it knows: `structure` as stored, plus the
structure's IRI, and `provenance` from the graph. Proposed addition for export:

```json
"graph": {
  "iri": "https://example.org/data/sr-iita-T1-r1",
  "exported_at": "2026-11-21T10:00:00Z",
  "query": "…the SPARQL query that selected it…"
}
```

The platform reads this into its own `PrerequisiteRelation` /
`KnowledgeStructure`, runs an analysis on it, and refers to the input by `iri`
in the new package's `used`. That closes the loop for CQ4 (provenance chain)
and CQ7 (export).

## Open questions

1. Does this fit the style of `paket-v0.1` (the `q_matrix` package)? If that
   format differs, this should follow it rather than the other way round.
2. Same format for export (D12), as proposed?
3. Response datasets identified by the SHA-256 of the original file, as the
   platform computes it today? That makes CQ5 (structures from the same data)
   a simple join.
4. Who assigns `test` ids, and how do item ids map to the catalogue?
5. Should the platform send fit results (e.g. `kst.validate`: gamma, DI) to the
   graph too, as statements about a structure, or do only structures go in?
