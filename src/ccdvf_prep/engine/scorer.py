"""Simulated scaled scoring (100-1000, pass >= 720) and mock result breakdown."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from ccdvf_prep.blueprint import (
    MAX_SCALED_SCORE,
    MIN_SCALED_SCORE,
    PASSING_SCORE,
    SCORED_ITEMS,
    TARGET_PACE_SEC,
    load_taxonomy,
)
from ccdvf_prep.models import AttemptRecord, Question


@dataclass(frozen=True)
class DomainMockBreakdown:
    domain_id: str
    domain_name: str
    weight: float
    scored_correct: int
    scored_total: int
    accuracy: float
    avg_time_sec: float
    exceeds_pace_budget: bool


@dataclass(frozen=True)
class MockEvaluation:
    scaled_score: int
    passed: bool
    scored_correct: int
    scored_total: int
    unscored_correct: int
    unscored_total: int
    total_time_sec: float
    avg_time_sec: float
    exceeds_pace_budget: bool
    domain_breakdown: tuple[DomainMockBreakdown, ...]


def compute_scaled_score(scored_correct: int, scored_total: int = SCORED_ITEMS) -> int:
    """Map raw scored-item accuracy linearly onto the 100-1,000 simulated exam scale.

    This is an ESTIMATE, not the official score. The real exam is criterion-referenced:
    Anthropic does not publish its raw-to-scaled conversion, which can weight items and
    differ between exam forms. With this linear mapping, the 720 pass mark corresponds
    to 42/60 correct (70%) scored items. Treat a simulated 720-760 as borderline.
    """
    if scored_total <= 0:
        raise ValueError("scored_total must be positive.")
    if scored_correct < 0 or scored_correct > scored_total:
        raise ValueError(f"scored_correct ({scored_correct}) must be within [0, {scored_total}].")
    raw = MIN_SCALED_SCORE + round(
        (MAX_SCALED_SCORE - MIN_SCALED_SCORE) * (scored_correct / scored_total)
    )
    return max(MIN_SCALED_SCORE, min(MAX_SCALED_SCORE, raw))


def evaluate_mock_attempts(
    attempts: Sequence[AttemptRecord],
    questions_by_id: Mapping[str, Question],
) -> MockEvaluation:
    """Evaluate a completed mock session strictly using the 60 scored items for scaled_score."""
    scored_attempts = [a for a in attempts if a.is_scored]
    unscored_attempts = [a for a in attempts if not a.is_scored]

    scored_total = len(scored_attempts)
    scored_correct = sum(1 for a in scored_attempts if a.is_correct)
    unscored_total = len(unscored_attempts)
    unscored_correct = sum(1 for a in unscored_attempts if a.is_correct)

    scaled_score = compute_scaled_score(scored_correct, scored_total) if scored_total > 0 else 100
    passed = scaled_score >= PASSING_SCORE

    total_time_sec = sum(a.time_spent_sec for a in attempts)
    avg_time_sec = total_time_sec / len(attempts) if attempts else 0.0

    taxonomy = load_taxonomy()
    domain_rows: list[DomainMockBreakdown] = []
    for d in taxonomy:
        domain_scored = [
            a
            for a in scored_attempts
            if a.question_id in questions_by_id and questions_by_id[a.question_id].domain == d.id
        ]
        domain_all = [
            a
            for a in attempts
            if a.question_id in questions_by_id and questions_by_id[a.question_id].domain == d.id
        ]
        d_total = len(domain_scored)
        d_correct = sum(1 for a in domain_scored if a.is_correct)
        d_acc = (d_correct / d_total) if d_total > 0 else 0.0
        d_avg_time = (
            sum(a.time_spent_sec for a in domain_all) / len(domain_all) if domain_all else 0.0
        )
        domain_rows.append(
            DomainMockBreakdown(
                domain_id=d.id,
                domain_name=d.name,
                weight=d.weight,
                scored_correct=d_correct,
                scored_total=d_total,
                accuracy=d_acc,
                avg_time_sec=d_avg_time,
                exceeds_pace_budget=d_avg_time > TARGET_PACE_SEC,
            )
        )

    return MockEvaluation(
        scaled_score=scaled_score,
        passed=passed,
        scored_correct=scored_correct,
        scored_total=scored_total,
        unscored_correct=unscored_correct,
        unscored_total=unscored_total,
        total_time_sec=total_time_sec,
        avg_time_sec=avg_time_sec,
        exceeds_pace_budget=avg_time_sec > TARGET_PACE_SEC,
        domain_breakdown=tuple(domain_rows),
    )
