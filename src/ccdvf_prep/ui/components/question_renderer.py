"""Reusable Markdown/code/trace question renderer with exact-count selection and rationales."""

from __future__ import annotations

import html
from collections.abc import Sequence

import streamlit as st

from ccdvf_prep.blueprint import get_domain_map, get_domain_skills_map
from ccdvf_prep.models import Question
from ccdvf_prep.ui.state import option_letter
from ccdvf_prep.ui.theme import compact_html, render_callout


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
        st.markdown(
            compact_html(
                f"""
                <div class="an-meta-strip">
                    <span class="an-meta-tag">{html.escape(domain_name)}</span>
                    <span>{html.escape(skill_name)}</span>
                    <span>·</span>
                    <span>{html.escape(question.difficulty.title())}</span>
                    <span>·</span>
                    <span class="an-meta-id">{html.escape(question.id)}</span>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

    with st.container(border=True):
        st.markdown(question.stem_md)
        if question.artifact_md:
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
            render_callout(
                f"Selected {count} of {question.select_count} required options.",
                tone="success",
            )
        elif count > question.select_count:
            render_callout(
                f"Selected {count} options — deselect {count - question.select_count} to match "
                f"the exact required count ({question.select_count}).",
                tone="error",
            )
        else:
            render_callout(
                f"Selected {count} of {question.select_count} required options.",
                tone="neutral",
            )
    return sorted(selected)


def render_rationales(
    question: Question,
    selected_indices: Sequence[int],
    *,
    is_correct: bool,
) -> None:
    """Display per-option explanations showing why the right answer works and distractors fail."""
    if is_correct:
        render_callout("Your response matches the keyed answer.", title="Correct", tone="success")
    else:
        correct_letters = ", ".join(option_letter(i) for i in question.correct_indices)
        render_callout(
            f"Correct answer: {correct_letters}. Review each option rationale below.",
            title="Incorrect",
            tone="error",
        )

    selected_set = set(selected_indices)
    correct_set = set(question.correct_indices)

    st.markdown("### Per-Option Rationale")
    for idx, (opt_text, rationale) in enumerate(
        zip(question.options, question.rationales, strict=True)
    ):
        letter = option_letter(idx)
        is_opt_correct = idx in correct_set
        is_opt_selected = idx in selected_set

        card_cls = ""
        badge_cls = "badge-neutral"
        if is_opt_correct and is_opt_selected:
            card_cls = "is-correct"
            badge_cls = "badge-correct"
            badge_text = "Correct · Your Choice"
        elif is_opt_correct:
            card_cls = "is-correct"
            badge_cls = "badge-correct"
            badge_text = "Correct"
        elif is_opt_selected:
            card_cls = "is-wrong-choice"
            badge_cls = "badge-wrong"
            badge_text = "Your Choice"
        else:
            badge_text = "Distractor"

        st.markdown(
            compact_html(
                f"""
                <div class="an-rationale-card {card_cls}">
                    <div class="an-rationale-header">
                        <span>{html.escape(letter)}. {html.escape(opt_text)}</span>
                        <span class="an-rationale-badge {badge_cls}">{badge_text}</span>
                    </div>
                    <div>{html.escape(rationale)}</div>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )
