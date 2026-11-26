"""Live 120-minute countdown timer fragment for the Full Exam Simulator."""

from __future__ import annotations

import time
from collections.abc import Callable

import streamlit as st

from ccdvf_prep.blueprint import TARGET_PACE_SEC, TIME_LIMIT_SEC, TOTAL_ITEMS
from ccdvf_prep.ui.state import format_duration_mmss


@st.fragment(run_every="1s")
def render_mock_countdown_timer(
    *,
    started_monotonic: float,
    answered_count: int,
    on_timeout: Callable[[], None],
    time_limit_sec: int = TIME_LIMIT_SEC,
) -> None:
    """Display live remaining wall-clock time and auto-submit at 00:00."""
    elapsed = max(0.0, time.monotonic() - started_monotonic)
    remaining = max(0.0, time_limit_sec - elapsed)

    if remaining <= 0.0:
        on_timeout()
        st.rerun(scope="app")
        return

    avg_pace = elapsed / answered_count if answered_count > 0 else 0.0
    col1, col2, col3 = st.columns([2, 2, 2])
    with col1:
        label = "Time Remaining"
        if remaining <= 600:
            st.error(f"**{label}:** `{format_duration_mmss(remaining)}`")
        elif remaining <= 1800:
            st.warning(f"**{label}:** `{format_duration_mmss(remaining)}`")
        else:
            st.info(f"**{label}:** `{format_duration_mmss(remaining)}`")
    with col2:
        st.metric("Progress", f"{answered_count} / {TOTAL_ITEMS} answered")
    with col3:
        if answered_count > 0:
            delta_color = "inverse" if avg_pace > TARGET_PACE_SEC else "normal"
            st.metric(
                "Current Pace",
                f"{avg_pace:.1f}s / Q",
                delta=f"Budget {TARGET_PACE_SEC}s",
                delta_color=delta_color,
            )
        else:
            st.metric("Current Pace", "—", delta=f"Budget {TARGET_PACE_SEC}s")
