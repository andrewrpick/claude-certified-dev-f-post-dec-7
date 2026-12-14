"""Unit tests for SQLite repository layer and JSON/YAML bank import & backup export."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
import yaml

from ccdvf_prep.db import (
    count_questions_by_domain,
    create_session,
    delete_question,
    get_question,
    list_questions,
    record_attempt,
)
from ccdvf_prep.io import (
    BankValidationError,
    export_full_backup_json,
    export_question_bank_json,
    import_bank_directory,
    import_bank_file,
    import_bank_payload,
)
from ccdvf_prep.models import AttemptRecord, SessionRecord
from tests.conftest import make_question


def test_import_json_and_yaml_and_upsert(mem_db: sqlite3.Connection, tmp_path: Path) -> None:
    q1 = make_question(
        qid="q_json_1", domain="tools_and_mcp", skill="mcp_server_development_and_integration"
    )
    q2 = make_question(qid="q_yaml_1", domain="claude_code", skill="claude_code_operation")

    json_path = tmp_path / "bank.json"
    json_path.write_text(json.dumps({"questions": [q1.model_dump()]}), encoding="utf-8")

    yaml_path = tmp_path / "bank.yaml"
    yaml_path.write_text(yaml.safe_dump([q2.model_dump()]), encoding="utf-8")

    s1 = import_bank_file(mem_db, json_path)
    assert (s1.inserted, s1.updated, s1.total) == (1, 0, 1)

    s2 = import_bank_file(mem_db, yaml_path)
    assert (s2.inserted, s2.updated, s2.total) == (1, 0, 1)

    # Re-importing updates rather than duplicating
    s3 = import_bank_file(mem_db, json_path)
    assert (s3.inserted, s3.updated, s3.total) == (0, 1, 1)

    counts = count_questions_by_domain(mem_db)
    assert counts == {"tools_and_mcp": 1, "claude_code": 1}
    assert get_question(mem_db, "q_json_1") is not None


def test_import_rejects_invalid_payload_atomically(mem_db: sqlite3.Connection) -> None:
    valid_q = make_question(qid="q_ok").model_dump()
    bad_q = make_question(qid="q_bad").model_dump()
    bad_q["domain"] = "not_a_real_domain"

    with pytest.raises(BankValidationError) as exc_info:
        import_bank_payload(mem_db, json.dumps([valid_q, bad_q]), "json")

    assert any("not_a_real_domain" in msg for msg in exc_info.value.errors)
    # Atomic rejection: neither item inserted
    assert list_questions(mem_db) == []


def test_import_bank_directory_and_export_roundtrip(
    mem_db: sqlite3.Connection, tmp_path: Path
) -> None:
    bank_dir = tmp_path / "banks"
    bank_dir.mkdir()
    q1 = make_question(
        qid="dir_1", domain="security_and_safety", skill="api_key_and_credential_handling"
    )
    q2 = make_question(
        qid="dir_2", domain="eval_testing_and_debugging", skill="failure_mode_diagnosis"
    )
    (bank_dir / "01.json").write_text(json.dumps([q1.model_dump()]), encoding="utf-8")
    (bank_dir / "02.yml").write_text(
        yaml.safe_dump({"questions": [q2.model_dump()]}), encoding="utf-8"
    )

    summary = import_bank_directory(mem_db, bank_dir)
    assert summary.inserted == 2

    create_session(
        mem_db,
        SessionRecord(id="sess_1", mode="drill", started_at="2026-12-08T10:00:00Z"),
    )
    record_attempt(
        mem_db,
        AttemptRecord(
            id="att_1",
            session_id="sess_1",
            question_id="dir_1",
            is_scored=True,
            selected_indices=[0],
            is_correct=True,
            flagged=False,
            time_spent_sec=42.5,
        ),
    )

    bank_export = json.loads(export_question_bank_json(mem_db))
    assert bank_export["question_count"] == 2

    full_backup = json.loads(export_full_backup_json(mem_db))
    assert len(full_backup["questions"]) == 2
    assert len(full_backup["sessions"]) == 1
    assert len(full_backup["attempts"]) == 1

    assert delete_question(mem_db, "dir_2") is True
    assert delete_question(mem_db, "missing_id") is False


def test_foreign_keys_enforced(mem_db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        record_attempt(
            mem_db,
            AttemptRecord(
                id="att_orphan",
                session_id="nonexistent_session",
                question_id="nonexistent_question",
                is_scored=True,
                selected_indices=[0],
                is_correct=False,
                flagged=False,
                time_spent_sec=10.0,
            ),
        )
