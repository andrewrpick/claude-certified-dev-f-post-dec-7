"""Pydantic v2 models and strict validation rules for CCDV-F practice questions."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ccdvf_prep.blueprint import get_domain_skills_map

Difficulty = Literal["easy", "medium", "hard"]


def utc_now_iso() -> str:
    """Return the current UTC timestamp formatted as ISO-8601 (YYYY-MM-DDTHH:MM:SSZ)."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Question(BaseModel):
    """Validated practice item conforming to the post-December 7, 2026 CCDV-F blueprint."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., description="Unique stable identifier for the question.")
    domain: str = Field(..., description="Domain ID registered in data/taxonomy.yaml.")
    skill: str = Field(..., description="Skill ID belonging to `domain` in data/taxonomy.yaml.")
    difficulty: Difficulty = Field(default="medium")
    select_count: int = Field(default=1, ge=1)
    stem_md: str = Field(..., description="Scenario prompt in Markdown.")
    artifact_md: str | None = Field(
        default=None,
        description="Optional Markdown code block, config JSON, cost table, or agent trace.",
    )
    options: list[str] = Field(..., min_length=2)
    correct_indices: list[int] = Field(..., min_length=1)
    rationales: list[str] = Field(..., min_length=2)
    is_unscored_eligible: bool = Field(default=True)
    source: str = Field(default="custom-authored")
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("id", "stem_md", "source")
    @classmethod
    def _validate_non_empty_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be empty or whitespace.")
        return stripped

    @field_validator("artifact_md")
    @classmethod
    def _normalize_optional_artifact(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None

    @field_validator("options", "rationales")
    @classmethod
    def _validate_text_list(cls, items: list[str]) -> list[str]:
        cleaned: list[str] = []
        for idx, item in enumerate(items):
            stripped = item.strip()
            if not stripped:
                raise ValueError(f"Entry at index {idx} must not be empty or whitespace.")
            cleaned.append(stripped)
        return cleaned

    @model_validator(mode="after")
    def _validate_cross_field_invariants(self) -> Question:
        domain_skills = get_domain_skills_map()
        if self.domain not in domain_skills:
            valid_domains = ", ".join(sorted(domain_skills))
            raise ValueError(f"Unknown domain {self.domain!r}. Valid domains: {valid_domains}.")
        if self.skill not in domain_skills[self.domain]:
            valid_skills = ", ".join(sorted(domain_skills[self.domain]))
            raise ValueError(
                f"Skill {self.skill!r} does not belong to domain {self.domain!r}. "
                f"Valid skills: {valid_skills}."
            )

        option_count = len(self.options)
        if len(self.rationales) != option_count:
            raise ValueError(
                f"rationales length ({len(self.rationales)}) must match "
                f"options length ({option_count})."
            )

        if len(self.correct_indices) != self.select_count:
            raise ValueError(
                f"correct_indices length ({len(self.correct_indices)}) must equal "
                f"select_count ({self.select_count})."
            )

        if len(set(self.correct_indices)) != len(self.correct_indices):
            raise ValueError("correct_indices must not contain duplicate indices.")

        for idx in self.correct_indices:
            if idx < 0 or idx >= option_count:
                raise ValueError(
                    f"correct_indices contains out-of-range index {idx} for {option_count} options."
                )

        if self.select_count >= option_count:
            raise ValueError(
                f"select_count ({self.select_count}) must be strictly less than "
                f"options length ({option_count})."
            )

        self.correct_indices = sorted(self.correct_indices)
        return self


class QuestionBank(BaseModel):
    """Wrapper model for a bank of validated questions with optional metadata."""

    model_config = ConfigDict(extra="ignore")

    name: str | None = None
    version: str | None = None
    description: str | None = None
    questions: list[Question] = Field(..., min_length=1)

    @model_validator(mode="after")
    def _validate_unique_ids(self) -> QuestionBank:
        seen: set[str] = set()
        duplicates: list[str] = []
        for q in self.questions:
            if q.id in seen:
                duplicates.append(q.id)
            seen.add(q.id)
        if duplicates:
            raise ValueError(
                f"Duplicate question IDs in bank: {', '.join(sorted(set(duplicates)))}"
            )
        return self
