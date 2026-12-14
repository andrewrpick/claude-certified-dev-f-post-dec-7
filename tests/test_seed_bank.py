"""Validation tests for the bundled post-Dec 7 seed bank."""

from __future__ import annotations

import random
import sqlite3

from ccdvf_prep.blueprint import (
    DEFAULT_SEED_BANK_DIR,
    SCORED_ITEMS,
    TOTAL_ITEMS,
    UNSCORED_ITEMS,
    load_taxonomy,
)
from ccdvf_prep.db import create_session, list_questions, record_attempt
from ccdvf_prep.engine import (
    check_mock_readiness,
    count_mock_overlap,
    get_mock_seen_question_ids,
    sample_mock_exam,
)
from ccdvf_prep.io import import_bank_directory
from ccdvf_prep.models import AttemptRecord, SessionRecord

SEED_BANK_SIZE = 236


def test_seed_bank_validates_and_covers_all_24_skills(mem_db: sqlite3.Connection) -> None:
    assert DEFAULT_SEED_BANK_DIR.exists(), "data/banks/seed_v1/ must exist"
    summary = import_bank_directory(mem_db, DEFAULT_SEED_BANK_DIR)
    assert summary.total == SEED_BANK_SIZE
    assert summary.inserted == SEED_BANK_SIZE

    questions = list_questions(mem_db)
    assert len(questions) == SEED_BANK_SIZE

    # The three official sample questions from the Exam Guide v1.1 are included
    assert sum(1 for q in questions if q.source == "official-sample") == 3

    # All 8 domains and all 24 skills must have coverage
    taxonomy = load_taxonomy()
    covered_pairs = {(q.domain, q.skill) for q in questions}
    for d in taxonomy:
        for s in d.skills:
            assert (d.id, s.id) in covered_pairs, f"Missing seed coverage for {d.id}.{s.id}"

    # Ensure both single-select and multi-select items exist
    multi_select = [q for q in questions if q.select_count > 1]
    assert len(multi_select) >= 25


def test_seed_bank_supports_three_non_overlapping_full_mocks(mem_db: sqlite3.Connection) -> None:
    """Three mocks taken in sequence share no items, because the sampler prefers unseen items."""
    import_bank_directory(mem_db, DEFAULT_SEED_BANK_DIR)
    rng = random.Random(20261207)
    seen_ids: set[str] = set()

    for mock_idx in range(3):
        readiness = check_mock_readiness(mem_db)
        assert readiness.is_ready, f"Bank not ready for mock #{mock_idx + 1}: {readiness}"
        items = sample_mock_exam(mem_db, rng=rng)
        assert len(items) == TOTAL_ITEMS
        assert sum(1 for item in items if item.is_scored) == SCORED_ITEMS
        assert sum(1 for item in items if not item.is_scored) == UNSCORED_ITEMS
        assert count_mock_overlap(items, get_mock_seen_question_ids(mem_db)) == 0

        mock_ids = {item.question.id for item in items}
        assert seen_ids.isdisjoint(mock_ids)
        seen_ids.update(mock_ids)
        _record_mock(mem_db, f"mock_{mock_idx}", items)

    assert len(seen_ids) == 3 * TOTAL_ITEMS

    # A fourth mock still samples, reusing seen items only where it must
    items = sample_mock_exam(mem_db, rng=rng)
    overlap = count_mock_overlap(items, get_mock_seen_question_ids(mem_db))
    assert overlap == TOTAL_ITEMS - (SEED_BANK_SIZE - 3 * TOTAL_ITEMS)


def _record_mock(conn: sqlite3.Connection, session_id: str, items: list) -> None:
    create_session(
        conn,
        SessionRecord(id=session_id, mode="mock", started_at="2026-12-08T10:00:00Z"),
    )
    for item in items:
        record_attempt(
            conn,
            AttemptRecord(
                id=f"{session_id}_{item.position}",
                session_id=session_id,
                question_id=item.question.id,
                is_scored=item.is_scored,
                selected_indices=[0],
                is_correct=False,
            ),
        )


def test_seed_bank_has_no_option_length_cue(mem_db: sqlite3.Connection) -> None:
    """The correct option must not be predictable from its length.

    A test-taker who always picks the longest option(s) must not do better than
    chance, and correct options must not be systematically longer than wrong ones.
    """
    import_bank_directory(mem_db, DEFAULT_SEED_BANK_DIR)
    questions = list_questions(mem_db)

    longest_hits = 0
    clearly_longest = 0
    ratios: list[float] = []
    for q in questions:
        lengths = [len(opt) for opt in q.options]
        correct = set(q.correct_indices)
        ranked = sorted(range(len(lengths)), key=lambda i: (-lengths[i], i))
        if set(ranked[: q.select_count]) == correct:
            longest_hits += 1
        wrong = [lengths[i] for i in range(len(lengths)) if i not in correct]
        right = [lengths[i] for i in correct]
        mean_right = sum(right) / len(right)
        mean_wrong = sum(wrong) / len(wrong)
        ratios.append(mean_right / mean_wrong)
        if min(right) >= 1.15 * max(wrong):
            clearly_longest += 1

    n = len(questions)
    assert longest_hits / n <= 0.35, f"pick-longest scores {longest_hits}/{n}"
    assert clearly_longest / n <= 0.05, f"{clearly_longest}/{n} items have a clearly longest key"
    mean_ratio = sum(ratios) / n
    assert 0.9 <= mean_ratio <= 1.1, f"mean correct/wrong length ratio is {mean_ratio:.2f}"
