"""Interactive 70-item question navigator grid (Answered / Unanswered / Flagged)."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

import streamlit as st


def render_navigator_grid(
    *,
    total_items: int,
    current_index: int,
    answers: Mapping[int, Sequence[int]],
    expected_counts: Mapping[int, int],
    flagged: set[int],
    on_select: Callable[[int], None],
) -> None:
    """Render a compact filterable navigator grid for jumping between mock exam items."""
    filter_mode = st.radio(
        "Navigator filter",
        options=["All", "Unanswered", "Flagged"],
        horizontal=True,
        key="sim_nav_filter",
        label_visibility="collapsed",
    )

    indices: list[int] = []
    for idx in range(total_items):
        is_answered = len(answers.get(idx, ())) == expected_counts.get(idx, 1)
        is_flagged = idx in flagged
        if filter_mode == "Unanswered" and is_answered:
            continue
        if filter_mode == "Flagged" and not is_flagged:
            continue
        indices.append(idx)

    if not indices:
        st.caption(f"No questions match filter: {filter_mode}.")
        return

    st.caption("Legend: `[#]` Current  |  `✓` Answered  |  `⚑` Flagged  |  `○` Unanswered")
    cols_per_row = 7
    for row_start in range(0, len(indices), cols_per_row):
        row_items = indices[row_start : row_start + cols_per_row]
        cols = st.columns(cols_per_row)
        for col, idx in zip(cols, row_items, strict=False):
            is_answered = len(answers.get(idx, ())) == expected_counts.get(idx, 1)
            is_flagged = idx in flagged
            marker = "✓" if is_answered else "○"
            flag_str = "⚑" if is_flagged else ""
            label = f"{idx + 1}{marker}{flag_str}"
            btn_type = "primary" if idx == current_index else "secondary"
            with col:
                if st.button(
                    label,
                    key=f"sim_nav_btn_{idx}",
                    type=btn_type,
                    use_container_width=True,
                ):
                    on_select(idx)
                    st.rerun()
