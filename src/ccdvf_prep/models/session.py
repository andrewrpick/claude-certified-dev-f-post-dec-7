"""Pydantic v2 models for study sessions, attempts, and spaced-repetition review state."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SessionMode = Literal["mock", "drill", "review"]
ReviewStatus = Literal["active", "mastered"]
NoteScope = Literal["general", "domain", "skill", "question"]


class SessionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    mode: SessionMode
    started_at: str
    completed_at: str | None = None
    time_limit_sec: int | None = None
    scaled_score: int | None = Field(default=None, ge=100, le=1000)
    passed: bool | None = None


class AttemptRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    session_id: str
    question_id: str
    is_scored: bool = True
    selected_indices: list[int]
    is_correct: bool
    flagged: bool = False
    time_spent_sec: float = Field(default=0.0, ge=0.0)


class ReviewStateRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str
    consecutive_correct: int = Field(default=0, ge=0)
    last_correct_session_id: str | None = None
    last_seen_at: str | None = None
    next_due_at: str | None = None
    status: ReviewStatus = "active"


class NoteRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    scope_type: NoteScope = "general"
    domain: str | None = None
    skill: str | None = None
    question_id: str | None = None
    title: str
    body_md: str
    updated_at: str
