"""Shared pytest fixtures for pure-Python engine, DB, and IO tests."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

import pytest

from ccdvf_prep.blueprint import load_taxonomy
from ccdvf_prep.db import get_connection, init_db, upsert_questions
from ccdvf_prep.models import Question


@pytest.fixture()
def mem_db() -> Iterator[sqlite3.Connection]:
    """Provide an isolated in-memory SQLite database initialized with schema.sql."""
    conn = get_connection(":memory:")
    init_db(conn)
    try:
        yield conn
    finally:
        conn.close()


def make_question(
    *,
    qid: str = "q_001",
    domain: str = "applications_and_integration",
    skill: str = "messages_api_and_streaming",
    difficulty: str = "medium",
    select_count: int = 1,
    correct_indices: list[int] | None = None,
    options: list[str] | None = None,
    rationales: list[str] | None = None,
    is_unscored_eligible: bool = True,
    source: str = "custom-authored",
    artifact_md: str | None = "```python\nprint('hello')\n```",
) -> Question:
    opts = options or ["Option A", "Option B", "Option C", "Option D"]
    rats = rationales or [f"Rationale for {o}" for o in opts]
    corr = correct_indices if correct_indices is not None else list(range(select_count))
    return Question(
        id=qid,
        domain=domain,
        skill=skill,
        difficulty=difficulty,  # type: ignore[arg-type]
        select_count=select_count,
        stem_md=f"Scenario stem for {qid}.",
        artifact_md=artifact_md,
        options=opts,
        correct_indices=corr,
        rationales=rats,
        is_unscored_eligible=is_unscored_eligible,
        source=source,
    )


def populate_mock_capable_db(
    conn: sqlite3.Connection,
    *,
    extra_per_domain: int = 2,
) -> list[Question]:
    """Insert enough questions across all 8 domains to sample >= 1 full 70-item mock."""
    taxonomy = load_taxonomy()
    questions: list[Question] = []
    for d in taxonomy:
        total_for_domain = d.scored_item_count + extra_per_domain
        for idx in range(total_for_domain):
            skill = d.skills[idx % len(d.skills)]
            difficulty = ("easy", "medium", "hard")[idx % 3]
            questions.append(
                make_question(
                    qid=f"{d.id}_{idx + 1:03d}",
                    domain=d.id,
                    skill=skill.id,
                    difficulty=difficulty,
                    is_unscored_eligible=True,
                )
            )
    upsert_questions(conn, questions)
    return questions
