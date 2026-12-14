"""Full Exam Simulator (70 items: 60 scored + 10 unscored, 120-min hard countdown)."""

from __future__ import annotations

import time
import uuid

import streamlit as st

from ccdvf_prep.blueprint import (
    PASSING_SCORE,
    SCORED_ITEMS,
    TARGET_PACE_SEC,
    TIME_LIMIT_SEC,
    TOTAL_ITEMS,
    UNSCORED_ITEMS,
)
from ccdvf_prep.db import complete_session, create_session, record_attempt
from ccdvf_prep.engine import (
    MockExamItem,
    check_mock_readiness,
    count_mock_overlap,
    evaluate_mock_attempts,
    get_mock_seen_question_ids,
    grade_response,
    sample_mock_exam,
    update_review_state_for_attempt,
)
from ccdvf_prep.models import AttemptRecord, SessionRecord, utc_now_iso
from ccdvf_prep.ui.components.navigator import render_navigator_grid
from ccdvf_prep.ui.components.question_renderer import (
    render_option_selector,
    render_question_content,
    render_rationales,
)
from ccdvf_prep.ui.components.study_note_panel import render_related_study_note_panel
from ccdvf_prep.ui.components.timer import render_mock_countdown_timer
from ccdvf_prep.ui.state import format_duration_mmss, get_db
from ccdvf_prep.ui.theme import KpiItem, render_callout, render_kpi_row, render_page_header

STATE_KEY = "mock_simulator_state"


def _flush_active_question_time(state: dict) -> None:
    now = time.monotonic()
    idx = state["current_index"]
    delta = max(0.0, now - state["question_entered_monotonic"])
    state["per_question_sec"][idx] = state["per_question_sec"].get(idx, 0.0) + delta
    state["question_entered_monotonic"] = now


def _submit_mock_exam(state: dict, *, auto_submitted: bool = False) -> None:
    if state["submitted"]:
        return

    _flush_active_question_time(state)
    conn = get_db()
    items: list[MockExamItem] = state["items"]
    attempts: list[AttemptRecord] = []
    questions_by_id = {item.question.id: item.question for item in items}

    for idx, item in enumerate(items):
        selected = state["answers"].get(idx, [])
        is_correct = grade_response(item.question, selected)
        flagged = idx in state["flagged"]
        elapsed = round(state["per_question_sec"].get(idx, 0.0), 2)
        attempt = AttemptRecord(
            id=f"att_{uuid.uuid4().hex[:12]}",
            session_id=state["session_id"],
            question_id=item.question.id,
            is_scored=item.is_scored,
            selected_indices=selected,
            is_correct=is_correct,
            flagged=flagged,
            time_spent_sec=elapsed,
        )
        record_attempt(conn, attempt)
        update_review_state_for_attempt(
            conn,
            question_id=item.question.id,
            session_id=state["session_id"],
            is_correct=is_correct,
            flagged=flagged,
        )
        attempts.append(attempt)

    evaluation = evaluate_mock_attempts(attempts, questions_by_id)
    complete_session(
        conn,
        state["session_id"],
        completed_at=utc_now_iso(),
        scaled_score=evaluation.scaled_score,
        passed=evaluation.passed,
    )
    state["submitted"] = True
    state["auto_submitted"] = auto_submitted
    state["attempts"] = attempts
    state["evaluation"] = evaluation


def _start_new_mock() -> None:
    conn = get_db()
    seen_ids = get_mock_seen_question_ids(conn)
    items = sample_mock_exam(conn)
    overlap = count_mock_overlap(items, seen_ids)
    session_id = f"mock_{uuid.uuid4().hex[:12]}"
    create_session(
        conn,
        SessionRecord(
            id=session_id,
            mode="mock",
            started_at=utc_now_iso(),
            time_limit_sec=TIME_LIMIT_SEC,
        ),
    )
    now = time.monotonic()
    st.session_state[STATE_KEY] = {
        "session_id": session_id,
        "items": items,
        "current_index": 0,
        "answers": {},
        "flagged": set(),
        "per_question_sec": {i: 0.0 for i in range(len(items))},
        "started_monotonic": now,
        "question_entered_monotonic": now,
        "submitted": False,
        "auto_submitted": False,
        "confirm_submit": False,
        "attempts": [],
        "evaluation": None,
        "overlap": overlap,
    }


def _render_pre_exam() -> None:
    conn = get_db()
    readiness = check_mock_readiness(conn)

    with st.container(border=True):
        st.markdown(
            f"""
            **Exam Rules — Version 1.1 Blueprint (Effective December 7, 2026)**
            - **{TOTAL_ITEMS} total items:** {SCORED_ITEMS} scored according to the 8 domain
              weights plus {UNSCORED_ITEMS} unidentified unscored items shuffled in.
            - **{TIME_LIMIT_SEC // 60} minutes** hard countdown timer with automatic submission at
              `00:00`.
            - **Zero feedback during the exam** — full rationales and scored/unscored labels unlock
              after submission.
            - **Estimated scaled score:** `100–1,000` (pass `>= {PASSING_SCORE}`), computed
              strictly from the {SCORED_ITEMS} scored items with a linear mapping
              ({PASSING_SCORE} ≈ 42/60 correct). The official conversion is not published, so
              this is an estimate; treat scores near the pass mark as borderline.
            """
        )

    st.subheader("Bank Readiness Check")
    st.dataframe(
        [
            {
                "Domain": ds.domain_name,
                "Required Scored": ds.required_scored,
                "Available": ds.available,
                "Status": "Ready" if ds.shortfall == 0 else f"Short {ds.shortfall}",
            }
            for ds in readiness.domain_status
        ],
        width="stretch",
        hide_index=True,
    )

    if not readiness.is_ready:
        render_callout(
            "Your bank does not yet have enough items to assemble a full 70-question mock "
            f"(remaining unscored-eligible pool: {readiness.unscored_eligible_remaining}/"
            f"{UNSCORED_ITEMS}). Import the starter bank on the Question Bank page.",
            title="Additional questions needed",
            tone="warning",
        )
        return

    seen_count = len(get_mock_seen_question_ids(conn))
    unseen_count = max(0, readiness.total_available - seen_count)
    if seen_count and unseen_count < TOTAL_ITEMS:
        render_callout(
            f"Only {unseen_count} items in your bank have not appeared in an earlier mock. "
            f"The next mock reuses at least {TOTAL_ITEMS - unseen_count} items you have seen, "
            "so its score will overstate readiness. Add new items before you rely on it.",
            title="Mock overlap",
            tone="warning",
        )
    elif seen_count:
        st.caption(
            f"{unseen_count} items have not appeared in an earlier mock; the sampler uses "
            "unseen items first."
        )

    if st.button("Start 120-Minute Full Mock Exam", type="primary"):
        _start_new_mock()
        st.rerun()


def _render_results(state: dict) -> None:
    evaluation = state["evaluation"]
    items: list[MockExamItem] = state["items"]
    attempts: list[AttemptRecord] = state["attempts"]

    if state["auto_submitted"]:
        render_callout(
            "Time expired at 00:00 — your exam was automatically submitted.",
            title="Auto-Submitted",
            tone="warning",
        )

    if evaluation.passed:
        render_callout(
            f"Estimated Scaled Score: {evaluation.scaled_score} / 1,000 "
            f"(Passing threshold: {PASSING_SCORE}).",
            title="Passed",
            tone="success",
        )
    else:
        render_callout(
            f"Estimated Scaled Score: {evaluation.scaled_score} / 1,000 "
            f"(Passing threshold: {PASSING_SCORE}). Focus on high-impact missed domains below.",
            title="Below Passing Threshold",
            tone="error",
        )

    render_kpi_row(
        [
            KpiItem(
                label="Est. Scaled Score",
                value=f"{evaluation.scaled_score}",
                subtext=f"Pass ≥ {PASSING_SCORE} · Linear estimate, not official",
                tone="success" if evaluation.passed else "error",
            ),
            KpiItem(
                label="Scored Items",
                value=f"{evaluation.scored_correct} / {evaluation.scored_total}",
                subtext=(
                    f"{evaluation.scored_correct / evaluation.scored_total * 100:.1f}% accuracy"
                ),
            ),
            KpiItem(
                label="Unscored Pretest",
                value=f"{evaluation.unscored_correct} / {evaluation.unscored_total}",
                subtext="Excluded from scaled score",
            ),
            KpiItem(
                label="Average Pace",
                value=f"{evaluation.avg_time_sec:.1f}s",
                subtext=f"Total {format_duration_mmss(evaluation.total_time_sec)}",
                tone="error" if evaluation.exceeds_pace_budget else "success",
            ),
        ]
    )

    st.subheader("Domain Accuracy & Pacing Breakdown")
    st.dataframe(
        [
            {
                "Domain": d.domain_name,
                "Weight": f"{int(round(d.weight * 100))}%",
                "Scored Correct": f"{d.scored_correct} / {d.scored_total}",
                "Accuracy": f"{d.accuracy * 100:.1f}%",
                "Avg Time (s)": round(d.avg_time_sec, 1),
                "Pace Status": "OVER 103s" if d.exceeds_pace_budget else "On Pace",
            }
            for d in evaluation.domain_breakdown
        ],
        width="stretch",
        hide_index=True,
    )

    st.subheader("Post-Exam Question Review")
    review_filter = st.radio(
        "Filter review items",
        options=["Missed Only", "Flagged Only", "All 70 Items"],
        horizontal=True,
    )
    for idx, (item, att) in enumerate(zip(items, attempts, strict=True), start=1):
        if review_filter == "Missed Only" and att.is_correct:
            continue
        if review_filter == "Flagged Only" and not att.flagged:
            continue
        scored_tag = "Scored" if item.is_scored else "Unscored (Pretest)"
        result_tag = "Correct" if att.is_correct else "Missed"
        flag_tag = " · Flagged" if att.flagged else ""
        header = (
            f"Q{idx} — {result_tag} ({scored_tag}{flag_tag}) · "
            f"{att.time_spent_sec:.1f}s · {item.question.id}"
        )
        with st.expander(header, expanded=False):
            render_question_content(item.question, show_metadata=True)
            render_rationales(
                item.question,
                att.selected_indices,
                is_correct=att.is_correct,
            )
            render_related_study_note_panel(
                get_db(),
                item.question,
                key_prefix=f"sim_rev_{state['session_id']}_{idx}",
                use_expander=False,
            )

    if st.button("Exit Results & Return to Simulator Setup", type="primary"):
        del st.session_state[STATE_KEY]
        st.rerun()


def render_simulator_page() -> None:
    render_page_header(
        "Full Exam Simulator",
        (
            f"Timed {TOTAL_ITEMS}-question simulation ({SCORED_ITEMS} weighted scored + "
            f"{UNSCORED_ITEMS} unidentified unscored) with a hard {TIME_LIMIT_SEC // 60}-minute "
            "countdown."
        ),
        eyebrow="Practice · Timed Simulation",
    )

    if STATE_KEY not in st.session_state:
        _render_pre_exam()
        return

    state = st.session_state[STATE_KEY]
    if state["submitted"]:
        _render_results(state)
        return

    items: list[MockExamItem] = state["items"]
    expected_counts = {i: item.question.select_count for i, item in enumerate(items)}
    answered_count = sum(
        1 for i in range(len(items)) if len(state["answers"].get(i, ())) == expected_counts[i]
    )

    if state.get("overlap"):
        st.caption(f"Note: {state['overlap']} of {TOTAL_ITEMS} items appeared in an earlier mock.")

    render_mock_countdown_timer(
        started_monotonic=state["started_monotonic"],
        answered_count=answered_count,
        on_timeout=lambda: _submit_mock_exam(state, auto_submitted=True),
        time_limit_sec=TIME_LIMIT_SEC,
    )
    st.divider()

    main_col, nav_col = st.columns([3, 1.4], gap="large")

    def _jump_to(new_index: int) -> None:
        _flush_active_question_time(state)
        state["current_index"] = new_index

    with main_col:
        idx: int = state["current_index"]
        item = items[idx]
        question = item.question

        st.subheader(f"Question {idx + 1} of {len(items)}")
        render_question_content(question, show_metadata=False)

        key_prefix = f"sim_{state['session_id']}_{idx}"
        selected = render_option_selector(
            question,
            key_prefix=key_prefix,
            current_selection=state["answers"].get(idx, ()),
            disabled=False,
        )
        state["answers"][idx] = selected

        is_flagged = st.checkbox(
            "Flag this question for review",
            value=idx in state["flagged"],
            key=f"{key_prefix}_flag",
        )
        if is_flagged:
            state["flagged"].add(idx)
        else:
            state["flagged"].discard(idx)

        st.divider()
        b_prev, b_next, b_submit = st.columns([1, 1, 1.5])
        with b_prev:
            if st.button("Previous", disabled=idx == 0, width="stretch"):
                _jump_to(idx - 1)
                st.rerun()
        with b_next:
            if st.button("Next", disabled=idx + 1 >= len(items), width="stretch"):
                _jump_to(idx + 1)
                st.rerun()
        with b_submit:
            if st.button("Submit Exam", type="primary", width="stretch"):
                state["confirm_submit"] = True

        if state.get("confirm_submit"):
            unanswered = len(items) - answered_count
            if unanswered > 0:
                render_callout(
                    f"You still have {unanswered} unanswered or partially answered question(s). "
                    "Are you sure you want to submit now?",
                    title="Confirm Submission",
                    tone="warning",
                )
            else:
                render_callout(
                    "All 70 questions answered. Confirm final submission?",
                    title="Ready to Submit",
                    tone="neutral",
                )
            c_yes, c_no = st.columns(2)
            with c_yes:
                if st.button("Confirm Final Submit", type="primary", width="stretch"):
                    _submit_mock_exam(state, auto_submitted=False)
                    st.rerun()
            with c_no:
                if st.button("Cancel", width="stretch"):
                    state["confirm_submit"] = False
                    st.rerun()

    with nav_col, st.container(border=True):
        st.markdown("#### Question Navigator")
        render_navigator_grid(
            total_items=len(items),
            current_index=state["current_index"],
            answers=state["answers"],
            expected_counts=expected_counts,
            flagged=state["flagged"],
            on_select=_jump_to,
        )
        st.caption(f"Target pace: ≤ {TARGET_PACE_SEC}s/question")
