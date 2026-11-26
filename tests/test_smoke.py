"""Bootstrap smoke tests verifying taxonomy and schema integrity."""

from __future__ import annotations

import math
import sqlite3
from pathlib import Path

from ccdvf_prep.blueprint import SCORED_ITEMS, load_taxonomy

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "src" / "ccdvf_prep" / "db" / "schema.sql"


def test_taxonomy_matches_post_dec_7_blueprint() -> None:
    domains = load_taxonomy()
    assert len(domains) == 8
    assert math.isclose(sum(d.weight for d in domains), 1.0, rel_tol=1e-9)
    assert sum(d.scored_item_count for d in domains) == SCORED_ITEMS
    assert sum(len(d.skills) for d in domains) == 24


def test_sqlite_schema_executes_cleanly() -> None:
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        assert {"questions", "sessions", "attempts", "review_state"}.issubset(tables)
    finally:
        conn.close()
