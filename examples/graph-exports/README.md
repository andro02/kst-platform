# Structures exported from the knowledge graph

Exported from [dddvnilo/knowledge-graph-storage](https://github.com/dddvnilo/knowledge-graph-storage)
(commit `c09c58c`) with the graph project's own tool, from the files in its
`store.toml` (no Virtuoso needed):

```bash
python tools/export.py pr-pisa-iita-v2 --out pr-pisa-iita-v2.json
python tools/export.py pr-pisa-iita-v2 --hash
```

Each JSON file is a structure in the platform's payload form; the
`.provenance.ttl` file next to it is the structure's provenance from the graph.

| File | Structure | Content hash (from `export.py --hash`) |
|---|---|---|
| `pr-pisa-iita-v2.json` | prerequisite relation: IITA v2 over PISA 2003 | `4758c49c8ab943466532820880489a96675929b48391f5fe5f837bd7c5c5bafe` |
| `pr-chain-iita-v2.json` | prerequisite relation: IITA v2 over the simulated chain | `07dee161de60e5f3f4aa74b568c69667d808bf6d71646909ccde25d66e00e20f` |
| `ks-pisa-iita-v2.json` | knowledge space spanned by the PISA relation | `6d17fadbdca8517e88207ffca8ee0f914ddf242e7c0aa5016d20a2bcaa6f2595` |

`tests/test_graph_exports.py` checks that the platform reads each file with
exactly this hash, and that every structure goes into the R packages (kst,
DAKS) and the Python package (learning_spaces) and comes back unchanged.
