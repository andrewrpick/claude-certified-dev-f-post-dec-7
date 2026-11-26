"""Reusable Markdown/code/trace question renderer with exact-count selection and rationales."""

from __future__ import annotations

from collections.abc import Sequence

import streamlit as st

from ccdvf_prep.blueprint import get_domain_map, get_domain_skills_map
from ccdvf_prep.models import Question
from ccdvf_prep.ui.state import option_letter


def render_question_content(
    question: Question,
    *,
    show_metadata: bool = True,
) -> None:
    """Render question stem and optional syntax-highlighted code/config/trace artifact."""
    if show_metadata:
        domains = get_domain_map()
        skills = get_domain_skills_map()
        domain_name = domains[question.domain].name
        skill_name = skills[question.domain][question.skill].name
        st.caption(
            f"**Domain:** {domain_name}  |  **Skill:** {skill_name}  |  "
            f"**Difficulty:** {question.difficulty.title()}  |  **ID:** `{question.id}`"
        )

    st.markdown(question.stem_md)
    if question.artifact_md:
        with st.container(border=True):
            st.markdown(question.artifact_md)


def render_option_selector(
    question: Question,
    *,
    key_prefix: str,
    current_selection: Sequence[int] = (),
    disabled: bool = False,
) -> list[int]:
    """Render radio buttons (single-select) or exact-count checkboxes (multi-select)."""
    if question.select_count == 1:
        labels = [f"**{option_letter(idx)}.** {text}" for idx, text in enumerate(question.options)]
        default_idx = current_selection[0] if len(current_selection) == 1 else None
        chosen = st.radio(
            "Select 1 answer:",
            options=list(range(len(question.options))),
            index=default_idx,
            format_func=lambda idx: labels[idx],
            key=f"{key_prefix}_radio",
            disabled=disabled,
        )
        return [] if chosen is None else [int(chosen)]

    st.markdown(f"**Select exactly {question.select_count} answers:**")
    selected: list[int] = []
    current_set = set(current_selection)
    for idx, text in enumerate(question.options):
        checked = st.checkbox(
            f"**{option_letter(idx)}.** {text}",
            value=idx in current_set,
            key=f"{key_prefix}_cb_{idx}",
            disabled=disabled,
        )
        if checked:
            selected.append(idx)

    count = len(selected)
    if not disabled:
        if count == question.select_count:
            st.success(f"Selected {count} of {question.select_count} required options.")
        elif count > question.select_count:
            st.error(
                f"Selected {count} options — deselect {count - question.select_count} to match "
                f"the exact required count ({question.select_count})."
            )
        else:
            st.info(f"Selected {count} of {question.select_count} required options.")
    return sorted(selected)


def render_rationales(
    question: Question,
    selected_indices: Sequence[int],
    *,
    is_correct: bool,
) -> None:
    """Display per-option explanations showing why the right answer works and distractors fail."""
    if is_correct:
        st.success("Correct!")
    else:
        correct_letters = ", ".join(option_letter(i) for i in question.correct_indices)
        st.error(f"Incorrect. Correct answer: **{correct_letters}**")

    selected_set = set(selected_indices)
    correct_set = set(question.correct_indices)

    st.markdown("#### Per-Option Rationale")
    for idx, (opt_text, rationale) in enumerate(
        zip(question.options, question.rationales, strict=True)
    ):
        letter = option_letter(idx)
        is_opt_correct = idx in correct_set
        is_opt_selected = idx in selected_set

        badges: list[str] = []
        if is_opt_correct:
            badges.append("CORRECT")
        if is_opt_selected:
            badges.append("YOUR CHOICE")

        badge_str = f" [{' | '.join(badges)}]" if badges else ""
        header = f"**{letter}.** {opt_text}{badge_str}"

        with st.container(border=True):
            if is_opt_correct:
                st.markdown(f":green[{header}]")
            elif is_opt_selected:
                st.markdown(f":red[{header}]")
            else:
                st.markdown(header)
            st.markdown(rationale)
