"""Unit tests for readiness trend, domain heatmap, and pacing breakdown analytics."""

from __future__ import annotations

import sqlite3

from ccdvf_prep.db import create_session, record_attempt, upsert_questions
from ccdvf_prep.engine import get_domain_heatmap, get_pacing_breakdown, get_readiness_trend
from ccdvf_prep.models import AttemptRecord, SessionRecord
from tests.conftest import make_question


def test_readiness_trend_heatmap_and_pacing_flag(mem_db: sqlite3.Connection) -> None:
    q_app = make_question(
        qid="q_app",
        domain="applications_and_integration",
        skill="messages_api_mechanics",
    )
    q_sec = make_question(
        qid="q_sec",
        domain="security_and_safety",
        skill="prompt_injection_and_jailbreak_defense",
    )
    upsert_questions(mem_db, [q_app, q_sec])

    create_session(
        mem_db,
        SessionRecord(
            id="mock_1",
            mode="mock",
            started_at="2026-12-08T10:00:00Z",
            completed_at="2026-12-08T11:50:00Z",
            time_limit_sec=7200,
            scaled_score=685,
            passed=False,
        ),
    )
    create_session(
        mem_db,
        SessionRecord(
            id="mock_2",
            mode="mock",
            started_at="2026-12-10T10:00:00Z",
            completed_at="2026-12-10T11:40:00Z",
            time_limit_sec=7200,
            scaled_score=805,
            passed=True,
        ),
    )

    # 1 miss + 1 hit on applications_and_integration (50% acc, 120s avg -> red pacing)
    record_attempt(
        mem_db,
        AttemptRecord(
            id="att_1",
            session_id="mock_1",
            question_id="q_app",
            is_scored=True,
            selected_indices=[1],
            is_correct=False,
            time_spent_sec=130.0,
        ),
    )
    record_attempt(
        mem_db,
        AttemptRecord(
            id="att_2",
            session_id="mock_2",
            question_id="q_app",
            is_scored=True,
            selected_indices=[0],
            is_correct=True,
            time_spent_sec=110.0,
        ),
    )
    # 1 hit on security_and_safety (100% acc, 80s avg -> under pacing)
    record_attempt(
        mem_db,
        AttemptRecord(
            id="att_3",
            session_id="mock_2",
            question_id="q_sec",
            is_scored=True,
            selected_indices=[0],
            is_correct=True,
            time_spent_sec=80.0,
        ),
    )

    trend = get_readiness_trend(mem_db)
    assert len(trend) == 2
    assert [p.scaled_score for p in trend] == [685, 805]
    assert [p.passed for p in trend] == [False, True]

    heatmap = {row.domain_id: row for row in get_domain_heatmap(mem_db)}
    assert heatmap["applications_and_integration"].accuracy_pct == 50.0
    assert heatmap["applications_and_integration"].weighted_score_gap == 0.20 * 0.5
    assert heatmap["security_and_safety"].accuracy_pct == 100.0
    assert heatmap["security_and_safety"].weighted_score_gap == 0.0
    assert heatmap["claude_code"].attempts_count == 0
    assert heatmap["claude_code"].accuracy_pct is None

    pacing = get_pacing_breakdown(mem_db)
    assert pacing.total_attempts == 3
    assert pacing.overall_exceeds_budget is True  # (130 + 110 + 80) / 3 = 106.67 > 103
    by_dom = {r.domain_id: r for r in pacing.by_domain}
    assert by_dom["applications_and_integration"].exceeds_budget is True
    assert by_dom["security_and_safety"].exceeds_budget is False
