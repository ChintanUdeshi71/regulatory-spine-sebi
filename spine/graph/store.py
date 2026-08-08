"""
spine/graph/store.py  —  the graph database wrapper.

Opens the embedded Kùzu database, builds the schema, and provides simple
insert/query methods the rest of the system uses. All queries are Cypher, so
the same code runs on Neo4j at scale (SPEC Part 11) — only the connection in
__init__ would change.

Why a thin wrapper instead of scattering Kùzu calls everywhere: it keeps every
database touch in one inspectable place, and it lets us swap the backend without
touching the query or UI layers.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import kuzu

from spine.graph.ddl import all_ddl
from spine.schema import to_props


class GraphStore:
    """A thin, inspectable wrapper over the embedded graph database."""

    # -----------------------------------------------------------------
    # SECTION 1 — OPEN / BUILD
    # -----------------------------------------------------------------
    def __init__(self, db_path: str = "data/graph/spine.kuzu", fresh: bool = False):
        """
        Open (or create) the graph database at db_path.
        fresh=True wipes any existing database first — used when rebuilding
        from the pre-extracted obligations so a run is reproducible.
        """
        path = Path(db_path)
        if fresh and path.exists():
            # Kùzu stores a database as a directory or file; remove it cleanly
            import shutil
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
        path.parent.mkdir(parents=True, exist_ok=True)

        self._db = kuzu.Database(str(path))
        self._conn = kuzu.Connection(self._db)

    def build_schema(self) -> None:
        """Apply every CREATE TABLE statement. Safe to call repeatedly."""
        for statement in all_ddl():
            self._conn.execute(statement)

    # -----------------------------------------------------------------
    # SECTION 2 — INSERTING NODES
    # One generic insert keeps things simple: given a table name and a
    # dataclass, build a parameterised CREATE. Parameterised = no string
    # injection, and values are typed correctly.
    # -----------------------------------------------------------------
    def insert_node(self, table: str, obj: Any) -> None:
        """Insert one node. `obj` is a dataclass from schema.py."""
        props = to_props(obj)
        # Build a parameterised CREATE: CREATE (n:Table {key: $key, ...})
        prop_map = ", ".join(f"{k}: ${k}" for k in props)
        cypher = f"CREATE (n:{table} {{{prop_map}}})"
        self._conn.execute(cypher, parameters=props)

    # -----------------------------------------------------------------
    # SECTION 3 — INSERTING RELATIONSHIPS
    # -----------------------------------------------------------------
    def insert_edge(
        self,
        rel: str,
        from_table: str, from_key: str, from_id: str,
        to_table: str, to_key: str, to_id: str,
        props: Optional[dict] = None,
    ) -> None:
        """
        Create one relationship of type `rel` between two existing nodes,
        matched by their primary keys.
        """
        props = props or {}
        set_clause = ""
        if props:
            set_clause = " {" + ", ".join(f"{k}: ${k}" for k in props) + "}"
        cypher = (
            f"MATCH (a:{from_table}), (b:{to_table}) "
            f"WHERE a.{from_key} = $from_id AND b.{to_key} = $to_id "
            f"CREATE (a)-[:{rel}{set_clause}]->(b)"
        )
        self._conn.execute(cypher, parameters={"from_id": from_id, "to_id": to_id, **props})

    # -----------------------------------------------------------------
    # SECTION 4 — QUERYING
    # Returns plain lists of dicts, so callers (queries, UI) never touch
    # the Kùzu result API directly.
    # -----------------------------------------------------------------
    def query(self, cypher: str, params: Optional[dict] = None) -> list[dict]:
        """Run a Cypher query and return rows as a list of dicts."""
        result = self._conn.execute(cypher, parameters=params or {})
        rows: list[dict] = []
        columns = result.get_column_names()
        while result.has_next():
            values = result.get_next()
            rows.append(dict(zip(columns, values)))
        return rows

    def close(self) -> None:
        """Close the connection cleanly."""
        # Kùzu closes on garbage collection; explicit for tidiness
        self._conn = None
        self._db = None
