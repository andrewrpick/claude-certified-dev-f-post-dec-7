"""Pure-Python exam engine logic (drill, weighted mock sampler, scoring, analytics, review)."""

from ccdvf_prep.engine.analytics import (
    DomainHeatmapRow,
    DomainPacingRow,
    PacingSummary,
    ReadinessPoint,
    get_domain_heatmap,
    get_pacing_breakdown,
    get_readiness_trend,
)
from ccdvf_prep.engine.drill import VALID_DRILL_LENGTHS, grade_response, sample_drill_questions
from ccdvf_prep.engine.review import (
    MASTERY_CONSECUTIVE_REQUIRED,
    DomainPriority,
    ReviewQueueItem,
    compute_domain_priorities,
    get_prioritized_review_queue,
    update_review_state_for_attempt,
)
from ccdvf_prep.engine.sampler import (
    DomainAvailability,
    InsufficientQuestionsError,
    MockExamItem,
    MockReadiness,
    check_mock_readiness,
    count_mock_overlap,
    get_mock_seen_question_ids,
    sample_mock_exam,
)
from ccdvf_prep.engine.scorer import (
    DomainMockBreakdown,
    MockEvaluation,
    compute_scaled_score,
    evaluate_mock_attempts,
)

__all__ = [
    "DomainAvailability",
    "DomainHeatmapRow",
    "DomainMockBreakdown",
    "DomainPacingRow",
    "DomainPriority",
    "InsufficientQuestionsError",
    "MASTERY_CONSECUTIVE_REQUIRED",
    "MockEvaluation",
    "MockExamItem",
    "MockReadiness",
    "PacingSummary",
    "ReadinessPoint",
    "ReviewQueueItem",
    "VALID_DRILL_LENGTHS",
    "check_mock_readiness",
    "compute_domain_priorities",
    "compute_scaled_score",
    "count_mock_overlap",
    "evaluate_mock_attempts",
    "get_domain_heatmap",
    "get_mock_seen_question_ids",
    "get_pacing_breakdown",
    "get_prioritized_review_queue",
    "get_readiness_trend",
    "grade_response",
    "sample_drill_questions",
    "sample_mock_exam",
    "update_review_state_for_attempt",
]
