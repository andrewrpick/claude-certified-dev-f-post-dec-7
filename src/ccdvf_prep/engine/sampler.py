"""Post-Dec 7 blueprint-weighted 70-question mock exam sampler (60 scored + 10 unscored)."""

from __future__ import annotations

import random
import sqlite3
from dataclasses import dataclass

from ccdvf_prep.blueprint import SCORED_ITEMS, TOTAL_ITEMS, UNSCORED_ITEMS, load_taxonomy
from ccdvf_prep.db.repository import list_questions
from ccdvf_prep.models import Question


@dataclass(frozen=True)
class MockExamItem:
    """A single positioned question in a mock exam (is_scored hidden until submission)."""

    position: int
    question: Question
    is_scored: bool


@dataclass(frozen=True)
class DomainAvailability:
    domain_id: str
    domain_name: str
    required_scored: int
    available: int

    @property
    def shortfall(self) -> int:
        return max(0, self.required_scored - self.available)


@dataclass(frozen=True)
class MockReadiness:
    is_ready: bool
    domain_status: tuple[DomainAvailability, ...]
    total_available: int
    unscored_eligible_remaining: int
    unscored_shortfall: int


class InsufficientQuestionsError(ValueError):
    """Raised when the question bank lacks items for a valid 70-item post-Dec 7 mock."""

    def __init__(self, readiness: MockReadiness) -> None:
        self.readiness = readiness
        parts: list[str] = []
        for ds in readiness.domain_status:
            if ds.shortfall > 0:
                parts.append(
                    f"{ds.domain_id}: need {ds.required_scored}, have {ds.available} "
                    f"(short {ds.shortfall})"
                )
        if readiness.unscored_shortfall > 0:
            parts.append(
                f"unscored pool: need {UNSCORED_ITEMS} extra unscored-eligible items after "
                f"selecting {SCORED_ITEMS} scored items, "
                f"have {readiness.unscored_eligible_remaining}"
            )
        super().__init__(
            "Insufficient questions to assemble a 70-item mock exam: " + "; ".join(parts)
        )


def check_mock_readiness(conn: sqlite3.Connection) -> MockReadiness:
    """Evaluate whether the database can supply 60 scored + 10 distinct unscored items."""
    taxonomy = load_taxonomy()
    all_questions = list_questions(conn)
    by_domain: dict[str, list[Question]] = {d.id: [] for d in taxonomy}
    for q in all_questions:
        if q.domain in by_domain:
            by_domain[q.domain].append(q)

    domain_statuses: list[DomainAvailability] = []
    # Maximum number of unscored-eligible items that can remain after picking required scored items.
    # For each domain, if we prioritize picking non-unscored-eligible items for the scored slots,
    # at most `min(len(unscored_eligible), total_in_domain - required_scored)` remain.
    max_remaining_unscored = 0
    for d in taxonomy:
        domain_items = by_domain[d.id]
        avail = len(domain_items)
        domain_statuses.append(
            DomainAvailability(
                domain_id=d.id,
                domain_name=d.name,
                required_scored=d.scored_item_count,
                available=avail,
            )
        )
        surplus = max(0, avail - d.scored_item_count)
        unscored_in_domain = sum(1 for q in domain_items if q.is_unscored_eligible)
        max_remaining_unscored += min(unscored_in_domain, surplus)

    unscored_shortfall = max(0, UNSCORED_ITEMS - max_remaining_unscored)
    is_ready = all(ds.shortfall == 0 for ds in domain_statuses) and unscored_shortfall == 0
    return MockReadiness(
        is_ready=is_ready,
        domain_status=tuple(domain_statuses),
        total_available=len(all_questions),
        unscored_eligible_remaining=max_remaining_unscored,
        unscored_shortfall=unscored_shortfall,
    )


def sample_mock_exam(
    conn: sqlite3.Connection,
    *,
    rng: random.Random | None = None,
) -> list[MockExamItem]:
    """Sample 60 blueprint-weighted scored items + 10 distinct unscored items, shuffled."""
    readiness = check_mock_readiness(conn)
    if not readiness.is_ready:
        raise InsufficientQuestionsError(readiness)

    generator = rng if rng is not None else random.Random()
    taxonomy = load_taxonomy()
    all_questions = list_questions(conn)
    by_domain: dict[str, list[Question]] = {d.id: [] for d in taxonomy}
    for q in all_questions:
        if q.domain in by_domain:
            by_domain[q.domain].append(q)

    # First reserve 10 distinct unscored-eligible items without violating any domain's
    # required scored count: pick from domains that currently have surplus > 0.
    surplus_by_domain = {d.id: len(by_domain[d.id]) - d.scored_item_count for d in taxonomy}
    unscored_candidates: list[Question] = []
    for d in taxonomy:
        if surplus_by_domain[d.id] > 0:
            eligible = [q for q in by_domain[d.id] if q.is_unscored_eligible]
            generator.shuffle(eligible)
            # Only up to surplus_by_domain[d.id] from this domain can become unscored
            unscored_candidates.extend(eligible[: surplus_by_domain[d.id]])

    if len(unscored_candidates) < UNSCORED_ITEMS:
        raise InsufficientQuestionsError(readiness)

    unscored_selected = generator.sample(unscored_candidates, k=UNSCORED_ITEMS)
    unscored_ids = {q.id for q in unscored_selected}

    scored_selected: list[Question] = []
    for d in taxonomy:
        remaining = [q for q in by_domain[d.id] if q.id not in unscored_ids]
        picked = generator.sample(remaining, k=d.scored_item_count)
        scored_selected.extend(picked)

    combined: list[tuple[Question, bool]] = [(q, True) for q in scored_selected] + [
        (q, False) for q in unscored_selected
    ]
    assert len(combined) == TOTAL_ITEMS
    generator.shuffle(combined)

    return [
        MockExamItem(position=idx + 1, question=q, is_scored=is_scored)
        for idx, (q, is_scored) in enumerate(combined)
    ]
