"""Contextual post-answer Study Guide & Personal Note panel for Drill, Review, and Mock Review."""

from __future__ import annotations

import sqlite3
import uuid

import streamlit as st

from ccdvf_prep.blueprint import get_domain_map, get_domain_skills_map
from ccdvf_prep.db import delete_note, get_question_note, upsert_note
from ccdvf_prep.io import get_skill_study_section
from ccdvf_prep.models import NoteRecord, Question, utc_now_iso


def render_related_study_note_panel(
    conn: sqlite3.Connection,
    question: Question,
    *,
    key_prefix: str,
    use_expander: bool = True,
) -> None:
    """Show the matching skill study guide section and a per-question personal note editor.

    Must only be called AFTER an answer has been revealed/submitted.
    """
    domain_map = get_domain_map()
    skill_map = get_domain_skills_map()
    domain_name = domain_map[question.domain].name
    skill_name = skill_map[question.domain][question.skill].name

    section = get_skill_study_section(question.domain, question.skill)
    existing = get_question_note(conn, question.id)
    note_label = (
        f"My Personal Note for `{question.id}` (Saved)"
        if existing is not None
        else f"Add Personal Note for `{question.id}`"
    )

    def _render_note_editor() -> None:
        body = st.text_area(
            "Markdown note (saved locally in SQLite and included in backups)",
            value=existing.body_md if existing is not None else "",
            height=130,
            key=f"{key_prefix}_qnote_body",
            placeholder="Capture why you missed this, a mental model, or a gotcha to remember...",
        )
        col_save, col_del = st.columns([2, 1])
        with col_save:
            if st.button(
                "Save Note",
                key=f"{key_prefix}_qnote_save",
                type="primary",
                use_container_width=True,
            ):
                if not body.strip():
                    st.warning("Enter note text before saving (or delete the existing note).")
                else:
                    note_id = (
                        existing.id if existing is not None else f"note_{uuid.uuid4().hex[:12]}"
                    )
                    upsert_note(
                        conn,
                        NoteRecord(
                            id=note_id,
                            scope_type="question",
                            domain=question.domain,
                            skill=question.skill,
                            question_id=question.id,
                            title=f"Question {question.id} ({skill_name})",
                            body_md=body.strip(),
                            updated_at=utc_now_iso(),
                        ),
                    )
                    st.toast("Personal note saved.")
                    st.rerun()
        with col_del:
            if existing is not None and st.button(
                "Delete Note",
                key=f"{key_prefix}_qnote_del",
                use_container_width=True,
            ):
                delete_note(conn, existing.id)
                st.toast("Personal note deleted.")
                st.rerun()

    if use_expander:
        if section is not None:
            with st.expander(f"Related Study Guide — {skill_name}", expanded=False):
                st.caption(f"{domain_name}  |  Source: `{section.source_path.name}`")
                st.markdown(section.body_md)
        with st.expander(note_label, expanded=False):
            _render_note_editor()
        return

    # Nested-safe tabs mode (for use inside post-exam question expanders)
    tab_labels = ["My Personal Note"]
    if section is not None:
        tab_labels.insert(0, f"Study Guide: {skill_name}")
    tabs = st.tabs(tab_labels)
    if section is not None:
        with tabs[0]:
            st.caption(f"{domain_name}  |  Source: `{section.source_path.name}`")
            st.markdown(section.body_md)
        with tabs[1]:
            _render_note_editor()
    else:
        with tabs[0]:
            _render_note_editor()
