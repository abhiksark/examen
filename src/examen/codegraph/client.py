# src/examen/codegraph/client.py
"""Thin read-only wrapper around code-review-graph's SQLite store.

We talk to the SQLite file directly rather than the Python API to avoid
incurring the full code-review-graph runtime cost in the hermetic runner.

NOTE: The actual code-review-graph schema may differ from the queries below.
Task 5.1 step 6 documents the real schema in docs/codegraph-schema-notes.md.
If the real schema names the impact table differently, update the SQL here.
The defensive `except sqlite3.OperationalError` handler ensures we degrade
gracefully (empty set) rather than crashing when the table is absent.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path


class CodegraphNotBuiltError(Exception):
    """Raised when .code-review-graph/codegraph.db does not exist for a repo."""


class CodegraphClient:
    """Read-only wrapper around .code-review-graph/codegraph.db."""

    def __init__(self, repo_root: Path):
        db_path = repo_root / ".code-review-graph" / "codegraph.db"
        if not db_path.exists():
            raise CodegraphNotBuiltError(
                f"codegraph not built at {db_path}. "
                "Run: code-review-graph build"
            )
        self._db_path = db_path
        self._conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)

    def is_built(self) -> bool:
        return self._db_path.exists()

    def get_impact_radius(self, symbol: str, *, max_depth: int = 3) -> set[str]:
        """Return the set of files affected by a change to `symbol`, up to max_depth."""
        try:
            cur = self._conn.execute(
                "SELECT DISTINCT affected_file FROM impact "
                "WHERE symbol = ? AND depth <= ?",
                (symbol, max_depth),
            )
            return {row[0] for row in cur.fetchall()}
        except sqlite3.OperationalError:
            # impact table may not exist in real schema; treat as no data
            return set()

    def close(self) -> None:
        self._conn.close()
