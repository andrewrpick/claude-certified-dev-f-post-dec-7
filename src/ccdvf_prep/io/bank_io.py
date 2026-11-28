"""Question bank JSON/YAML importer with Pydantic v2 validation and backup exporter."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import ValidationError

from ccdvf_prep.db.repository import (
    list_attempts,
    list_notes,
    list_questions,
    list_review_states,
    list_sessions,
    upsert_questions,
)
from ccdvf_prep.models import Question, QuestionBank, utc_now_iso

BankFormat = Literal["json", "yaml"]


class BankValidationError(ValueError):
    """Raised when one or more items in a question bank fail strict schema validation."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("\n".join(errors))


@dataclass(frozen=True)
class ImportSummary:
    inserted: int
    updated: int
    total: int


def detect_format(filename: str | Path) -> BankFormat:
    suffix = Path(filename).suffix.lower()
    if suffix == ".json":
        return "json"
    if suffix in {".yaml", ".yml"}:
        return "yaml"
    raise ValueError(
        f"Unsupported question bank file extension {suffix!r}. Use .json, .yaml, or .yml."
    )


def parse_question_bank(content: str | bytes, fmt: BankFormat) -> list[Question]:
    """Parse and strictly validate a JSON or YAML question bank payload."""
    text = content.decode("utf-8") if isinstance(content, bytes) else content
    try:
        raw: Any = json.loads(text) if fmt == "json" else yaml.safe_load(text)
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise BankValidationError([f"Failed to parse {fmt.upper()}: {exc}"]) from exc

    if isinstance(raw, list):
        items_raw = raw
    elif isinstance(raw, dict) and isinstance(raw.get("questions"), list):
        items_raw = raw["questions"]
    else:
        raise BankValidationError(
            ["Bank root must be a list of questions or an object with a 'questions' list."]
        )

    if not items_raw:
        raise BankValidationError(["Question bank must contain at least one question."])

    valid_questions: list[Question] = []
    errors: list[str] = []
    seen_ids: set[str] = set()

    for idx, item in enumerate(items_raw):
        item_label = f"Item #{idx + 1}"
        if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"].strip():
            item_label = f"Item #{idx + 1} (id={item['id'].strip()!r})"
        try:
            q = Question.model_validate(item)
        except ValidationError as exc:
            for err in exc.errors():
                loc = ".".join(str(part) for part in err["loc"]) or "item"
                errors.append(f"{item_label} [{loc}]: {err['msg']}")
            continue

        if q.id in seen_ids:
            errors.append(f"{item_label}: duplicate question id {q.id!r} within the same file.")
            continue
        seen_ids.add(q.id)
        valid_questions.append(q)

    if errors:
        raise BankValidationError(errors)

    # Run wrapper-level validation as a final invariant check
    QuestionBank(questions=valid_questions)
    return valid_questions


def import_bank_payload(
    conn: sqlite3.Connection,
    content: str | bytes,
    fmt: BankFormat,
) -> ImportSummary:
    """Validate and upsert a JSON/YAML question bank payload into SQLite."""
    questions = parse_question_bank(content, fmt)
    inserted, updated = upsert_questions(conn, questions)
    return ImportSummary(inserted=inserted, updated=updated, total=len(questions))


def import_bank_file(conn: sqlite3.Connection, path: Path) -> ImportSummary:
    """Validate and upsert a local JSON/YAML question bank file into SQLite."""
    fmt = detect_format(path)
    return import_bank_payload(conn, path.read_bytes(), fmt)


def import_bank_directory(conn: sqlite3.Connection, directory: Path) -> ImportSummary:
    """Validate and import all JSON/YAML bank files in a directory (sorted by filename)."""
    files = sorted(
        p
        for p in directory.iterdir()
        if p.is_file() and p.suffix.lower() in {".json", ".yaml", ".yml"}
    )
    if not files:
        raise FileNotFoundError(f"No .json/.yaml/.yml bank files found in {directory}")

    all_questions: list[Question] = []
    seen_ids: set[str] = set()
    errors: list[str] = []

    for path in files:
        fmt = detect_format(path)
        try:
            questions = parse_question_bank(path.read_bytes(), fmt)
        except BankValidationError as exc:
            errors.extend(f"{path.name}: {msg}" for msg in exc.errors)
            continue
        for q in questions:
            if q.id in seen_ids:
                errors.append(f"{path.name}: duplicate question id {q.id!r} across bank files.")
                continue
            seen_ids.add(q.id)
            all_questions.append(q)

    if errors:
        raise BankValidationError(errors)

    inserted, updated = upsert_questions(conn, all_questions)
    return ImportSummary(inserted=inserted, updated=updated, total=len(all_questions))


def export_question_bank_json(conn: sqlite3.Connection) -> str:
    """Export all stored questions as a formatted JSON bank string."""
    questions = list_questions(conn)
    payload = {
        "exported_at": utc_now_iso(),
        "question_count": len(questions),
        "questions": [q.model_dump() for q in questions],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def export_full_backup_json(conn: sqlite3.Connection) -> str:
    """Export questions, sessions, attempts, review_state, and personal notes as a JSON backup."""
    questions = list_questions(conn)
    sessions = list_sessions(conn)
    attempts = list_attempts(conn)
    review_states = list_review_states(conn)
    notes = list_notes(conn)
    payload = {
        "exported_at": utc_now_iso(),
        "questions": [q.model_dump() for q in questions],
        "sessions": [s.model_dump() for s in sessions],
        "attempts": [a.model_dump() for a in attempts],
        "review_state": [r.model_dump() for r in review_states],
        "notes": [n.model_dump() for n in notes],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)
