"""Unit tests for the 70-question weighted mock sampler and 100-1000 scaled scoring engine."""

from __future__ import annotations

import random
import sqlite3
from collections import Counter

import pytest

from ccdvf_prep.blueprint import SCORED_ITEMS, TOTAL_ITEMS, UNSCORED_ITEMS, load_taxonomy
from ccdvf_prep.db import upsert_questions
from ccdvf_prep.engine import (
    InsufficientQuestionsError,
    check_mock_readiness,
    compute_scaled_score,
    evaluate_mock_attempts,
    sample_mock_exam,
)
from ccdvf_prep.models import AttemptRecord
from tests.conftest import make_question, populate_mock_capable_db


def test_mock_sampler_enforces_exact_post_dec_7_weights_and_unscored_split(
    mem_db: sqlite3.Connection,
) -> None:
    populate_mock_capable_db(mem_db, extra_per_domain=3)
    readiness = check_mock_readiness(mem_db)
    assert readiness.is_ready is True

    items = sample_mock_exam(mem_db, rng=random.Random(1234))
    assert len(items) == TOTAL_ITEMS

    # All 70 question IDs must be unique
    ids = [item.question.id for item in items]
    assert len(set(ids)) == TOTAL_ITEMS

    scored = [item for item in items if item.is_scored]
    unscored = [item for item in items if not item.is_scored]
    assert len(scored) == SCORED_ITEMS
    assert len(unscored) == UNSCORED_ITEMS
    assert all(item.question.is_unscored_eligible for item in unscored)

    # Exact scored item count per domain
    counts_by_domain = Counter(item.question.domain for item in scored)
    for d in load_taxonomy():
        assert counts_by_domain[d.id] == d.scored_item_count


def test_mock_sampler_raises_with_clear_shortfall_details(mem_db: sqlite3.Connection) -> None:
    upsert_questions(mem_db, [make_question(qid="only_one")])
    readiness = check_mock_readiness(mem_db)
    assert readiness.is_ready is False
    with pytest.raises(InsufficientQuestionsError, match="applications_and_integration"):
        sample_mock_exam(mem_db)


def test_scaled_score_boundaries_and_pass_threshold() -> None:
    assert compute_scaled_score(0, 60) == 100
    assert compute_scaled_score(60, 60) == 1000
    assert compute_scaled_score(41, 60) == 715  # Fail (< 720)
    assert compute_scaled_score(42, 60) == 730  # Pass (>= 720)
    assert compute_scaled_score(47, 60) == 805  # Meets >= 800 readiness goal


def test_unscored_items_never_affect_scaled_score(mem_db: sqlite3.Connection) -> None:
    questions = populate_mock_capable_db(mem_db, extra_per_domain=3)
    questions_by_id = {q.id: q for q in questions}
    items = sample_mock_exam(mem_db, rng=random.Random(99))

    # Scenario A: 42/60 scored correct, 0/10 unscored correct
    scored_seen = 0
    attempts_a: list[AttemptRecord] = []
    attempts_b: list[AttemptRecord] = []
    for idx, item in enumerate(items):
        if item.is_scored:
            is_correct = scored_seen < 42
            scored_seen += 1
            corr_a = is_correct
            corr_b = is_correct
        else:
            corr_a = False
            corr_b = True  # All 10 unscored correct in B

        attempts_a.append(
            AttemptRecord(
                id=f"a_{idx}",
                session_id="s_a",
                question_id=item.question.id,
                is_scored=item.is_scored,
                selected_indices=[0],
                is_correct=corr_a,
                flagged=False,
                time_spent_sec=90.0,
            )
        )
        attempts_b.append(
            AttemptRecord(
                id=f"b_{idx}",
                session_id="s_b",
                question_id=item.question.id,
                is_scored=item.is_scored,
                selected_indices=[0],
                is_correct=corr_b,
                flagged=False,
                time_spent_sec=110.0,
            )
        )

    eval_a = evaluate_mock_attempts(attempts_a, questions_by_id)
    eval_b = evaluate_mock_attempts(attempts_b, questions_by_id)

    assert eval_a.scaled_score == 730
    assert eval_b.scaled_score == 730
    assert eval_a.passed is True
    assert eval_a.unscored_correct == 0
    assert eval_b.unscored_correct == 10
    assert eval_a.exceeds_pace_budget is False
    assert eval_b.exceeds_pace_budget is True
