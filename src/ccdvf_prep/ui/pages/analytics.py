"""Plotly Analytics Dashboard: readiness trend, domain heatmap, and pacing breakdown."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from ccdvf_prep.blueprint import GOAL_PACE_SEC, PASSING_SCORE, TARGET_PACE_SEC, TARGET_SCORE
from ccdvf_prep.engine import get_domain_heatmap, get_pacing_breakdown, get_readiness_trend
from ccdvf_prep.ui.state import get_db


def render_analytics_page() -> None:
    st.title("Analytics Dashboard")
    st.caption(
        f"Track simulated scaled scores against the {PASSING_SCORE} passing mark "
        f"({TARGET_SCORE}+ goal) and monitor pacing against the {TARGET_PACE_SEC}s/question limit."
    )

    conn = get_db()
    scope_label = st.radio(
        "Analytics Scope (Heatmap & Pacing)",
        options=["All Sessions", "Full Mocks Only", "Drills Only", "Weak-Spot Reviews Only"],
        horizontal=True,
    )
    mode_map = {
        "All Sessions": None,
        "Full Mocks Only": "mock",
        "Drills Only": "drill",
        "Weak-Spot Reviews Only": "review",
    }
    mode_filter = mode_map[scope_label]

    # 1. Readiness Summary Trend Line
    st.subheader("Readiness Summary — Mock Exam Scaled Score Trend")
    trend = get_readiness_trend(conn)
    if trend:
        fig_trend = go.Figure()
        fig_trend.add_trace(
            go.Scatter(
                x=[f"Mock #{p.mock_number}" for p in trend],
                y=[p.scaled_score for p in trend],
                mode="lines+markers+text",
                text=[str(p.scaled_score) for p in trend],
                textposition="top center",
                name="Scaled Score",
                line={"color": "#2563eb", "width": 3},
                marker={"size": 10},
                hovertemplate=(
                    "<b>%{x}</b><br>Scaled Score: %{y}<br>"
                    "Avg Pace: %{customdata[0]:.1f}s/Q<br>"
                    "Completed: %{customdata[1]}<extra></extra>"
                ),
                customdata=[[p.avg_time_sec, p.completed_at] for p in trend],
            )
        )
        fig_trend.add_hline(
            y=PASSING_SCORE,
            line_dash="dash",
            line_color="#dc2626",
            annotation_text=f"Pass ({PASSING_SCORE})",
            annotation_position="bottom right",
        )
        fig_trend.add_hline(
            y=TARGET_SCORE,
            line_dash="dot",
            line_color="#16a34a",
            annotation_text=f"Readiness Goal ({TARGET_SCORE})",
            annotation_position="top right",
        )
        fig_trend.update_layout(
            yaxis={"range": [100, 1020], "title": "Simulated Scaled Score (100–1,000)"},
            xaxis={"title": "Completed Full Mocks"},
            height=360,
            margin={"l": 40, "r": 20, "t": 20, "b": 40},
        )
        st.plotly_chart(fig_trend, use_container_width=True)
    else:
        st.info("Complete at least one Full Exam Simulator run to see your scaled score trend.")

    st.divider()

    # 2. Domain Heatmap
    st.subheader("Domain Heatmap — Accuracy, Volume & Weighted Score Gap")
    heatmap = get_domain_heatmap(conn, mode=mode_filter)
    attempted_domains = [row for row in heatmap if row.attempts_count > 0]

    table_rows = [
        {
            "Domain": row.domain_name,
            "Weight": f"{int(round(row.weight * 100))}%",
            "Attempts": row.attempts_count,
            "Accuracy %": f"{row.accuracy_pct:.1f}%" if row.accuracy_pct is not None else "—",
            "Weighted Score Gap": (
                f"{row.weighted_score_gap * 100:.2f} pts"
                if row.weighted_score_gap is not None
                else "—"
            ),
        }
        for row in heatmap
    ]
    st.dataframe(table_rows, use_container_width=True, hide_index=True)

    if attempted_domains:
        sorted_by_gap = sorted(
            attempted_domains,
            key=lambda r: r.weighted_score_gap or 0.0,
            reverse=True,
        )
        fig_gap = go.Figure(
            go.Bar(
                x=[(r.weighted_score_gap or 0.0) * 100 for r in sorted_by_gap],
                y=[r.domain_name for r in sorted_by_gap],
                orientation="h",
                marker_color=[
                    "#dc2626" if (r.accuracy_pct or 0.0) < 70.0 else "#2563eb"
                    for r in sorted_by_gap
                ],
                text=[f"{r.accuracy_pct:.1f}% acc ({r.attempts_count} Qs)" for r in sorted_by_gap],
                textposition="auto",
            )
        )
        fig_gap.update_layout(
            xaxis_title="Weighted Score Gap (Blueprint Weight × Error Rate × 100)",
            yaxis={"autorange": "reversed"},
            height=340,
            margin={"l": 20, "r": 20, "t": 20, "b": 40},
        )
        st.plotly_chart(fig_gap, use_container_width=True)
    else:
        st.info("No attempts recorded in this scope yet.")

    st.divider()

    # 3. Pacing Breakdown
    st.subheader(f"Pacing Breakdown (Red when > {TARGET_PACE_SEC}s/question)")
    pacing = get_pacing_breakdown(conn, mode=mode_filter)
    if pacing.overall_avg_time_sec is not None:
        c1, c2, c3 = st.columns(3)
        c1.metric("Attempts Analyzed", str(pacing.total_attempts))
        c2.metric(
            "Overall Average Pace",
            f"{pacing.overall_avg_time_sec:.1f}s / Q",
            delta="OVER 103s BUDGET" if pacing.overall_exceeds_budget else "Within 103s budget",
            delta_color="inverse" if pacing.overall_exceeds_budget else "normal",
        )
        c3.metric("Target Readiness Pace", f"< {GOAL_PACE_SEC}s / Q")

        paced_domains = [r for r in pacing.by_domain if r.avg_time_sec is not None]
        fig_pace = go.Figure(
            go.Bar(
                x=[r.domain_name for r in paced_domains],
                y=[r.avg_time_sec for r in paced_domains],
                marker_color=["#dc2626" if r.exceeds_budget else "#0ea5e9" for r in paced_domains],
                text=[f"{r.avg_time_sec:.1f}s" for r in paced_domains],
                textposition="outside",
            )
        )
        fig_pace.add_hline(
            y=TARGET_PACE_SEC,
            line_dash="dash",
            line_color="#dc2626",
            annotation_text=f"Exam Limit ({TARGET_PACE_SEC}s)",
            annotation_position="top right",
        )
        fig_pace.add_hline(
            y=GOAL_PACE_SEC,
            line_dash="dot",
            line_color="#16a34a",
            annotation_text=f"Goal ({GOAL_PACE_SEC}s)",
            annotation_position="bottom right",
        )
        fig_pace.update_layout(
            yaxis_title="Average Seconds per Question",
            height=360,
            margin={"l": 40, "r": 20, "t": 30, "b": 80},
        )
        st.plotly_chart(fig_pace, use_container_width=True)
    else:
        st.info("Complete at least one question to view pacing telemetry.")
