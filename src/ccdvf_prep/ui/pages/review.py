"""Weak-Spot Review Queue page prioritized by Blueprint Weight * Domain Error Rate."""

from __future__ import annotations

import time
import uuid

import streamlit as st

from ccdvf_prep.db import complete_session, create_session, list_review_states, record_attempt
from ccdvf_prep.engine import (
    MASTERY_CONSECUTIVE_REQUIRED,
    ReviewQueueItem,
    compute_domain_priorities,
    get_prioritized_review_queue,
    grade_response,
    update_review_state_for_attempt,
)
from ccdvf_prep.models import AttemptRecord, SessionRecord, utc_now_iso
from ccdvf_prep.ui.components.question_renderer import (
    render_option_selector,
    render_question_content,
    render_rationales,
)
from ccdvf_prep.ui.state import get_db

STATE_KEY = "review_session"


def _start_review_session(items: list[ReviewQueueItem]) -> None:
    conn = get_db()
    session_id = f"review_{uuid.uuid4().hex[:12]}"
    create_session(
        conn,
        SessionRecord(
            id=session_id,
            mode="review",
            started_at=utc_now_iso(),
            time_limit_sec=None,
        ),
    )
    st.session_state[STATE_KEY] = {
        "session_id": session_id,
        "items": items,
        "index": 0,
        "question_started_monotonic": time.monotonic(),
        "revealed": False,
        "last_selected": [],
        "last_correct": False,
        "last_elapsed": 0.0,
        "last_status_note": "",
        "results": [],
        "finished": False,
    }


def _render_queue_overview() -> None:
    conn = get_db()
    queue = get_prioritized_review_queue(conn)
    mastered = list_review_states(conn, status="mastered")
    priorities = compute_domain_priorities(conn)

    c1, c2, c3 = st.columns(3)
    c1.metric("Active Weak-Spot Items", str(len(queue)))
    c2.metric("Mastered Items", str(len(mastered)))
    top_dom = next((p for p in priorities if p.active_count > 0), None)
    c3.metric(
        "Highest-Impact Domain",
        top_dom.domain_name if top_dom else "—",
        delta=f"Impact {top_dom.impact_score:.3f}" if top_dom else "No active weak spots",
    )

    st.subheader("Domain Impact Priority (Blueprint Weight × Error Rate)")
    st.dataframe(
        [
            {
                "Domain": p.domain_name,
                "Blueprint Weight": f"{int(round(p.weight * 100))}%",
                "Error Rate": f"{p.error_rate * 100:.1f}%",
                "Impact Score": round(p.impact_score, 4),
                "Queued Items": p.active_count,
            }
            for p in priorities
        ],
        use_container_width=True,
        hide_index=True,
    )

    if not queue:
        st.info(
            "Your weak-spot queue is clear! Missed or flagged questions from Drills and "
            "Full Mocks will automatically appear here."
        )
        return

    max_count = min(20, len(queue))
    batch_size = st.slider(
        "Review session size",
        min_value=1,
        max_value=max_count,
        value=min(10, max_count),
    )
    if st.button("Start Prioritized Review Session", type="primary"):
        _start_review_session(queue[:batch_size])
        st.rerun()


def _render_review_summary(state: dict) -> None:
    results = state["results"]
    total = len(results)
    correct = sum(1 for r in results if r["is_correct"])
    mastered_now = sum(1 for r in results if r["mastered"])

    st.success("Weak-spot review session complete!")
    c1, c2, c3 = st.columns(3)
    c1.metric("Reviewed", str(total))
    c2.metric("Correct", f"{correct} / {total}")
    c3.metric("Newly Mastered", str(mastered_now))

    if st.button("Back to Review Queue", type="primary"):
        del st.session_state[STATE_KEY]
        st.rerun()


def render_review_page() -> None:
    st.title("Weak-Spot Review Queue")
    st.caption(
        "Missed and flagged items prioritized by Blueprint Weight × Domain Error Rate. "
        f"Items move to Mastered after {MASTERY_CONSECUTIVE_REQUIRED} consecutive correct "
        "answers spaced across separate sessions."
    )

    if STATE_KEY not in st.session_state:
        _render_queue_overview()
        return

    state = st.session_state[STATE_KEY]
    if state["finished"]:
        _render_review_summary(state)
        return

    conn = get_db()
    items: list[ReviewQueueItem] = state["items"]
    idx: int = state["index"]
    item = items[idx]
    question = item.question

    st.progress((idx + (1 if state["revealed"] else 0)) / len(items))
    col_h1, col_h2 = st.columns([3, 1.5])
    with col_h1:
        st.subheader(f"Review Item {idx + 1} of {len(items)}")
    with col_h2:
        st.caption(
            f"Streak: **{item.state.consecutive_correct}/{MASTERY_CONSECUTIVE_REQUIRED}**  |  "
            f"Domain impact: **{item.domain_impact_score:.3f}**"
        )

    render_question_content(question, show_metadata=True)
    key_prefix = f"rev_{state['session_id']}_{idx}"
    selected = render_option_selector(
        question,
        key_prefix=key_prefix,
        current_selection=state["last_selected"] if state["revealed"] else (),
        disabled=state["revealed"],
    )

    if not state["revealed"]:
        col_sub, col_quit = st.columns([2, 1])
        with col_sub:
            can_submit = len(selected) == question.select_count
            if st.button(
                "Submit Answer",
                type="primary",
                disabled=not can_submit,
                use_container_width=True,
            ):
                elapsed = max(0.0, time.monotonic() - state["question_started_monotonic"])
                is_correct = grade_response(question, selected)
                record_attempt(
                    conn,
                    AttemptRecord(
                        id=f"att_{uuid.uuid4().hex[:12]}",
                        session_id=state["session_id"],
                        question_id=question.id,
                        is_scored=True,
                        selected_indices=selected,
                        is_correct=is_correct,
                        flagged=False,
                        time_spent_sec=round(elapsed, 2),
                    ),
                )
                updated = update_review_state_for_attempt(
                    conn,
                    question_id=question.id,
                    session_id=state["session_id"],
                    is_correct=is_correct,
                    flagged=False,
                )
                mastered_now = updated is not None and updated.status == "mastered"
                if mastered_now:
                    note = "Mastered! Removed from the active weak-spot queue."
                elif is_correct and updated is not None:
                    note = (
                        f"Progress: {updated.consecutive_correct}/{MASTERY_CONSECUTIVE_REQUIRED} "
                        "consecutive sessions correct. Get it right in a future session to master."
                    )
                else:
                    note = "Streak reset to 0/2 — stays at the front of the review queue."

                state["revealed"] = True
                state["last_selected"] = selected
                state["last_correct"] = is_correct
                state["last_elapsed"] = elapsed
                state["last_status_note"] = note
                state["results"].append(
                    {
                        "question_id": question.id,
                        "is_correct": is_correct,
                        "mastered": mastered_now,
                    }
                )
                st.rerun()
        with col_quit:
            if st.button("End Early", use_container_width=True):
                complete_session(conn, state["session_id"], completed_at=utc_now_iso())
                state["finished"] = True
                st.rerun()
    else:
        st.info(state["last_status_note"])
        render_rationales(
            question,
            state["last_selected"],
            is_correct=state["last_correct"],
        )
        is_last = idx + 1 >= len(items)
        if st.button(
            "Finish Review" if is_last else "Next Review Item",
            type="primary",
            use_container_width=True,
        ):
            if is_last:
                complete_session(conn, state["session_id"], completed_at=utc_now_iso())
                state["finished"] = True
            else:
                state["index"] = idx + 1
                state["revealed"] = False
                state["last_selected"] = []
                state["question_started_monotonic"] = time.monotonic()
            st.rerun()
