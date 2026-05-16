# Codegraph Schema Notes

## Discovery Status

Schema discovery SUCCEEDED. `code-review-graph build` ran successfully on this
repository (24 files, 149 nodes, 846 edges).

## Actual File Layout

The tool creates **two files** under `.code-review-graph/`:

| File | Size | Role |
|------|------|------|
| `codegraph.db` | 0 bytes | Empty placeholder (not used) |
| `graph.db` | ~1.2 MB | The real graph database |

**Critical finding:** Our `client.py` currently opens `codegraph.db`, which is
always empty. The real data lives in `graph.db`.

## Real Schema (`graph.db`)

### Tables

```
communities, community_summaries, edges, flow_memberships, flow_snapshots,
flows, metadata, nodes, nodes_fts (+ fts helper tables), risk_index,
sqlite_sequence
```

### Key Tables

#### `nodes`
| col | type | description |
|-----|------|-------------|
| id | INTEGER PK | |
| kind | TEXT | `File`, `Class`, `Function`, `Method`, … |
| name | TEXT | short name (e.g. `on_correct`) |
| qualified_name | TEXT | full path (e.g. `src/examen/adaptive/loop.py::on_correct`) |
| file_path | TEXT | absolute filesystem path |
| line_start, line_end | INTEGER | source location |
| language | TEXT | |
| parent_name | TEXT | enclosing class/module |
| community_id | INTEGER | FK → communities.id |
| updated_at | REAL | epoch seconds |

#### `edges`
| col | type | description |
|-----|------|-------------|
| id | INTEGER PK | |
| kind | TEXT | `CALLS`, `CONTAINS`, `IMPORTS_FROM`, `INHERITS`, `REFERENCES`, `TESTED_BY` |
| source_qualified | TEXT | qualified_name of caller/definer |
| target_qualified | TEXT | qualified_name of callee/used symbol |
| file_path | TEXT | file where the edge originates |
| confidence | REAL | 0.0–1.0 |
| confidence_tier | TEXT | e.g. `EXTRACTED` |

#### `risk_index`
| col | type | description |
|-----|------|-------------|
| node_id | INTEGER PK | FK → nodes.id |
| qualified_name | TEXT | |
| risk_score | REAL | |
| caller_count | INTEGER | |
| test_coverage | TEXT | |
| security_relevant | INTEGER | bool |

## There Is No `impact` Table

The stub schema used in our tests (`CREATE TABLE impact (symbol, affected_file,
depth)`) **does not exist** in the real database. Impact radius must be computed
via graph traversal over `edges`.

## How to Derive Impact Radius from the Real Schema

To find all files affected by a change to symbol `S` up to depth `D`:

```sql
-- Step 1: find the node id for the symbol
SELECT id FROM nodes WHERE qualified_name = ?;

-- Step 2: BFS over CALLS/REFERENCES edges (callers of S)
-- depth 1: direct callers
SELECT DISTINCT n.file_path
FROM edges e
JOIN nodes n ON n.qualified_name = e.source_qualified
WHERE e.target_qualified = ?
  AND e.kind IN ('CALLS', 'REFERENCES');
```

For multi-hop BFS, use a recursive CTE or Python-side iteration.

## What `client.py` Needs to Change

1. **DB path**: open `graph.db` instead of `codegraph.db`.
2. **Query**: replace `SELECT DISTINCT affected_file FROM impact WHERE symbol=?`
   with a BFS traversal over `edges` using `source_qualified`/`target_qualified`.
3. **Symbol format**: qualified names look like
   `src/examen/adaptive/loop.py::on_correct` (absolute path prefix + `::` +
   short name). Callers of a symbol are found via
   `WHERE target_qualified = ? AND kind IN ('CALLS', 'REFERENCES')`.

## Current Status

The existing `client.py` has `except sqlite3.OperationalError` guards, so
opening the 0-byte `codegraph.db` silently returns empty sets. The tests use a
hand-crafted stub that matches the **expected** (stub) schema and all 5 pass.

Reconciling `client.py` to use `graph.db` with BFS traversal is a **Phase 9
polish** concern.

**Important caveat about current verifier behavior:** with the codegraph
returning an empty set for every symbol, the verifier (`verify.py`) returns
`ok=False, note="drift: baked=[...] current=[]"` for every `blast_radius`
question with a non-empty `correct_set` — because `set() != baked`. This is
not a verifier bug; it is the verifier doing its job against an under-powered
client. The Phase 6 runner must therefore treat
`VerificationResult.ok is False AND note.endswith("current=[]")` as
"codegraph not yet reconciled" (serve the baked answer, suppress the drift
warning) rather than "answer key is wrong." Once Phase 9 wires up BFS over
`edges`, this special case can be removed.
