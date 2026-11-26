"""Weak-spot spaced-repetition review queue prioritized by Blueprint Weight * Domain Error Rate."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from ccdvf_prep.blueprint import load_taxonomy
from ccdvf_prep.db.repository import (
    get_review_state,
    list_attempts,
    list_questions,
    list_review_states,
    upsert_review_state,
)
from ccdvf_prep.models import Question, ReviewStateRecord, utc_now_iso

MASTERY_CONSECUTIVE_REQUIRED = 2
DEFAULT_UNATTEMPTED_ERROR_RATE = 0.5


@dataclass(frozen=True)
class DomainPriority:
    domain_id: str
    domain_name: str
    weight: float
    error_rate: float
    impact_score: float
    active_count: int


@dataclass(frozen=True)
class ReviewQueueItem:
    question: Question
    state: ReviewStateRecord
    domain_impact_score: float
    domain_error_rate: float


def _add_hours_iso(now_iso: str, hours: int) -> str:
    dt = datetime.strptime(now_iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    return (dt + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def update_review_state_for_attempt(
    conn: sqlite3.Connection,
    *,
    question_id: str,
    session_id: str,
    is_correct: bool,
    flagged: bool = False,
    now_iso: str | None = None,
) -> ReviewStateRecord | None:
    """Update spaced-repetition review_state after an attempt.

    Rules (PRD Section 3.1.3 & AGENTS.md):
    - Missed items enter/remain in the active queue with consecutive_correct = 0.
    - Flagged items enter/remain in the active queue (preserving progress if answered correctly,
      or resetting to 0 if missed).
    - Active items answered correctly in a *different* session from `last_correct_session_id`
      increment `consecutive_correct`; reaching 2 transitions status to 'mastered'.
    - Two correct answers in the same session do NOT increment mastery twice.
    """
    timestamp = now_iso or utc_now_iso()
    existing = get_review_state(conn, question_id)

    if not is_correct:
        state = ReviewStateRecord(
            question_id=question_id,
            consecutive_correct=0,
            last_correct_session_id=None,
            last_seen_at=timestamp,
            next_due_at=timestamp,
            status="active",
        )
        return upsert_review_state(conn, state)

    if flagged:
        # Flagged items are always queued for review even if answered correctly.
        if existing is None or existing.status == "mastered":
            state = ReviewStateRecord(
                question_id=question_id,
                consecutive_correct=0,
                last_correct_session_id=None,
                last_seen_at=timestamp,
                next_due_at=timestamp,
                status="active",
            )
        else:
            state = ReviewStateRecord(
                question_id=question_id,
                consecutive_correct=existing.consecutive_correct,
                last_correct_session_id=existing.last_correct_session_id,
                last_seen_at=timestamp,
                next_due_at=timestamp,
                status="active",
            )
        return upsert_review_state(conn, state)

    # Correct and not flagged: only update if already active in review_state.
    if existing is None or existing.status != "active":
        return existing

    # Enforce separate-session spacing for consecutive correct answers.
    if existing.last_correct_session_id == session_id:
        state = ReviewStateRecord(
            question_id=question_id,
            consecutive_correct=existing.consecutive_correct,
            last_correct_session_id=existing.last_correct_session_id,
            last_seen_at=timestamp,
            next_due_at=existing.next_due_at,
            status="active",
        )
        return upsert_review_state(conn, state)

    new_streak = existing.consecutive_correct + 1
    if new_streak >= MASTERY_CONSECUTIVE_REQUIRED:
        state = ReviewStateRecord(
            question_id=question_id,
            consecutive_correct=new_streak,
            last_correct_session_id=session_id,
            last_seen_at=timestamp,
            next_due_at=None,
            status="mastered",
        )
    else:
        state = ReviewStateRecord(
            question_id=question_id,
            consecutive_correct=new_streak,
            last_correct_session_id=session_id,
            last_seen_at=timestamp,
            next_due_at=_add_hours_iso(timestamp, hours=24),
            status="active",
        )
    return upsert_review_state(conn, state)


def compute_domain_priorities(conn: sqlite3.Connection) -> list[DomainPriority]:
    """Compute Blueprint Weight * Domain Error Rate for all 8 domains, highest impact first."""
    taxonomy = load_taxonomy()
    questions_by_id = {q.id: q for q in list_questions(conn)}
    attempts = list_attempts(conn)
    active_states = list_review_states(conn, status="active")

    totals: dict[str, int] = {d.id: 0 for d in taxonomy}
    errors: dict[str, int] = {d.id: 0 for d in taxonomy}
    active_counts: dict[str, int] = {d.id: 0 for d in taxonomy}

    for a in attempts:
        q = questions_by_id.get(a.question_id)
        if q is None or q.domain not in totals:
            continue
        totals[q.domain] += 1
        if not a.is_correct:
            errors[q.domain] += 1

    for st in active_states:
        q = questions_by_id.get(st.question_id)
        if q is not None and q.domain in active_counts:
            active_counts[q.domain] += 1

    priorities: list[DomainPriority] = []
    for d in taxonomy:
        err_rate = (
            (errors[d.id] / totals[d.id]) if totals[d.id] > 0 else DEFAULT_UNATTEMPTED_ERROR_RATE
        )
        impact = d.weight * err_rate
        priorities.append(
            DomainPriority(
                domain_id=d.id,
                domain_name=d.name,
                weight=d.weight,
                error_rate=err_rate,
                impact_score=impact,
                active_count=active_counts[d.id],
            )
        )

    priorities.sort(key=lambda p: (-p.impact_score, -p.weight, p.domain_id))
    return priorities


def get_prioritized_review_queue(
    conn: sqlite3.Connection,
    *,
    limit: int | None = None,
) -> list[ReviewQueueItem]:
    """Return active weak-spot questions ordered by highest Blueprint Weight * Error Rate."""
    priorities = {p.domain_id: p for p in compute_domain_priorities(conn)}
    questions_by_id = {q.id: q for q in list_questions(conn)}
    active_states = list_review_states(conn, status="active")

    items: list[ReviewQueueItem] = []
    for st in active_states:
        q = questions_by_id.get(st.question_id)
        if q is None:
            continue
        p = priorities[q.domain]
        items.append(
            ReviewQueueItem(
                question=q,
                state=st,
                domain_impact_score=p.impact_score,
                domain_error_rate=p.error_rate,
            )
        )

    items.sort(
        key=lambda item: (
            -item.domain_impact_score,
            item.state.consecutive_correct,
            item.state.next_due_at or "",
            item.state.last_seen_at or "",
            item.question.id,
        )
    )
    if limit is not None:
        return items[:limit]
    return items
