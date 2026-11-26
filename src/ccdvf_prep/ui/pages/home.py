"""Overview & quick-start home page."""

from __future__ import annotations

import streamlit as st

from ccdvf_prep.blueprint import (
    DEFAULT_SEED_BANK_DIR,
    GOAL_PACE_SEC,
    PASSING_SCORE,
    SCORED_ITEMS,
    TARGET_PACE_SEC,
    TARGET_SCORE,
    TIME_LIMIT_SEC,
    TOTAL_ITEMS,
    UNSCORED_ITEMS,
    load_taxonomy,
)
from ccdvf_prep.db import count_questions_by_domain, list_review_states
from ccdvf_prep.engine import (
    check_mock_readiness,
    get_pacing_breakdown,
    get_readiness_trend,
)
from ccdvf_prep.io import import_bank_directory
from ccdvf_prep.ui.state import get_db


def render_home_page() -> None:
    st.title("CCDV-F Exam Prep — Version 1.1 Blueprint")
    st.caption(
        "Single-user local trainer for the post-December 7, 2026 Claude Certified Developer – "
        "Foundations exam."
    )

    conn = get_db()
    readiness = check_mock_readiness(conn)
    trend = get_readiness_trend(conn)
    pacing = get_pacing_breakdown(conn)
    active_review = list_review_states(conn, status="active")
    mastered_review = list_review_states(conn, status="mastered")

    if readiness.total_available == 0 and DEFAULT_SEED_BANK_DIR.exists():
        st.info(
            "Your local question bank is currently empty. Import the bundled validated "
            "post-Dec 7 starter bank to begin drilling and running full 70-question mocks."
        )
        if st.button("Import Starter Bank (210 Questions)", type="primary"):
            summary = import_bank_directory(conn, DEFAULT_SEED_BANK_DIR)
            st.success(
                f"Imported {summary.inserted} questions "
                f"({summary.updated} updated). Ready to study!"
            )
            st.rerun()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric(
        "Question Bank",
        f"{readiness.total_available} items",
        delta="Mock ready" if readiness.is_ready else "Needs more items",
        delta_color="normal" if readiness.is_ready else "off",
    )
    if trend:
        latest = trend[-1]
        col2.metric(
            "Latest Mock Score",
            f"{latest.scaled_score} / 1,000",
            delta=f"{'PASS' if latest.passed else 'BELOW 720'} (Goal {TARGET_SCORE}+)",
            delta_color="normal" if latest.passed else "inverse",
        )
    else:
        col2.metric("Latest Mock Score", "—", delta=f"Pass {PASSING_SCORE} / Goal {TARGET_SCORE}+")

    if pacing.overall_avg_time_sec is not None:
        col3.metric(
            "Avg Pace",
            f"{pacing.overall_avg_time_sec:.1f}s / Q",
            delta=f"Limit {TARGET_PACE_SEC}s (Goal <{GOAL_PACE_SEC}s)",
            delta_color="inverse" if pacing.overall_exceeds_budget else "normal",
        )
    else:
        col3.metric("Avg Pace", "—", delta=f"Limit {TARGET_PACE_SEC}s / Q")

    col4.metric(
        "Weak-Spot Queue",
        f"{len(active_review)} active",
        delta=f"{len(mastered_review)} mastered",
    )

    st.divider()
    st.subheader("Post-December 7 Blueprint & Bank Coverage")
    st.caption(
        f"Format: {TOTAL_ITEMS} items ({SCORED_ITEMS} scored + {UNSCORED_ITEMS} unidentified "
        f"unscored)  |  Time Limit: {TIME_LIMIT_SEC // 60} min  |  Passing Score: {PASSING_SCORE}"
    )

    counts = count_questions_by_domain(conn)
    rows = []
    for d in load_taxonomy():
        have = counts.get(d.id, 0)
        rows.append(
            {
                "Domain": d.name,
                "Weight": f"{int(round(d.weight * 100))}%",
                "Scored / Mock": d.scored_item_count,
                "In Bank": have,
                "Full Mocks Supported": have // d.scored_item_count if d.scored_item_count else 0,
                "Skills": len(d.skills),
            }
        )
    st.dataframe(rows, use_container_width=True, hide_index=True)
