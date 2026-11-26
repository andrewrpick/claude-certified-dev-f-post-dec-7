"""Domain & Skill Drill filtering, sampling, and exact-match response grading."""

from __future__ import annotations

import random
import sqlite3
from collections.abc import Sequence

from ccdvf_prep.db.repository import list_questions
from ccdvf_prep.models import Question

VALID_DRILL_LENGTHS = (5, 10, 20)


def grade_response(question: Question, selected_indices: Sequence[int]) -> bool:
    """Grade single- or multi-select answers strictly against question.correct_indices."""
    unique_selected = sorted(set(selected_indices))
    if len(unique_selected) != len(selected_indices):
        return False
    if len(unique_selected) != question.select_count:
        return False
    return unique_selected == question.correct_indices


def sample_drill_questions(
    conn: sqlite3.Connection,
    *,
    domains: Sequence[str] | None = None,
    skills: Sequence[str] | None = None,
    difficulties: Sequence[str] | None = None,
    length: int = 10,
    rng: random.Random | None = None,
) -> list[Question]:
    """Sample up to `length` filtered questions for a Domain & Skill Drill session."""
    if length not in VALID_DRILL_LENGTHS:
        raise ValueError(f"Drill length must be one of {VALID_DRILL_LENGTHS}, got {length}.")

    pool = list_questions(
        conn,
        domains=domains,
        skills=skills,
        difficulties=difficulties,
    )
    if not pool:
        return []

    generator = rng if rng is not None else random.Random()
    if len(pool) <= length:
        shuffled = list(pool)
        generator.shuffle(shuffled)
        return shuffled

    return generator.sample(pool, k=length)
