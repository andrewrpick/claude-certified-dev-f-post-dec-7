"""Overview & quick-start home page styled with the Anthropic editorial design system."""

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
from ccdvf_prep.db import count_questions_by_domain, list_notes, list_review_states
from ccdvf_prep.engine import (
    check_mock_readiness,
    get_pacing_breakdown,
    get_readiness_trend,
)
from ccdvf_prep.io import import_bank_directory, load_study_guides
from ccdvf_prep.ui.state import get_db
from ccdvf_prep.ui.theme import KpiItem, render_callout, render_kpi_row, render_page_header


def render_home_page() -> None:
    render_page_header(
        "Claude Certified Developer — Foundations",
        (
            "Focused local workspace for the Version 1.1 blueprint effective December 7, 2026: "
            "read domain guides, run targeted drills, and sit timed 70-question simulations."
        ),
        eyebrow="Exam Preparation · Version 1.1 Blueprint",
    )

    conn = get_db()
    readiness = check_mock_readiness(conn)
    trend = get_readiness_trend(conn)
    pacing = get_pacing_breakdown(conn)
    active_review = list_review_states(conn, status="active")
    mastered_review = list_review_states(conn, status="mastered")
    guides = load_study_guides()
    personal_notes = list_notes(conn)

    if readiness.total_available == 0 and DEFAULT_SEED_BANK_DIR.exists():
        render_callout(
            "Your local question bank is empty. Import the bundled 210-question starter bank "
            "to unlock full 70-question mocks and domain drills.",
            title="Get started in one click",
            tone="warning",
        )
        if st.button("Import Starter Bank (210 Questions)", type="primary"):
            summary = import_bank_directory(conn, DEFAULT_SEED_BANK_DIR)
            st.success(
                f"Imported {summary.inserted} questions "
                f"({summary.updated} updated). Ready to study!"
            )
            st.rerun()

    kpis: list[KpiItem] = [
        KpiItem(
            label="Question Bank",
            value=f"{readiness.total_available}",
            subtext="Ready for 70-Q mocks" if readiness.is_ready else "Import starter bank",
            tone="success" if readiness.is_ready else "warning",
        ),
        KpiItem(
            label="Latest Mock Score",
            value=f"{trend[-1].scaled_score}" if trend else "—",
            subtext=(
                f"{'Passing' if trend[-1].passed else 'Below 720'} · Goal {TARGET_SCORE}+"
                if trend
                else f"Pass {PASSING_SCORE} · Goal {TARGET_SCORE}+"
            ),
            tone=("success" if trend[-1].passed else "error") if trend else "neutral",
        ),
        KpiItem(
            label="Average Pace",
            value=(
                f"{pacing.overall_avg_time_sec:.1f}s"
                if pacing.overall_avg_time_sec is not None
                else "—"
            ),
            subtext=(
                f"Over {TARGET_PACE_SEC}s limit"
                if pacing.overall_exceeds_budget
                else f"Budget ≤ {TARGET_PACE_SEC}s · Goal < {GOAL_PACE_SEC}s"
            ),
            tone=(
                ("error" if pacing.overall_exceeds_budget else "success")
                if pacing.overall_avg_time_sec is not None
                else "neutral"
            ),
        ),
        KpiItem(
            label="Weak-Spot Queue",
            value=f"{len(active_review)}",
            subtext=f"{len(mastered_review)} mastered · {len(personal_notes)} notes",
            tone="warning" if len(active_review) > 0 else "success",
        ),
    ]
    render_kpi_row(kpis)

    nav_pages = st.session_state.get("nav_pages", {})
    st.subheader("Study Paths")
    p1, p2, p3, p4 = st.columns(4)
    with p1, st.container(border=True):
        st.markdown("**Study Guides**")
        st.caption(f"{len(guides)} domain guides covering all 24 skills plus personal notes.")
        if "notes" in nav_pages and st.button(
            "Read Guides", key="home_go_notes", use_container_width=True
        ):
            st.switch_page(nav_pages["notes"])
    with p2, st.container(border=True):
        st.markdown("**Domain & Skill Drill**")
        st.caption("5, 10, or 20 questions with instant rationales and paused review timing.")
        if "drill" in nav_pages and st.button(
            "Start Drill", key="home_go_drill", use_container_width=True
        ):
            st.switch_page(nav_pages["drill"])
    with p3, st.container(border=True):
        st.markdown("**Full Exam Simulator**")
        st.caption(
            f"{TOTAL_ITEMS} items ({SCORED_ITEMS} scored + {UNSCORED_ITEMS} unscored) · "
            f"{TIME_LIMIT_SEC // 60} min."
        )
        if "simulator" in nav_pages and st.button(
            "Open Simulator", key="home_go_sim", type="primary", use_container_width=True
        ):
            st.switch_page(nav_pages["simulator"])
    with p4, st.container(border=True):
        st.markdown("**Weak-Spot Review**")
        st.caption("Ordered by Weight × Error Rate; 2 separate sessions to master.")
        if "review" in nav_pages and st.button(
            "Review Weak Spots", key="home_go_review", use_container_width=True
        ):
            st.switch_page(nav_pages["review"])

    st.subheader("Blueprint Weights & Bank Coverage")
    st.caption(
        f"Exam format: {TOTAL_ITEMS} items ({SCORED_ITEMS} scored + {UNSCORED_ITEMS} unidentified "
        f"unscored)  ·  Time limit: {TIME_LIMIT_SEC // 60} min  ·  Passing score: {PASSING_SCORE}"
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
