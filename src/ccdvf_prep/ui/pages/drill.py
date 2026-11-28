"""Domain & Skill Drill mode with immediate per-option rationales and pause-on-reveal timing."""

from __future__ import annotations

import time
import uuid

import streamlit as st

from ccdvf_prep.blueprint import get_domain_map, load_taxonomy
from ccdvf_prep.db import complete_session, create_session, record_attempt
from ccdvf_prep.engine import (
    VALID_DRILL_LENGTHS,
    grade_response,
    sample_drill_questions,
    update_review_state_for_attempt,
)
from ccdvf_prep.models import AttemptRecord, Question, SessionRecord, utc_now_iso
from ccdvf_prep.ui.components.question_renderer import (
    render_option_selector,
    render_question_content,
    render_rationales,
)
from ccdvf_prep.ui.components.study_note_panel import render_related_study_note_panel
from ccdvf_prep.ui.state import get_db
from ccdvf_prep.ui.theme import KpiItem, render_callout, render_kpi_row, render_page_header

STATE_KEY = "drill_session"


def _start_drill(questions: list[Question]) -> None:
    conn = get_db()
    session_id = f"drill_{uuid.uuid4().hex[:12]}"
    create_session(
        conn,
        SessionRecord(
            id=session_id,
            mode="drill",
            started_at=utc_now_iso(),
            time_limit_sec=None,
        ),
    )
    st.session_state[STATE_KEY] = {
        "session_id": session_id,
        "questions": questions,
        "index": 0,
        "question_started_monotonic": time.monotonic(),
        "revealed": False,
        "last_selected": [],
        "last_correct": False,
        "last_elapsed": 0.0,
        "last_flagged": False,
        "results": [],
        "finished": False,
    }


def _render_setup() -> None:
    conn = get_db()
    taxonomy = load_taxonomy()
    domain_labels = {d.id: f"{d.name} ({int(round(d.weight * 100))}%)" for d in taxonomy}

    with st.container(border=True):
        st.subheader("Configure Drill Session")
        selected_domains = st.multiselect(
            "Domains (leave empty for all 8 domains)",
            options=[d.id for d in taxonomy],
            format_func=lambda did: domain_labels[did],
        )

        active_domain_ids = selected_domains or [d.id for d in taxonomy]
        skill_options: list[str] = []
        skill_labels: dict[str, str] = {}
        for d in taxonomy:
            if d.id in active_domain_ids:
                for s in d.skills:
                    skill_options.append(s.id)
                    skill_labels[s.id] = f"{d.name}: {s.name}"

        selected_skills = st.multiselect(
            "Skills (optional)",
            options=skill_options,
            format_func=lambda sid: skill_labels[sid],
        )

        col1, col2 = st.columns(2)
        with col1:
            selected_difficulties = st.multiselect(
                "Difficulty (leave empty for all)",
                options=["easy", "medium", "hard"],
                format_func=str.title,
            )
        with col2:
            drill_length = st.selectbox(
                "Session Length", options=list(VALID_DRILL_LENGTHS), index=1
            )

        if st.button("Start Drill", type="primary"):
            questions = sample_drill_questions(
                conn,
                domains=selected_domains or None,
                skills=selected_skills or None,
                difficulties=selected_difficulties or None,
                length=int(drill_length),
            )
            if not questions:
                render_callout(
                    "No questions matched your filters. Import the starter bank on Question Bank "
                    "or broaden your filter selection.",
                    tone="warning",
                )
                return
            if len(questions) < int(drill_length):
                st.info(f"Starting with {len(questions)} matching questions available in the bank.")
            _start_drill(questions)
            st.rerun()


def _render_summary(state: dict) -> None:
    results = state["results"]
    total = len(results)
    correct = sum(1 for r in results if r["is_correct"])
    avg_sec = sum(r["time_spent_sec"] for r in results) / total if total else 0.0
    flagged_cnt = sum(1 for r in results if r["flagged"])

    render_callout(
        "Drill session logged to your local history.", title="Session Complete", tone="success"
    )
    render_kpi_row(
        [
            KpiItem(label="Accuracy", value=f"{(correct / total * 100):.1f}%" if total else "0%"),
            KpiItem(label="Score", value=f"{correct} / {total}"),
            KpiItem(label="Avg Time / Q", value=f"{avg_sec:.1f}s"),
            KpiItem(label="Flagged for Review", value=str(flagged_cnt)),
        ]
    )

    domain_map = get_domain_map()
    st.dataframe(
        [
            {
                "Question": r["question_id"],
                "Domain": domain_map[r["domain"]].name,
                "Result": "Correct" if r["is_correct"] else "Missed",
                "Flagged": "Yes" if r["flagged"] else "No",
                "Time (s)": round(r["time_spent_sec"], 1),
            }
            for r in results
        ],
        use_container_width=True,
        hide_index=True,
    )

    if st.button("Start Another Drill", type="primary"):
        del st.session_state[STATE_KEY]
        st.rerun()


def render_drill_page() -> None:
    render_page_header(
        "Domain & Skill Drill",
        (
            "Targeted practice with immediate per-option rationales and contextual study notes. "
            "Your per-question timer pauses automatically while reviewing explanations."
        ),
        eyebrow="Practice · Immediate Feedback",
    )

    if STATE_KEY not in st.session_state:
        _render_setup()
        return

    state = st.session_state[STATE_KEY]
    if state["finished"]:
        _render_summary(state)
        return

    conn = get_db()
    questions: list[Question] = state["questions"]
    idx: int = state["index"]
    question = questions[idx]

    top_left, top_right = st.columns([3, 1])
    with top_left:
        st.progress((idx + (1 if state["revealed"] else 0)) / len(questions))
        st.subheader(f"Question {idx + 1} of {len(questions)}")
    with top_right:
        if state["revealed"]:
            st.caption(f"Timer paused at **{state['last_elapsed']:.1f}s**")
        else:
            st.caption("Timer running · pauses on reveal")

    render_question_content(question, show_metadata=True)

    key_prefix = f"drill_{state['session_id']}_{idx}"
    selected = render_option_selector(
        question,
        key_prefix=key_prefix,
        current_selection=state["last_selected"] if state["revealed"] else (),
        disabled=state["revealed"],
    )

    if not state["revealed"]:
        col_flag, col_submit, col_quit = st.columns([2, 2, 1])
        with col_flag:
            flagged = st.checkbox(
                "Flag for Weak-Spot Review",
                key=f"{key_prefix}_flag",
            )
        with col_submit:
            can_submit = len(selected) == question.select_count
            if st.button(
                "Submit & Reveal Rationale",
                type="primary",
                disabled=not can_submit,
                use_container_width=True,
            ):
                elapsed = max(0.0, time.monotonic() - state["question_started_monotonic"])
                is_correct = grade_response(question, selected)
                attempt = AttemptRecord(
                    id=f"att_{uuid.uuid4().hex[:12]}",
                    session_id=state["session_id"],
                    question_id=question.id,
                    is_scored=True,
                    selected_indices=selected,
                    is_correct=is_correct,
                    flagged=flagged,
                    time_spent_sec=round(elapsed, 2),
                )
                record_attempt(conn, attempt)
                update_review_state_for_attempt(
                    conn,
                    question_id=question.id,
                    session_id=state["session_id"],
                    is_correct=is_correct,
                    flagged=flagged,
                )
                state["revealed"] = True
                state["last_selected"] = selected
                state["last_correct"] = is_correct
                state["last_elapsed"] = elapsed
                state["last_flagged"] = flagged
                state["results"].append(
                    {
                        "question_id": question.id,
                        "domain": question.domain,
                        "is_correct": is_correct,
                        "flagged": flagged,
                        "time_spent_sec": elapsed,
                    }
                )
                st.rerun()
        with col_quit:
            if st.button("End Early", use_container_width=True):
                complete_session(conn, state["session_id"], completed_at=utc_now_iso())
                state["finished"] = True
                st.rerun()
    else:
        render_rationales(
            question,
            state["last_selected"],
            is_correct=state["last_correct"],
        )
        render_related_study_note_panel(conn, question, key_prefix=key_prefix)
        col_next, col_flag_after = st.columns([2, 2])
        with col_flag_after:
            if not state["last_flagged"] and st.button("Add to Weak-Spot Review Queue"):
                update_review_state_for_attempt(
                    conn,
                    question_id=question.id,
                    session_id=state["session_id"],
                    is_correct=state["last_correct"],
                    flagged=True,
                )
                state["last_flagged"] = True
                state["results"][-1]["flagged"] = True
                st.toast("Added to Weak-Spot Review Queue.")
                st.rerun()
        with col_next:
            is_last = idx + 1 >= len(questions)
            btn_label = "Finish Drill" if is_last else "Next Question"
            if st.button(btn_label, type="primary", use_container_width=True):
                if is_last:
                    complete_session(conn, state["session_id"], completed_at=utc_now_iso())
                    state["finished"] = True
                else:
                    state["index"] = idx + 1
                    state["revealed"] = False
                    state["last_selected"] = []
                    state["last_flagged"] = False
                    state["question_started_monotonic"] = time.monotonic()
                st.rerun()
