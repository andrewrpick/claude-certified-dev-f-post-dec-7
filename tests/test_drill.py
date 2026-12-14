"""Unit tests for Domain & Skill Drill filtering, sampling, and exact-match grading."""

from __future__ import annotations

import random
import sqlite3

import pytest

from ccdvf_prep.engine import grade_response, sample_drill_questions
from tests.conftest import make_question, populate_mock_capable_db


def test_grade_single_and_exact_count_multi_select() -> None:
    q_single = make_question(qid="gs1", select_count=1, correct_indices=[2])
    assert grade_response(q_single, [2]) is True
    assert grade_response(q_single, [1]) is False
    assert grade_response(q_single, [2, 3]) is False

    q_multi = make_question(
        qid="gm1",
        select_count=2,
        options=["A", "B", "C", "D", "E"],
        rationales=["rA", "rB", "rC", "rD", "rE"],
        correct_indices=[1, 3],
    )
    assert grade_response(q_multi, [3, 1]) is True
    assert grade_response(q_multi, [1]) is False
    assert grade_response(q_multi, [1, 3, 4]) is False
    assert grade_response(q_multi, [1, 1]) is False


def test_sample_drill_questions_filtering_and_lengths(mem_db: sqlite3.Connection) -> None:
    populate_mock_capable_db(mem_db, extra_per_domain=4)

    sample_10 = sample_drill_questions(
        mem_db,
        domains=["applications_and_integration"],
        length=10,
        rng=random.Random(42),
    )
    assert len(sample_10) == 10
    assert all(q.domain == "applications_and_integration" for q in sample_10)

    sample_skill_hard = sample_drill_questions(
        mem_db,
        domains=["agents_and_workflows"],
        skills=["agent_pattern_diagnosis"],
        difficulties=["hard"],
        length=5,
        rng=random.Random(7),
    )
    assert len(sample_skill_hard) >= 1
    assert all(
        q.domain == "agents_and_workflows"
        and q.skill == "agent_pattern_diagnosis"
        and q.difficulty == "hard"
        for q in sample_skill_hard
    )

    with pytest.raises(ValueError, match="Drill length"):
        sample_drill_questions(mem_db, length=7)
