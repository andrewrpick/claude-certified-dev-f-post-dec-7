"""Parameterized SQLite repository helpers for questions, sessions, attempts, and review_state."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence

from ccdvf_prep.models import (
    AttemptRecord,
    NoteRecord,
    NoteScope,
    Question,
    ReviewStateRecord,
    SessionMode,
    SessionRecord,
)


def _compact_json(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def _row_to_question(row: sqlite3.Row) -> Question:
    return Question(
        id=row["id"],
        domain=row["domain"],
        skill=row["skill"],
        difficulty=row["difficulty"],
        select_count=row["select_count"],
        stem_md=row["stem_md"],
        artifact_md=row["artifact_md"],
        options=json.loads(row["options_json"]),
        correct_indices=json.loads(row["correct_indices_json"]),
        rationales=json.loads(row["rationales_json"]),
        is_unscored_eligible=bool(row["is_unscored_eligible"]),
        source=row["source"],
        created_at=row["created_at"],
    )


def _row_to_session(row: sqlite3.Row) -> SessionRecord:
    return SessionRecord(
        id=row["id"],
        mode=row["mode"],
        started_at=row["started_at"],
        completed_at=row["completed_at"],
        time_limit_sec=row["time_limit_sec"],
        scaled_score=row["scaled_score"],
        passed=None if row["passed"] is None else bool(row["passed"]),
    )


def _row_to_attempt(row: sqlite3.Row) -> AttemptRecord:
    return AttemptRecord(
        id=row["id"],
        session_id=row["session_id"],
        question_id=row["question_id"],
        is_scored=bool(row["is_scored"]),
        selected_indices=json.loads(row["selected_indices_json"]),
        is_correct=bool(row["is_correct"]),
        flagged=bool(row["flagged"]),
        time_spent_sec=float(row["time_spent_sec"]),
    )


def _row_to_review_state(row: sqlite3.Row) -> ReviewStateRecord:
    return ReviewStateRecord(
        question_id=row["question_id"],
        consecutive_correct=int(row["consecutive_correct"]),
        last_correct_session_id=row["last_correct_session_id"],
        last_seen_at=row["last_seen_at"],
        next_due_at=row["next_due_at"],
        status=row["status"],
    )


def upsert_questions(
    conn: sqlite3.Connection,
    questions: Sequence[Question],
) -> tuple[int, int]:
    """Insert or update questions by ID. Returns (inserted_count, updated_count)."""
    if not questions:
        return (0, 0)

    ids = [q.id for q in questions]
    placeholders = ",".join("?" for _ in ids)
    existing = {
        row["id"]
        for row in conn.execute(
            f"SELECT id FROM questions WHERE id IN ({placeholders})",
            ids,
        ).fetchall()
    }

    inserted = 0
    updated = 0
    sql = """
        INSERT INTO questions (
            id, domain, skill, difficulty, select_count, stem_md, artifact_md,
            options_json, correct_indices_json, rationales_json,
            is_unscored_eligible, source, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            domain = excluded.domain,
            skill = excluded.skill,
            difficulty = excluded.difficulty,
            select_count = excluded.select_count,
            stem_md = excluded.stem_md,
            artifact_md = excluded.artifact_md,
            options_json = excluded.options_json,
            correct_indices_json = excluded.correct_indices_json,
            rationales_json = excluded.rationales_json,
            is_unscored_eligible = excluded.is_unscored_eligible,
            source = excluded.source
    """
    with conn:
        for q in questions:
            if q.id in existing:
                updated += 1
            else:
                inserted += 1
                existing.add(q.id)
            conn.execute(
                sql,
                (
                    q.id,
                    q.domain,
                    q.skill,
                    q.difficulty,
                    q.select_count,
                    q.stem_md,
                    q.artifact_md,
                    _compact_json(q.options),
                    _compact_json(q.correct_indices),
                    _compact_json(q.rationales),
                    int(q.is_unscored_eligible),
                    q.source,
                    q.created_at,
                ),
            )
    return (inserted, updated)


def get_question(conn: sqlite3.Connection, question_id: str) -> Question | None:
    row = conn.execute("SELECT * FROM questions WHERE id = ?", (question_id,)).fetchone()
    return _row_to_question(row) if row is not None else None


def list_questions(
    conn: sqlite3.Connection,
    *,
    domains: Sequence[str] | None = None,
    skills: Sequence[str] | None = None,
    difficulties: Sequence[str] | None = None,
    source: str | None = None,
    unscored_eligible_only: bool = False,
) -> list[Question]:
    """List questions matching optional filter criteria."""
    clauses: list[str] = []
    params: list[object] = []

    if domains:
        placeholders = ",".join("?" for _ in domains)
        clauses.append(f"domain IN ({placeholders})")
        params.extend(domains)
    if skills:
        placeholders = ",".join("?" for _ in skills)
        clauses.append(f"skill IN ({placeholders})")
        params.extend(skills)
    if difficulties:
        placeholders = ",".join("?" for _ in difficulties)
        clauses.append(f"difficulty IN ({placeholders})")
        params.extend(difficulties)
    if source:
        clauses.append("source = ?")
        params.append(source)
    if unscored_eligible_only:
        clauses.append("is_unscored_eligible = 1")

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"SELECT * FROM questions {where} ORDER BY domain, skill, id",
        params,
    ).fetchall()
    return [_row_to_question(row) for row in rows]


def count_questions_by_domain(conn: sqlite3.Connection) -> dict[str, int]:
    rows = conn.execute("SELECT domain, COUNT(*) AS cnt FROM questions GROUP BY domain").fetchall()
    return {row["domain"]: int(row["cnt"]) for row in rows}


def delete_question(conn: sqlite3.Connection, question_id: str) -> bool:
    with conn:
        cur = conn.execute("DELETE FROM questions WHERE id = ?", (question_id,))
    return cur.rowcount > 0


def create_session(conn: sqlite3.Connection, session: SessionRecord) -> SessionRecord:
    with conn:
        conn.execute(
            """
            INSERT INTO sessions (
                id, mode, started_at, completed_at, time_limit_sec, scaled_score, passed
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session.id,
                session.mode,
                session.started_at,
                session.completed_at,
                session.time_limit_sec,
                session.scaled_score,
                None if session.passed is None else int(session.passed),
            ),
        )
    return session


def complete_session(
    conn: sqlite3.Connection,
    session_id: str,
    *,
    completed_at: str,
    scaled_score: int | None = None,
    passed: bool | None = None,
) -> None:
    with conn:
        conn.execute(
            """
            UPDATE sessions
            SET completed_at = ?, scaled_score = ?, passed = ?
            WHERE id = ?
            """,
            (
                completed_at,
                scaled_score,
                None if passed is None else int(passed),
                session_id,
            ),
        )


def get_session(conn: sqlite3.Connection, session_id: str) -> SessionRecord | None:
    row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    return _row_to_session(row) if row is not None else None


def list_sessions(
    conn: sqlite3.Connection,
    *,
    mode: SessionMode | None = None,
    completed_only: bool = False,
) -> list[SessionRecord]:
    clauses: list[str] = []
    params: list[object] = []
    if mode is not None:
        clauses.append("mode = ?")
        params.append(mode)
    if completed_only:
        clauses.append("completed_at IS NOT NULL")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"SELECT * FROM sessions {where} ORDER BY started_at ASC",
        params,
    ).fetchall()
    return [_row_to_session(row) for row in rows]


def record_attempt(conn: sqlite3.Connection, attempt: AttemptRecord) -> AttemptRecord:
    with conn:
        conn.execute(
            """
            INSERT INTO attempts (
                id, session_id, question_id, is_scored,
                selected_indices_json, is_correct, flagged, time_spent_sec
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                attempt.id,
                attempt.session_id,
                attempt.question_id,
                int(attempt.is_scored),
                _compact_json(sorted(attempt.selected_indices)),
                int(attempt.is_correct),
                int(attempt.flagged),
                float(attempt.time_spent_sec),
            ),
        )
    return attempt


def list_attempts(
    conn: sqlite3.Connection,
    *,
    session_id: str | None = None,
    question_id: str | None = None,
) -> list[AttemptRecord]:
    clauses: list[str] = []
    params: list[object] = []
    if session_id is not None:
        clauses.append("session_id = ?")
        params.append(session_id)
    if question_id is not None:
        clauses.append("question_id = ?")
        params.append(question_id)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"SELECT * FROM attempts {where} ORDER BY rowid ASC",
        params,
    ).fetchall()
    return [_row_to_attempt(row) for row in rows]


def get_review_state(
    conn: sqlite3.Connection,
    question_id: str,
) -> ReviewStateRecord | None:
    row = conn.execute(
        "SELECT * FROM review_state WHERE question_id = ?",
        (question_id,),
    ).fetchone()
    return _row_to_review_state(row) if row is not None else None


def upsert_review_state(
    conn: sqlite3.Connection,
    state: ReviewStateRecord,
) -> ReviewStateRecord:
    with conn:
        conn.execute(
            """
            INSERT INTO review_state (
                question_id, consecutive_correct, last_correct_session_id,
                last_seen_at, next_due_at, status
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(question_id) DO UPDATE SET
                consecutive_correct = excluded.consecutive_correct,
                last_correct_session_id = excluded.last_correct_session_id,
                last_seen_at = excluded.last_seen_at,
                next_due_at = excluded.next_due_at,
                status = excluded.status
            """,
            (
                state.question_id,
                state.consecutive_correct,
                state.last_correct_session_id,
                state.last_seen_at,
                state.next_due_at,
                state.status,
            ),
        )
    return state


def list_review_states(
    conn: sqlite3.Connection,
    *,
    status: str | None = None,
) -> list[ReviewStateRecord]:
    if status is not None:
        rows = conn.execute(
            "SELECT * FROM review_state WHERE status = ? "
            "ORDER BY next_due_at ASC, last_seen_at ASC",
            (status,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM review_state ORDER BY status ASC, next_due_at ASC"
        ).fetchall()
    return [_row_to_review_state(row) for row in rows]


def _row_to_note(row: sqlite3.Row) -> NoteRecord:
    return NoteRecord(
        id=row["id"],
        scope_type=row["scope_type"],
        domain=row["domain"],
        skill=row["skill"],
        question_id=row["question_id"],
        title=row["title"],
        body_md=row["body_md"],
        updated_at=row["updated_at"],
    )


def upsert_note(conn: sqlite3.Connection, note: NoteRecord) -> NoteRecord:
    """Insert or update a personal Markdown note by ID."""
    with conn:
        conn.execute(
            """
            INSERT INTO notes (
                id, scope_type, domain, skill, question_id, title, body_md, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                scope_type = excluded.scope_type,
                domain = excluded.domain,
                skill = excluded.skill,
                question_id = excluded.question_id,
                title = excluded.title,
                body_md = excluded.body_md,
                updated_at = excluded.updated_at
            """,
            (
                note.id,
                note.scope_type,
                note.domain,
                note.skill,
                note.question_id,
                note.title.strip(),
                note.body_md,
                note.updated_at,
            ),
        )
    return note


def get_note(conn: sqlite3.Connection, note_id: str) -> NoteRecord | None:
    row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    return _row_to_note(row) if row is not None else None


def get_question_note(conn: sqlite3.Connection, question_id: str) -> NoteRecord | None:
    """Return the personal note attached to a specific question, if any."""
    row = conn.execute(
        "SELECT * FROM notes WHERE scope_type = 'question' AND question_id = ? "
        "ORDER BY updated_at DESC LIMIT 1",
        (question_id,),
    ).fetchone()
    return _row_to_note(row) if row is not None else None


def list_notes(
    conn: sqlite3.Connection,
    *,
    scope_type: NoteScope | None = None,
    domain: str | None = None,
    skill: str | None = None,
    question_id: str | None = None,
    search: str | None = None,
) -> list[NoteRecord]:
    """List personal notes matching optional filters, newest updated first."""
    clauses: list[str] = []
    params: list[object] = []

    if scope_type is not None:
        clauses.append("scope_type = ?")
        params.append(scope_type)
    if domain is not None:
        clauses.append("domain = ?")
        params.append(domain)
    if skill is not None:
        clauses.append("skill = ?")
        params.append(skill)
    if question_id is not None:
        clauses.append("question_id = ?")
        params.append(question_id)
    if search and search.strip():
        like = f"%{search.strip().lower()}%"
        clauses.append("(LOWER(title) LIKE ? OR LOWER(body_md) LIKE ?)")
        params.extend([like, like])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"SELECT * FROM notes {where} ORDER BY updated_at DESC, id ASC",
        params,
    ).fetchall()
    return [_row_to_note(row) for row in rows]


def delete_note(conn: sqlite3.Connection, note_id: str) -> bool:
    with conn:
        cur = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    return cur.rowcount > 0
