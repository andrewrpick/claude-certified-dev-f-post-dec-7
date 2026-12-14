"""Plotly Analytics Dashboard styled with the Anthropic editorial design system."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from ccdvf_prep.blueprint import GOAL_PACE_SEC, PASSING_SCORE, TARGET_PACE_SEC, TARGET_SCORE
from ccdvf_prep.engine import get_domain_heatmap, get_pacing_breakdown, get_readiness_trend
from ccdvf_prep.ui.state import get_db
from ccdvf_prep.ui.theme import (
    KpiItem,
    apply_anthropic_plotly_theme,
    get_colors,
    render_callout,
    render_kpi_row,
    render_page_header,
)


def render_analytics_page() -> None:
    colors = get_colors()
    render_page_header(
        "Analytics Dashboard",
        (
            "Track estimated scaled scores (linear mapping, not the official conversion) "
            f"against the {PASSING_SCORE} passing mark "
            f"({TARGET_SCORE}+ target) and monitor pacing against the {TARGET_PACE_SEC}s/Q budget."
        ),
        eyebrow="Insights · Readiness & Pacing",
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
                textfont={"color": colors["ink_primary"], "size": 12},
                name="Scaled Score",
                line={"color": colors["clay"], "width": 3},
                marker={
                    "size": 10,
                    "color": colors["clay"],
                    "line": {"color": colors["surface"], "width": 2},
                },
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
            line_color=colors["error"],
            annotation_text=f"Pass ({PASSING_SCORE})",
            annotation_position="bottom right",
            annotation_font_color=colors["error"],
        )
        fig_trend.add_hline(
            y=TARGET_SCORE,
            line_dash="dot",
            line_color=colors["success"],
            annotation_text=f"Readiness Goal ({TARGET_SCORE})",
            annotation_position="top right",
            annotation_font_color=colors["success"],
        )
        apply_anthropic_plotly_theme(fig_trend, height=360)
        fig_trend.update_layout(
            yaxis={"range": [100, 1020], "title": "Estimated Scaled Score (100–1,000)"},
            xaxis={"title": "Completed Full Mocks"},
            margin={"l": 45, "r": 25, "t": 24, "b": 45},
        )
        with st.container(border=True):
            st.plotly_chart(fig_trend, width="stretch")
    else:
        render_callout(
            "Complete at least one Full Exam Simulator run to populate your scaled score trend.",
            tone="neutral",
        )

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
    st.dataframe(table_rows, width="stretch", hide_index=True)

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
                    colors["error"] if (r.accuracy_pct or 0.0) < 70.0 else colors["clay"]
                    for r in sorted_by_gap
                ],
                text=[f"{r.accuracy_pct:.1f}% acc ({r.attempts_count} Qs)" for r in sorted_by_gap],
                textposition="auto",
                textfont={"color": colors["surface"]},
            )
        )
        apply_anthropic_plotly_theme(fig_gap, height=340)
        fig_gap.update_layout(
            xaxis_title="Weighted Score Gap (Blueprint Weight × Error Rate × 100)",
            yaxis={"autorange": "reversed"},
            margin={"l": 20, "r": 25, "t": 20, "b": 45},
        )
        with st.container(border=True):
            st.plotly_chart(fig_gap, width="stretch")
    else:
        render_callout("No attempts recorded in this scope yet.", tone="neutral")

    st.divider()

    # 3. Pacing Breakdown
    st.subheader(f"Pacing Breakdown (Flagged Red when > {TARGET_PACE_SEC}s/Q)")
    pacing = get_pacing_breakdown(conn, mode=mode_filter)
    if pacing.overall_avg_time_sec is not None:
        render_kpi_row(
            [
                KpiItem(label="Attempts Analyzed", value=str(pacing.total_attempts)),
                KpiItem(
                    label="Overall Average Pace",
                    value=f"{pacing.overall_avg_time_sec:.1f}s",
                    subtext=(
                        f"Exceeds {TARGET_PACE_SEC}s budget"
                        if pacing.overall_exceeds_budget
                        else f"Within {TARGET_PACE_SEC}s budget"
                    ),
                    tone="error" if pacing.overall_exceeds_budget else "success",
                ),
                KpiItem(
                    label="Target Readiness Pace",
                    value=f"< {GOAL_PACE_SEC}s",
                    subtext=f"Hard exam avg: {TARGET_PACE_SEC}s / Q",
                ),
            ]
        )

        paced_domains = [r for r in pacing.by_domain if r.avg_time_sec is not None]
        fig_pace = go.Figure(
            go.Bar(
                x=[r.domain_name for r in paced_domains],
                y=[r.avg_time_sec for r in paced_domains],
                marker_color=[
                    colors["error"] if r.exceeds_budget else colors["slate"] for r in paced_domains
                ],
                text=[f"{r.avg_time_sec:.1f}s" for r in paced_domains],
                textposition="outside",
                textfont={"color": colors["ink_secondary"]},
            )
        )
        fig_pace.add_hline(
            y=TARGET_PACE_SEC,
            line_dash="dash",
            line_color=colors["error"],
            annotation_text=f"Exam Limit ({TARGET_PACE_SEC}s)",
            annotation_position="top right",
            annotation_font_color=colors["error"],
        )
        fig_pace.add_hline(
            y=GOAL_PACE_SEC,
            line_dash="dot",
            line_color=colors["success"],
            annotation_text=f"Goal ({GOAL_PACE_SEC}s)",
            annotation_position="bottom right",
            annotation_font_color=colors["success"],
        )
        apply_anthropic_plotly_theme(fig_pace, height=370)
        fig_pace.update_layout(
            yaxis_title="Average Seconds per Question",
            margin={"l": 45, "r": 25, "t": 32, "b": 85},
        )
        with st.container(border=True):
            st.plotly_chart(fig_pace, width="stretch")
    else:
        render_callout("Complete at least one question to view pacing telemetry.", tone="neutral")
