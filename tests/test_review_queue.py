"""Unit tests for the weak-spot spaced-repetition review queue."""

from __future__ import annotations

import sqlite3

from ccdvf_prep.db import create_session, get_review_state, record_attempt, upsert_questions
from ccdvf_prep.engine import get_prioritized_review_queue, update_review_state_for_attempt
from ccdvf_prep.models import AttemptRecord, SessionRecord
from tests.conftest import make_question


def test_two_session_mastery_rule_blocks_same_session_double_count(
    mem_db: sqlite3.Connection,
) -> None:
    q = make_question(qid="q_rev_1")
    upsert_questions(mem_db, [q])

    for sid in ("s1", "s2", "s3"):
        create_session(
            mem_db,
            SessionRecord(id=sid, mode="review", started_at="2026-12-08T10:00:00Z"),
        )

    # Miss in s1 -> queued active with 0 consecutive correct
    st1 = update_review_state_for_attempt(
        mem_db,
        question_id="q_rev_1",
        session_id="s1",
        is_correct=False,
        now_iso="2026-12-08T10:05:00Z",
    )
    assert st1 is not None
    assert st1.status == "active"
    assert st1.consecutive_correct == 0

    # Correct in s2 -> consecutive_correct = 1, still active
    st2 = update_review_state_for_attempt(
        mem_db,
        question_id="q_rev_1",
        session_id="s2",
        is_correct=True,
        now_iso="2026-12-09T10:05:00Z",
    )
    assert st2 is not None
    assert st2.status == "active"
    assert st2.consecutive_correct == 1

    # Second correct in the SAME session s2 -> must NOT increment to mastered
    st2_repeat = update_review_state_for_attempt(
        mem_db,
        question_id="q_rev_1",
        session_id="s2",
        is_correct=True,
        now_iso="2026-12-09T10:06:00Z",
    )
    assert st2_repeat is not None
    assert st2_repeat.status == "active"
    assert st2_repeat.consecutive_correct == 1

    # Second correct in a SEPARATE session s3 -> transitions to mastered!
    st3 = update_review_state_for_attempt(
        mem_db,
        question_id="q_rev_1",
        session_id="s3",
        is_correct=True,
        now_iso="2026-12-10T10:05:00Z",
    )
    assert st3 is not None
    assert st3.status == "mastered"
    assert st3.consecutive_correct == 2


def test_flagged_correct_item_enters_active_queue(mem_db: sqlite3.Connection) -> None:
    q = make_question(qid="q_flag")
    upsert_questions(mem_db, [q])
    create_session(
        mem_db,
        SessionRecord(id="s_flag", mode="drill", started_at="2026-12-08T10:00:00Z"),
    )

    update_review_state_for_attempt(
        mem_db,
        question_id="q_flag",
        session_id="s_flag",
        is_correct=True,
        flagged=True,
    )
    st = get_review_state(mem_db, "q_flag")
    assert st is not None
    assert st.status == "active"


def test_queue_prioritizes_blueprint_weight_times_error_rate(mem_db: sqlite3.Connection) -> None:
    # Domain A: applications_and_integration (weight 0.20), 100% error -> impact 0.20
    # Domain B: security_and_safety (weight 0.08), 100% error -> impact 0.08
    # Domain C: agents_and_workflows (weight 0.17), 50% error -> impact 0.085
    q_app = make_question(
        qid="q_app", domain="applications_and_integration", skill="messages_api_mechanics"
    )
    q_sec = make_question(
        qid="q_sec", domain="security_and_safety", skill="prompt_injection_and_jailbreak_defense"
    )
    q_ag1 = make_question(
        qid="q_ag1", domain="agents_and_workflows", skill="agent_pattern_diagnosis"
    )
    q_ag2 = make_question(
        qid="q_ag2", domain="agents_and_workflows", skill="architecture_and_runtime_selection"
    )
    upsert_questions(mem_db, [q_app, q_sec, q_ag1, q_ag2])
    create_session(
        mem_db,
        SessionRecord(id="s1", mode="drill", started_at="2026-12-08T10:00:00Z"),
    )

    attempts = [
        AttemptRecord(
            id="a1", session_id="s1", question_id="q_app", selected_indices=[1], is_correct=False
        ),
        AttemptRecord(
            id="a2", session_id="s1", question_id="q_sec", selected_indices=[1], is_correct=False
        ),
        AttemptRecord(
            id="a3", session_id="s1", question_id="q_ag1", selected_indices=[1], is_correct=False
        ),
        AttemptRecord(
            id="a4", session_id="s1", question_id="q_ag2", selected_indices=[0], is_correct=True
        ),
    ]
    for att in attempts:
        record_attempt(mem_db, att)
        update_review_state_for_attempt(
            mem_db,
            question_id=att.question_id,
            session_id="s1",
            is_correct=att.is_correct,
        )

    queue = get_prioritized_review_queue(mem_db)
    # Expected order: q_app (0.20) -> q_ag1 (0.085) -> q_sec (0.08)
    assert [item.question.id for item in queue] == ["q_app", "q_ag1", "q_sec"]
