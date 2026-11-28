"""Live 120-minute countdown timer fragment for the Full Exam Simulator."""

from __future__ import annotations

import time
from collections.abc import Callable

import streamlit as st

from ccdvf_prep.blueprint import TARGET_PACE_SEC, TIME_LIMIT_SEC, TOTAL_ITEMS
from ccdvf_prep.ui.state import format_duration_mmss
from ccdvf_prep.ui.theme import compact_html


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
    time_tone = ""
    if remaining <= 600:
        time_tone = "tone-error"
    elif remaining <= 1800:
        time_tone = "tone-warning"

    pace_tone = "tone-error" if (answered_count > 0 and avg_pace > TARGET_PACE_SEC) else ""
    pace_display = f"{avg_pace:.1f}s / Q" if answered_count > 0 else "—"

    st.markdown(
        compact_html(
            f"""
            <div class="an-exam-bar">
                <div class="an-exam-pill {time_tone}">
                    <div class="an-exam-pill-label">Time Remaining</div>
                    <div class="an-exam-pill-value">{format_duration_mmss(remaining)}</div>
                </div>
                <div class="an-exam-pill">
                    <div class="an-exam-pill-label">Answered</div>
                    <div class="an-exam-pill-value">{answered_count} / {TOTAL_ITEMS}</div>
                </div>
                <div class="an-exam-pill {pace_tone}">
                    <div class="an-exam-pill-label">Current Pace (Budget ≤ {TARGET_PACE_SEC}s)</div>
                    <div class="an-exam-pill-value">{pace_display}</div>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )
