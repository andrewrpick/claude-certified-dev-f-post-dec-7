"""Readiness trend, domain heatmap, and pacing breakdown analytics."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from ccdvf_prep.blueprint import TARGET_PACE_SEC, load_taxonomy
from ccdvf_prep.db.repository import list_attempts, list_questions, list_sessions


@dataclass(frozen=True)
class ReadinessPoint:
    session_id: str
    mock_number: int
    completed_at: str
    scaled_score: int
    passed: bool
    avg_time_sec: float


@dataclass(frozen=True)
class DomainHeatmapRow:
    domain_id: str
    domain_name: str
    weight: float
    attempts_count: int
    correct_count: int
    accuracy_pct: float | None
    error_rate: float | None
    weighted_score_gap: float | None


@dataclass(frozen=True)
class DomainPacingRow:
    domain_id: str
    domain_name: str
    attempts_count: int
    avg_time_sec: float | None
    exceeds_budget: bool


@dataclass(frozen=True)
class PacingSummary:
    total_attempts: int
    overall_avg_time_sec: float | None
    overall_exceeds_budget: bool
    by_domain: tuple[DomainPacingRow, ...]


def get_readiness_trend(conn: sqlite3.Connection) -> list[ReadinessPoint]:
    """Return chronological completed mock sessions with scaled score and pacing."""
    mock_sessions = list_sessions(conn, mode="mock", completed_only=True)
    points: list[ReadinessPoint] = []
    for idx, s in enumerate(mock_sessions, start=1):
        if s.scaled_score is None or s.completed_at is None:
            continue
        attempts = list_attempts(conn, session_id=s.id)
        avg_time = sum(a.time_spent_sec for a in attempts) / len(attempts) if attempts else 0.0
        points.append(
            ReadinessPoint(
                session_id=s.id,
                mock_number=idx,
                completed_at=s.completed_at,
                scaled_score=s.scaled_score,
                passed=bool(s.passed),
                avg_time_sec=avg_time,
            )
        )
    return points


def get_domain_heatmap(
    conn: sqlite3.Connection,
    *,
    mode: str | None = None,
) -> list[DomainHeatmapRow]:
    """Compute per-domain accuracy, attempt volume, and weighted score gap (weight * error_rate)."""
    taxonomy = load_taxonomy()
    questions_by_id = {q.id: q for q in list_questions(conn)}

    if mode is not None:
        session_ids = {s.id for s in list_sessions(conn, mode=mode)}  # type: ignore[arg-type]
        attempts = [a for a in list_attempts(conn) if a.session_id in session_ids]
    else:
        attempts = list_attempts(conn)

    counts: dict[str, int] = {d.id: 0 for d in taxonomy}
    corrects: dict[str, int] = {d.id: 0 for d in taxonomy}
    for a in attempts:
        q = questions_by_id.get(a.question_id)
        if q is None or q.domain not in counts:
            continue
        counts[q.domain] += 1
        if a.is_correct:
            corrects[q.domain] += 1

    rows: list[DomainHeatmapRow] = []
    for d in taxonomy:
        total = counts[d.id]
        corr = corrects[d.id]
        if total > 0:
            acc = corr / total
            err = 1.0 - acc
            gap = d.weight * err
            rows.append(
                DomainHeatmapRow(
                    domain_id=d.id,
                    domain_name=d.name,
                    weight=d.weight,
                    attempts_count=total,
                    correct_count=corr,
                    accuracy_pct=round(acc * 100.0, 1),
                    error_rate=err,
                    weighted_score_gap=gap,
                )
            )
        else:
            rows.append(
                DomainHeatmapRow(
                    domain_id=d.id,
                    domain_name=d.name,
                    weight=d.weight,
                    attempts_count=0,
                    correct_count=0,
                    accuracy_pct=None,
                    error_rate=None,
                    weighted_score_gap=None,
                )
            )
    return rows


def get_pacing_breakdown(
    conn: sqlite3.Connection,
    *,
    mode: str | None = None,
) -> PacingSummary:
    """Compute overall and per-domain average seconds/question, flagging > 103s."""
    taxonomy = load_taxonomy()
    questions_by_id = {q.id: q for q in list_questions(conn)}

    if mode is not None:
        session_ids = {s.id for s in list_sessions(conn, mode=mode)}  # type: ignore[arg-type]
        attempts = [a for a in list_attempts(conn) if a.session_id in session_ids]
    else:
        attempts = list_attempts(conn)

    total_attempts = len(attempts)
    overall_avg = (
        sum(a.time_spent_sec for a in attempts) / total_attempts if total_attempts > 0 else None
    )

    time_sums: dict[str, float] = {d.id: 0.0 for d in taxonomy}
    time_counts: dict[str, int] = {d.id: 0 for d in taxonomy}
    for a in attempts:
        q = questions_by_id.get(a.question_id)
        if q is None or q.domain not in time_sums:
            continue
        time_sums[q.domain] += a.time_spent_sec
        time_counts[q.domain] += 1

    domain_rows: list[DomainPacingRow] = []
    for d in taxonomy:
        cnt = time_counts[d.id]
        avg = (time_sums[d.id] / cnt) if cnt > 0 else None
        domain_rows.append(
            DomainPacingRow(
                domain_id=d.id,
                domain_name=d.name,
                attempts_count=cnt,
                avg_time_sec=avg,
                exceeds_budget=avg is not None and avg > TARGET_PACE_SEC,
            )
        )

    return PacingSummary(
        total_attempts=total_attempts,
        overall_avg_time_sec=overall_avg,
        overall_exceeds_budget=overall_avg is not None and overall_avg > TARGET_PACE_SEC,
        by_domain=tuple(domain_rows),
    )
