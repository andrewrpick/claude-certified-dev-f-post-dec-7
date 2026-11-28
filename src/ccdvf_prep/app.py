"""Streamlit entrypoint for the CCDV-F Exam Prep App (Post-Dec 7, 2026 Blueprint)."""

from __future__ import annotations

import streamlit as st

from ccdvf_prep.ui.pages.analytics import render_analytics_page
from ccdvf_prep.ui.pages.bank import render_bank_page
from ccdvf_prep.ui.pages.drill import render_drill_page
from ccdvf_prep.ui.pages.home import render_home_page
from ccdvf_prep.ui.pages.notes import render_notes_page
from ccdvf_prep.ui.pages.review import render_review_page
from ccdvf_prep.ui.pages.simulator import render_simulator_page
from ccdvf_prep.ui.theme import (
    inject_anthropic_theme,
    render_brand_sidebar,
    render_sidebar_blueprint_footer,
)


def main() -> None:
    st.set_page_config(
        page_title="CCDV-F Prep — Claude Certified Developer Foundations",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    inject_anthropic_theme()
    render_brand_sidebar()

    p_home = st.Page(render_home_page, title="Overview", url_path="overview", default=True)
    p_notes = st.Page(render_notes_page, title="Study Guide & Notes", url_path="notes")
    p_drill = st.Page(render_drill_page, title="Domain & Skill Drill", url_path="drill")
    p_sim = st.Page(render_simulator_page, title="Full Exam Simulator", url_path="simulator")
    p_review = st.Page(render_review_page, title="Weak-Spot Review", url_path="review")
    p_analytics = st.Page(render_analytics_page, title="Analytics Dashboard", url_path="analytics")
    p_bank = st.Page(render_bank_page, title="Question Bank", url_path="bank")

    st.session_state["nav_pages"] = {
        "home": p_home,
        "notes": p_notes,
        "drill": p_drill,
        "simulator": p_sim,
        "review": p_review,
        "analytics": p_analytics,
        "bank": p_bank,
    }

    pages = {
        "Study": [p_home, p_notes],
        "Practice": [p_drill, p_sim, p_review],
        "Insights & Library": [p_analytics, p_bank],
    }

    nav = st.navigation(pages)
    render_sidebar_blueprint_footer()
    nav.run()


if __name__ == "__main__":
    main()
