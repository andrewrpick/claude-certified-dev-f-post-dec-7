"""Unit tests for Pydantic v2 Question and QuestionBank validation rules."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from ccdvf_prep.models import Question, QuestionBank
from tests.conftest import make_question


def test_valid_single_and_multi_select_questions() -> None:
    single = make_question(qid="q_single", select_count=1, correct_indices=[2])
    assert single.correct_indices == [2]

    multi = make_question(
        qid="q_multi",
        select_count=2,
        options=["A", "B", "C", "D", "E"],
        rationales=["rA", "rB", "rC", "rD", "rE"],
        correct_indices=[3, 1],
    )
    assert multi.correct_indices == [1, 3]


def test_rejects_unknown_domain_or_mismatched_skill() -> None:
    with pytest.raises(ValidationError, match="Unknown domain"):
        make_question(domain="legacy_domain", skill="messages_api_mechanics")

    with pytest.raises(ValidationError, match="does not belong to domain"):
        make_question(domain="claude_code", skill="messages_api_mechanics")


def test_rejects_rationale_length_mismatch() -> None:
    with pytest.raises(ValidationError, match="rationales length"):
        make_question(
            options=["A", "B", "C", "D"],
            rationales=["Only one", "Only two"],
        )


def test_rejects_select_count_and_index_errors() -> None:
    with pytest.raises(ValidationError, match="must equal select_count"):
        make_question(select_count=2, correct_indices=[0])

    with pytest.raises(ValidationError, match="duplicate indices"):
        make_question(select_count=2, correct_indices=[1, 1])

    with pytest.raises(ValidationError, match="out-of-range"):
        make_question(select_count=1, correct_indices=[4])

    with pytest.raises(ValidationError, match="strictly less than options length"):
        make_question(
            select_count=2,
            options=["A", "B"],
            rationales=["rA", "rB"],
            correct_indices=[0, 1],
        )


def test_rejects_blank_required_fields() -> None:
    with pytest.raises(ValidationError, match="must not be empty"):
        Question(
            id="   ",
            domain="claude_code",
            skill="claude_code_customization_and_extension",
            select_count=1,
            stem_md="Valid stem",
            options=["A", "B"],
            correct_indices=[0],
            rationales=["rA", "rB"],
        )


def test_question_bank_rejects_duplicate_ids() -> None:
    q1 = make_question(qid="dup_001")
    q2 = make_question(qid="dup_001")
    with pytest.raises(ValidationError, match="Duplicate question IDs"):
        QuestionBank(questions=[q1, q2])
