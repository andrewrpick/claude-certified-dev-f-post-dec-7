"""Unit and integration tests for Markdown study guides and SQLite personal notes."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from ccdvf_prep.blueprint import DEFAULT_NOTES_DIR, load_taxonomy
from ccdvf_prep.db import (
    delete_note,
    get_note,
    get_question_note,
    list_notes,
    upsert_note,
    upsert_questions,
)
from ccdvf_prep.io import (
    export_full_backup_json,
    get_domain_study_guide,
    get_skill_study_section,
    load_study_guides,
    search_study_guides,
)
from ccdvf_prep.models import NoteRecord
from tests.conftest import make_question


def test_personal_notes_crud_search_and_backup(mem_db: sqlite3.Connection) -> None:
    q = make_question(qid="q_note_1")
    upsert_questions(mem_db, [q])

    n_gen = NoteRecord(
        id="note_gen",
        scope_type="general",
        title="Pacing Strategy",
        body_md="Aim for **90s per question** on first pass.",
        updated_at="2026-12-08T10:00:00Z",
    )
    n_q = NoteRecord(
        id="note_q1",
        scope_type="question",
        domain=q.domain,
        skill=q.skill,
        question_id=q.id,
        title="Remember pause_turn",
        body_md="Server tools can return `stop_reason: pause_turn`.",
        updated_at="2026-12-08T10:05:00Z",
    )
    upsert_note(mem_db, n_gen)
    upsert_note(mem_db, n_q)

    assert get_note(mem_db, "note_gen") == n_gen
    assert get_question_note(mem_db, q.id) == n_q
    assert len(list_notes(mem_db)) == 2
    assert [n.id for n in list_notes(mem_db, search="pause_turn")] == ["note_q1"]
    assert [n.id for n in list_notes(mem_db, scope_type="general")] == ["note_gen"]

    # Full backup includes personal notes
    backup = json.loads(export_full_backup_json(mem_db))
    assert len(backup["notes"]) == 2

    # Update & delete
    n_gen_updated = n_gen.model_copy(
        update={"body_md": "Aim for 85s per question.", "updated_at": "2026-12-09T10:00:00Z"}
    )
    upsert_note(mem_db, n_gen_updated)
    assert get_note(mem_db, "note_gen") == n_gen_updated

    assert delete_note(mem_db, "note_gen") is True
    assert get_note(mem_db, "note_gen") is None


def test_custom_markdown_guide_loading_and_search(tmp_path: Path) -> None:
    notes_dir = tmp_path / "notes"
    notes_dir.mkdir()
    (notes_dir / "custom_guide.md").write_text(
        """---
title: Custom Prompting Notes
domain: prompt_and_context_engineering
summary: Quick notes on grounding.
---

# Custom Prompting Notes

<!-- skill: document_grounding_and_citations -->
## Document Grounding
Always enable citations on document blocks to verify quotes.

<!-- section: exam_traps -->
## Exam Traps
Do not rely on memory when source evidence is missing.
""",
        encoding="utf-8",
    )
    # Also test plain Markdown without frontmatter
    (notes_dir / "my_scratch.md").write_text(
        "# Scratchpad\n\nRemember `cache_control` breakpoints.\n",
        encoding="utf-8",
    )

    guides = load_study_guides(notes_dir)
    assert len(guides) == 2

    guide = get_domain_study_guide("prompt_and_context_engineering", notes_dir)
    assert guide is not None
    assert guide.title == "Custom Prompting Notes"

    section = get_skill_study_section(
        "prompt_and_context_engineering", "document_grounding_and_citations", notes_dir
    )
    assert section is not None
    assert "enable citations" in section.body_md
    assert "Exam Traps" not in section.body_md

    matches = search_study_guides("cache_control", notes_dir)
    assert len(matches) == 1
    assert matches[0].guide.title == "Scratchpad"


def test_bundled_study_guides_cover_all_8_domains_and_24_skills() -> None:
    assert DEFAULT_NOTES_DIR.exists(), "data/notes/ must exist"
    guides = load_study_guides(DEFAULT_NOTES_DIR)
    assert len(guides) >= 8

    for domain in load_taxonomy():
        guide = get_domain_study_guide(domain.id, DEFAULT_NOTES_DIR)
        assert guide is not None, f"Missing study guide for domain {domain.id}"
        assert "<!-- skill:" not in guide.body_md
        assert "<!-- section:" not in guide.body_md
        for skill in domain.skills:
            section = get_skill_study_section(domain.id, skill.id, DEFAULT_NOTES_DIR)
            assert section is not None, f"Missing skill section for {domain.id}.{skill.id}"
            assert len(section.body_md) >= 100
