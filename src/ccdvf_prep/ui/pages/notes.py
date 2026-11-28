"""Study Guide & Personal Notes reading and authoring page."""

from __future__ import annotations

import uuid

import streamlit as st

from ccdvf_prep.blueprint import DEFAULT_NOTES_DIR, get_domain_map, load_taxonomy
from ccdvf_prep.db import delete_note, list_notes, upsert_note
from ccdvf_prep.io import StudyGuide, load_study_guides, search_study_guides
from ccdvf_prep.models import NoteRecord, NoteScope, utc_now_iso
from ccdvf_prep.ui.state import get_db
from ccdvf_prep.ui.theme import render_callout, render_page_header


def _render_study_guides_tab() -> None:
    guides = load_study_guides()
    if not guides:
        render_callout(
            "No Markdown study guides found in data/notes/. Drop .md files there to read "
            "and search them here.",
            tone="neutral",
        )
        return

    notes_rel = DEFAULT_NOTES_DIR.relative_to(DEFAULT_NOTES_DIR.parents[1])
    st.caption(
        f"Reading Markdown guides from `{notes_rel}/`. "
        "Edit these files in VS Code/Obsidian or drop extra `.md` files into that folder."
    )

    col_pick, col_search = st.columns([2, 1.6], gap="medium")
    guide_by_slug: dict[str, StudyGuide] = {g.slug: g for g in guides}
    with col_pick:
        selected_slug = st.selectbox(
            "Domain Guide",
            options=list(guide_by_slug.keys()),
            format_func=lambda slug: guide_by_slug[slug].title,
            key="guides_selected_slug",
        )
    with col_search:
        search_query = st.text_input(
            "Search All Guides",
            placeholder="prompt caching, stop_reason, PreToolUse, pass^k...",
            key="guides_search_query",
        )

    if search_query.strip():
        matches = search_study_guides(search_query)
        st.subheader(f"Search Results ({len(matches)})")
        if not matches:
            render_callout(f"No study guide matches for '{search_query.strip()}'.", tone="neutral")
        else:
            for match in matches:
                with st.expander(
                    f"{match.guide.title}  (`{match.guide.source_path.name}`)",
                    expanded=True,
                ):
                    st.caption(match.snippet)
                    st.markdown(match.guide.body_md)
        return

    guide = guide_by_slug[selected_slug]

    if guide.summary:
        render_callout(guide.summary, tone="neutral")

    section_keys = list(guide.skill_sections.keys())
    if section_keys:
        view_options = ["__all__", *section_keys]
        section_choice = st.radio(
            "Section View",
            options=view_options,
            format_func=lambda k: (
                "Full Domain Guide" if k == "__all__" else guide.skill_sections[k].title
            ),
            horizontal=True,
            key=f"guide_section_{guide.slug}",
        )
        with st.container(border=True):
            if section_choice == "__all__":
                st.markdown(guide.body_md)
            else:
                st.markdown(guide.skill_sections[section_choice].body_md)
    else:
        with st.container(border=True):
            st.markdown(guide.body_md)

    if guide.domain:
        conn = get_db()
        domain_notes = list_notes(conn, domain=guide.domain)
        st.divider()
        with st.expander(
            f"My Personal Notes for this Domain ({len(domain_notes)})",
            expanded=False,
        ):
            for note in domain_notes:
                st.markdown(f"**{note.title}** · `{note.scope_type}` · Updated `{note.updated_at}`")
                st.markdown(note.body_md)
                st.divider()

            quick_title = st.text_input(
                "Quick Note Title",
                placeholder="e.g., Streaming stop_reason checklist",
                key=f"quick_note_title_{guide.slug}",
            )
            quick_body = st.text_area(
                "Quick Note (Markdown)",
                height=120,
                key=f"quick_note_body_{guide.slug}",
            )
            if st.button(
                "Save Domain Note",
                key=f"quick_note_save_{guide.slug}",
                type="primary",
            ):
                if not quick_title.strip() or not quick_body.strip():
                    st.warning("Provide both a title and Markdown body.")
                else:
                    upsert_note(
                        conn,
                        NoteRecord(
                            id=f"note_{uuid.uuid4().hex[:12]}",
                            scope_type="domain",
                            domain=guide.domain,
                            skill=None,
                            question_id=None,
                            title=quick_title.strip(),
                            body_md=quick_body.strip(),
                            updated_at=utc_now_iso(),
                        ),
                    )
                    st.success("Saved domain note.")
                    st.rerun()


def _render_personal_notes_tab() -> None:
    conn = get_db()
    taxonomy = load_taxonomy()
    domain_map = get_domain_map()

    with st.expander("Create New Personal Note", expanded=False):
        scope_choice = st.selectbox(
            "Scope",
            options=["general", "domain", "skill"],
            format_func=str.title,
            key="new_note_scope",
        )
        chosen_domain: str | None = None
        chosen_skill: str | None = None
        if scope_choice in {"domain", "skill"}:
            chosen_domain = st.selectbox(
                "Domain",
                options=[d.id for d in taxonomy],
                format_func=lambda did: domain_map[did].name,
                key="new_note_domain",
            )
        if scope_choice == "skill" and chosen_domain is not None:
            dom_skills = domain_map[chosen_domain].skills
            skill_labels = {s.id: s.name for s in dom_skills}
            chosen_skill = st.selectbox(
                "Skill",
                options=[s.id for s in dom_skills],
                format_func=lambda sid: skill_labels[sid],
                key="new_note_skill",
            )

        title = st.text_input(
            "Title",
            placeholder="e.g., My Prompt Caching Cheat Sheet",
            key="new_note_title",
        )
        body_md = st.text_area(
            "Markdown Content",
            height=180,
            placeholder="Write Markdown notes, code snippets, or takeaways...",
            key="new_note_body",
        )
        if st.button("Save Personal Note", type="primary", key="new_note_submit"):
            if not title.strip() or not body_md.strip():
                st.warning("Title and Markdown content are both required.")
            else:
                scope_val: NoteScope = scope_choice  # type: ignore[assignment]
                upsert_note(
                    conn,
                    NoteRecord(
                        id=f"note_{uuid.uuid4().hex[:12]}",
                        scope_type=scope_val,
                        domain=chosen_domain,
                        skill=chosen_skill,
                        question_id=None,
                        title=title.strip(),
                        body_md=body_md.strip(),
                        updated_at=utc_now_iso(),
                    ),
                )
                st.success("Note created.")
                st.rerun()

    col_f1, col_f2, col_f3 = st.columns([1.2, 1.8, 2])
    with col_f1:
        scope_filter = st.selectbox(
            "Filter by Scope",
            options=["all", "general", "domain", "skill", "question"],
            format_func=lambda s: "All Scopes" if s == "all" else s.title(),
            key="notes_filter_scope",
        )
    with col_f2:
        domain_filter = st.selectbox(
            "Filter by Domain",
            options=["all", *[d.id for d in taxonomy]],
            format_func=lambda d: "All Domains" if d == "all" else domain_map[d].name,
            key="notes_filter_domain",
        )
    with col_f3:
        search_text = st.text_input(
            "Search Personal Notes",
            placeholder="Filter by title or content...",
            key="notes_filter_search",
        )

    notes = list_notes(
        conn,
        scope_type=None if scope_filter == "all" else scope_filter,  # type: ignore[arg-type]
        domain=None if domain_filter == "all" else domain_filter,
        search=search_text or None,
    )

    st.subheader(f"Saved Notes ({len(notes)})")
    if not notes:
        render_callout(
            "No personal notes yet. Create one above, or attach notes directly to questions "
            "after revealing answers in Drill or Weak-Spot Review.",
            tone="neutral",
        )
        return

    for note in notes:
        meta_parts = [note.scope_type.title()]
        if note.domain and note.domain in domain_map:
            meta_parts.append(domain_map[note.domain].name)
        if note.question_id:
            meta_parts.append(f"Question `{note.question_id}`")
        meta_parts.append(f"Updated {note.updated_at}")

        with st.expander(f"{note.title} — {' · '.join(meta_parts)}", expanded=False):
            tab_read, tab_edit = st.tabs(["Read", "Edit"])
            with tab_read:
                st.markdown(note.body_md)
            with tab_edit:
                edit_title = st.text_input(
                    "Title",
                    value=note.title,
                    key=f"edit_title_{note.id}",
                )
                edit_body = st.text_area(
                    "Markdown Content",
                    value=note.body_md,
                    height=180,
                    key=f"edit_body_{note.id}",
                )
                c_save, c_del = st.columns([2, 1])
                with c_save:
                    if st.button(
                        "Save Changes",
                        key=f"edit_save_{note.id}",
                        type="primary",
                        use_container_width=True,
                    ):
                        if not edit_title.strip() or not edit_body.strip():
                            st.warning("Title and content cannot be empty.")
                        else:
                            upsert_note(
                                conn,
                                NoteRecord(
                                    id=note.id,
                                    scope_type=note.scope_type,
                                    domain=note.domain,
                                    skill=note.skill,
                                    question_id=note.question_id,
                                    title=edit_title.strip(),
                                    body_md=edit_body.strip(),
                                    updated_at=utc_now_iso(),
                                ),
                            )
                            st.toast("Note updated.")
                            st.rerun()
                with c_del:
                    if st.button(
                        "Delete",
                        key=f"edit_del_{note.id}",
                        use_container_width=True,
                    ):
                        delete_note(conn, note.id)
                        st.toast("Note deleted.")
                        st.rerun()


def render_notes_page() -> None:
    render_page_header(
        "Study Guide & Notes",
        (
            "Editorial reference guides across all 8 blueprint domains and 24 skills, "
            "paired with your personal Markdown notes."
        ),
        eyebrow="Study · Reference Library",
    )

    tab_guides, tab_personal = st.tabs(["Exam Study Guides", "My Personal Notes"])
    with tab_guides:
        _render_study_guides_tab()
    with tab_personal:
        _render_personal_notes_tab()
